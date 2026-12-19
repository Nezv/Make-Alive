// P314: see MACityStreets.h. The method was approved from a picture drawn with numpy, scipy and Pillow, so the small
// image operations below (resizes, distance transform, blur, river drawing, numpy's noise) copy those exactly: the same
// seed gives the streets of the approved picture.
#include "City/Generate/MACityStreets.h"

#include "City/Generate/MAPyRandom.h"
#include "City/Generate/MAWorldRoll.h"

#include <cmath>

namespace
{
	const double Pi = 3.141592653589793238462643383279502884;
	const double FieldM = 10.0; // lattice of the street direction field
	const double FineM = 2.0;   // lattice of what is taken up (water, roads, slots)
	const double StepM = 8.0;   // street tracing step

	// Along: metres between streets that run with the roads and shore (a block's depth); Across: between the cross
	// streets (a block's length); Front, Depth: a building slot; Bend: how far the streets may wander, degrees.
	struct FStyle
	{
		const TCHAR* Name;
		double Along, Across, Width, Front, Depth, Gap, Setback, Bend;
	};
	const FStyle Styles[] = {
		{TEXT("downtown"), 58, 64, 7.5, 38, 18, 0.0, 0.2, 0},
		{TEXT("old_town"), 46, 52, 5.5, 32, 15, 0.0, 0.2, 24},
		{TEXT("residential"), 56, 74, 6.0, 32, 16, 0.4, 0.7, 6},
		{TEXT("suburbs"), 68, 104, 6.0, 24, 18, 2.2, 1.8, 24},
		{TEXT("industrial"), 120, 145, 9.0, 46, 44, 5.0, 4.0, 0},
		{TEXT("harbour"), 56, 72, 7.0, 34, 18, 0.4, 0.7, 3},
		{TEXT("commercial_strip"), 64, 78, 7.5, 38, 20, 0.2, 0.5, 0},
		{TEXT("civic"), 82, 96, 7.0, 38, 30, 3.0, 2.5, 3},
	};
	const int32 OldTown = 1, Residential = 2, Harbour = 5, Civic = 7, Park = 8;

	const TCHAR* DistrictName(int32 Code) { return Code == Park ? TEXT("park") : Styles[Code].Name; }

	// typed slots the world's places get: frontage, depth
	struct FPlace
	{
		const TCHAR* Type;
		double Front, Depth;
	};
	const FPlace Places[] = {
		{TEXT("hospital"), 80, 60}, {TEXT("police_station"), 40, 32}, {TEXT("fire_station"), 42, 34},
		{TEXT("school"), 72, 55}, {TEXT("church"), 30, 42}, {TEXT("mall"), 110, 80},
		{TEXT("supermarket"), 62, 46}, {TEXT("pharmacy"), 18, 20}, {TEXT("gas_station"), 36, 30},
	};

	template <typename T>
	struct TGrid
	{
		int32 N = 0;
		TArray<T> V;
		void Init(int32 InN, const T& Value)
		{
			N = InN;
			V.Init(Value, InN * InN);
		}
		T& At(int32 X, int32 Y) { return V[Y * N + X]; }
		const T& At(int32 X, int32 Y) const { return V[Y * N + X]; }
	};

	// ---------------------------------------------------------------- Pillow's drawing

	int32 RoundUp(double F) { return (int32)(F >= 0.0 ? std::floor(F + 0.5) : -std::floor(std::fabs(F) + 0.5)); }
	int32 RoundDown(double F) { return (int32)(F >= 0.0 ? std::ceil(F - 0.5) : -std::ceil(std::fabs(F) - 0.5)); }

	void HLine(TGrid<uint8>& M, int32 X0, int32 Y, int32 X1)
	{
		if (Y < 0 || Y >= M.N) return;
		X0 = FMath::Max(X0, 0);
		X1 = FMath::Min(X1, M.N - 1);
		if (X0 <= X1) FMemory::Memset(&M.At(X0, Y), 1, X1 - X0 + 1);
	}

	void Quad(TGrid<uint8>& M, const FIntPoint (&P)[4])
	{
		struct FEdge
		{
			int32 X0, Y0, XMin, XMax, YMin, YMax;
			float Dx;
		};
		TArray<FEdge, TInlineAllocator<4>> Table;
		int32 YMin = MAX_int32, YMax = MIN_int32;
		for (int32 I = 0; I < 4; ++I)
		{
			const FIntPoint A = P[I], B = P[(I + 1) % 4];
			FEdge E;
			E.X0 = A.X;
			E.Y0 = A.Y;
			E.XMin = FMath::Min(A.X, B.X);
			E.XMax = FMath::Max(A.X, B.X);
			E.YMin = FMath::Min(A.Y, B.Y);
			E.YMax = FMath::Max(A.Y, B.Y);
			E.Dx = A.Y != B.Y ? (float)(B.X - A.X) / (float)(B.Y - A.Y) : 0.f;
			YMin = FMath::Min(YMin, E.YMin);
			YMax = FMath::Max(YMax, E.YMax);
			if (E.YMin == E.YMax) HLine(M, E.XMin, E.YMin, E.XMax);
			else Table.Add(E);
		}
		YMin = FMath::Max(YMin, 0);
		YMax = FMath::Min(YMax, M.N);
		for (int32 Y = YMin; Y <= YMax; ++Y)
		{
			TArray<float, TInlineAllocator<8>> Xs;
			for (const FEdge& E : Table)
			{
				if (Y >= E.YMin && Y <= E.YMax)
				{
					const float X = (float)(Y - E.Y0) * E.Dx + (float)E.X0;
					Xs.Add(X);
					if (Y == E.YMax && Y < YMax) Xs.Add(X);
				}
			}
			Xs.Sort();
			int32 XPos = MIN_int32;
			for (int32 I = 1; I < Xs.Num(); I += 2)
			{
				const int32 End = RoundDown(Xs[I]);
				if (End < XPos) continue;
				int32 Start = RoundUp(Xs[I - 1]);
				if (XPos > Start)
				{
					Start = XPos;
					if (End < Start) continue;
				}
				HLine(M, Start, Y, End);
				XPos = End + 1;
			}
		}
	}

	void WideLine(TGrid<uint8>& M, int32 X0, int32 Y0, int32 X1, int32 Y1, int32 Width)
	{
		const int32 Dx = X1 - X0, Dy = Y1 - Y0;
		if (Dx == 0 && Dy == 0)
		{
			HLine(M, X0, Y0, X0);
			return;
		}
		const double Big = std::hypot((double)Dx, (double)Dy);
		const double Small = (Width - 1) / 2.0;
		const double RMax = RoundUp(Small) / Big;
		const double RMin = RoundDown(Small) / Big;
		const int32 DxMin = RoundDown(RMin * Dy), DxMax = RoundDown(RMax * Dy);
		const int32 DyMin = RoundDown(RMin * Dx), DyMax = RoundDown(RMax * Dx);
		const FIntPoint P[4] = {
			FIntPoint(X0 - DxMin, Y0 + DyMax), FIntPoint(X1 - DxMin, Y1 + DyMax),
			FIntPoint(X1 + DxMax, Y1 - DyMin), FIntPoint(X0 + DxMax, Y0 - DyMin)};
		Quad(M, P);
	}

	void FillEllipse(TGrid<uint8>& M, int32 X0, int32 Y0, int32 X1, int32 Y1)
	{
		const int64 A = X1 - X0, B = Y1 - Y0;
		if (A < 0 || B < 0) return;
		auto Delta = [A, B](int64 X, int64 Y) { return FMath::Abs(A * A * Y * Y + B * B * X * X - A * A * B * B); };
		int64 X = A, Y = B % 2;
		const int64 EndX = A % 2, EndY = B;
		int64 Row = MIN_int64;
		while (true)
		{
			if (Y != Row) // the first step of a row is its widest
			{
				Row = Y;
				HLine(M, X0 + (int32)((A - X) / 2), Y0 + (int32)((B - Y) / 2), X0 + (int32)((A + X) / 2));
				HLine(M, X0 + (int32)((A - X) / 2), Y0 + (int32)((B + Y) / 2), X0 + (int32)((A + X) / 2));
			}
			if (X == EndX && Y == EndY) break;
			int64 NX = X, NY = Y + 2, Best = Delta(NX, NY);
			if (NX > 1)
			{
				int64 D = Delta(X - 2, Y + 2);
				if (Best > D) { NX = X - 2; NY = Y + 2; Best = D; }
				D = Delta(X - 2, Y);
				if (Best > D) { NX = X - 2; NY = Y; }
			}
			X = NX;
			Y = NY;
		}
	}

	// ---------------------------------------------------------------- Pillow's resizes

	struct FCoeffs
	{
		TArray<int32> First, Count;
		TArray<double> K;
		int32 Stride = 0;
	};

	FCoeffs Coefficients(int32 In, int32 Out, double Support, TFunctionRef<double(double)> Filter)
	{
		FCoeffs C;
		const double Scale = (double)In / Out;
		const double FilterScale = FMath::Max(Scale, 1.0);
		const double Reach = Support * FilterScale;
		C.Stride = (int32)std::ceil(Reach) * 2 + 1;
		C.First.SetNum(Out);
		C.Count.SetNum(Out);
		C.K.SetNumZeroed(Out * C.Stride);
		for (int32 I = 0; I < Out; ++I)
		{
			const double Center = (I + 0.5) * Scale;
			const double Inv = 1.0 / FilterScale;
			int32 Min = FMath::Max((int32)(Center - Reach + 0.5), 0);
			const int32 Max = FMath::Min((int32)(Center + Reach + 0.5), In) - Min;
			double Sum = 0.0;
			for (int32 X = 0; X < Max; ++X)
			{
				const double W = Filter((X + Min - Center + 0.5) * Inv);
				C.K[I * C.Stride + X] = W;
				Sum += W;
			}
			if (Sum != 0.0)
			{
				for (int32 X = 0; X < Max; ++X) C.K[I * C.Stride + X] /= Sum;
			}
			C.First[I] = Min;
			C.Count[I] = Max;
		}
		return C;
	}

	/** An 8-bit square picture enlarged with bilinear filtering. */
	TGrid<uint8> Bilinear(const TGrid<uint8>& In, int32 Out)
	{
		const FCoeffs C = Coefficients(In.N, Out, 1.0, [](double X) { X = std::fabs(X); return X < 1.0 ? 1.0 - X : 0.0; });
		TArray<int32> K;
		K.SetNum(C.K.Num());
		for (int32 I = 0; I < K.Num(); ++I)
		{
			K[I] = C.K[I] < 0 ? (int32)(-0.5 + C.K[I] * (1 << 22)) : (int32)(0.5 + C.K[I] * (1 << 22));
		}
		auto Clip = [](int32 S) { return (uint8)FMath::Clamp(S >> 22, 0, 255); };
		TArray<uint8> Across; // Out wide, In.N high
		Across.SetNumUninitialized(Out * In.N);
		for (int32 Y = 0; Y < In.N; ++Y)
		{
			for (int32 X = 0; X < Out; ++X)
			{
				int32 S = 1 << 21;
				for (int32 J = 0; J < C.Count[X]; ++J) S += In.At(C.First[X] + J, Y) * K[X * C.Stride + J];
				Across[Y * Out + X] = Clip(S);
			}
		}
		TGrid<uint8> Big;
		Big.Init(Out, 0);
		for (int32 Y = 0; Y < Out; ++Y)
		{
			for (int32 X = 0; X < Out; ++X)
			{
				int32 S = 1 << 21;
				for (int32 J = 0; J < C.Count[Y]; ++J) S += Across[(C.First[Y] + J) * Out + X] * K[Y * C.Stride + J];
				Big.At(X, Y) = Clip(S);
			}
		}
		return Big;
	}

	/** A float square picture enlarged with bicubic filtering. */
	TGrid<float> Bicubic(const TGrid<float>& In, int32 Out)
	{
		const FCoeffs C = Coefficients(In.N, Out, 2.0, [](double X)
		{
			const double A = -0.5;
			X = std::fabs(X);
			if (X < 1.0) return ((A + 2.0) * X - (A + 3.0)) * X * X + 1.0;
			if (X < 2.0) return (((X - 5.0) * X + 8.0) * X - 4.0) * A;
			return 0.0;
		});
		TArray<float> Across;
		Across.SetNumUninitialized(Out * In.N);
		for (int32 Y = 0; Y < In.N; ++Y)
		{
			for (int32 X = 0; X < Out; ++X)
			{
				double S = 0.0;
				for (int32 J = 0; J < C.Count[X]; ++J) S += In.At(C.First[X] + J, Y) * C.K[X * C.Stride + J];
				Across[Y * Out + X] = (float)S;
			}
		}
		TGrid<float> Big;
		Big.Init(Out, 0.f);
		for (int32 Y = 0; Y < Out; ++Y)
		{
			for (int32 X = 0; X < Out; ++X)
			{
				double S = 0.0;
				for (int32 J = 0; J < C.Count[Y]; ++J) S += Across[(C.First[Y] + J) * Out + X] * C.K[Y * C.Stride + J];
				Big.At(X, Y) = (float)S;
			}
		}
		return Big;
	}

	// ---------------------------------------------------------------- distance transform, blur

	/** Squared distance, in cells, from every cell to the nearest set one (Felzenszwalb and Huttenlocher). */
	TArray<double> SquaredDistance(const TGrid<uint8>& Set)
	{
		const int32 N = Set.N;
		const double Far = 1.0e18;
		TArray<double> D;
		D.SetNumUninitialized(N * N);
		for (int32 I = 0; I < N * N; ++I) D[I] = Set.V[I] ? 0.0 : Far;
		TArray<double> F, Z, Out;
		TArray<int32> V;
		F.SetNum(N);
		Out.SetNum(N);
		Z.SetNum(N + 1);
		V.SetNum(N);
		auto Line = [&](int32 Base, int32 Step)
		{
			int32 K = -1;
			for (int32 Q = 0; Q < N; ++Q)
			{
				F[Q] = D[Base + Q * Step];
				if (F[Q] >= Far) continue;
				double S = -Far;
				while (K >= 0)
				{
					S = ((F[Q] + (double)Q * Q) - (F[V[K]] + (double)V[K] * V[K])) / (2.0 * (Q - V[K]));
					if (S > Z[K]) break;
					--K;
				}
				++K;
				V[K] = Q;
				Z[K] = K == 0 ? -Far : S;
				Z[K + 1] = Far;
			}
			if (K < 0) return;
			int32 J = 0;
			for (int32 Q = 0; Q < N; ++Q)
			{
				while (Z[J + 1] < Q) ++J;
				D[Base + Q * Step] = (double)(Q - V[J]) * (Q - V[J]) + F[V[J]];
			}
		};
		for (int32 X = 0; X < N; ++X) Line(X, N);
		for (int32 Y = 0; Y < N; ++Y) Line(Y * N, 1);
		return D;
	}

	/** scipy's gaussian_filter: rows then columns, the edges mirrored. */
	void Blur(TArray<double>& V, int32 N, double Sigma)
	{
		const int32 R = (int32)(4.0 * Sigma + 0.5);
		TArray<double> W;
		W.SetNum(2 * R + 1);
		double Sum = 0.0;
		for (int32 I = -R; I <= R; ++I)
		{
			W[I + R] = std::exp(-0.5 / (Sigma * Sigma) * (double)(I * I));
			Sum += W[I + R];
		}
		for (double& X : W) X /= Sum;
		auto Mirror = [N](int32 I)
		{
			while (I < 0 || I >= N) I = I < 0 ? -I - 1 : 2 * N - I - 1;
			return I;
		};
		TArray<double> In, Line;
		In.SetNum(N);
		Line.SetNum(N);
		auto Pass = [&](int32 Base, int32 Step)
		{
			for (int32 I = 0; I < N; ++I) In[I] = V[Base + I * Step];
			for (int32 I = 0; I < N; ++I)
			{
				double S = In[I] * W[R];
				for (int32 J = -R; J < 0; ++J) S += (In[Mirror(I + J)] + In[Mirror(I - J)]) * W[R + J];
				Line[I] = S;
			}
			for (int32 I = 0; I < N; ++I) V[Base + I * Step] = Line[I];
		};
		for (int32 X = 0; X < N; ++X) Pass(X, N);
		for (int32 Y = 0; Y < N; ++Y) Pass(Y * N, 1);
	}

	// ---------------------------------------------------------------- numpy's default_rng(seed)

	struct FNumpyRng
	{
		uint64 StateHi = 0, StateLo = 0, IncHi = 0, IncLo = 0;

		explicit FNumpyRng(uint32 Seed)
		{
			uint32 Const = 0x43b0d7e5u;
			auto Hash = [&Const](uint32 V)
			{
				V ^= Const;
				Const *= 0x931e8875u;
				V *= Const;
				return V ^ (V >> 16);
			};
			auto Mix = [](uint32 X, uint32 Y)
			{
				const uint32 R = 0xca01f9ddu * X - 0x4973f715u * Y;
				return R ^ (R >> 16);
			};
			uint32 Pool[4];
			for (int32 I = 0; I < 4; ++I) Pool[I] = Hash(I == 0 ? Seed : 0u);
			for (int32 S = 0; S < 4; ++S)
			{
				for (int32 D = 0; D < 4; ++D)
				{
					if (S != D) Pool[D] = Mix(Pool[D], Hash(Pool[S]));
				}
			}
			uint32 OutConst = 0x8b51f9ddu;
			uint32 Words[8];
			for (int32 I = 0; I < 8; ++I)
			{
				uint32 V = Pool[I % 4] ^ OutConst;
				OutConst *= 0x58f38dedu;
				V *= OutConst;
				Words[I] = V ^ (V >> 16);
			}
			auto Wide = [&Words](int32 I) { return (uint64)Words[2 * I] | ((uint64)Words[2 * I + 1] << 32); };
			const uint64 SeqHi = Wide(2), SeqLo = Wide(3);
			IncHi = (SeqHi << 1) | (SeqLo >> 63);
			IncLo = (SeqLo << 1) | 1u;
			Step();
			const uint64 Lo = StateLo + Wide(1);
			StateHi += Wide(0) + (Lo < StateLo ? 1 : 0);
			StateLo = Lo;
			Step();
		}

		static void Mul64(uint64 A, uint64 B, uint64& Hi, uint64& Lo)
		{
			const uint64 A0 = (uint32)A, A1 = A >> 32, B0 = (uint32)B, B1 = B >> 32;
			const uint64 P00 = A0 * B0, P01 = A0 * B1, P10 = A1 * B0, P11 = A1 * B1;
			const uint64 Mid = (P00 >> 32) + (uint32)P01 + (uint32)P10;
			Lo = (Mid << 32) | (uint32)P00;
			Hi = P11 + (P01 >> 32) + (P10 >> 32) + (Mid >> 32);
		}

		void Step()
		{
			const uint64 MulHi = 2549297995355413924ull, MulLo = 4865540595714422341ull;
			uint64 Hi, Lo;
			Mul64(StateLo, MulLo, Hi, Lo);
			Hi += StateHi * MulLo + StateLo * MulHi;
			const uint64 Sum = Lo + IncLo;
			StateHi = Hi + IncHi + (Sum < Lo ? 1 : 0);
			StateLo = Sum;
		}

		double Uniform(double Low, double High)
		{
			Step();
			const uint64 X = StateHi ^ StateLo;
			const uint32 Rot = (uint32)(StateHi >> 58);
			const uint64 Out = (X >> Rot) | (X << ((64 - Rot) & 63));
			return Low + (High - Low) * ((Out >> 11) * (1.0 / 9007199254740992.0));
		}
	};

	// ---------------------------------------------------------------- polylines

	double Gap(const FVector2D& A, const FVector2D& B) { return std::hypot(B.X - A.X, B.Y - A.Y); }

	TArray<FVector2D> Thinned(const TArray<FVector2D>& P, double Tolerance) // Douglas-Peucker
	{
		if (P.Num() < 3) return P;
		const FVector2D A = P[0], L = P.Last() - P[0];
		const double Length = std::sqrt(L.X * L.X + L.Y * L.Y);
		int32 K = 0;
		double Worst = -1.0;
		for (int32 I = 1; I + 1 < P.Num(); ++I)
		{
			const FVector2D R = P[I] - A;
			const double Off = Length != 0.0 ? std::fabs(R.X * L.Y - R.Y * L.X) / Length : std::sqrt(R.X * R.X + R.Y * R.Y);
			if (Off > Worst)
			{
				Worst = Off;
				K = I - 1;
			}
		}
		if (Worst <= Tolerance) return {P[0], P.Last()};
		TArray<FVector2D> Head(P.GetData(), K + 2), Tail(P.GetData() + K + 1, P.Num() - K - 1);
		TArray<FVector2D> Out = Thinned(Head, Tolerance);
		Out.Pop();
		Out.Append(Thinned(Tail, Tolerance));
		return Out;
	}

	TArray<FVector2D> Rounded(TArray<FVector2D> P, int32 Times = 3) // Chaikin, ends kept
	{
		for (int32 T = 0; T < Times; ++T)
		{
			TArray<FVector2D> Out;
			Out.Add(P[0]);
			for (int32 I = 0; I + 1 < P.Num(); ++I)
			{
				const FVector2D A = P[I], B = P[I + 1];
				Out.Add(FVector2D(A.X * 0.75 + B.X * 0.25, A.Y * 0.75 + B.Y * 0.25));
				Out.Add(FVector2D(A.X * 0.25 + B.X * 0.75, A.Y * 0.25 + B.Y * 0.75));
			}
			Out.Add(P.Last());
			P = MoveTemp(Out);
		}
		return P;
	}

	TArray<FVector2D> Resampled(const TArray<FVector2D>& P, double Step)
	{
		TArray<FVector2D> Out;
		Out.Add(P[0]);
		double Carry = 0.0;
		for (int32 I = 0; I + 1 < P.Num(); ++I)
		{
			const FVector2D A = P[I], B = P[I + 1];
			const double Length = Gap(A, B);
			double At = Step - Carry;
			while (At <= Length)
			{
				Out.Add(FVector2D(A.X + (B.X - A.X) * At / Length, A.Y + (B.Y - A.Y) * At / Length));
				At += Step;
			}
			Carry = std::fmod(Carry + Length, Step);
		}
		if (Gap(Out.Last(), P.Last()) > 1.0) Out.Add(P.Last());
		return Out;
	}

	// ---------------------------------------------------------------- street points in buckets

	struct FSpot
	{
		double X, Y, Dx, Dy;
		int32 Line;
	};

	struct FNear
	{
		TMap<FIntPoint, TArray<FSpot>> At;
		static constexpr double Cell = 40.0;

		void Add(const FVector2D& P, const FVector2D& D, int32 Line)
		{
			At.FindOrAdd(FIntPoint(FMath::FloorToInt32(P.X / Cell), FMath::FloorToInt32(P.Y / Cell)))
				.Add(FSpot{P.X, P.Y, D.X, D.Y, Line});
		}

		/** Calls Fn(distance, spot) for every spot closer than R; stops when Fn returns true. */
		template <typename TFn>
		bool Around(const FVector2D& P, double R, TFn&& Fn) const
		{
			const int32 X0 = FMath::FloorToInt32((P.X - R) / Cell), X1 = FMath::FloorToInt32((P.X + R) / Cell);
			const int32 Y0 = FMath::FloorToInt32((P.Y - R) / Cell), Y1 = FMath::FloorToInt32((P.Y + R) / Cell);
			for (int32 I = X0; I <= X1; ++I)
			{
				for (int32 J = Y0; J <= Y1; ++J)
				{
					if (const TArray<FSpot>* List = At.Find(FIntPoint(I, J)))
					{
						for (const FSpot& S : *List)
						{
							const double D = std::hypot(S.X - P.X, S.Y - P.Y);
							if (D < R && Fn(D, S)) return true;
						}
					}
				}
			}
			return false;
		}

		bool Nearest(const FVector2D& P, double R, FSpot& Out) const
		{
			bool bHas = false;
			double Best = 0.0;
			Around(P, R, [&](double D, const FSpot& S)
			{
				bool bBetter = !bHas || D < Best;
				if (bHas && D == Best)
				{
					bBetter = S.X != Out.X ? S.X < Out.X : (S.Y != Out.Y ? S.Y < Out.Y : S.Line < Out.Line);
				}
				if (bBetter)
				{
					bHas = true;
					Best = D;
					Out = S;
				}
				return false;
			});
			return bHas;
		}
	};

	// ---------------------------------------------------------------- the town

	using MACityStreets::FSlot;
	using MACityStreets::FStreet;

	class FGrower
	{
	public:
		explicit FGrower(const FMAWorldRollResult& InWorld)
			: World(InWorld), Rng((int64)InWorld.Seed * 977 + 5), Cols(InWorld.Cols), CellM(InWorld.CellM),
			Size((double)InWorld.Cols * InWorld.CellM)
		{
		}

		MACityStreets::FTown Run()
		{
			Water();
			Districts();
			Roads();
			Field();
			Grow();
			Tidy();
			LaySlots();
			return {MoveTemp(Lines), MoveTemp(Slots)};
		}

	private:
		const FMAWorldRollResult& World;
		FMAPyRandom Rng;
		const int32 Cols;
		const double CellM;
		const double Size;

		TGrid<uint8> Sea, River, Wet, Taken;
		TArray<float> DryDist;
		TArray<int8> DGrid;
		TArray<float> Angle;
		int32 FieldN = 0;
		TArray<FStreet> Lines;
		FNear Near;
		TArray<FSlot> Slots;

		// ---- ground ----
		void Water()
		{
			TGrid<uint8> Cells;
			Cells.Init(Cols, 0);
			for (int32 Y = 0; Y < Cols; ++Y)
			{
				for (int32 X = 0; X < Cols; ++X)
				{
					const TCHAR C = World.WaterRows[Y][X];
					Cells.At(X, Y) = C == TEXT('S') || C == TEXT('L') ? 255 : 0;
				}
			}
			const int32 Fine = (int32)(Size / FineM);
			const TGrid<uint8> Big = Bilinear(Cells, Fine);
			Sea.Init(Fine, 0);
			for (int32 I = 0; I < Sea.V.Num(); ++I) Sea.V[I] = Big.V[I] > 127 ? 1 : 0;
			River.Init(Fine, 0);
			for (const FMAWorldRiverOut& R : World.Rivers)
			{
				const double W0 = R.WidthM, W1 = R.WidthDownstreamM;
				for (int32 K = 0; K + 1 < R.Polyline.Num(); ++K)
				{
					const double Width = (W0 + (W1 - W0) * K / FMath::Max(R.Polyline.Num() - 1, 1)) / FineM;
					const FVector2D A = R.Polyline[K] / FineM, B = R.Polyline[K + 1] / FineM;
					const int32 W = FMath::Max(1, (int32)std::nearbyint(Width));
					WideLine(River, (int32)A.X, (int32)A.Y, (int32)B.X, (int32)B.Y, W);
					const double Rad = Width / 2.0;
					FillEllipse(River, (int32)(B.X - Rad), (int32)(B.Y - Rad), (int32)(B.X + Rad), (int32)(B.Y + Rad));
				}
			}
			Wet.Init(Fine, 0);
			for (int32 I = 0; I < Wet.V.Num(); ++I) Wet.V[I] = Sea.V[I] | River.V[I];
			const TArray<double> D2 = SquaredDistance(Wet);
			DryDist.SetNumUninitialized(D2.Num());
			for (int32 I = 0; I < D2.Num(); ++I) DryDist[I] = (float)std::sqrt(D2[I]) * (float)FineM;
		}

		void Districts()
		{
			DGrid.Init(-1, Cols * Cols);
			for (const FMAWorldSettlementOut& S : World.Settlements)
			{
				for (const FMAWorldDistrictOut& D : S.Districts)
				{
					int32 Code = Park;
					for (int32 I = 0; I < Park; ++I)
					{
						if (D.Type == Styles[I].Name) Code = I;
					}
					for (int32 C : D.Cells) DGrid[C] = (int8)Code;
				}
			}
		}

		int32 District(const FVector2D& P) const
		{
			const int32 I = FMath::FloorToInt32(P.X / CellM), J = FMath::FloorToInt32(P.Y / CellM);
			return I >= 0 && I < Cols && J >= 0 && J < Cols ? DGrid[J * Cols + I] : -1;
		}

		double Shore(const FVector2D& P) const
		{
			const int32 I = (int32)(P.X / FineM), J = (int32)(P.Y / FineM), N = Wet.N;
			return I >= 0 && I < N && J >= 0 && J < N ? (double)DryDist[J * N + I] : 0.0;
		}

		bool Open(const FVector2D& P) const
		{
			const int32 D = District(P);
			return D >= 0 && D != Park && Shore(P) > 13.0;
		}

		// ---- what the streets grow from ----

		/** A smoothed road may cut across a corner of the sea: push those points back onto land. */
		struct FAshore
		{
			TGrid<uint8> Clear; // every other fine cell, at least 16 m from the sea
		};

		TArray<FVector2D> Ashore(const FAshore& Land, const TArray<FVector2D>& Points) const
		{
			const int32 N = Land.Clear.N;
			const double Cell = FineM * 2;
			TArray<FVector2D> Out;
			for (const FVector2D& P : Points)
			{
				const int32 I = FMath::Clamp((int32)(P.X / Cell), 0, N - 1);
				const int32 J = FMath::Clamp((int32)(P.Y / Cell), 0, N - 1);
				if (Land.Clear.At(I, J))
				{
					Out.Add(P);
					continue;
				}
				int64 Best = MAX_int64;
				FIntPoint At(I, J);
				for (int32 R = 1; R < N && (int64)R * R <= Best; ++R)
				{
					for (int32 Y = J - R; Y <= J + R; ++Y)
					{
						const bool bEdge = Y == J - R || Y == J + R;
						for (int32 X = I - R; X <= I + R; X += bEdge ? 1 : 2 * R)
						{
							if (X < 0 || Y < 0 || X >= N || Y >= N || !Land.Clear.At(X, Y)) continue;
							const int64 D = (int64)(X - I) * (X - I) + (int64)(Y - J) * (Y - J);
							if (D < Best)
							{
								Best = D;
								At = FIntPoint(X, Y);
							}
						}
					}
				}
				Out.Add(FVector2D(At.X * Cell, At.Y * Cell));
			}
			TArray<FVector2D> Smooth = Out;
			for (int32 K = 1; K + 1 < Out.Num(); ++K)
			{
				FVector2D Sum = FVector2D::ZeroVector;
				const int32 Lo = FMath::Max(K - 3, 0), Hi = FMath::Min(K + 4, Out.Num());
				for (int32 J = Lo; J < Hi; ++J) Sum += Out[J];
				Smooth[K] = FVector2D(Sum.X / (Hi - Lo), Sum.Y / (Hi - Lo));
			}
			return Smooth;
		}

		void Roads()
		{
			FAshore Land;
			{
				TGrid<uint8> Half;
				Half.Init(Sea.N / 2, 0);
				for (int32 Y = 0; Y < Half.N; ++Y)
				{
					for (int32 X = 0; X < Half.N; ++X) Half.At(X, Y) = Sea.At(X * 2, Y * 2);
				}
				const TArray<double> D2 = SquaredDistance(Half);
				Land.Clear.Init(Half.N, 0);
				for (int32 I = 0; I < D2.Num(); ++I) Land.Clear.V[I] = std::sqrt(D2[I]) * FineM * 2 >= 16.0 ? 1 : 0;
			}
			for (const FMAWorldRoadOut& Road : World.Roads)
			{
				if (Road.Class == TEXT("local") || Road.Polyline.Num() < 2) continue;
				TArray<FVector2D> Points = Ashore(Land, Resampled(Rounded(Thinned(Road.Polyline, 45.0)), StepM));
				// a road that branches off an earlier one still has to meet it after both were smoothed
				FSpot Trunk;
				if (Near.Nearest(Points[0], 150.0, Trunk)) Points[0] = FVector2D(Trunk.X, Trunk.Y);
				AddLine(Points, Road.Class == TEXT("highway") ? 12.0 : 10.0, Road.Class);
			}
		}

		void AddLine(const TArray<FVector2D>& Points, double Width, const FString& Kind,
			const TArray<TPair<FVector2D, FVector2D>>& Bridges = {})
		{
			const int32 Index = Lines.Num();
			FStreet S;
			S.Points = Points;
			S.WidthM = Width;
			S.Kind = Kind;
			S.Bridges = Bridges;
			Lines.Add(MoveTemp(S));
			for (int32 K = 0; K < Points.Num(); ++K)
			{
				const FVector2D D = Points[FMath::Min(K + 1, Points.Num() - 1)] - Points[FMath::Max(K - 1, 0)];
				double Length = std::hypot(D.X, D.Y);
				if (Length == 0.0) Length = 1.0;
				Near.Add(Points[K], FVector2D(D.X / Length, D.Y / Length), Index);
			}
		}

		// ---- which way a street runs at each spot ----
		void Field()
		{
			const int32 N = FieldN = (int32)(Size / FieldM);
			TGrid<uint8> Mask;
			Mask.Init(N, 0);
			for (int32 Y = 0; Y < N; ++Y)
			{
				for (int32 X = 0; X < N; ++X)
				{
					const int32 I = (int32)((X + 0.5) * Cols / N), J = (int32)((Y + 0.5) * Cols / N);
					Mask.At(X, Y) = DGrid[J * Cols + I] >= 0 ? 1 : 0;
				}
			}
			for (int32 Round = 0; Round < 4; ++Round)
			{
				const TGrid<uint8> Was = Mask;
				for (int32 Y = 0; Y < N; ++Y)
				{
					for (int32 X = 0; X < N; ++X)
					{
						if (Was.At(X, Y)) continue;
						if ((X > 0 && Was.At(X - 1, Y)) || (X + 1 < N && Was.At(X + 1, Y))
							|| (Y > 0 && Was.At(X, Y - 1)) || (Y + 1 < N && Was.At(X, Y + 1)))
						{
							Mask.At(X, Y) = 1;
						}
					}
				}
			}
			TArray<FIntPoint> Cell;
			TArray<double> Px, Py;
			for (int32 Y = 0; Y < N; ++Y)
			{
				for (int32 X = 0; X < N; ++X)
				{
					if (!Mask.At(X, Y)) continue;
					Cell.Add(FIntPoint(X, Y));
					Px.Add((X + 0.5) * FieldM);
					Py.Add((Y + 0.5) * FieldM);
				}
			}
			const int32 Count = Cell.Num();
			TArray<double> C2, S2, Best, At;
			C2.SetNumZeroed(Count);
			S2.SetNumZeroed(Count);
			Best.SetNum(Count);
			At.SetNum(Count);
			auto Pull = [&](int32 I, double Theta, double Weight)
			{
				C2[I] += Weight * std::cos(2 * Theta);
				S2[I] += Weight * std::sin(2 * Theta);
			};
			// the roads: along the nearest stretch of each
			for (const FStreet& Line : Lines)
			{
				for (int32 I = 0; I < Count; ++I)
				{
					Best[I] = 1e18;
					At[I] = 0.0;
				}
				const TArray<FVector2D>& P = Line.Points;
				for (int32 K = 0; K + 1 < P.Num(); K += 4)
				{
					const FVector2D A = P[K], V = P[FMath::Min(K + 4, P.Num() - 1)] - P[K];
					double L2 = V.X * V.X + V.Y * V.Y;
					if (L2 == 0.0) L2 = 1.0;
					const double Way = std::atan2(V.Y, V.X);
					for (int32 I = 0; I < Count; ++I)
					{
						const double T = FMath::Clamp(((Px[I] - A.X) * V.X + (Py[I] - A.Y) * V.Y) / L2, 0.0, 1.0);
						const double Ex = Px[I] - A.X - V.X * T, Ey = Py[I] - A.Y - V.Y * T;
						const double D2 = Ex * Ex + Ey * Ey;
						if (D2 < Best[I])
						{
							Best[I] = D2;
							At[I] = Way;
						}
					}
				}
				for (int32 I = 0; I < Count; ++I) Pull(I, At[I], std::exp(-Best[I] / (210.0 * 210.0)));
			}
			// the water: along the shore
			{
				TGrid<uint8> Small;
				Small.Init(N, 0);
				bool bAny = false;
				for (int32 Y = 0; Y < N; ++Y)
				{
					for (int32 X = 0; X < N; ++X)
					{
						const int32 I = (int32)((X + 0.5) * Wet.N / N), J = (int32)((Y + 0.5) * Wet.N / N);
						Small.At(X, Y) = Wet.At(I, J);
						bAny |= Small.At(X, Y) != 0;
					}
				}
				if (bAny)
				{
					TArray<double> Away = SquaredDistance(Small);
					for (double& D : Away) D = std::sqrt(D) * FieldM;
					Blur(Away, N, 5.0);
					for (int32 I = 0; I < Count; ++I)
					{
						const int32 X = Cell[I].X, Y = Cell[I].Y;
						const int32 X0 = FMath::Max(X - 1, 0), X1 = FMath::Min(X + 1, N - 1);
						const int32 Y0 = FMath::Max(Y - 1, 0), Y1 = FMath::Min(Y + 1, N - 1);
						const double Gx = (Away[Y * N + X1] - Away[Y * N + X0]) / (X1 - X0);
						const double Gy = (Away[Y1 * N + X] - Away[Y0 * N + X]) / (Y1 - Y0);
						const double D = Away[Y * N + X];
						const bool bHarbour = DGrid[(int32)(Py[I] / CellM) * Cols + (int32)(Px[I] / CellM)] == Harbour;
						Pull(I, std::atan2(Gx, -Gy), std::exp(-((D / 130.0) * (D / 130.0))) * (bHarbour ? 3.5 : 1.3));
					}
				}
			}
			// each district patch leans its own way, so neighbouring grids meet at an angle
			for (const FMAWorldSettlementOut& S : World.Settlements)
			{
				const double Town = Rng.Uniform(0.0, Pi);
				for (const FMAWorldDistrictOut& D : S.Districts)
				{
					const double Own = Town + Rng.Uniform(-0.45, 0.45);
					const double Dx = D.Centre.X, Dy = D.Centre.Y;
					const double Reach = std::sqrt(FMath::Max(D.AreaKm2, 0.02)) * 1e3 * 0.7;
					const bool bOld = D.Type == Styles[OldTown].Name;
					for (int32 I = 0; I < Count; ++I)
					{
						const double Ex = Px[I] - Dx, Ey = Py[I] - Dy;
						const double Weight = std::exp(-((Ex * Ex + Ey * Ey) / (Reach * Reach)));
						Pull(I, Own, 0.22 * Weight);
						if (bOld) Pull(I, std::atan2(Ey, Ex), 1.5 * Weight);
					}
				}
				for (int32 I = 0; I < Count; ++I)
				{
					const double Ex = Px[I] - S.Centre.X, Ey = Py[I] - S.Centre.Y;
					Pull(I, Town, 0.04 * std::exp(-((Ex * Ex + Ey * Ey) / (1500.0 * 1500.0))));
				}
			}
			// wander: smooth noise, as much as the district allows
			FNumpyRng Noise((uint32)World.Seed);
			TGrid<float> Knots;
			Knots.Init(48, 0.f);
			for (float& K : Knots.V) K = (float)Noise.Uniform(-1.0, 1.0);
			const TGrid<float> Wander = Bicubic(Knots, N);
			TArray<double> Bend;
			Bend.SetNumZeroed(Cols * Cols);
			for (int32 I = 0; I < Bend.Num(); ++I)
			{
				if (DGrid[I] >= 0 && DGrid[I] != Park) Bend[I] = Styles[DGrid[I]].Bend;
			}
			Blur(Bend, Cols, 1.0);
			Angle.SetNumZeroed(N * N);
			for (int32 I = 0; I < Count; ++I)
			{
				const int32 X = Cell[I].X, Y = Cell[I].Y;
				double Theta = 0.5 * std::atan2(S2[I], C2[I]);
				Theta += Bend[(int32)(Py[I] / CellM) * Cols + (int32)(Px[I] / CellM)] * (Pi / 180.0) * (double)Wander.At(X, Y);
				Angle[Y * N + X] = (float)Theta;
			}
		}

		FVector2D Heading(const FVector2D& P, int32 Family, const FVector2D& Prev) const
		{
			const int32 I = FMath::Clamp((int32)(P.X / FieldM), 0, FieldN - 1);
			const int32 J = FMath::Clamp((int32)(P.Y / FieldM), 0, FieldN - 1);
			const double Theta = (double)Angle[J * FieldN + I] + (Family ? Pi / 2 : 0.0);
			FVector2D D(std::cos(Theta), std::sin(Theta));
			if (D.X * Prev.X + D.Y * Prev.Y < 0) D = FVector2D(-D.X, -D.Y);
			return D;
		}

		double Spacing(const FVector2D& P, int32 Family) const
		{
			int32 D = District(P);
			if (D < 0 || D == Park) D = Residential;
			return Family == 0 ? Styles[D].Along : Styles[D].Across;
		}

		/** A street already running the same way within R. */
		bool Beside(const FVector2D& P, const FVector2D& D, double R) const
		{
			return Near.Around(P, R, [&D](double, const FSpot& S) { return std::fabs(S.Dx * D.X + S.Dy * D.Y) > 0.82; });
		}

		// ---- tracing ----
		TArray<FVector2D> Walk(const FVector2D& Seed, int32 Family, const FVector2D& Sense,
			TArray<TPair<FVector2D, FVector2D>>& Spans)
		{
			FVector2D P = Seed, D = Heading(P, Family, Sense);
			TArray<FVector2D> Out;
			const int32 Bridged = Spans.Num();
			for (int32 Round = 0; Round < 220; ++Round)
			{
				const FVector2D Mid(P.X + D.X * StepM / 2, P.Y + D.Y * StepM / 2);
				const FVector2D D2 = Heading(Mid, Family, D);
				if (D2.X * D.X + D2.Y * D.Y < 0.8) break;
				const FVector2D Q(P.X + D2.X * StepM, P.Y + D2.Y * StepM);
				if (!Open(Q))
				{
					FVector2D Over;
					if (!AcrossRiver(P, D2, Over)) break;
					Spans.Add({P, Over});
					TArray<FVector2D> Deck = Resampled({P, Over}, StepM);
					Deck.RemoveAt(0);
					Out.Append(Deck);
					P = Over;
					D = D2;
					continue;
				}
				const double Room = Spacing(Q, Family) * 0.56;
				if (Beside(Q, D2, Room)) break;
				if (Out.Num() > 14)
				{
					bool bSelf = false;
					for (int32 I = 0; I < Out.Num() - 12 && !bSelf; ++I) bSelf = Gap(Out[I], Q) < Room;
					if (bSelf) break;
				}
				Out.Add(Q);
				P = Q;
				D = D2;
			}
			// a street that has just crossed a bridge goes further to find a street to meet
			Join(Out, P, D, Spans.Num() > Bridged ? 20 : 8);
			return Out;
		}

		/** Run on to a street just ahead instead of stopping short of it. */
		void Join(TArray<FVector2D>& Out, const FVector2D& P, const FVector2D& D, int32 Reach) const
		{
			for (int32 K = 1; K <= Reach; ++K)
			{
				const FVector2D Q(P.X + D.X * StepM * K, P.Y + D.Y * StepM * K);
				if (Shore(Q) <= 10.0 || District(Q) == Park) return;
				FSpot Hit;
				if (Near.Nearest(Q, StepM * 0.8, Hit))
				{
					TArray<FVector2D> Link = Resampled({P, FVector2D(Hit.X, Hit.Y)}, StepM);
					Link.RemoveAt(0);
					Out.Append(Link);
					return;
				}
			}
		}

		/** The far bank, if what stops the street is a river narrow enough to bridge and no bridge is close. */
		bool AcrossRiver(const FVector2D& P, const FVector2D& D, FVector2D& Out) const
		{
			bool bEntered = false;
			for (int32 K = 1; K < 16; ++K)
			{
				const FVector2D Q(P.X + D.X * 8.0 * K, P.Y + D.Y * 8.0 * K);
				const int32 I = (int32)(Q.X / FineM), J = (int32)(Q.Y / FineM);
				if (I < 0 || I >= River.N || J < 0 || J >= River.N) return false;
				if (River.At(I, J))
				{
					bEntered = true;
				}
				else if (Wet.At(I, J))
				{
					return false;
				}
				else if (bEntered && Open(Q))
				{
					const FVector2D Mid((P.X + Q.X) / 2, (P.Y + Q.Y) / 2);
					for (const FStreet& Line : Lines)
					{
						for (const TPair<FVector2D, FVector2D>& B : Line.Bridges)
						{
							if (std::hypot((B.Key.X + B.Value.X) / 2 - Mid.X, (B.Key.Y + B.Value.Y) / 2 - Mid.Y) < 230) return false;
						}
					}
					Out = Q;
					return true;
				}
			}
			return false;
		}

		void Grow()
		{
			struct FSeed
			{
				FVector2D P;
				int32 Family;
			};
			TArray<FSeed> Queue;
			int32 Head = 0;
			// first from the world's roads: cross streets leave them, and one street runs beside each
			for (int32 L = 0, Count = Lines.Num(); L < Count; ++L)
			{
				double Carried = 0.0;
				const TArray<FVector2D>& Pts = Lines[L].Points;
				for (int32 K = 1; K + 1 < Pts.Num(); ++K)
				{
					Carried += StepM;
					const FVector2D P = Pts[K];
					if (District(P) < 0 || Carried < Spacing(P, 1)) continue;
					Carried = 0.0;
					const FVector2D D = Pts[K + 1] - Pts[K - 1];
					double Length = std::hypot(D.X, D.Y);
					if (Length == 0.0) Length = 1.0;
					const FVector2D Normal(-D.Y / Length, D.X / Length);
					for (int32 Family = 0; Family < 2; ++Family)
					{
						const FVector2D H = Heading(P, Family, Normal);
						if (std::fabs(H.X * Normal.X + H.Y * Normal.Y) > 0.6)
						{
							Queue.Add({FVector2D(P.X + H.X * 14, P.Y + H.Y * 14), Family});
						}
						else
						{
							const double Side = Spacing(P, Family);
							for (int32 Sign = -1; Sign <= 1; Sign += 2)
							{
								Queue.Add({FVector2D(P.X + Normal.X * Side * Sign, P.Y + Normal.Y * Side * Sign), Family});
							}
						}
					}
				}
			}
			// then anywhere the roads' streets never reached
			TArray<FIntPoint> Rest;
			for (int32 Y = 0; Y < Cols; ++Y)
			{
				for (int32 X = 0; X < Cols; ++X)
				{
					if (DGrid[Y * Cols + X] >= 0) Rest.Add(FIntPoint(X, Y));
				}
			}
			Rng.Shuffle(Rest);
			int32 NextRest = 0;
			while (Head < Queue.Num() || NextRest < Rest.Num())
			{
				FSeed Seed;
				if (Head < Queue.Num())
				{
					Seed = Queue[Head++];
				}
				else
				{
					const FIntPoint C = Rest[NextRest++];
					Seed.P = FVector2D((C.X + 0.5) * CellM, (C.Y + 0.5) * CellM);
					Seed.Family = (int32)Rng.RandRange(2);
				}
				if (!Open(Seed.P)) continue;
				const FVector2D D = Heading(Seed.P, Seed.Family, FVector2D(1.0, 0.3));
				if (Beside(Seed.P, D, Spacing(Seed.P, Seed.Family) * 0.78)) continue;
				TArray<TPair<FVector2D, FVector2D>> Spans;
				const TArray<FVector2D> Back = Walk(Seed.P, Seed.Family, FVector2D(-D.X, -D.Y), Spans);
				const TArray<FVector2D> Fore = Walk(Seed.P, Seed.Family, D, Spans);
				TArray<FVector2D> Points;
				for (int32 I = Back.Num() - 1; I >= 0; --I) Points.Add(Back[I]);
				Points.Add(Seed.P);
				Points.Append(Fore);
				if (Points.Num() * StepM < 48) continue;
				const int32 Code = District(Seed.P);
				AddLine(Points, Styles[Code].Width, Styles[Code].Name, Spans);
				const double Side = Spacing(Seed.P, Seed.Family);
				for (int32 K = 3; K < Points.Num() - 3; K += FMath::Max(1, (int32)(Side / StepM)))
				{
					const FVector2D P = Points[K];
					const FVector2D H = Points[K + 1] - Points[K - 1];
					double Length = std::hypot(H.X, H.Y);
					if (Length == 0.0) Length = 1.0;
					const FVector2D Normal(-H.Y / Length, H.X / Length);
					for (int32 Sign = -1; Sign <= 1; Sign += 2)
					{
						Queue.Add({FVector2D(P.X + Normal.X * Side * Sign, P.Y + Normal.Y * Side * Sign), Seed.Family});
					}
					Queue.Add({P, 1 - Seed.Family});
				}
			}
		}

		static bool IsMajor(const FStreet& S) { return S.Kind == TEXT("highway") || S.Kind == TEXT("main"); }

		bool Touches(int32 Index, const FVector2D& P) const
		{
			return Near.Around(P, 7.0, [Index](double, const FSpot& S) { return S.Line != Index; });
		}

		/** Cut the tails that lead nowhere, and drop what no road can be reached from. */
		void Tidy()
		{
			for (int32 Index = 0; Index < Lines.Num(); ++Index)
			{
				FStreet& Line = Lines[Index];
				if (IsMajor(Line)) continue;
				TArray<FVector2D>& Pts = Line.Points;
				TArray<int32> Met;
				auto FindMet = [&]()
				{
					Met.Reset();
					for (int32 K = 0; K < Pts.Num(); ++K)
					{
						if (Touches(Index, Pts[K])) Met.Add(K);
					}
				};
				FindMet();
				// a bridge must lead somewhere: streets met on both sides of it, or it goes, with the far bank's stub
				const TArray<TPair<FVector2D, FVector2D>> Spans = Line.Bridges;
				for (const TPair<FVector2D, FVector2D>& Span : Spans)
				{
					if (Pts.Num() == 0) break;
					auto Closest = [&Pts](const FVector2D& E)
					{
						int32 Best = 0;
						for (int32 K = 1; K < Pts.Num(); ++K)
						{
							if (Gap(Pts[K], E) < Gap(Pts[Best], E)) Best = K;
						}
						return Best;
					};
					int32 E0 = Closest(Span.Key), E1 = Closest(Span.Value);
					if (E0 > E1) Swap(E0, E1);
					const bool bBefore = Met.ContainsByPredicate([E0](int32 K) { return K < E0; });
					const bool bAfter = Met.ContainsByPredicate([E1](int32 K) { return K > E1; });
					if (bBefore && bAfter) continue;
					Line.Bridges.RemoveSingle(Span);
					if (bBefore) Pts.SetNum(E0 + 1);
					else Pts.RemoveAt(0, E1);
					FindMet();
				}
				if (Met.Num() == 0)
				{
					Pts.Reset();
					Line.Bridges.Reset();
					continue;
				}
				const double Tail = (Line.Kind == TEXT("suburbs") ? 90.0 : 30.0) / StepM;
				const int32 First = Met[0], Last = Met.Last(), End = Pts.Num() - 1;
				const int32 Lo = 0 < First && (First > Tail || First < 4) ? First : 0;
				const int32 Hi = End - Last > Tail || End - Last < 4 ? Last : End;
				Pts = TArray<FVector2D>(Pts.GetData() + Lo, Hi + 1 - Lo);
			}
			// connected to the world's roads, or a real quarter of its own
			TArray<int32> Parent;
			Parent.SetNum(Lines.Num());
			for (int32 I = 0; I < Lines.Num(); ++I) Parent[I] = I;
			auto Root = [&Parent](int32 A)
			{
				while (Parent[A] != A)
				{
					Parent[A] = Parent[Parent[A]];
					A = Parent[A];
				}
				return A;
			};
			Near = FNear();
			for (int32 I = 0; I < Lines.Num(); ++I)
			{
				for (const FVector2D& P : Lines[I].Points) Near.Add(P, FVector2D(1.0, 0.0), I);
			}
			for (int32 I = 0; I < Lines.Num(); ++I)
			{
				for (const FVector2D& P : Lines[I].Points)
				{
					Near.Around(P, 7.0, [&](double, const FSpot& S)
					{
						if (S.Line != I) Parent[Root(I)] = Root(S.Line);
						return false;
					});
				}
			}
			TArray<double> Total;
			Total.SetNumZeroed(Lines.Num());
			TArray<bool> RoadSide;
			RoadSide.SetNumZeroed(Lines.Num());
			for (int32 I = 0; I < Lines.Num(); ++I)
			{
				Total[Root(I)] += Lines[I].Points.Num() * StepM;
				if (IsMajor(Lines[I])) RoadSide[Root(I)] = true;
			}
			TArray<FStreet> Kept;
			for (int32 I = 0; I < Lines.Num(); ++I)
			{
				if (Lines[I].Points.Num() > 2 && (RoadSide[Root(I)] || Total[Root(I)] > 600.0)) Kept.Add(Lines[I]);
			}
			Lines = MoveTemp(Kept);
		}

		// ---- building slots ----
		void LaySlots()
		{
			const int32 Fine = (int32)(Size / FineM);
			Taken.Init(Fine, 0);
			for (const FStreet& Line : Lines)
			{
				const int32 Width = (int32)std::nearbyint((Line.WidthM + 2.4) / FineM);
				for (int32 K = 0; K + 1 < Line.Points.Num(); ++K)
				{
					const FVector2D A = Line.Points[K] / FineM, B = Line.Points[K + 1] / FineM;
					WideLine(Taken, (int32)A.X, (int32)A.Y, (int32)B.X, (int32)B.Y, Width);
				}
			}
			const int32 Per = (int32)(CellM / FineM);
			for (int32 Y = 0; Y < Fine; ++Y)
			{
				for (int32 X = 0; X < Fine; ++X)
				{
					const int32 D = DGrid[(Y / Per) * Cols + X / Per];
					if (D < 0 || D == Park || DryDist[Y * Fine + X] < 9.f) Taken.At(X, Y) = 1;
				}
			}
			PlaceSlots();
			TArray<int32> Order;
			for (int32 I = 0; I < Lines.Num(); ++I) Order.Add(I);
			Order.StableSort([this](int32 A, int32 B)
			{
				const FStreet &L = Lines[A], &R = Lines[B];
				const int32 La = IsMajor(L) ? 0 : 1, Ra = IsMajor(R) ? 0 : 1;
				if (La != Ra) return La < Ra;
				const int32 Ld = L.Kind == Styles[0].Name ? 0 : 1, Rd = R.Kind == Styles[0].Name ? 0 : 1;
				if (Ld != Rd) return Ld < Rd;
				return L.Points.Num() > R.Points.Num();
			});
			for (int32 Index : Order)
			{
				const TArray<FVector2D>& Pts = Lines[Index].Points;
				for (int32 Side = -1; Side <= 1; Side += 2)
				{
					double Travelled = 0.0, NextAt = 6.0;
					for (int32 K = 1; K < Pts.Num(); ++K)
					{
						const FVector2D A = Pts[K - 1], B = Pts[K];
						const double Seg = Gap(A, B);
						while (Seg != 0.0 && NextAt <= Travelled + Seg)
						{
							const double T = (NextAt - Travelled) / Seg;
							const FVector2D P(A.X + (B.X - A.X) * T, A.Y + (B.Y - A.Y) * T);
							const FVector2D D((B.X - A.X) / Seg, (B.Y - A.Y) / Seg);
							const int32 Code = District(FVector2D(P.X - D.Y * Side * 20, P.Y + D.X * Side * 20));
							if (Code < 0 || Code == Park)
							{
								NextAt += 12.0;
								continue;
							}
							const FStyle& Style = Styles[Code];
							const double Front = Style.Front * Rng.Uniform(0.85, 1.2);
							const double Tries[6][2] = {{Front, Style.Depth}, {Front, FMath::Min(Style.Depth, 14.0)},
							{Front * 0.65, Style.Depth}, {Front * 0.65, FMath::Min(Style.Depth, 14.0)}, {14.0, 14.0}, {11.0, 12.0}};
							bool Done = false;
							for (const auto& Try : Tries)
							{
								if (Put(P, D, Side, Index, Style.Setback, Try[0], Try[1], Code, -1)) { NextAt += Try[0] + Style.Gap; Done = true; break; }
							}
							if (!Done) NextAt += 2.0;
						}
						Travelled += Seg;
					}
				}
			}
		}

		/** A slot Front x Depth beside the street at P, if the ground is free. */
		bool Put(const FVector2D& P, const FVector2D& D, int32 Side, int32 Line, double Setback, double Front, double Depth,
			int32 Code, int32 Poi)
		{
			const FVector2D N(-D.Y * Side, D.X * Side);
			const double NearEdge = Lines[Line].WidthM / 2 + 1.8 + Setback;
			const int32 Us = (int32)std::ceil((Front + 0.1) / FineM);
			const int32 Vs = (int32)std::ceil((Depth + 0.1) / FineM);
			TArray<FIntPoint> Cells;
			Cells.Reserve(Us * Vs);
			for (int32 J = 0; J < Vs; ++J)
			{
				const double V = NearEdge + J * FineM;
				for (int32 I = 0; I < Us; ++I)
				{
					const double U = -Front / 2 + I * FineM;
					const int32 X = (int32)((P.X + D.X * U + N.X * V) / FineM);
					const int32 Y = (int32)((P.Y + D.Y * U + N.Y * V) / FineM);
					if (X < 1 || Y < 1 || X >= Taken.N - 1 || Y >= Taken.N - 1 || Taken.At(X, Y)) return false;
					Cells.Add(FIntPoint(X, Y));
				}
			}
			for (const FIntPoint& C : Cells)
			{
				Taken.At(C.X, C.Y) = 1;
			}
			auto Corner = [&](double A, double B) { return FVector2D(P.X + D.X * A + N.X * B, P.Y + D.Y * A + N.Y * B); };
			FSlot S;
			S.Corners[0] = Corner(-Front / 2, NearEdge);
			S.Corners[1] = Corner(Front / 2, NearEdge);
			S.Corners[2] = Corner(Front / 2, NearEdge + Depth);
			S.Corners[3] = Corner(-Front / 2, NearEdge + Depth);
			S.Along = D;
			S.Inward = N;
			S.FrontM = Front;
			S.DepthM = Depth;
			S.District = DistrictName(Code);
			S.Street = Line;
			S.Poi = Poi;
			Slots.Add(MoveTemp(S));
			return true;
		}

		/** The world's hospital, police and the rest get a slot of their own size on the nearest street with room. */
		void PlaceSlots()
		{
			struct FAt
			{
				double D;
				int32 Line, K;
			};
			for (int32 P = 0; P < World.Pois.Num(); ++P)
			{
				const FMAWorldPoiOut& Poi = World.Pois[P];
				const FPlace* Want = nullptr;
				for (const FPlace& C : Places)
				{
					if (Poi.Type == C.Type) Want = &C;
				}
				if (!Want) continue;
				TArray<FAt> Spots;
				for (int32 I = 0; I < Lines.Num(); ++I)
				{
					for (int32 K = 0; K + 1 < Lines[I].Points.Num(); ++K) Spots.Add({Gap(Poi.At, Lines[I].Points[K]), I, K});
				}
				Spots.StableSort([](const FAt& A, const FAt& B) { return A.D < B.D; });
				int32 Code = District(Poi.At);
				if (Code < 0) Code = Civic;
				for (int32 S = 0; S < FMath::Min(Spots.Num(), 600); ++S)
				{
					const FVector2D A = Lines[Spots[S].Line].Points[Spots[S].K], B = Lines[Spots[S].Line].Points[Spots[S].K + 1];
					double Seg = Gap(A, B);
					if (Seg == 0.0) Seg = 1.0;
					const FVector2D D((B.X - A.X) / Seg, (B.Y - A.Y) / Seg);
					if (Put(A, D, 1, Spots[S].Line, 6.0, Want->Front, Want->Depth, Code, P)
						|| Put(A, D, -1, Spots[S].Line, 6.0, Want->Front, Want->Depth, Code, P))
					{
						break;
					}
				}
			}
		}
	};
}

namespace MACityStreets
{
	FTown Grow(const FMAWorldRollResult& World)
	{
		if (World.Cols <= 0 || World.Cols != World.Rows || World.WaterRows.Num() < World.Rows) return FTown();
		return FGrower(World).Run();
	}

	FString ToJson(const FTown& Town)
	{
		auto At = [](const FVector2D& P) { return FString::Printf(TEXT("[%.3f,%.3f]"), P.X, P.Y); };
		TArray<FString> Streets, Slots;
		for (const FStreet& S : Town.Streets)
		{
			TArray<FString> Points, Bridges;
			for (const FVector2D& P : S.Points) Points.Add(At(P));
			for (const TPair<FVector2D, FVector2D>& B : S.Bridges) Bridges.Add(FString::Printf(TEXT("[%s,%s]"), *At(B.Key), *At(B.Value)));
			Streets.Add(FString::Printf(TEXT("{\"width\":%g,\"kind\":\"%s\",\"points\":[%s],\"bridges\":[%s]}"), S.WidthM, *S.Kind,
				*FString::Join(Points, TEXT(",")), *FString::Join(Bridges, TEXT(","))));
		}
		for (const FSlot& S : Town.Slots)
		{
			Slots.Add(FString::Printf(TEXT("{\"corners\":[%s,%s,%s,%s],\"district\":\"%s\",\"poi\":%d}"), *At(S.Corners[0]),
				*At(S.Corners[1]), *At(S.Corners[2]), *At(S.Corners[3]), *S.District, S.Poi));
		}
		return FString::Printf(TEXT("{\"streets\":[%s],\"slots\":[%s]}"), *FString::Join(Streets, TEXT(",\n")),
			*FString::Join(Slots, TEXT(",\n")));
	}
}
