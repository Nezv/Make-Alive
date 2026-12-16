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
	const double Climb = 0.3;
	const double FootM = 50.0;
	/** Erosion: rounds, how hard water cuts against how hard the land holds its shape, and the slope loose ground
	 *  stands at. */
	const int32 Rounds = 8;
	const double Cut = 0.035;
	const double Hold = 0.35;
	const double Talus = 0.6;
	const int32 SlumpPasses = 25;
	/** Rounds of averaging that take the creases out of the land before the water gets to it. */
	const int32 SmoothPasses = 12;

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
	CountX = Water.NumX();
	CountZ = Water.NumZ();
	StepM = Water.Step();
	Plane = Layout.Ground.YM;
	Top = Plane;
	PeakAt = Min;
	const int32 NX = CountX + 1, NZ = CountZ + 1;
	Height.Init(static_cast<float>(Plane), NX * NZ);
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

	TArray<uint8> Wet, Dry;
	Wet.SetNumUninitialized(NX * NZ);
	Dry.SetNumUninitialized(NX * NZ);
	for (int32 K = 0; K < NZ; ++K)
	{
		for (int32 I = 0; I < NX; ++I)
		{
			Wet[K * NX + I] = Water.At(I, K) > 0.f;
			Dry[K * NX + I] = !Wet[K * NX + I];
		}
	}
	const TArray<float> ToBuilt = Distances(Built.Set, NX, NZ, StepM);
	const TArray<float> ToWater = Distances(Wet, NX, NZ, StepM);

	// how high the land would stand: the world's heights, broken up, started gently from the level ground and the shores
	const double Ox = (Layout.Seed % 911) * 0.731 + 0.37, Oz = (Layout.Seed % 877) * 0.517 + 0.61;
	TArray<float> Rise;
	Rise.Init(0.f, NX * NZ);
	for (int32 K = 0; K < NZ; ++K)
	{
		for (int32 I = 0; I < NX; ++I)
		{
			const int32 N = K * NX + I;
			const double Free = FMath::Max(0.0, FMath::Min(ToBuilt[N] - LevelMarginM, ToWater[N] - ShoreRunM));
			const FVector2D P = Water.Corner(I, K);
			const double World = WorldHeight(Layout.Relief, P);
			if (Free <= 0.0 || World <= 0.0)
			{
				continue;
			}
			auto Noise = [&](double SizeM, double Turn)
			{
				return FMath::PerlinNoise2D(FVector2D(P.X / SizeM + Ox + Turn, P.Y / SizeM + Oz - Turn));
			};
			const double Broken = 0.8 * Noise(420.0, 0.0) + 0.45 * Noise(190.0, 17.3);
			const double Full = FMath::Max(8.0, World) * FMath::Clamp(1.0 + Broken, 0.25, 1.9);
			// the foot of a hill wanders: it does not run alongside every field edge
			const double Out = Free * FMath::Clamp(1.0 + 0.9 * Noise(230.0, 61.7), 0.45, 1.6);
			const double Slope = Climb * (FMath::Sqrt(Out * Out + FootM * FootM) - FootM);
			Rise[N] = static_cast<float>(Full * FMath::Tanh(Slope / Full));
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

	const double Surface = Layout.Waters.Num() > 0 ? Layout.Waters[0].YM : -1.6;
	for (int32 K = 0; K < NZ; ++K)
	{
		for (int32 I = 0; I < NX; ++I)
		{
			const int32 N = K * NX + I;
			const double S = Water.At(I, K);
			double Y = Plane;
			if (S > 0.0)
			{
				Y = Surface - FMath::Min(BedDepthM, 0.3 + 0.12 * S);
			}
			else if (ToBuilt[N] > LevelMarginM)
			{
				// near the line the water grid knows how far it is; farther off, the distance between corners does
				const double Ashore = S > -2.0 * StepM ? -S : FMath::Max(2.0 * StepM, static_cast<double>(ToWater[N]));
				Y = FMath::Lerp(Surface, Plane, FMath::SmoothStep(0.0, ShoreRunM, Ashore)) + Rise[N];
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
