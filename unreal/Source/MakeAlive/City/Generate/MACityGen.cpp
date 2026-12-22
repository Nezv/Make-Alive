#include "City/Generate/MACityGen.h"

#include "City/Generate/MACityCoastGen.h"
#include "City/Generate/MACityGenInternal.h"
#include "City/Generate/MAWorldRoll.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Templates/Function.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>

namespace MACityGenDetail
{
	// ------------------------------------------------------------------ Python round(float, ndigits)

	struct FU128
	{
		uint64 Hi = 0;
		uint64 Lo = 0;
	};

	FU128 MulMantPow5(uint64 Mant, int32 Digits)
	{
		uint32 P = 1;
		for (int32 I = 0; I < Digits; ++I) P *= 5u;
		const uint64 ALo = Mant & 0xFFFFFFFFULL;
		const uint64 AHi = Mant >> 32;
		const uint64 P0 = ALo * (uint64)P;
		const uint64 P1 = AHi * (uint64)P;
		const uint64 Lo = P0 + (P1 << 32);
		const uint64 Hi = (P1 >> 32) + (Lo < P0 ? 1ULL : 0ULL);
		return {Hi, Lo};
	}

	bool BitAt(const FU128& V, int32 Idx)
	{
		if (Idx < 0) return false;
		if (Idx < 64) return ((V.Lo >> Idx) & 1ULL) != 0;
		if (Idx < 128) return ((V.Hi >> (Idx - 64)) & 1ULL) != 0;
		return false;
	}

	bool AnyBitsBelow(const FU128& V, int32 Idx)
	{
		if (Idx <= 0) return false;
		if (Idx >= 128) return V.Hi != 0 || V.Lo != 0;
		if (Idx >= 64)
		{
			if (V.Lo != 0) return true;
			const int32 Hb = Idx - 64;
			const uint64 Mask = Hb <= 0 ? 0ULL : (Hb >= 64 ? ~0ULL : ((1ULL << Hb) - 1ULL));
			return (V.Hi & Mask) != 0;
		}
		return (V.Lo & ((1ULL << Idx) - 1ULL)) != 0;
	}

	uint64 ShiftRightU64(const FU128& V, int32 Sh)
	{
		if (Sh <= 0) return V.Lo;
		if (Sh >= 128) return 0;
		if (Sh >= 64)
		{
			const int32 S = Sh - 64;
			return S >= 64 ? 0ULL : (V.Hi >> S);
		}
		uint64 Out = V.Lo >> Sh;
		Out |= V.Hi << (64 - Sh);
		return Out;
	}

	double RoundDec(double V, int32 Digits)
	{
		if (!std::isfinite(V) || V == 0.0)
		{
			return V;
		}
		const bool bNeg = V < 0.0;
		const double AbsV = bNeg ? -V : V;
		uint64 Bits = 0;
		std::memcpy(&Bits, &AbsV, sizeof(Bits));
		const int32 ExpBits = (int32)((Bits >> 52) & 0x7FFULL);
		if (ExpBits == 0x7FF)
		{
			return V;
		}
		const uint64 Frac = Bits & ((1ULL << 52) - 1ULL);
		int32 E = 0;
		uint64 M = 0;
		if (ExpBits == 0)
		{
			M = Frac;
			E = 1 - 1023 - 52;
		}
		else
		{
			M = (1ULL << 52) | Frac;
			E = ExpBits - 1023 - 52;
		}
		if (M == 0)
		{
			return V;
		}
		const FU128 K = MulMantPow5(M, Digits);
		const int32 S = E + Digits;
		double Scale = 1.0;
		for (int32 I = 0; I < Digits; ++I) Scale *= 10.0;
		double Result = 0.0;
		if (S < 0)
		{
			const int32 Sh = -S;
			uint64 Q = ShiftRightU64(K, Sh);
			if (BitAt(K, Sh - 1))
			{
				if (AnyBitsBelow(K, Sh - 1) || (Q & 1ULL))
				{
					++Q;
				}
			}
			Result = (double)Q / Scale;
		}
		else
		{
			const double HiPart = (double)K.Hi * std::ldexp(1.0, 64 + S);
			const double LoPart = (double)K.Lo * std::ldexp(1.0, S);
			Result = (HiPart + LoPart) / Scale;
		}
		return bNeg ? -Result : Result;
	}

	int32 RoundInt(double V)
	{
		return (int32)std::nearbyint(V);
	}

	double Degrees(double Rad)
	{
		return Rad * (180.0 / Pi);
	}

	double Radians(double Deg)
	{
		return Deg * (Pi / 180.0);
	}

	// ------------------------------------------------------------------ geometry

	TArray<FEdge> EdgesOf(const TArray<FVector2D>& Poly)
	{
		TArray<FEdge> Out;
		const int32 N = Poly.Num();
		Out.Reserve(N);
		for (int32 I = 0; I < N; ++I)
		{
			FEdge E;
			E.A = Poly[I];
			E.B = Poly[(I + 1) % N];
			Out.Add(E);
		}
		return Out;
	}

	FVector2D Outward(const FVector2D& A, const FVector2D& B)
	{
		const double Dx = B.X - A.X;
		const double Dy = B.Y - A.Y;
		const double N = std::hypot(Dx, Dy);
		return FVector2D(Dy / N, -Dx / N);
	}

	double AreaSigned(const TArray<FVector2D>& Poly)
	{
		double Sum = 0.0;
		const TArray<FEdge> Edges = EdgesOf(Poly);
		for (const FEdge& E : Edges)
		{
			Sum += E.A.X * E.B.Y - E.B.X * E.A.Y;
		}
		return Sum / 2.0;
	}

	double PolyAreaAbs(const TArray<FVector2D>& Poly)
	{
		double Sum = 0.0;
		const int32 N = Poly.Num();
		if (N == 0)
		{
			return 0.0;
		}
		for (int32 I = 0; I < N; ++I)
		{
			const FVector2D& A = Poly[I];
			const FVector2D& B = Poly[(I + 1) % N];
			Sum += A.X * B.Y - B.X * A.Y;
		}
		return std::abs(Sum) / 2.0;
	}

	double PointSegment(const FVector2D& P, const FVector2D& A, const FVector2D& B)
	{
		const double Dx = B.X - A.X;
		const double Dy = B.Y - A.Y;
		const double Den = Dx * Dx + Dy * Dy;
		const double T = FMath::Clamp(((P.X - A.X) * Dx + (P.Y - A.Y) * Dy) / (Den != 0.0 ? Den : 1.0), 0.0, 1.0);
		return std::hypot(P.X - A.X - T * Dx, P.Y - A.Y - T * Dy);
	}

	static int32 SegSide(const FVector2D& P, const FVector2D& Q, const FVector2D& R)
	{
		const double V = (Q.X - P.X) * (R.Y - P.Y) - (Q.Y - P.Y) * (R.X - P.X);
		return std::abs(V) < 1e-9 ? 0 : (V > 0.0 ? 1 : -1);
	}

	bool SegmentsCross(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FVector2D& D)
	{
		const int32 S1 = SegSide(A, B, C);
		const int32 S2 = SegSide(A, B, D);
		const int32 S3 = SegSide(C, D, A);
		const int32 S4 = SegSide(C, D, B);
		if (S1 * S2 < 0 && S3 * S4 < 0)
		{
			return true;
		}
		auto Within = [](const FVector2D& P, const FVector2D& Q, const FVector2D& R)
		{
			return FMath::Min(P.X, Q.X) - 1e-9 <= R.X && R.X <= FMath::Max(P.X, Q.X) + 1e-9
				&& FMath::Min(P.Y, Q.Y) - 1e-9 <= R.Y && R.Y <= FMath::Max(P.Y, Q.Y) + 1e-9;
		};
		return (S1 == 0 && Within(A, B, C)) || (S2 == 0 && Within(A, B, D))
			|| (S3 == 0 && Within(C, D, A)) || (S4 == 0 && Within(C, D, B));
	}

	double SegmentDistance(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FVector2D& D)
	{
		if (SegmentsCross(A, B, C, D))
		{
			return 0.0;
		}
		return FMath::Min(FMath::Min(PointSegment(A, C, D), PointSegment(B, C, D)),
			FMath::Min(PointSegment(C, A, B), PointSegment(D, A, B)));
	}

	bool Inside(const FVector2D& P, const TArray<FVector2D>& Poly)
	{
		bool bHit = false;
		const int32 N = Poly.Num();
		for (int32 I = 0; I < N; ++I)
		{
			const FVector2D& A = Poly[I];
			const FVector2D& B = Poly[(I + 1) % N];
			if ((A.Y > P.Y) != (B.Y > P.Y) && P.X < A.X + (P.Y - A.Y) * (B.X - A.X) / (B.Y - A.Y))
			{
				bHit = !bHit;
			}
		}
		return bHit;
	}

	TArray<FVector2D> RectPoints(double X, double Y, double W, double D)
	{
		TArray<FVector2D> Out;
		Out.Add(FVector2D(X, Y));
		Out.Add(FVector2D(X + W, Y));
		Out.Add(FVector2D(X + W, Y + D));
		Out.Add(FVector2D(X, Y + D));
		return Out;
	}

	FBox BBoxOf(const TArray<FVector2D>& Pts, double Pad)
	{
		FBox B;
		if (Pts.Num() == 0)
		{
			B.X0 = B.X1 = -Pad;
			B.Z0 = B.Z1 = -Pad;
			return B;
		}
		double MinX = Pts[0].X, MaxX = Pts[0].X, MinZ = Pts[0].Y, MaxZ = Pts[0].Y;
		for (const FVector2D& P : Pts)
		{
			MinX = FMath::Min(MinX, P.X);
			MaxX = FMath::Max(MaxX, P.X);
			MinZ = FMath::Min(MinZ, P.Y);
			MaxZ = FMath::Max(MaxZ, P.Y);
		}
		B.X0 = MinX - Pad;
		B.Z0 = MinZ - Pad;
		B.X1 = MaxX + Pad;
		B.Z1 = MaxZ + Pad;
		return B;
	}

	FBox BBoxOfTwo(const FVector2D& A, const FVector2D& B, double Pad)
	{
		FBox Box;
		Box.X0 = FMath::Min(A.X, B.X) - Pad;
		Box.Z0 = FMath::Min(A.Y, B.Y) - Pad;
		Box.X1 = FMath::Max(A.X, B.X) + Pad;
		Box.Z1 = FMath::Max(A.Y, B.Y) + Pad;
		return Box;
	}

	FBox BBoxOfPoint(const FVector2D& P, double Pad)
	{
		FBox Box;
		Box.X0 = P.X - Pad;
		Box.Z0 = P.Y - Pad;
		Box.X1 = P.X + Pad;
		Box.Z1 = P.Y + Pad;
		return Box;
	}

	FBox GrowBox(const FBox& B, double Pad)
	{
		return FBox{B.X0 - Pad, B.Z0 - Pad, B.X1 + Pad, B.Z1 + Pad};
	}

	double PolySegDist(const TArray<FVector2D>& Poly, const FVector2D& A, const FVector2D& B)
	{
		if (Inside(A, Poly) || Inside(B, Poly))
		{
			return 0.0;
		}
		double Best = std::numeric_limits<double>::infinity();
		const TArray<FEdge> Edges = EdgesOf(Poly);
		for (const FEdge& E : Edges)
		{
			const double D = SegmentDistance(E.A, E.B, A, B);
			if (D < Best)
			{
				Best = D;
			}
		}
		return Best;
	}

	double PolyPolyDist(const TArray<FVector2D>& PA, const TArray<FVector2D>& PB)
	{
		if ((PA.Num() > 0 && PB.Num() > 0) && (Inside(PA[0], PB) || Inside(PB[0], PA)))
		{
			return 0.0;
		}
		double Best = std::numeric_limits<double>::infinity();
		const TArray<FEdge> EA = EdgesOf(PA);
		const TArray<FEdge> EB = EdgesOf(PB);
		for (const FEdge& A : EA)
		{
			for (const FEdge& B : EB)
			{
				const double D = SegmentDistance(A.A, A.B, B.A, B.B);
				if (D < Best)
				{
					Best = D;
				}
			}
		}
		return Best;
	}

	double PointPolyDist(const FVector2D& P, const TArray<FVector2D>& Poly)
	{
		double Best = std::numeric_limits<double>::infinity();
		const TArray<FEdge> Edges = EdgesOf(Poly);
		for (const FEdge& E : Edges)
		{
			const double D = PointSegment(P, E.A, E.B);
			if (D < Best)
			{
				Best = D;
			}
		}
		return Best;
	}

	TArray<FVector2D> ShrinkPoly(const TArray<FVector2D>& Poly, double By)
	{
		const int32 N = Poly.Num();
		double Cx = 0.0, Cz = 0.0;
		for (const FVector2D& P : Poly)
		{
			Cx += P.X;
			Cz += P.Y;
		}
		Cx /= (double)FMath::Max(N, 1);
		Cz /= (double)FMath::Max(N, 1);
		TArray<FVector2D> Out;
		Out.Reserve(N);
		for (const FVector2D& P : Poly)
		{
			const double Dx = P.X - Cx;
			const double Dz = P.Y - Cz;
			const double Len0 = std::hypot(Dx, Dz);
			const double Len = Len0 != 0.0 ? Len0 : 1.0;
			Out.Add(FVector2D(P.X - Dx / Len * By, P.Y - Dz / Len * By));
		}
		return Out;
	}

	TArray<FVector2D> InsetPoly(const TArray<FVector2D>& Poly, double D)
	{
		const double Sign = AreaSigned(Poly) > 0.0 ? -1.0 : 1.0;
		const int32 K = Poly.Num();
		TArray<FVector2D> Out;
		Out.Reserve(K);
		for (int32 I = 0; I < K; ++I)
		{
			const FVector2D& A = Poly[(I - 1 + K) % K];
			const FVector2D& B = Poly[I];
			const FVector2D& C = Poly[(I + 1) % K];
			const FVector2D N1 = Outward(A, B);
			const FVector2D N2 = Outward(B, C);
			const FVector2D I1(N1.X * Sign, N1.Y * Sign);
			const FVector2D I2(N2.X * Sign, N2.Y * Sign);
			const double F = 1.0 + I1.X * I2.X + I1.Y * I2.Y;
			Out.Add(FVector2D(B.X + (I1.X + I2.X) / F * D, B.Y + (I1.Y + I2.Y) / F * D));
		}
		return Out;
	}

	bool Overlaps(const TArray<FVector2D>& PA, const TArray<FVector2D>& PB, double Tol)
	{
		return PolyPolyDist(ShrinkPoly(PA, Tol), ShrinkPoly(PB, Tol)) <= 0.0;
	}

	TArray<FVector2D> RectPoly(const FVector2D& C, const FVector2D& U, double W, double D)
	{
		const double Vx = -U.Y;
		const double Vz = U.X;
		const double Hw = W / 2.0;
		const double Hd = D / 2.0;
		TArray<FVector2D> Out;
		Out.Add(FVector2D(C.X - U.X * Hw - Vx * Hd, C.Y - U.Y * Hw - Vz * Hd));
		Out.Add(FVector2D(C.X + U.X * Hw - Vx * Hd, C.Y + U.Y * Hw - Vz * Hd));
		Out.Add(FVector2D(C.X + U.X * Hw + Vx * Hd, C.Y + U.Y * Hw + Vz * Hd));
		Out.Add(FVector2D(C.X - U.X * Hw + Vx * Hd, C.Y - U.Y * Hw + Vz * Hd));
		return Out;
	}

	FVector2D LocalXZ(double X, double Y, double Rot, double Lx, double Ly)
	{
		const double C = std::cos(Radians(Rot));
		const double S = std::sin(Radians(Rot));
		return FVector2D(X + Lx * C - Ly * S, -(Y + Lx * S + Ly * C));
	}

	bool ClipSegment(const FVector2D& A, const FVector2D& B, const FBox& Bounds, FVector2D& OutA, FVector2D& OutB)
	{
		const double Dx = B.X - A.X;
		const double Dz = B.Y - A.Y;
		double T0 = 0.0, T1 = 1.0;
		const double Ps[4] = {-Dx, Dx, -Dz, Dz};
		const double Qs[4] = {A.X - Bounds.X0, Bounds.X1 - A.X, A.Y - Bounds.Z0, Bounds.Z1 - A.Y};
		for (int32 I = 0; I < 4; ++I)
		{
			const double P = Ps[I];
			const double Q = Qs[I];
			if (std::abs(P) < 1e-12)
			{
				if (Q < 0.0)
				{
					return false;
				}
			}
			else
			{
				const double R = Q / P;
				if (P < 0.0)
				{
					if (R > T1) return false;
					if (R > T0) T0 = R;
				}
				else
				{
					if (R < T0) return false;
					if (R < T1) T1 = R;
				}
			}
		}
		if (T0 > T1)
		{
			return false;
		}
		OutA = FVector2D(A.X + Dx * T0, A.Y + Dz * T0);
		OutB = FVector2D(A.X + Dx * T1, A.Y + Dz * T1);
		return true;
	}

	static TArray<FVector2D> ClipEdge(const TArray<FVector2D>& Pts,
		const TFunction<bool(const FVector2D&)>& InsideFn, const TFunction<FVector2D(const FVector2D&, const FVector2D&)>& Intersect)
	{
		TArray<FVector2D> Out;
		const int32 N = Pts.Num();
		for (int32 I = 0; I < N; ++I)
		{
			const FVector2D& Cur = Pts[I];
			const FVector2D& Prev = Pts[(I - 1 + N) % N];
			const bool bCi = InsideFn(Cur);
			const bool bPi = InsideFn(Prev);
			if (bCi)
			{
				if (!bPi)
				{
					Out.Add(Intersect(Prev, Cur));
				}
				Out.Add(Cur);
			}
			else if (bPi)
			{
				Out.Add(Intersect(Prev, Cur));
			}
		}
		return Out;
	}

	TArray<FVector2D> ClipPoly(const TArray<FVector2D>& Poly, const FBox& Bounds)
	{
		TArray<FVector2D> Pts;
		Pts.Reserve(Poly.Num());
		for (const FVector2D& P : Poly)
		{
			Pts.Add(FVector2D(P.X, P.Y));
		}
		const double MinX = Bounds.X0, MinZ = Bounds.Z0, MaxX = Bounds.X1, MaxZ = Bounds.Z1;
		auto Ix = [](double XVal)
		{
			return [XVal](const FVector2D& P, const FVector2D& Q)
			{
				const double T = std::abs(Q.X - P.X) > 1e-12 ? (XVal - P.X) / (Q.X - P.X) : 0.0;
				return FVector2D(XVal, P.Y + (Q.Y - P.Y) * T);
			};
		};
		auto Iz = [](double ZVal)
		{
			return [ZVal](const FVector2D& P, const FVector2D& Q)
			{
				const double T = std::abs(Q.Y - P.Y) > 1e-12 ? (ZVal - P.Y) / (Q.Y - P.Y) : 0.0;
				return FVector2D(P.X + (Q.X - P.X) * T, ZVal);
			};
		};
		Pts = ClipEdge(Pts, [MinX](const FVector2D& P) { return P.X >= MinX; }, Ix(MinX));
		if (Pts.Num() > 0) Pts = ClipEdge(Pts, [MaxX](const FVector2D& P) { return P.X <= MaxX; }, Ix(MaxX));
		if (Pts.Num() > 0) Pts = ClipEdge(Pts, [MinZ](const FVector2D& P) { return P.Y >= MinZ; }, Iz(MinZ));
		if (Pts.Num() > 0) Pts = ClipEdge(Pts, [MaxZ](const FVector2D& P) { return P.Y <= MaxZ; }, Iz(MaxZ));
		return Pts;
	}

	TArray<FRectRun> RectPolys(const TArray<TArray<uint8>>& Mask)
	{
		const int32 H = Mask.Num();
		const int32 W = H > 0 ? Mask[0].Num() : 0;
		struct FRunData { int32 R0; int32 R1; };
		TMap<int64, FRunData> Active;
		TArray<FRectRun> Out;
		auto RunKey = [](int32 S, int32 E) { return ((int64)S << 32) ^ (int64)(uint32)E; };
		for (int32 R = 0; R < H; ++R)
		{
			TArray<TPair<int32, int32>> Runs;
			int32 C = 0;
			while (C < W)
			{
				if (!Mask[R][C])
				{
					++C;
					continue;
				}
				const int32 S = C;
				while (C < W && Mask[R][C])
				{
					++C;
				}
				Runs.Add(TPair<int32, int32>(S, C - 1));
			}
			TMap<int64, FRunData> Next;
			for (const TPair<int32, int32>& Run : Runs)
			{
				const int64 Key = RunKey(Run.Key, Run.Value);
				if (const FRunData* Found = Active.Find(Key))
				{
					FRunData D = *Found;
					D.R1 = R;
					Next.Add(Key, D);
					Active.Remove(Key);
				}
				else
				{
					Next.Add(Key, FRunData{R, R});
				}
			}
			// flush active runs in sorted (s, e) order
			TArray<TPair<int64, FRunData>> Remaining;
			for (const TPair<int64, FRunData>& It : Active)
			{
				Remaining.Add(It);
			}
			Remaining.Sort([](const TPair<int64, FRunData>& A, const TPair<int64, FRunData>& B) { return A.Key < B.Key; });
			for (const TPair<int64, FRunData>& It : Remaining)
			{
				const int32 S = (int32)(It.Key >> 32);
				const int32 E = (int32)(uint32)(It.Key & 0xFFFFFFFFLL);
				Out.Add(FRectRun{S, It.Value.R0, E, It.Value.R1});
			}
			Active = MoveTemp(Next);
		}
		TArray<TPair<int64, FRunData>> Remaining;
		for (const TPair<int64, FRunData>& It : Active)
		{
			Remaining.Add(It);
		}
		Remaining.Sort([](const TPair<int64, FRunData>& A, const TPair<int64, FRunData>& B) { return A.Key < B.Key; });
		for (const TPair<int64, FRunData>& It : Remaining)
		{
			const int32 S = (int32)(It.Key >> 32);
			const int32 E = (int32)(uint32)(It.Key & 0xFFFFFFFFLL);
			Out.Add(FRectRun{S, It.Value.R0, E, It.Value.R1});
		}
		Out.Sort([](const FRectRun& A, const FRectRun& B)
		{
			if (A.R0 != B.R0) return A.R0 < B.R0;
			if (A.S != B.S) return A.S < B.S;
			if (A.R1 != B.R1) return A.R1 < B.R1;
			return A.E < B.E;
		});
		return Out;
	}

	// ------------------------------------------------------------------ FIndex

	void FIndex::Reset(double InCell)
	{
		Cell = InCell;
		Boxes.Reset();
		Items.Reset();
		Grid.Reset();
	}

	void FIndex::Add(int32 Item, const FBox& Box)
	{
		const int32 K = Items.Num();
		Items.Add(Item);
		Boxes.Add(Box);
		const int32 I0 = (int32)std::floor(Box.X0 / Cell);
		const int32 I1 = (int32)std::floor(Box.X1 / Cell);
		const int32 J0 = (int32)std::floor(Box.Z0 / Cell);
		const int32 J1 = (int32)std::floor(Box.Z1 / Cell);
		for (int32 I = I0; I <= I1; ++I)
		{
			for (int32 J = J0; J <= J1; ++J)
			{
				const int64 Key = ((int64)I << 32) ^ (int64)(uint32)J;
				Grid.FindOrAdd(Key).Add(K);
			}
		}
	}

	TArray<int32> FIndex::Near(const FBox& Query) const
	{
		TArray<int32> Out;
		TSet<int32> Seen;
		const int32 I0 = (int32)std::floor(Query.X0 / Cell);
		const int32 I1 = (int32)std::floor(Query.X1 / Cell);
		const int32 J0 = (int32)std::floor(Query.Z0 / Cell);
		const int32 J1 = (int32)std::floor(Query.Z1 / Cell);
		for (int32 I = I0; I <= I1; ++I)
		{
			for (int32 J = J0; J <= J1; ++J)
			{
				const int64 Key = ((int64)I << 32) ^ (int64)(uint32)J;
				const TArray<int32>* Bucket = Grid.Find(Key);
				if (!Bucket)
				{
					continue;
				}
				for (int32 K : *Bucket)
				{
					if (Seen.Contains(K))
					{
						continue;
					}
					Seen.Add(K);
					if (BoxesMeet(Boxes[K], Query))
					{
						Out.Add(Items[K]);
					}
				}
			}
		}
		return Out;
	}

	// ------------------------------------------------------------------ library.json + sidecars

	static double Num(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, double Default = 0.0)
	{
		if (Obj.IsValid())
		{
			double V = 0.0;
			if (Obj->TryGetNumberField(Field, V))
			{
				return V;
			}
		}
		return Default;
	}

	static int32 NumI(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, int32 Default = 0)
	{
		if (Obj.IsValid())
		{
			double V = 0.0;
			if (Obj->TryGetNumberField(Field, V))
			{
				return (int32)V;
			}
			int32 I = 0;
			if (Obj->TryGetNumberField(Field, I))
			{
				return I;
			}
		}
		return Default;
	}

	static FString Str(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, const FString& Default = FString())
	{
		if (Obj.IsValid())
		{
			FString V;
			if (Obj->TryGetStringField(Field, V))
			{
				return V;
			}
		}
		return Default;
	}

	static TArray<FVector2D> ReadPoly2(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field)
	{
		TArray<FVector2D> Out;
		const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
		if (Obj.IsValid() && Obj->TryGetArrayField(Field, Arr) && Arr)
		{
			for (const TSharedPtr<FJsonValue>& V : *Arr)
			{
				const TArray<TSharedPtr<FJsonValue>>* Pt = nullptr;
				if (V.IsValid() && V->TryGetArray(Pt) && Pt && Pt->Num() >= 2)
				{
					Out.Add(FVector2D((*Pt)[0]->AsNumber(), (*Pt)[1]->AsNumber()));
				}
			}
		}
		return Out;
	}

	static FSpec ParseSpec(const TSharedPtr<FJsonObject>& Sp)
	{
		FSpec S;
		S.Id = Str(Sp, TEXT("id"));
		S.Seed = NumI(Sp, TEXT("seed"));
		const TSharedPtr<FJsonObject>* Place = nullptr;
		if (Sp.IsValid() && Sp->TryGetObjectField(TEXT("placement"), Place) && Place && Place->IsValid())
		{
			S.PlX = Num(*Place, TEXT("x"));
			S.PlY = Num(*Place, TEXT("y"));
			S.PlRot = Num(*Place, TEXT("rot"));
		}
		S.Floors = NumI(Sp, TEXT("floors"));
		S.GroundH = Num(Sp, TEXT("ground_h"));
		S.FloorH = Num(Sp, TEXT("floor_h"));
		S.WallT = Num(Sp, TEXT("wall_t"));
		const TSharedPtr<FJsonObject>* Lot = nullptr;
		if (Sp.IsValid() && Sp->TryGetObjectField(TEXT("lot"), Lot) && Lot && Lot->IsValid())
		{
			S.LotW = Num(*Lot, TEXT("w"));
			S.LotD = Num(*Lot, TEXT("d"));
			S.Apron = Num(*Lot, TEXT("apron"));
			(*Lot)->TryGetBoolField(TEXT("lawn"), S.bLawn);
		}
		const TArray<TSharedPtr<FJsonValue>>* Fp = nullptr;
		if (Sp.IsValid() && Sp->TryGetArrayField(TEXT("footprint"), Fp) && Fp)
		{
			for (const TSharedPtr<FJsonValue>& V : *Fp)
			{
				const TArray<TSharedPtr<FJsonValue>>* Pt = nullptr;
				if (V.IsValid() && V->TryGetArray(Pt) && Pt && Pt->Num() >= 2)
				{
					S.Footprint.Add(FVector2D((*Pt)[0]->AsNumber(), (*Pt)[1]->AsNumber()));
				}
			}
		}
		const TArray<TSharedPtr<FJsonValue>>* Se = nullptr;
		if (Sp.IsValid() && Sp->TryGetArrayField(TEXT("street_edges"), Se) && Se)
		{
			for (const TSharedPtr<FJsonValue>& V : *Se)
			{
				S.StreetEdges.Add((int32)V->AsNumber());
			}
		}
		const TSharedPtr<FJsonObject>* Core = nullptr;
		if (Sp.IsValid() && Sp->TryGetObjectField(TEXT("core"), Core) && Core && Core->IsValid())
		{
			S.CoreX = Num(*Core, TEXT("x"));
			S.CoreY = Num(*Core, TEXT("y"));
			S.CoreW = Num(*Core, TEXT("w"));
			S.CoreD = Num(*Core, TEXT("d"));
		}
		const TSharedPtr<FJsonObject>* Roof = nullptr;
		if (Sp.IsValid() && Sp->TryGetObjectField(TEXT("roof"), Roof) && Roof && Roof->IsValid())
		{
			S.RoofKind = Str(*Roof, TEXT("kind"));
			S.ParapetH = Num(*Roof, TEXT("parapet_h"));
			S.RoofPitch = Num(*Roof, TEXT("pitch"));
			S.RoofTopExtra = S.ParapetH;
			const TSharedPtr<FJsonObject>* Pent = nullptr;
			if ((*Roof)->TryGetObjectField(TEXT("penthouse"), Pent) && Pent && Pent->IsValid())
			{
				double H = 0.0;
				if ((*Pent)->TryGetNumberField(TEXT("h"), H))
				{
					S.RoofTopExtra = H;
				}
			}
		}
		{
			const TSharedPtr<FJsonObject>* Style = nullptr;
			const TArray<TSharedPtr<FJsonValue>>* Clear = nullptr;
			if (Sp.IsValid() && Sp->TryGetObjectField(TEXT("style"), Style) && Style && Style->IsValid()
				&& (*Style)->TryGetArrayField(TEXT("edge_clear"), Clear) && Clear)
			{
				for (const TSharedPtr<FJsonValue>& V : *Clear)
				{
					S.EdgeClear.Add(V->AsNumber());
				}
			}
			if (Style && Style->IsValid())
			{
				S.Wall = Str(*Style, TEXT("wall"));
			}
		}
		S.Sector = Str(Sp, TEXT("sector"));
		S.Use = Str(Sp, TEXT("use"));
		S.Size = NumI(Sp, TEXT("size"));
		S.Shape = Str(Sp, TEXT("shape"));
		S.Corner = Str(Sp, TEXT("corner"));
		FString Prog;
		if (Sp.IsValid() && Sp->TryGetStringField(TEXT("program"), Prog))
		{
			S.Program = Prog;
			S.bHasProgram = true;
		}
		return S;
	}

	bool LoadLibrary(const FString& Path, FLibrary& Out, FString& OutError)
	{
		Out = FLibrary();
		Out.Dir = FPaths::GetPath(Path);
		FString Text;
		if (!FFileHelper::LoadFileToString(Text, *Path))
		{
			OutError = FString::Printf(TEXT("cannot read library %s"), *Path);
			return false;
		}
		TSharedPtr<FJsonObject> Root;
		const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
		if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
		{
			OutError = FString::Printf(TEXT("cannot parse library %s"), *Path);
			return false;
		}
		const TArray<TSharedPtr<FJsonValue>>* EntryArr = nullptr;
		if (!Root->TryGetArrayField(TEXT("entries"), EntryArr) || !EntryArr)
		{
			OutError = TEXT("library has no entries");
			return false;
		}
		for (const TSharedPtr<FJsonValue>& V : *EntryArr)
		{
			const TSharedPtr<FJsonObject> E = V.IsValid() ? V->AsObject() : nullptr;
			if (!E.IsValid())
			{
				continue;
			}
			FLibraryEntry Ent;
			Ent.Id = Str(E, TEXT("id"));
			Ent.Role = Str(E, TEXT("role"));
			Ent.Style = Str(E, TEXT("style"));
			Ent.Use = Str(E, TEXT("use"));
			Ent.Size = NumI(E, TEXT("size"));
			Ent.Shape = Str(E, TEXT("shape"));
			Ent.Roof = Str(E, TEXT("roof"));
			FString Prog;
			if (E->TryGetStringField(TEXT("program"), Prog))
			{
				Ent.Program = Prog;
				Ent.bHasProgram = true;
			}
			Ent.Floors = NumI(E, TEXT("floors"));
			Ent.Height = Num(E, TEXT("height"));
			const TSharedPtr<FJsonObject>* SpecObj = nullptr;
			if (E->TryGetObjectField(TEXT("spec"), SpecObj) && SpecObj && SpecObj->IsValid())
			{
				Ent.Spec = ParseSpec(*SpecObj);
			}
			const TArray<TSharedPtr<FJsonValue>>* FpArr = nullptr;
			if (E->TryGetArrayField(TEXT("footprint"), FpArr) && FpArr && FpArr->Num() >= 2)
			{
				Ent.FpW = (*FpArr)[0]->AsNumber();
				Ent.FpD = (*FpArr)[1]->AsNumber();
			}
			const TArray<TSharedPtr<FJsonValue>>* LotArr = nullptr;
			if (E->TryGetArrayField(TEXT("lot"), LotArr) && LotArr && LotArr->Num() >= 2)
			{
				Ent.LotW = (*LotArr)[0]->AsNumber();
				Ent.LotD = (*LotArr)[1]->AsNumber();
			}
			Out.ById.Add(Ent.Id, Out.Entries.Num());
			Out.Entries.Add(MoveTemp(Ent));
		}
		return Out.Entries.Num() > 0;
	}

	const FSidecar* FLibrary::GetSidecar(const FString& Id) const
	{
		if (TSharedPtr<FSidecar>* Found = Sidecars.Find(Id))
		{
			return Found->Get();
		}
		const FString Path = FPaths::Combine(Dir, Id + TEXT(".json"));
		FString Text;
		TSharedPtr<FSidecar> Sc = MakeShared<FSidecar>();
		if (FFileHelper::LoadFileToString(Text, *Path))
		{
			TSharedPtr<FJsonObject> Root;
			const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
			if (FJsonSerializer::Deserialize(Reader, Root) && Root.IsValid())
			{
				const TArray<TSharedPtr<FJsonValue>>* OpArr = nullptr;
				if (Root->TryGetArrayField(TEXT("openings"), OpArr) && OpArr)
				{
					for (const TSharedPtr<FJsonValue>& V : *OpArr)
					{
						const TSharedPtr<FJsonObject> O = V.IsValid() ? V->AsObject() : nullptr;
						if (!O.IsValid()) continue;
						FOpening Op;
						Op.Id = Str(O, TEXT("id"));
						Op.Kind = Str(O, TEXT("kind"));
						Op.Edge = NumI(O, TEXT("edge"));
						Op.Floor = NumI(O, TEXT("floor"));
						Op.U = Num(O, TEXT("u"));
						Op.Sill = Num(O, TEXT("sill"));
						Op.W = Num(O, TEXT("w"));
						Op.H = Num(O, TEXT("h"));
						Sc->Openings.Add(MoveTemp(Op));
					}
				}
				const TSharedPtr<FJsonObject>* RoomsObj = nullptr;
				if (Root->TryGetObjectField(TEXT("rooms"), RoomsObj) && RoomsObj && RoomsObj->IsValid())
				{
					const TArray<TSharedPtr<FJsonValue>>* DoorArr = nullptr;
					if ((*RoomsObj)->TryGetArrayField(TEXT("doors"), DoorArr) && DoorArr)
					{
						for (const TSharedPtr<FJsonValue>& V : *DoorArr)
						{
							const TSharedPtr<FJsonObject> D = V.IsValid() ? V->AsObject() : nullptr;
							if (!D.IsValid()) continue;
							FRoomDoor Rd;
							Rd.Axis = Str(D, TEXT("axis"));
							Rd.C = Num(D, TEXT("c"));
							Rd.U = Num(D, TEXT("u"));
							Rd.HoleW = Num(D, TEXT("hole_w"));
							Rd.HoleH = Num(D, TEXT("hole_h"));
							Rd.Floor = NumI(D, TEXT("floor"));
							Sc->Doors.Add(MoveTemp(Rd));
						}
					}
					const TArray<TSharedPtr<FJsonValue>>* RoomArr = nullptr;
					if ((*RoomsObj)->TryGetArrayField(TEXT("rooms"), RoomArr) && RoomArr)
					{
						for (const TSharedPtr<FJsonValue>& V : *RoomArr)
						{
							const TSharedPtr<FJsonObject> R = V.IsValid() ? V->AsObject() : nullptr;
							if (!R.IsValid()) continue;
							FRoomRec Rr;
							Rr.Id = Str(R, TEXT("id"));
							Rr.Kind = Str(R, TEXT("kind"));
							Rr.Floor = NumI(R, TEXT("floor"));
							const TArray<TSharedPtr<FJsonValue>>* Rects = nullptr;
							if (R->TryGetArrayField(TEXT("rects"), Rects) && Rects)
							{
								for (const TSharedPtr<FJsonValue>& Rv : *Rects)
								{
									const TArray<TSharedPtr<FJsonValue>>* Q = nullptr;
									if (Rv.IsValid() && Rv->TryGetArray(Q) && Q && Q->Num() >= 4)
									{
										FRectD Rect;
										Rect.X0 = (*Q)[0]->AsNumber();
										Rect.Y0 = (*Q)[1]->AsNumber();
										Rect.X1 = (*Q)[2]->AsNumber();
										Rect.Y1 = (*Q)[3]->AsNumber();
										Rr.Rects.Add(Rect);
									}
								}
							}
							Sc->Rooms.Add(MoveTemp(Rr));
						}
					}
				}
			}
		}
		Sidecars.Add(Id, Sc);
		return Sc.Get();
	}

	// ------------------------------------------------------------------ spec helpers / fronts / templates

	double SpecHeight(const FSpec& S)
	{
		return S.GroundH + (S.Floors - 1) * S.FloorH;
	}

	double SpecTopHeight(const FSpec& S)
	{
		if (S.RoofKind == TEXT("hip"))
		{
			double MinX = 0.0, MaxX = 0.0, MinY = 0.0, MaxY = 0.0;
			if (S.Footprint.Num() > 0)
			{
				MinX = MaxX = S.Footprint[0].X;
				MinY = MaxY = S.Footprint[0].Y;
				for (const FVector2D& P : S.Footprint)
				{
					MinX = FMath::Min(MinX, P.X);
					MaxX = FMath::Max(MaxX, P.X);
					MinY = FMath::Min(MinY, P.Y);
					MaxY = FMath::Max(MaxY, P.Y);
				}
			}
			const double Run = FMath::Min(MaxX - MinX, MaxY - MinY) / 2.0;
			return SpecHeight(S) + std::tan(Radians(S.RoofPitch)) * Run;
		}
		return SpecHeight(S) + S.RoofTopExtra;
	}

	double FloorBase(const FSpec& S, int32 Floor)
	{
		return Floor == 0 ? 0.0 : S.GroundH + (Floor - 1) * S.FloorH;
	}

	FVector2D WorldPoint(const FSpec& S, double X, double Y)
	{
		const double C = std::cos(Radians(S.PlRot));
		const double Sn = std::sin(Radians(S.PlRot));
		return FVector2D(S.PlX + X * C - Y * Sn, S.PlY + X * Sn + Y * C);
	}

	FVector StreetPoint(const FSpec& S, double X, double Y, double Z)
	{
		const FVector2D B = WorldPoint(S, X, Y);
		return FVector(R2(B.X), R2(Z + 0.42), R2(-B.Y));
	}

	FVector2D StreetDir(const FSpec& S, double Nx, double Ny)
	{
		const double A = Radians(S.PlRot);
		const double C = std::cos(A);
		const double Sn = std::sin(A);
		return FVector2D(R2(Nx * C - Ny * Sn), R2(-(Nx * Sn + Ny * C)));
	}

	/** P293: the sign blanks of a civic or business building: the port of civic.plan()'s `signs` and of
	 *  spec.program_blanks (tools/P242_City_WaveFour/buildings). False when the building has no program, no street edge or no door. */
	bool ProgramSignBlanks(const FSpec& S, const TArray<FOpening>& Openings, TArray<FMACitySignBlank>& Out)
	{
		static const TCHAR* const Programs[] = {TEXT("hospital"), TEXT("school"), TEXT("police"), TEXT("military"),
			TEXT("supermarket"), TEXT("pizza"), TEXT("burger"), TEXT("convenience")};
		bool bKnown = false;
		for (const TCHAR* P : Programs)
		{
			bKnown = bKnown || (S.bHasProgram && S.Program == P);
		}
		if (!bKnown || S.StreetEdges.Num() == 0)
		{
			return false;
		}
		const int32 E = S.StreetEdges[0];
		const TArray<FEdge> Edges = EdgesOf(S.Footprint);
		if (E < 0 || E >= Edges.Num())
		{
			return false;
		}
		struct FCvOp
		{
			double U0 = 0.0, U1 = 0.0, Z0 = 0.0, Z1 = 0.0;
			FString Kind;
		};
		const FVector2D A = Edges[E].A;
		const FVector2D B = Edges[E].B;
		const double L = Dist(A, B);
		const FVector2D T((B.X - A.X) / L, (B.Y - A.Y) / L);
		const FVector2D N(T.Y, -T.X);
		const double Clear = (E < S.EdgeClear.Num()) ? S.EdgeClear[E] : 2.5;
		const double Gh = S.GroundH;
		TArray<FCvOp> Ops, Upper;
		for (const FOpening& O : Openings)
		{
			if (O.Edge != E)
			{
				continue;
			}
			FCvOp Op;
			Op.Z0 = FloorBase(S, O.Floor) + O.Sill;
			Op.Z1 = Op.Z0 + O.H;
			Op.U0 = O.U;
			Op.U1 = O.U + O.W;
			Op.Kind = O.Kind;
			(O.Floor == 0 ? Ops : Upper).Add(Op);
		}
		Ops.StableSort([](const FCvOp& X, const FCvOp& Y) { return X.U0 < Y.U0; });
		Upper.StableSort([](const FCvOp& X, const FCvOp& Y) { return X.U0 < Y.U0; });
		const FCvOp* Door = nullptr;
		for (const FCvOp& O : Ops)
		{
			if (O.Kind == TEXT("door") && O.Z0 < 0.1 && (!Door || O.U1 - O.U0 > Door->U1 - Door->U0))
			{
				Door = &O;
			}
		}
		if (!Door)
		{
			for (const FCvOp& O : Ops)
			{
				if ((O.Kind == TEXT("shopfront") || O.Kind == TEXT("garage")) && O.Z0 < 0.1
					&& (!Door || O.U1 - O.U0 > Door->U1 - Door->U0))
				{
					Door = &O;
				}
			}
		}
		if (!Door)
		{
			return false;
		}
		const double Uc = (Door->U0 + Door->U1) / 2.0;
		const double Wd = Door->U1 - Door->U0;
		const bool bHip = S.RoofKind == TEXT("hip");
		const double Top = FloorBase(S, S.Floors) + (bHip ? 0.07 : FMath::Max(0.35, S.ParapetH != 0.0 ? S.ParapetH : 0.9));
		const double Lo = 0.35, Hi = L - 0.35;
		struct FCvSign
		{
			FString Kind, Mount, Shape;
			double W = 0.0, H = 0.0;
			double At[3] = {0.0, 0.0, 0.0};
			double Nrm[2] = {0.0, 0.0};
		};
		TArray<FCvSign> Signs;
		auto Round3 = [](double V) { return RoundDec(V, 3) + 0.0; };
		auto Clamp = [](double U0, double U1, double A0, double A1, double& Ou0, double& Ou1)
		{
			const double W = U1 - U0;
			if (W > A1 - A0) { Ou0 = A0; Ou1 = A1; }
			else if (U0 < A0) { Ou0 = A0; Ou1 = A0 + W; }
			else if (U1 > A1) { Ou0 = A1 - W; Ou1 = A1; }
			else { Ou0 = U0; Ou1 = U1; }
		};
		auto MakeSign = [&](const TCHAR* Kind, const TCHAR* Mount, const TCHAR* Shape, double U0, double U1, double Z0,
			double Z1, double O, double Depth)
		{
			const double Mid = (U0 + U1) / 2.0;
			FCvSign Sg;
			Sg.Kind = Kind;
			Sg.Mount = Mount;
			Sg.Shape = Shape;
			Sg.W = Round3(U1 - U0);
			Sg.H = Round3(Z1 - Z0);
			Sg.At[0] = Round3(A.X + T.X * Mid + N.X * (O + Depth));
			Sg.At[1] = Round3(A.Y + T.Y * Mid + N.Y * (O + Depth));
			Sg.At[2] = Round3(Z0);
			Sg.Nrm[0] = RoundDec(N.X, 4) + 0.0;
			Sg.Nrm[1] = RoundDec(N.Y, 4) + 0.0;
			Signs.Add(Sg);
		};
		bool bVest = false;
		double VestZ = 0.0;
		auto Vestibule = [&]()
		{
			VestZ = Round3(FMath::Min(FMath::Max(Door->Z1 + 0.3, 3.1), Gh - 0.5));
			bVest = true;
		};
		auto Fascia = [&](double Width, double H, const TCHAR* Kind)
		{
			double U0, U1;
			Clamp(Uc - Width / 2.0, Uc + Width / 2.0, Lo, Hi, U0, U1);
			double Head = -1.0e30, Sill = 1.0e30;
			bool bHead = false, bSill = false;
			for (const FCvOp& O : Ops)
			{
				if (O.U1 > U0 && O.U0 < U1) { Head = FMath::Max(Head, O.Z1); bHead = true; }
			}
			for (const FCvOp& O : Upper)
			{
				if (O.U1 > U0 && O.U0 < U1) { Sill = FMath::Min(Sill, O.Z0); bSill = true; }
			}
			if (!bHead) Head = Door->Z1;
			if (!bSill) Sill = Gh + 0.9;
			if (bVest) Head = FMath::Max(Head, VestZ + 0.3);
			const double Z1 = FMath::Min(Gh + 0.4, Sill - 0.12);
			double Z0 = FMath::Max(Head + 0.1, Z1 - H);
			if (Z1 - Z0 < 0.45) Z0 = Z1 - 0.45;
			MakeSign(Kind, TEXT("wall"), TEXT("rect"), U0, U1, Z0, Z1, 0.05, 0.12);
		};
		auto Canopy = [&](double Width, double Depth, double FasciaH)
		{
			Depth = FMath::Max(1.2, FMath::Min(Depth, Clear - 0.5));
			double U0, U1;
			Clamp(Uc - Width / 2.0, Uc + Width / 2.0, Lo, Hi, U0, U1);
			double Under = FMath::Max(Door->Z1 + 0.15, 2.7);
			Under = FMath::Min(Under, Gh - 0.3);
			MakeSign(TEXT("canopy"), TEXT("canopy"), TEXT("rect"), U0 + 0.35, U1 - 0.35, Under + 0.08,
				Under + FasciaH - 0.08, Depth, 0.1);
		};
		auto RoofSign = [&](const TCHAR* Kind, const TCHAR* Shape, double W, double H, double Lift) -> bool
		{
			if (bHip)
			{
				return false;
			}
			double U0, U1;
			Clamp(Uc - W / 2.0, Uc + W / 2.0, Lo + 0.4, Hi - 0.4, U0, U1);
			MakeSign(Kind, TEXT("roof"), Shape, U0, U1, Top + Lift, Top + Lift + H, -S.WallT / 2.0, 0.12);
			return true;
		};
		auto Pylon = [&](double W, double H, double Z0, bool bLeft)
		{
			if (FMath::Abs(N.X) > 1e-6 || N.Y > -0.999)
			{
				return;
			}
			const double X = bLeft ? FMath::Max(0.9, FMath::Min(1.4, S.LotW * 0.07)) : S.LotW - 1.2;
			const double Y = 0.30 + 0.65;
			FCvSign Sg;
			Sg.Kind = TEXT("pylon");
			Sg.Mount = TEXT("pole");
			Sg.Shape = TEXT("rect");
			Sg.W = W;
			Sg.H = H;
			Sg.At[0] = Round3(X);
			Sg.At[1] = Round3(Y);
			Sg.At[2] = Z0;
			Sg.Nrm[0] = RoundDec(N.X, 4) + 0.0;
			Sg.Nrm[1] = RoundDec(N.Y, 4) + 0.0;
			Signs.Add(Sg);
		};
		const FString& Prog = S.Program;
		if (Prog == TEXT("hospital"))
		{
			Canopy(FMath::Max(7.0, Wd + 4.2), 3.4, 0.55);
			Vestibule();
			RoofSign(TEXT("cross"), TEXT("cross"), 2.6, 2.6, 0.9);
		}
		else if (Prog == TEXT("military"))
		{
			const double GateW = 4.6;
			const double XDoor = A.X + T.X * Uc;
			const double Gx = FMath::Max(GateW / 2.0 + 1.2, FMath::Min(S.LotW - GateW / 2.0 - 3.3, XDoor));
			const double Fy = 1.0;
			FCvSign Sg;
			Sg.Kind = TEXT("gate");
			Sg.Mount = TEXT("pole");
			Sg.Shape = TEXT("rect");
			Sg.W = Round3(GateW);
			Sg.H = 0.64;
			Sg.At[0] = Round3(Gx);
			Sg.At[1] = Round3(Fy - 0.304);
			Sg.At[2] = Round3(-0.30 + 2.98);
			Sg.Nrm[0] = 0.0;
			Sg.Nrm[1] = -1.0;
			Signs.Add(Sg);
		}
		else if (Prog == TEXT("school"))
		{
			Canopy(Wd + 2.6, 2.4, 0.5);
			if (!RoofSign(TEXT("clock"), TEXT("disc"), 1.5, 1.5, 1.0))
			{
				Fascia(3.6, 0.6, TEXT("clock"));
			}
		}
		else if (Prog == TEXT("police"))
		{
			Canopy(Wd + 1.8, 2.0, 0.5);
			Fascia(FMath::Min(6.2, FMath::Max(4.6, Wd + 3.6)), 0.8, TEXT("station"));
		}
		else if (Prog == TEXT("supermarket"))
		{
			Vestibule();
			Fascia(FMath::Min(10.0, FMath::Max(6.0, Wd + 4.0)), 1.1, TEXT("fascia"));
			Pylon(1.5, 2.2, 5.0, true);
		}
		else if (Prog == TEXT("pizza"))
		{
			Fascia(FMath::Min(5.6, FMath::Max(4.2, Wd + 2.4)), 0.8, TEXT("fascia"));
			RoofSign(TEXT("pizza"), TEXT("disc"), 1.8, 1.8, 0.9);
		}
		else if (Prog == TEXT("burger"))
		{
			Fascia(FMath::Min(6.4, FMath::Max(4.8, Wd + 3.0)), 0.9, TEXT("fascia"));
			Pylon(1.7, 2.6, 4.6, false);
		}
		else if (Prog == TEXT("convenience"))
		{
			Fascia(FMath::Min(6.0, FMath::Max(4.4, Wd + 2.6)), 0.8, TEXT("fascia"));
			Pylon(1.3, 1.9, 4.0, true);
		}
		for (const FCvSign& Sg : Signs)
		{
			FMACitySignBlank Blank;
			Blank.Id = Sg.Kind;
			Blank.Kind = Sg.Kind;
			Blank.Shape = Sg.Shape;
			Blank.Mount = Sg.Mount;
			Blank.WidthM = R2(Sg.W);
			Blank.HeightM = R2(Sg.H);
			Blank.AtM = StreetPoint(S, Sg.At[0], Sg.At[1], Sg.At[2]);
			Blank.Normal = StreetDir(S, Sg.Nrm[0], Sg.Nrm[1]);
			Blank.bFront = true;
			Blank.Over = Prog;
			Out.Add(Blank);
		}
		return Out.Num() > 0;
	}

	FFrFronts StreetFronts(const FSpec& S, const TArray<FOpening>& Openings)
	{
		FFrFronts Out;
		const TArray<FEdge> Edges = EdgesOf(S.Footprint);
		const bool bShop = S.Use != TEXT("residential");
		const double ZSign = S.Floors > 1 ? FloorBase(S, 1) - 0.39 : S.GroundH - 0.55;
		for (const FOpening& O : Openings)
		{
			if (O.Floor != 0 || !S.StreetEdges.Contains(O.Edge))
			{
				continue;
			}
			const bool bDoorKind = O.Kind == TEXT("door") || O.Kind == TEXT("shopfront");
			if (!bDoorKind && O.Kind != TEXT("garage"))
			{
				continue;
			}
			if (O.Edge < 0 || O.Edge >= Edges.Num())
			{
				continue;
			}
			const FEdge& E = Edges[O.Edge];
			const double Length = Dist(E.A, E.B);
			const double Dx = (E.B.X - E.A.X) / Length;
			const double Dy = (E.B.Y - E.A.Y) / Length;
			const FVector2D N = Outward(E.A, E.B);
			const double U = O.U + O.W / 2.0;
			const double Px = E.A.X + Dx * U;
			const double Py = E.A.Y + Dy * U;
			FMACityDoor Entry;
			Entry.Id = O.Id;
			Entry.Kind = O.Kind;
			Entry.Edge = O.Edge;
			Entry.WidthM = R2(O.W);
			Entry.HeightM = R2(O.H);
			const FVector At = StreetPoint(S, Px, Py, 0.0);
			Entry.AtM = At;
			Entry.Normal = StreetDir(S, N.X, N.Y);
			Entry.bFront = S.StreetEdges.Num() > 0 && O.Edge == S.StreetEdges[0];
			if (bDoorKind || O.Kind == TEXT("garage"))
			{
				// Garages join Doors so exterior keep-out (trees, poles) covers them too.
				Out.Doors.Add(Entry);
			}
			if (O.Kind == TEXT("shopfront"))
			{
				Out.Shopfronts.Add(Entry);
			}
			if (bShop && O.W >= 1.2 && ZSign > O.H + 0.25)
			{
				FMACitySignBlank Blank;
				Blank.Id = O.Id;
				Blank.WidthM = R2(FMath::Min(O.W + 0.3, 4.6));
				Blank.HeightM = 0.5;
				Blank.AtM = StreetPoint(S, Px + N.X * 0.06, Py + N.Y * 0.06, ZSign);
				Blank.Normal = Entry.Normal;
				Blank.bFront = Entry.bFront;
				Blank.Over = O.Kind;
				Out.SignBlanks.Add(Blank);
			}
		}
		if (S.bHasProgram && !S.Program.IsEmpty())
		{
			TArray<FMACitySignBlank> Program;
			if (ProgramSignBlanks(S, Openings, Program))
			{
				Out.SignBlanks = Program;
			}
		}
		return Out;
	}

	FTemplates BuildTemplates(const FSpec& S, const FSidecar& Sidecar)
	{
		FTemplates T;
		const TArray<FEdge> Edges = EdgesOf(S.Footprint);
		const double WallT = S.WallT;
		for (const FOpening& O : Sidecar.Openings)
		{
			if (O.Floor != 0 || O.Kind != TEXT("window"))
			{
				continue;
			}
			const FEdge& E = Edges[O.Edge];
			const double Length = Dist(E.A, E.B);
			const double Dx = (E.B.X - E.A.X) / Length;
			const double Dy = (E.B.Y - E.A.Y) / Length;
			const FVector2D N = Outward(E.A, E.B);
			const double U = O.U + O.W / 2.0;
			FWindowSlot W;
			W.C = FVector2D(E.A.X + Dx * U - N.X * WallT / 2.0, E.A.Y + Dy * U - N.Y * WallT / 2.0);
			W.N = N;
			W.Z = O.Sill + O.H / 2.0;
			W.W = FMath::Max(0.2, O.W - 0.06);
			W.H = FMath::Max(0.2, O.H - 0.06);
			T.Windows.Add(W);
		}
		for (const FOpening& O : Sidecar.Openings)
		{
			if (O.Floor != 0 || (O.Kind != TEXT("door") && O.Kind != TEXT("shopfront")) || S.StreetEdges.Contains(O.Edge))
			{
				continue;
			}
			const FEdge& E = Edges[O.Edge];
			const double Length = Dist(E.A, E.B);
			const double Dx = (E.B.X - E.A.X) / Length;
			const double Dy = (E.B.Y - E.A.Y) / Length;
			const FVector2D N = Outward(E.A, E.B);
			const double U = O.U + O.W / 2.0;
			FSideSlot Sid;
			Sid.C = FVector2D(E.A.X + Dx * U - N.X * WallT / 2.0, E.A.Y + Dy * U - N.Y * WallT / 2.0);
			Sid.Along = FVector2D(Dx, Dy);
			Sid.W = O.W - 2.0 * 0.07;
			Sid.H = O.H - 0.02;
			T.Side.Add(Sid);
		}
		for (const FRoomDoor& D : Sidecar.Doors)
		{
			if (D.Floor != 0)
			{
				continue;
			}
			FInnerSlot In;
			if (D.Axis == TEXT("x"))
			{
				In.C = FVector2D(D.C, D.U);
				In.Along = FVector2D(0.0, 1.0);
			}
			else
			{
				In.C = FVector2D(D.U, D.C);
				In.Along = FVector2D(1.0, 0.0);
			}
			In.W = D.HoleW - 2.0 * 0.05;
			In.H = D.HoleH - 0.05;
			T.Inner.Add(In);
		}
		for (const FRoomRec& R : Sidecar.Rooms)
		{
			if (R.Floor != 0 || R.Rects.Num() == 0)
			{
				continue;
			}
			if (R.Kind != TEXT("storage") && R.Kind != TEXT("back_room") && R.Kind != TEXT("hall") && R.Kind != TEXT("corridor"))
			{
				continue;
			}
			int32 Best = -1;
			double BestA = -1.0;
			for (int32 I = 0; I < R.Rects.Num(); ++I)
			{
				const FRectD& Q = R.Rects[I];
				const double A = (Q.X1 - Q.X0) * (Q.Y1 - Q.Y0);
				if (A > BestA)
				{
					BestA = A;
					Best = I;
				}
			}
			if (Best < 0)
			{
				continue;
			}
			const FRectD& Rect = R.Rects[Best];
			if ((Rect.X1 - Rect.X0) < 1.6 || (Rect.Y1 - Rect.Y0) < 1.6)
			{
				continue;
			}
			FRoomSlot Room;
			Room.Id = R.Id;
			Room.Kind = R.Kind;
			Room.X0 = Rect.X0;
			Room.Y0 = Rect.Y0;
			Room.X1 = Rect.X1;
			Room.Y1 = Rect.Y1;
			T.Rooms.Add(Room);
		}
		return T;
	}

	void FillWorldSlots(const FSpec& S, const TArray<FMACityDoor>& Doors,
		const FTemplates& Tpl, TArray<FMACityPhysicsDoor>& OutDoors, TArray<FMACityPhysicsWindow>& OutWindows)
	{
		const double T = S.WallT;
		for (const FMACityDoor& D : Doors)
		{
			const FVector2D N = D.Normal;
			FMACityPhysicsDoor Out;
			Out.Kind = TEXT("front");
			Out.AtM = FVector(R2(D.AtM.X - N.X * T / 2.0), D.AtM.Y, R2(D.AtM.Z - N.Y * T / 2.0));
			Out.Tan = FVector2D(R2(N.Y), R2(-N.X));
			Out.WidthM = R2(D.WidthM - 2.0 * 0.07);
			Out.HeightM = R2(D.HeightM - 0.02);
			Out.bFront = D.bFront;
			OutDoors.Add(Out);
		}
		for (const FSideSlot& D : Tpl.Side)
		{
			FMACityPhysicsDoor Out;
			Out.Kind = TEXT("side");
			Out.AtM = StreetPoint(S, D.C.X, D.C.Y, 0.0);
			Out.Tan = StreetDir(S, D.Along.X, D.Along.Y);
			Out.WidthM = R2(D.W);
			Out.HeightM = R2(D.H);
			Out.bFront = false;
			OutDoors.Add(Out);
		}
		for (const FInnerSlot& D : Tpl.Inner)
		{
			FMACityPhysicsDoor Out;
			Out.Kind = TEXT("inner");
			Out.AtM = StreetPoint(S, D.C.X, D.C.Y, 0.0);
			Out.Tan = StreetDir(S, D.Along.X, D.Along.Y);
			Out.WidthM = R2(D.W);
			Out.HeightM = R2(D.H);
			Out.bFront = false;
			OutDoors.Add(Out);
		}
		for (const FWindowSlot& W : Tpl.Windows)
		{
			FMACityPhysicsWindow Out;
			Out.AtM = StreetPoint(S, W.C.X, W.C.Y, W.Z);
			Out.Normal = StreetDir(S, W.N.X, W.N.Y);
			Out.WidthM = R2(W.W);
			Out.HeightM = R2(W.H);
			OutWindows.Add(Out);
		}
	}
}

// ====================================================================== public API

namespace
{
	FString ResolveDefault(const FString& InPath)
	{
		FString Path = InPath;
		if (FPaths::IsRelative(Path))
		{
			Path = FPaths::ConvertRelativePathToFull(Path);
		}
		FPaths::NormalizeFilename(Path);
		return Path;
	}
}

namespace MACityGen
{
	const TCHAR* DefaultRulesPath()
	{
		return TEXT("tools/P242_City_WaveFour/world/world_rules.json");
	}

	const TCHAR* DefaultLibraryPath()
	{
		return TEXT("models/library/library.json");
	}

	bool Generate(int32 Seed, const FString& RulesPath, const FString& LibraryPath,
		FMACityLayout& OutLayout, FString& OutError)
	{
		using namespace MACityGenDetail;
		const FString Repo = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("../")));
		FString Rules = RulesPath.IsEmpty() ? FPaths::Combine(Repo, DefaultRulesPath()) : ResolveDefault(RulesPath);
		FString LibPath = LibraryPath.IsEmpty() ? FPaths::Combine(Repo, DefaultLibraryPath()) : ResolveDefault(LibraryPath);
		if (!FPaths::FileExists(Rules) && FPaths::IsRelative(RulesPath))
		{
			Rules = ResolveDefault(RulesPath);
		}
		FMAWorldRollResult World;
		FString Error;
		if (!MAWorldRoll::RollWorld(Seed, Rules, World, Error))
		{
			OutError = Error;
			return false;
		}
		FLibrary Library;
		if (!LoadLibrary(LibPath, Library, Error))
		{
			OutError = Error;
			return false;
		}
		FRollCity City(World, Seed, Library);
		if (!City.Build(OutLayout, OutError))
		{
			return false;
		}
		OutLayout.Seed = Seed;
		OutLayout.bLibraryMode = true;
		OutLayout.GeneratedBy = TEXT("MACityGen");
		OutLayout.Generator = TEXT("MACityGen");
		MACityCoastGen::Build(OutLayout);
		return true;
	}

	bool WriteLayoutJson(const FMACityLayout& Layout, const FString& Path)
	{
		return FFileHelper::SaveStringToFile(LayoutToJson(Layout), *Path, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	}
}
