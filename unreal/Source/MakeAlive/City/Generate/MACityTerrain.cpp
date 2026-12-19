#include "City/Generate/MACityTerrain.h"

#include "City/Generate/MACityWater.h"

namespace
{
	/** Level ground reaches this far past anything built. */
	const double LevelMarginM = 20.0;
	/** A shore climbs from the waterline to the level plane over this run. */
	const double ShoreRunM = 30.0;
	/** The bed, at its deepest, under the water's surface. */
	const double BedDepthM = 1.2;
	/** How steeply hills start to climb, and how gently they leave the level ground (the rounding, metres). */
	const double Climb = 0.48;
	const double FootM = 22.0;
	/** Erosion: rounds, how hard water cuts against how hard the land holds its shape, and the slope loose ground
	 *  stands at (steep enough for bare rock on the flanks). */
	const int32 Rounds = 8;
	const double Cut = 0.045;
	const double Hold = 0.3;
	const double Talus = 0.9;
	const int32 SlumpPasses = 25;
	/** Rounds of averaging that take the creases out of the land before the water gets to it. */
	const int32 SmoothPasses = 4;
	/** The highest the hills of the map grow, metres above the level plane; and those past its edge. */
	const double HillCapM = 95.0;
	const double OuterCapM = 135.0;
	/** Past the map's edge, how far the ground takes to run from the edge's height into the far hills. */
	const double OuterRampM = 450.0;
	/** Hills sink to this share of their height along a river, and recover over this run: valleys follow rivers. */
	const double ValleyFloor = 0.3;
	const double ValleyRunM = 180.0;
	/** Rivers: stations along the curve; level with the flat water this near anything built, the sea or a lake;
	 *  climbing to their valley over the next run; this far under the valley floor; banks reshaped this far out, at
	 *  most over this run. */
	const double StationM = 5.0;
	const double PinM = 45.0;
	const double PinRampM = 120.0;
	const double ChannelM = 1.5;
	const double BankReachM = 120.0;
	const double BankRunMaxM = 110.0;

	/** A grid of corners, and the marking of what stands on it. */
	struct FCorners
	{
		FVector2D Min;
		double Step;
		int32 NX, NZ;
		TArray<uint8> Set;

		void Segment(const FVector2D& A, const FVector2D& B, double Radius)
		{
			const double R = FMath::Max(Radius, Step * 0.75);
			const int32 I0 = FMath::Max(0, FMath::FloorToInt32((FMath::Min(A.X, B.X) - R - Min.X) / Step));
			const int32 I1 = FMath::Min(NX - 1, FMath::CeilToInt32((FMath::Max(A.X, B.X) + R - Min.X) / Step));
			const int32 K0 = FMath::Max(0, FMath::FloorToInt32((FMath::Min(A.Y, B.Y) - R - Min.Y) / Step));
			const int32 K1 = FMath::Min(NZ - 1, FMath::CeilToInt32((FMath::Max(A.Y, B.Y) + R - Min.Y) / Step));
			for (int32 K = K0; K <= K1; ++K)
			{
				for (int32 I = I0; I <= I1; ++I)
				{
					const FVector2D P(Min.X + I * Step, Min.Y + K * Step);
					if (FVector2D::DistSquared(P, FMath::ClosestPointOnSegment2D(P, A, B)) <= R * R)
					{
						Set[K * NX + I] = 1;
					}
				}
			}
		}

		void Point(const FVector& At) { Segment(FVector2D(At.X, At.Z), FVector2D(At.X, At.Z), 0.0); }

		/** A polygon's outline and its inside. */
		void Fill(TConstArrayView<FVector2D> Poly)
		{
			if (Poly.Num() == 0)
			{
				return;
			}
			double Lo = Poly[0].Y, Hi = Poly[0].Y;
			for (int32 N = 0; N < Poly.Num(); ++N)
			{
				Segment(Poly[N], Poly[(N + 1) % Poly.Num()], 0.0);
				Lo = FMath::Min(Lo, Poly[N].Y);
				Hi = FMath::Max(Hi, Poly[N].Y);
			}
			const int32 K0 = FMath::Max(0, FMath::CeilToInt32((Lo - Min.Y) / Step));
			const int32 K1 = FMath::Min(NZ - 1, FMath::FloorToInt32((Hi - Min.Y) / Step));
			for (int32 K = K0; K <= K1; ++K)
			{
				const double Z = Min.Y + K * Step;
				TArray<double, TInlineAllocator<8>> Cross;
				for (int32 N = 0; N < Poly.Num(); ++N)
				{
					const FVector2D A = Poly[N], B = Poly[(N + 1) % Poly.Num()];
					if ((A.Y <= Z) != (B.Y <= Z))
					{
						Cross.Add(A.X + (B.X - A.X) * (Z - A.Y) / (B.Y - A.Y));
					}
				}
				Cross.Sort();
				for (int32 C = 0; C + 1 < Cross.Num(); C += 2)
				{
					const int32 I1 = FMath::Min(NX - 1, FMath::FloorToInt32((Cross[C + 1] - Min.X) / Step));
					for (int32 I = FMath::Max(0, FMath::CeilToInt32((Cross[C] - Min.X) / Step)); I <= I1; ++I)
					{
						Set[K * NX + I] = 1;
					}
				}
			}
		}
	};

	/** Metres from each corner to the nearest set one (exact Euclidean distance transform, Felzenszwalb). */
	TArray<float> Distances(const TArray<uint8>& Set, int32 NX, int32 NZ, double Step)
	{
		TArray<double> Grid;
		Grid.SetNumUninitialized(NX * NZ);
		for (int32 N = 0; N < Grid.Num(); ++N)
		{
			Grid[N] = Set[N] ? 0.0 : 1e12;
		}
		const int32 Long = FMath::Max(NX, NZ);
		TArray<double> F, D, Z;
		TArray<int32> V;
		F.SetNumUninitialized(Long);
		D.SetNumUninitialized(Long);
		Z.SetNumUninitialized(Long + 1);
		V.SetNumUninitialized(Long);
		auto Line = [&](int32 First, int32 Stride, int32 Count)
		{
			for (int32 Q = 0; Q < Count; ++Q)
			{
				F[Q] = Grid[First + Q * Stride];
			}
			int32 K = 0;
			V[0] = 0;
			Z[0] = -1e30;
			Z[1] = 1e30;
			for (int32 Q = 1; Q < Count; ++Q)
			{
				auto Meet = [&](int32 P) { return ((F[Q] + double(Q) * Q) - (F[P] + double(P) * P)) / (2.0 * (Q - P)); };
				double S = Meet(V[K]);
				while (S <= Z[K])
				{
					S = Meet(V[--K]);
				}
				V[++K] = Q;
				Z[K] = S;
				Z[K + 1] = 1e30;
			}
			K = 0;
			for (int32 Q = 0; Q < Count; ++Q)
			{
				while (Z[K + 1] < Q)
				{
					++K;
				}
				Grid[First + Q * Stride] = double(Q - V[K]) * (Q - V[K]) + F[V[K]];
			}
		};
		for (int32 I = 0; I < NX; ++I)
		{
			Line(I, NX, NZ);
		}
		for (int32 K = 0; K < NZ; ++K)
		{
			Line(K * NX, 1, NX);
		}
		TArray<float> Out;
		Out.SetNumUninitialized(Grid.Num());
		for (int32 N = 0; N < Grid.Num(); ++N)
		{
			Out[N] = static_cast<float>(FMath::Sqrt(Grid[N]) * Step);
		}
		return Out;
	}

	/** The world's height at a point of the city, between the world's cell centres. */
	double WorldHeight(const FMACityRelief& Relief, const FVector2D& P)
	{
		if (Relief.HeightM.Num() < Relief.Cols * Relief.Rows || Relief.Cols < 1 || Relief.Rows < 1)
		{
			return 0.0;
		}
		const double U = FMath::Clamp((P.X - Relief.MinM.X) / Relief.CellM - 0.5, 0.0, Relief.Cols - 1.0);
		const double V = FMath::Clamp((P.Y - Relief.MinM.Y) / Relief.CellM - 0.5, 0.0, Relief.Rows - 1.0);
		const int32 I = FMath::FloorToInt32(U), K = FMath::FloorToInt32(V);
		auto H = [&](int32 X, int32 Y)
		{
			return Relief.HeightM[FMath::Min(Y, Relief.Rows - 1) * Relief.Cols + FMath::Min(X, Relief.Cols - 1)];
		};
		return FMath::Lerp(FMath::Lerp(H(I, K), H(I + 1, K), U - I), FMath::Lerp(H(I, K + 1), H(I + 1, K + 1), U - I), V - K);
	}

	/** Seeded rolling hills and ridges, metres above the level plane: about 22 m in the lowest valleys to 75 m on the
	 *  highest ridges, whatever the world's own heights are (they add on top). */
	double TerrainHillHeight(const FVector2D& P, double Ox, double Oz)
	{
		auto Noise = [&P, Ox, Oz](double SizeM, double Turn)
		{
			return FMath::PerlinNoise2D(FVector2D(P.X / SizeM + Ox + Turn, P.Y / SizeM + Oz - Turn));
		};
		const double Mass = FMath::Clamp(0.5 + 0.8 * Noise(950.0, 3.1), 0.0, 1.0);
		const double Roll = FMath::Clamp(0.5 + 0.7 * (0.55 * Noise(380.0, 11.7) + 0.3 * Noise(170.0, 29.3) + 0.15 * Noise(75.0, 41.9)), 0.0, 1.0);
		const double R1 = 1.0 - FMath::Abs(Noise(260.0, 53.1)), R2 = 1.0 - FMath::Abs(Noise(120.0, 71.3));
		const double Ridge = 0.7 * R1 * R1 * R1 + 0.3 * R2 * R2;
		const double Raw = 0.4 * Mass + 0.25 * Roll + 0.35 * Ridge * (0.55 + 0.45 * Mass);
		return 22.0 + 53.0 * FMath::Clamp(Raw, 0.0, 1.0);
	}

	/** A station on a river's curve: where, half the water's width, the water's surface. */
	struct FTerrainRiverStation
	{
		FVector2D P = FVector2D::ZeroVector;
		double Half = 0.0;
		double Y = 0.0;
	};

	/** Cuts the free corners (those above zero) the way running water and sliding ground would. */
	void Erode(TArray<float>& Rise, int32 NX, int32 NZ, double Step)
	{
		const int32 Count = NX * NZ;
		const TArray<float> Shape = Rise;
		const FIntPoint Around[8] = { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 }, { 1, 1 }, { -1, 1 }, { 1, -1 }, { -1, -1 } };
		auto Each = [&](int32 N, auto&& Do)
		{
			const int32 I = N % NX, K = N / NX;
			for (int32 A = 0; A < 8; ++A)
			{
				const int32 X = I + Around[A].X, Y = K + Around[A].Y;
				if (X >= 0 && X < NX && Y >= 0 && Y < NZ)
				{
					Do(Y * NX + X, A < 4 ? 1.0 : UE_DOUBLE_SQRT_2);
				}
			}
		};
		struct FItem
		{
			float Level;
			int32 N;
			bool operator<(const FItem& Other) const { return Level != Other.Level ? Level < Other.Level : N < Other.N; }
		};
		TArray<int32> To, Order;
		TArray<uint8> State;
		TArray<float> Area;
		TArray<FItem> Heap;
		for (int32 Round = 0; Round < Rounds; ++Round)
		{
			// flood the land from the level ground upwards: every corner drains to one already reached, pits included
			To.Init(INDEX_NONE, Count);
			State.Init(0, Count);
			Order.Reset();
			Heap.Reset();
			for (int32 N = 0; N < Count; ++N)
			{
				if (Shape[N] <= 0.f)
				{
					State[N] = 2;
				}
			}
			for (int32 N = 0; N < Count; ++N)
			{
				if (State[N] == 2)
				{
					continue;
				}
				Each(N, [&](int32 M, double)
				{
					if (State[N] == 0 && Shape[M] <= 0.f)
					{
						State[N] = 1;
						To[N] = M;
						Heap.HeapPush(FItem{ Rise[N], N });
					}
				});
			}
			while (Heap.Num() > 0)
			{
				FItem Item;
				Heap.HeapPop(Item, EAllowShrinking::No);
				const int32 N = Item.N;
				double Steepest = 0.0;
				Each(N, [&](int32 M, double L)
				{
					// a little chance in the choice, or every gully would run dead straight along the grid
					const uint32 Lot = (static_cast<uint32>(N) * 2654435761u) ^ (static_cast<uint32>(M) * 2246822519u);
					const double Slope = (Rise[N] - Rise[M]) / L * (0.6 + 0.8 * ((Lot >> 16) / 65535.0));
					if (State[M] == 2 && Slope > Steepest)
					{
						Steepest = Slope;
						To[N] = M;
					}
				});
				State[N] = 2;
				Order.Add(N);
				Each(N, [&](int32 M, double)
				{
					if (State[M] == 0)
					{
						State[M] = 1;
						To[M] = N;
						Heap.HeapPush(FItem{ FMath::Max(Rise[M], Item.Level), M });
					}
				});
			}
			// how much land drains through each corner
			Area.Init(1.f, Count);
			for (int32 O = Order.Num() - 1; O >= 0; --O)
			{
				Area[To[Order[O]]] += Area[Order[O]];
			}
			// stream power: the more water, the nearer a corner is cut to the one it drains to
			for (const int32 N : Order)
			{
				const int32 M = To[N];
				const double Length = (M % NX != N % NX && M / NX != N / NX) ? UE_DOUBLE_SQRT_2 : 1.0;
				const double Power = Cut * FMath::Sqrt(static_cast<double>(Area[N])) / Length;
				const double Stream = FMath::Min(Rise[M], Shape[N]);
				const double Target = (Hold * Shape[N] + Power * Stream) / (Hold + Power);
				Rise[N] = static_cast<float>(FMath::Lerp(static_cast<double>(Rise[N]), Target, 0.6));
			}
		}
		// ground steeper than it can rest at slides down
		for (int32 Pass = 0; Pass < SlumpPasses; ++Pass)
		{
			for (int32 N = 0; N < Count; ++N)
			{
				if (Shape[N] <= 0.f)
				{
					continue;
				}
				Each(N, [&](int32 M, double L)
				{
					const double Excess = Rise[N] - Rise[M] - Talus * Step * L;
					if (Excess > 0.0)
					{
						Rise[N] -= static_cast<float>(Excess * 0.2);
						if (Shape[M] > 0.f)
						{
							Rise[M] += static_cast<float>(Excess * 0.2);
						}
					}
				});
			}
		}
	}
}


void FMACityTerrain::Init(const FMACityLayout& Layout, const FMACityWater& Water)
{
	Min = Layout.Ground.MinM;
	Max = Layout.Ground.MaxM;
	CountX = Water.NumX();
	CountZ = Water.NumZ();
	StepM = Water.Step();
	Plane = Layout.Ground.YM;
	Base = Layout.Waters.Num() > 0 ? Layout.Waters[0].YM : -1.6;
	Top = Plane;
	PeakAt = Min;
	SlopedCorners = 0;
	Relief = Layout.Relief;
	NoiseX = (Layout.Seed % 911) * 0.731 + 0.37;
	NoiseZ = (Layout.Seed % 877) * 0.517 + 0.61;
	const int32 NX = CountX + 1, NZ = CountZ + 1;
	Height.Init(static_cast<float>(Plane), NX * NZ);
	Surface.Init(static_cast<float>(Base), NX * NZ);
	Sea.Init(-1000.f, NX * NZ);
	if (CountX == 0 || CountZ == 0)
	{
		return;
	}

	// what people have levelled
	FCorners Built{ Min, StepM, NX, NZ };
	Built.Set.Init(0, NX * NZ);
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		Built.Fill(B.Footprint);
	}
	for (const FMACityRoad& R : Layout.Roads)
	{
		Built.Segment(R.A, R.B, R.RoadWidthM * 0.5 + R.CurbWidthM);
	}
	for (const FMACityPlaza& P : Layout.Plazas)
	{
		Built.Fill(P.Polygon);
	}
	for (const FMACityFarm& F : Layout.Farms)
	{
		Built.Fill(F.Polygon);
	}
	for (const TArray<FVector2D>& P : Layout.UrbanPolygons)
	{
		Built.Fill(P);
	}
	for (const FMACityWave3Lot& L : Layout.Wave3Lots)
	{
		Built.Fill(L.Polygon);
	}
	for (const FMACityWall& W : Layout.MilitaryWalls)
	{
		Built.Segment(W.A, W.B, W.ThicknessM);
	}
	for (const FMACityLamp& L : Layout.Lamps)
	{
		Built.Point(L.AtM);
	}
	for (const FMACityBarricade& B : Layout.Barricades)
	{
		Built.Point(B.AtM);
	}
	for (const FMACityCover& C : Layout.Cover)
	{
		Built.Point(C.AtM);
	}
	for (const FMACityClutter& C : Layout.Clutter)
	{
		Built.Point(C.AtM);
	}
	Built.Point(Layout.Spawn.AtM);

	// the sea and the lakes level the land to their surface; rivers only carve their own valleys
	TArray<uint8> SeaSet, RiverSet;
	SeaSet.SetNumUninitialized(NX * NZ);
	RiverSet.SetNumUninitialized(NX * NZ);
	for (int32 K = 0; K < NZ; ++K)
	{
		for (int32 I = 0; I < NX; ++I)
		{
			const int32 N = K * NX + I;
			Sea[N] = Water.SeaAt(I, K);
			SeaSet[N] = Sea[N] > 0.f;
			RiverSet[N] = Water.At(I, K) > 0.f && !SeaSet[N];
		}
	}
	const TArray<float> ToBuilt = Distances(Built.Set, NX, NZ, StepM);
	const TArray<float> ToSea = Distances(SeaSet, NX, NZ, StepM);
	const TArray<float> ToRiver = Distances(RiverSet, NX, NZ, StepM);

	// how high the land would stand: seeded hills and ridges over the world's heights, started gently from the level
	// ground and the shores, and sunk into valleys along the rivers
	const double Ox = NoiseX, Oz = NoiseZ;
	TArray<float> Rise;
	Rise.Init(0.f, NX * NZ);
	for (int32 K = 0; K < NZ; ++K)
	{
		for (int32 I = 0; I < NX; ++I)
		{
			const int32 N = K * NX + I;
			const double Free = FMath::Max(0.0, FMath::Min(ToBuilt[N] - LevelMarginM, ToSea[N] - ShoreRunM));
			if (Free <= 0.0)
			{
				continue;
			}
			const FVector2D P = Water.Corner(I, K);
			const double World = FMath::Max(0.0, WorldHeight(Layout.Relief, P) - Plane);
			const double Full = FMath::Min(HillCapM, TerrainHillHeight(P, Ox, Oz) + 0.5 * World);
			// the foot of a hill wanders: it does not run alongside every field edge
			const double Wander = FMath::PerlinNoise2D(FVector2D(P.X / 230.0 + Ox + 61.7, P.Y / 230.0 + Oz - 61.7));
			const double Out = Free * FMath::Clamp(1.0 + 0.9 * Wander, 0.45, 1.6);
			const double Slope = Climb * (FMath::Sqrt(Out * Out + FootM * FootM) - FootM);
			const double Valley = FMath::Lerp(ValleyFloor, 1.0, FMath::SmoothStep(0.0, ValleyRunM, static_cast<double>(ToRiver[N])));
			Rise[N] = static_cast<float>(Full * FMath::Tanh(Slope / Full) * Valley);
		}
	}
	// round off the creases where the climbs from two sides meet, then roughen what is left
	TArray<float> Held = Rise;
	for (int32 Pass = 0; Pass < SmoothPasses; ++Pass)
	{
		Held = Rise;
		for (int32 K = 1; K + 1 < NZ; ++K)
		{
			for (int32 I = 1; I + 1 < NX; ++I)
			{
				const int32 N = K * NX + I;
				if (Rise[N] > 0.f)
				{
					Rise[N] = 0.2f * (Held[N] + Held[N - 1] + Held[N + 1] + Held[N - NX] + Held[N + NX]);
				}
			}
		}
	}
	for (int32 K = 0; K < NZ; ++K)
	{
		for (int32 I = 0; I < NX; ++I)
		{
			const FVector2D P = Water.Corner(I, K);
			const double Rough = 0.3 * FMath::PerlinNoise2D(FVector2D(P.X / 90.0 + Oz, P.Y / 90.0 - Ox))
				+ 0.15 * FMath::PerlinNoise2D(FVector2D(P.X / 37.0 - Ox, P.Y / 37.0 + Oz));
			Rise[K * NX + I] *= static_cast<float>(1.0 + Rough);
		}
	}
	Erode(Rise, NX, NZ, StepM);

	// the rivers' surfaces: level with the flat water next to anything built, the sea and the lakes; in the open
	// country a little under the lowest of the valley floor beside them, and never rising on the way down
	auto Nearest = [&](const FVector2D& P)
	{
		const int32 I = FMath::Clamp(FMath::RoundToInt32((P.X - Min.X) / StepM), 0, CountX);
		const int32 K = FMath::Clamp(FMath::RoundToInt32((P.Y - Min.Y) / StepM), 0, CountZ);
		return K * NX + I;
	};
	TArray<TArray<FTerrainRiverStation>> Runs;
	for (const FMACityRiver& River : Layout.Rivers)
	{
		auto HalfOf = [&River](int32 S) { return River.WidthsM.IsValidIndex(S) ? River.WidthsM[S] * 0.5 : 4.0; };
		TArray<FTerrainRiverStation> Run;
		for (int32 S = 0; S + 1 < River.Points.Num(); ++S)
		{
			const FVector2D A = River.Points[S], B = River.Points[S + 1];
			const int32 Steps = FMath::Max(1, FMath::CeilToInt32(FVector2D::Distance(A, B) / StationM));
			for (int32 J = 0; J < Steps; ++J)
			{
				const double T = static_cast<double>(J) / Steps;
				Run.Add(FTerrainRiverStation{ FMath::Lerp(A, B, T), FMath::Lerp(HalfOf(S), HalfOf(S + 1), T), Base });
			}
		}
		if (River.Points.Num() > 0)
		{
			Run.Add(FTerrainRiverStation{ River.Points.Last(), HalfOf(River.Points.Num() - 1), Base });
		}
		if (Run.Num() < 2)
		{
			continue;
		}
		TArray<double> Ground;
		TArray<uint8> Pinned;
		Ground.SetNumUninitialized(Run.Num());
		Pinned.SetNumUninitialized(Run.Num());
		for (int32 J = 0; J < Run.Num(); ++J)
		{
			const FTerrainRiverStation& St = Run[J];
			const int32 N = Nearest(St.P);
			const double Pin = FMath::Min(ToBuilt[N], ToSea[N]);
			double Floor = Plane + Rise[N];
			const double Reach = St.Half + 12.0;
			const int32 I0 = FMath::Max(0, FMath::FloorToInt32((St.P.X - Reach - Min.X) / StepM));
			const int32 I1 = FMath::Min(CountX, FMath::CeilToInt32((St.P.X + Reach - Min.X) / StepM));
			const int32 K0 = FMath::Max(0, FMath::FloorToInt32((St.P.Y - Reach - Min.Y) / StepM));
			const int32 K1 = FMath::Min(CountZ, FMath::CeilToInt32((St.P.Y + Reach - Min.Y) / StepM));
			for (int32 K = K0; K <= K1; ++K)
			{
				for (int32 I = I0; I <= I1; ++I)
				{
					if (FVector2D::DistSquared(Water.Corner(I, K), St.P) <= Reach * Reach)
					{
						Floor = FMath::Min(Floor, Plane + Rise[K * NX + I]);
					}
				}
			}
			Ground[J] = FMath::Lerp(Base, FMath::Max(Base, Floor - ChannelM), FMath::SmoothStep(PinM, PinM + PinRampM, Pin));
			Pinned[J] = Pin <= PinM;
		}
		for (int32 Pass = 0; Pass < 8; ++Pass)
		{
			const TArray<double> Was = Ground;
			for (int32 J = 0; J < Was.Num(); ++J)
			{
				Ground[J] = 0.25 * (Was[FMath::Max(J - 1, 0)] + 2.0 * Was[J] + Was[FMath::Min(J + 1, Was.Num() - 1)]);
			}
		}
		for (int32 J = 0; J < Ground.Num(); ++J)
		{
			Ground[J] = Pinned[J] ? Base : FMath::Max(Base, Ground[J]);
		}
		// downhill from either end: the running lowest; the end the river rises from is the one that leaves it higher
		TArray<double> Down = Ground, Up = Ground;
		double DownSum = Down[0], UpSum = 0.0;
		for (int32 J = 1; J < Down.Num(); ++J)
		{
			Down[J] = FMath::Min(Down[J], Down[J - 1]);
			DownSum += Down[J];
		}
		for (int32 J = Up.Num() - 1; J >= 0; --J)
		{
			Up[J] = J + 1 < Up.Num() ? FMath::Min(Up[J], Up[J + 1]) : Up[J];
			UpSum += Up[J];
		}
		const TArray<double>& Chosen = UpSum > DownSum + 1e-3 ? Up : Down;
		for (int32 J = 0; J < Run.Num(); ++J)
		{
			Run[J].Y = Chosen[J];
		}
		Runs.Add(MoveTemp(Run));
	}

	// every corner near a river: how far from its curve, the water's half width there and its surface
	TArray<float> NearD, NearHalf, NearY;
	NearD.Init(1e9f, NX * NZ);
	NearHalf.Init(0.f, NX * NZ);
	NearY.Init(static_cast<float>(Base), NX * NZ);
	for (const TArray<FTerrainRiverStation>& Run : Runs)
	{
		for (int32 J = 0; J + 1 < Run.Num(); ++J)
		{
			const FTerrainRiverStation& A = Run[J];
			const FTerrainRiverStation& B = Run[J + 1];
			const FVector2D AB = B.P - A.P;
			const double L2 = AB.SizeSquared();
			const double Reach = FMath::Max(A.Half, B.Half) + BankReachM;
			const int32 I0 = FMath::Max(0, FMath::FloorToInt32((FMath::Min(A.P.X, B.P.X) - Reach - Min.X) / StepM));
			const int32 I1 = FMath::Min(CountX, FMath::CeilToInt32((FMath::Max(A.P.X, B.P.X) + Reach - Min.X) / StepM));
			const int32 K0 = FMath::Max(0, FMath::FloorToInt32((FMath::Min(A.P.Y, B.P.Y) - Reach - Min.Y) / StepM));
			const int32 K1 = FMath::Min(CountZ, FMath::CeilToInt32((FMath::Max(A.P.Y, B.P.Y) + Reach - Min.Y) / StepM));
			for (int32 K = K0; K <= K1; ++K)
			{
				for (int32 I = I0; I <= I1; ++I)
				{
					const FVector2D P = Water.Corner(I, K);
					const double T = L2 > 1e-12 ? FMath::Clamp(FVector2D::DotProduct(P - A.P, AB) / L2, 0.0, 1.0) : 0.0;
					const double D = FVector2D::Distance(P, A.P + AB * T);
					const int32 N = K * NX + I;
					if (D < NearD[N])
					{
						NearD[N] = static_cast<float>(D);
						NearHalf[N] = static_cast<float>(FMath::Lerp(A.Half, B.Half, T));
						NearY[N] = static_cast<float>(FMath::Lerp(A.Y, B.Y, T));
					}
				}
			}
		}
	}
	for (int32 K = 0; K < NZ; ++K)
	{
		for (int32 I = 0; I < NX; ++I)
		{
			const int32 N = K * NX + I;
			if (Sea[N] <= 0.f && NearD[N] <= NearHalf[N] + 3.0 * StepM)
			{
				Surface[N] = NearY[N];
				SlopedCorners += (Water.At(I, K) > 0.f && NearY[N] > Base + 0.05) ? 1 : 0;
			}
		}
	}

	for (int32 K = 0; K < NZ; ++K)
	{
		for (int32 I = 0; I < NX; ++I)
		{
			const int32 N = K * NX + I;
			const double S = Water.At(I, K);
			double Y = Plane;
			if (S > 0.0)
			{
				Y = Surface[N] - FMath::Min(BedDepthM, 0.3 + 0.12 * S);
			}
			else if (ToBuilt[N] > LevelMarginM)
			{
				const double Hill = Plane + Rise[N];
				Y = Hill;
				if (ToSea[N] < 1e6f)
				{
					// near the line the water grid knows how far it is; farther off, the distance between corners does
					const double Ashore = Sea[N] > -2.0 * StepM ? -Sea[N] : FMath::Max(2.0 * StepM, static_cast<double>(ToSea[N]));
					Y = FMath::Lerp(Base, Hill, FMath::SmoothStep(0.0, ShoreRunM, Ashore));
				}
				if (NearD[N] < 1e8f)
				{
					// a pebble bank from the waterline, then the valley side: steeper the deeper the river is cut in
					const double River = NearY[N];
					const double Ashore = FMath::Max(0.0, static_cast<double>(NearD[N] - NearHalf[N]));
					const double Run = FMath::Clamp(1.4 * (Hill - River), ShoreRunM, BankRunMaxM);
					Y = FMath::Min(Y, FMath::Lerp(River, Hill, FMath::SmoothStep(0.0, Run, Ashore)));
					if (River > Base + 0.05 && Ashore < 2.0 * StepM)
					{
						// an upstream bank never dips under its own river
						Y = FMath::Max(Y, River + 0.1);
					}
				}
			}
			Height[N] = static_cast<float>(Y);
			if (Y > Top)
			{
				Top = Y;
				PeakAt = Water.Corner(I, K);
			}
		}
	}
}

double FMACityTerrain::HeightAt(const FVector2D& P) const
{
	if (CountX == 0 || CountZ == 0)
	{
		return Plane;
	}
	const double U = FMath::Clamp((P.X - Min.X) / StepM, 0.0, static_cast<double>(CountX));
	const double V = FMath::Clamp((P.Y - Min.Y) / StepM, 0.0, static_cast<double>(CountZ));
	const int32 I = FMath::Min(FMath::FloorToInt32(U), CountX - 1), K = FMath::Min(FMath::FloorToInt32(V), CountZ - 1);
	const double Fu = U - I, Fv = V - K;
	const double H0 = At(I, K), H1 = At(I + 1, K), H2 = At(I + 1, K + 1), H3 = At(I, K + 1);
	return Fu > Fv ? H0 + (H1 - H0) * Fu + (H2 - H1) * Fv : H0 + (H2 - H3) * Fu + (H3 - H0) * Fv;
}

double FMACityTerrain::SampleGrid(const TArray<float>& Grid, const FVector2D& P) const
{
	if (CountX == 0 || CountZ == 0 || Grid.Num() < (CountX + 1) * (CountZ + 1))
	{
		return Base;
	}
	const int32 NX = CountX + 1;
	const double U = FMath::Clamp((P.X - Min.X) / StepM, 0.0, static_cast<double>(CountX));
	const double V = FMath::Clamp((P.Y - Min.Y) / StepM, 0.0, static_cast<double>(CountZ));
	const int32 I = FMath::Min(FMath::FloorToInt32(U), CountX - 1), K = FMath::Min(FMath::FloorToInt32(V), CountZ - 1);
	const double Fu = U - I, Fv = V - K;
	return FMath::Lerp(FMath::Lerp(static_cast<double>(Grid[K * NX + I]), static_cast<double>(Grid[K * NX + I + 1]), Fu),
		FMath::Lerp(static_cast<double>(Grid[(K + 1) * NX + I]), static_cast<double>(Grid[(K + 1) * NX + I + 1]), Fu), Fv);
}

double FMACityTerrain::WaterSurfaceAt(int32 I, int32 K) const
{
	const int32 N = K * (CountX + 1) + I;
	return Surface.IsValidIndex(N) ? static_cast<double>(Surface[N]) : Base;
}

double FMACityTerrain::WaterSurfaceAt(const FVector2D& P) const
{
	return SampleGrid(Surface, P);
}

double FMACityTerrain::SeaFacing(const FVector2D& P) const
{
	if (CountX == 0 || CountZ == 0)
	{
		return 0.0;
	}
	// the edge point nearest P, and its neighbours along the edge farther apart the farther out P is, so a coast
	// opens out into the distance instead of running straight out as a wall
	const FVector2D Q(FMath::Clamp(P.X, Min.X, Max.X), FMath::Clamp(P.Y, Min.Y, Max.Y));
	const double Spread = FMath::Max(StepM, FVector2D::Distance(P, Q) * 0.6);
	const FVector2D Offsets[5] = { FVector2D::ZeroVector, FVector2D(Spread, 0.0), FVector2D(-Spread, 0.0), FVector2D(0.0, Spread), FVector2D(0.0, -Spread) };
	double Sum = 0.0;
	for (const FVector2D& Offset : Offsets)
	{
		Sum += FMath::SmoothStep(-60.0, 10.0, SampleGrid(Sea, Q + Offset));
	}
	return Sum / 5.0;
}

double FMACityTerrain::SampleOuterHeight(const FVector2D& P) const
{
	const FVector2D Q(FMath::Clamp(P.X, Min.X, Max.X), FMath::Clamp(P.Y, Min.Y, Max.Y));
	const double Edge = HeightAt(Q);
	const double Out = FVector2D::Distance(P, Q);
	if (Out <= 0.0)
	{
		return Edge;
	}
	// the map's hills run on into higher ridges on the horizon
	const double World = FMath::Max(0.0, WorldHeight(Relief, P) - Plane);
	const double Grow = FMath::Lerp(1.0, 1.75, FMath::SmoothStep(0.0, 2500.0, Out));
	const double Far = Plane + FMath::Min(OuterCapM, TerrainHillHeight(P, NoiseX, NoiseZ) * Grow + 0.5 * World);
	const double Land = FMath::Lerp(Edge, Far, FMath::SmoothStep(0.0, OuterRampM, Out));
	// where the edge looks onto the sea, the bed goes on down under it
	const double Basin = FMath::Lerp(Edge, Base - 10.0, FMath::SmoothStep(0.0, 500.0, Out));
	return FMath::Lerp(Land, Basin, SeaFacing(P));
}
