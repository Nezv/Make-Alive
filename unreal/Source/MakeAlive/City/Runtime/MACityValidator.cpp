#include "City/Runtime/MACityValidator.h"

#include "City/Generate/MACityLayout.h"
#include "City/Generate/MACityTerrain.h"
#include "City/Generate/MACityWater.h"
#include "City/Runtime/MACityLooted.h"

#include <cmath>
#include <limits>

namespace
{
	constexpr int32 kMaxSamplesPerRule = 3;

	/** Signed integer pair hash matching MACityPropGen. */
	static FORCEINLINE int64 CellKey(int32 Ix, int32 Iz)
	{
		return (static_cast<int64>(Ix) << 32) ^ static_cast<int64>(static_cast<uint32>(Iz));
	}

	/** Ordered pair deduplication key for indices A != B (0 <= A, B). */
	static FORCEINLINE uint64 PairKey(int32 A, int32 B)
	{
		const uint32 Lo = static_cast<uint32>(A < B ? A : B);
		const uint32 Hi = static_cast<uint32>(A < B ? B : A);
		return (static_cast<uint64>(Lo) << 32) | static_cast<uint64>(Hi);
	}

	struct FGrid2D
	{
		double CellSize = 10.0;
		TMap<int64, TArray<int32>> Cells;

		explicit FGrid2D(double InCellSize) : CellSize(FMath::Max(InCellSize, 1.0)) {}

		void AddPoint(const FVector2D& P, int32 Id)
		{
			const int32 Ix = FMath::FloorToInt(P.X / CellSize);
			const int32 Iz = FMath::FloorToInt(P.Y / CellSize);
			Cells.FindOrAdd(CellKey(Ix, Iz)).Add(Id);
		}

		void AddBox(const FVector2D& MinP, const FVector2D& MaxP, int32 Id)
		{
			const int32 X0 = FMath::FloorToInt(MinP.X / CellSize);
			const int32 X1 = FMath::FloorToInt(MaxP.X / CellSize);
			const int32 Z0 = FMath::FloorToInt(MinP.Y / CellSize);
			const int32 Z1 = FMath::FloorToInt(MaxP.Y / CellSize);
			for (int32 Ix = X0; Ix <= X1; ++Ix)
			{
				for (int32 Iz = Z0; Iz <= Z1; ++Iz)
				{
					Cells.FindOrAdd(CellKey(Ix, Iz)).Add(Id);
				}
			}
		}

		template <typename Fn>
		void QueryBox(const FVector2D& MinP, const FVector2D& MaxP, Fn&& Visitor) const
		{
			const int32 X0 = FMath::FloorToInt(MinP.X / CellSize);
			const int32 X1 = FMath::FloorToInt(MaxP.X / CellSize);
			const int32 Z0 = FMath::FloorToInt(MinP.Y / CellSize);
			const int32 Z1 = FMath::FloorToInt(MaxP.Y / CellSize);
			for (int32 Ix = X0; Ix <= X1; ++Ix)
			{
				for (int32 Iz = Z0; Iz <= Z1; ++Iz)
				{
					if (const TArray<int32>* Bucket = Cells.Find(CellKey(Ix, Iz)))
					{
						for (int32 Id : *Bucket)
						{
							Visitor(Id);
						}
					}
				}
			}
		}
	};

	struct FBox2
	{
		FVector2D Min = FVector2D::ZeroVector;
		FVector2D Max = FVector2D::ZeroVector;
	};

	FBox2 BoundsOf(const TArray<FVector2D>& Poly)
	{
		FBox2 B;
		if (Poly.Num() == 0)
		{
			return B;
		}
		B.Min = Poly[0];
		B.Max = Poly[0];
		for (int32 I = 1; I < Poly.Num(); ++I)
		{
			B.Min.X = FMath::Min(B.Min.X, Poly[I].X);
			B.Min.Y = FMath::Min(B.Min.Y, Poly[I].Y);
			B.Max.X = FMath::Max(B.Max.X, Poly[I].X);
			B.Max.Y = FMath::Max(B.Max.Y, Poly[I].Y);
		}
		return B;
	}

	FORCEINLINE bool BoxesOverlap(const FBox2& A, const FBox2& B, double Pad = 0.0)
	{
		return A.Max.X + Pad >= B.Min.X && B.Max.X + Pad >= A.Min.X
			&& A.Max.Y + Pad >= B.Min.Y && B.Max.Y + Pad >= A.Min.Y;
	}

	FORCEINLINE double Cross2D(const FVector2D& A, const FVector2D& B)
	{
		return A.X * B.Y - A.Y * B.X;
	}

	double PointSegDist(const FVector2D& P, const FVector2D& A, const FVector2D& B, double* OutT = nullptr)
	{
		const FVector2D AB = B - A;
		const double LenSq = AB.SizeSquared();
		double T = 0.0;
		if (LenSq > 1e-12)
		{
			T = FMath::Clamp(FVector2D::DotProduct(P - A, AB) / LenSq, 0.0, 1.0);
		}
		if (OutT)
		{
			*OutT = T;
		}
		return (P - (A + AB * T)).Size();
	}

	bool PointInPoly(const FVector2D& P, const TArray<FVector2D>& Poly)
	{
		const int32 N = Poly.Num();
		if (N < 3)
		{
			return false;
		}
		bool bInside = false;
		for (int32 I = 0, J = N - 1; I < N; J = I++)
		{
			const FVector2D& A = Poly[I];
			const FVector2D& B = Poly[J];
			const bool bCross = (A.Y > P.Y) != (B.Y > P.Y);
			if (bCross)
			{
				const double XInt = A.X + (P.Y - A.Y) * (B.X - A.X) / (B.Y - A.Y);
				if (P.X < XInt)
				{
					bInside = !bInside;
				}
			}
		}
		return bInside;
	}

	bool SegmentsIntersect(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FVector2D& D)
	{
		const FVector2D R = B - A;
		const FVector2D S = D - C;
		const double Denom = Cross2D(R, S);
		if (std::fabs(Denom) <= 1e-12)
		{
			return false;
		}
		const FVector2D CA = C - A;
		const double T = Cross2D(CA, S) / Denom;
		const double U = Cross2D(CA, R) / Denom;
		return T >= 0.0 && T <= 1.0 && U >= 0.0 && U <= 1.0;
	}

	double PolyPolyDist(const TArray<FVector2D>& A, const TArray<FVector2D>& B)
	{
		const int32 NA = A.Num();
		const int32 NB = B.Num();
		if (NA < 3 || NB < 3)
		{
			return std::numeric_limits<double>::max();
		}
		for (int32 I = 0; I < NA; ++I)
		{
			if (PointInPoly(A[I], B))
			{
				return 0.0;
			}
		}
		for (int32 J = 0; J < NB; ++J)
		{
			if (PointInPoly(B[J], A))
			{
				return 0.0;
			}
		}
		double MinDist = std::numeric_limits<double>::max();
		for (int32 I = 0; I < NA; ++I)
		{
			const FVector2D& A0 = A[I];
			const FVector2D& A1 = A[(I + 1) % NA];
			for (int32 J = 0; J < NB; ++J)
			{
				const FVector2D& B0 = B[J];
				const FVector2D& B1 = B[(J + 1) % NB];
				if (SegmentsIntersect(A0, A1, B0, B1))
				{
					return 0.0;
				}
				MinDist = FMath::Min(MinDist, PointSegDist(A0, B0, B1));
				MinDist = FMath::Min(MinDist, PointSegDist(B0, A0, A1));
			}
		}
		return MinDist;
	}

	/** Separating Axis Theorem overlap check for convex 2D limit boxes.
	 *  Tolerance mirrors Fits() (MACityGen.cpp Overlaps with 0.02 shrink per box => 0.04 total, 0.05 with slack). */
	bool ConvexPolysOverlap(const TArray<FVector2D>& A, const TArray<FVector2D>& B, double ToleranceM)
	{
		auto HasSeparatingAxis = [&](const TArray<FVector2D>& Src, const TArray<FVector2D>& Other) -> bool
		{
			const int32 N = Src.Num();
			for (int32 I = 0; I < N; ++I)
			{
				const FVector2D Edge = Src[(I + 1) % N] - Src[I];
				const double Len = Edge.Size();
				if (Len <= 1e-9)
				{
					continue;
				}
				const FVector2D Axis(-Edge.Y / Len, Edge.X / Len);
				double MinA = std::numeric_limits<double>::max();
				double MaxA = -std::numeric_limits<double>::max();
				for (const FVector2D& P : Src)
				{
					const double Proj = FVector2D::DotProduct(P, Axis);
					MinA = FMath::Min(MinA, Proj);
					MaxA = FMath::Max(MaxA, Proj);
				}
				double MinB = std::numeric_limits<double>::max();
				double MaxB = -std::numeric_limits<double>::max();
				for (const FVector2D& P : Other)
				{
					const double Proj = FVector2D::DotProduct(P, Axis);
					MinB = FMath::Min(MinB, Proj);
					MaxB = FMath::Max(MaxB, Proj);
				}
				if (MaxA - MinB <= ToleranceM || MaxB - MinA <= ToleranceM)
				{
					return true;
				}
			}
			return false;
		};
		return !HasSeparatingAxis(A, B) && !HasSeparatingAxis(B, A);
	}

	FVector2D PolyCentroid(const TArray<FVector2D>& Poly)
	{
		const int32 N = Poly.Num();
		if (N == 0)
		{
			return FVector2D::ZeroVector;
		}
		double Area2 = 0.0;
		FVector2D C = FVector2D::ZeroVector;
		for (int32 I = 0; I < N; ++I)
		{
			const FVector2D& A = Poly[I];
			const FVector2D& B = Poly[(I + 1) % N];
			const double W = Cross2D(A, B);
			Area2 += W;
			C += (A + B) * W;
		}
		if (std::fabs(Area2) > 1e-6)
		{
			return C / (3.0 * Area2);
		}
		FVector2D Avg = FVector2D::ZeroVector;
		for (const FVector2D& P : Poly)
		{
			Avg += P;
		}
		return Avg / static_cast<double>(N);
	}

	struct FDoorEntry
	{
		FVector2D Pos;
		FVector2D Normal;
		bool bHasNormal = false;
		FString OwnerId;
		FString DoorId;
	};

	/** True when point P lies inside a forward clearance box or within RadiusM of the door. */
	bool HitsDoorZone(const FVector2D& P, const FDoorEntry& D, double ForwardM, double HalfWidthM, double RadiusM)
	{
		const FVector2D Rel = P - D.Pos;
		if (Rel.SizeSquared() <= RadiusM * RadiusM)
		{
			return true;
		}
		if (D.bHasNormal)
		{
			const double Fwd = FVector2D::DotProduct(Rel, D.Normal);
			const FVector2D Right(-D.Normal.Y, D.Normal.X);
			const double Lat = std::fabs(FVector2D::DotProduct(Rel, Right));
			if (Fwd >= -0.2 && Fwd <= ForwardM && Lat <= HalfWidthM)
			{
				return true;
			}
		}
		return false;
	}

	struct FRoadSeg
	{
		FVector2D A;
		FVector2D B;
		FVector2D Dir;
		double Len = 0.0;
		double Half = 0.0;
		int32 Tier = 0;
	};

	struct FRoadArm
	{
		FVector2D Dir;
		int32 Tier = 0;
	};

	struct FRoadNode
	{
		FVector2D P;
		TArray<FRoadArm> Arms;
	};

	/** Builds intersection nodes matching MACityPropGen::BuildNodes. */
	void BuildRoadNodes(const FMACityLayout& Layout, TArray<FRoadNode>& OutNodes)
	{
		TArray<FRoadSeg> Segs;
		Segs.Reserve(Layout.Roads.Num());
		FGrid2D RoadHash(24.0);

		for (const FMACityRoad& R : Layout.Roads)
		{
			if (R.Kind != TEXT("asphalt") || R.bFarmTrack)
			{
				continue;
			}
			const FVector2D Diff = R.B - R.A;
			const double Len = Diff.Size();
			if (Len < 0.5)
			{
				continue;
			}
			FRoadSeg S;
			S.A = R.A;
			S.B = R.B;
			S.Dir = Diff / Len;
			S.Len = Len;
			S.Half = 0.5 * (R.RoadWidthM > 0.0 ? R.RoadWidthM : 6.0);
			S.Tier = R.Tier;
			const int32 Id = Segs.Add(S);
			const FVector2D MinP(FMath::Min(R.A.X, R.B.X) - 10.0, FMath::Min(R.A.Y, R.B.Y) - 10.0);
			const FVector2D MaxP(FMath::Max(R.A.X, R.B.X) + 10.0, FMath::Max(R.A.Y, R.B.Y) + 10.0);
			RoadHash.AddBox(MinP, MaxP, Id);
		}

		FGrid2D NodeHash(6.0);
		auto NodeAt = [&](const FVector2D& P) -> int32
		{
			int32 Found = -1;
			const FVector2D Pad(2.2, 2.2);
			NodeHash.QueryBox(P - Pad, P + Pad, [&](int32 Id)
			{
				if (Found < 0 && (OutNodes[Id].P - P).SizeSquared() < 2.2 * 2.2)
				{
					Found = Id;
				}
			});
			if (Found >= 0)
			{
				return Found;
			}
			FRoadNode N;
			N.P = P;
			Found = OutNodes.Add(N);
			NodeHash.AddPoint(P, Found);
			return Found;
		};

		for (int32 I = 0; I < Segs.Num(); ++I)
		{
			const FRoadSeg& S = Segs[I];
			for (int32 End = 0; End < 2; ++End)
			{
				const FVector2D P = End ? S.B : S.A;
				const FVector2D Away = End ? -S.Dir : S.Dir;
				const int32 Ni = NodeAt(P);
				OutNodes[Ni].Arms.Add({Away, S.Tier});
				const FVector2D Pad(3.0, 3.0);
				RoadHash.QueryBox(P - Pad, P + Pad, [&](int32 J)
				{
					if (J == I)
					{
						return;
					}
					const FRoadSeg& O = Segs[J];
					double T = 0.0;
					const double D = PointSegDist(P, O.A, O.B, &T);
					if (D < 1.0 + 0.3 * O.Half && T > 0.04 && T < 0.96 && O.Len * T > 3.0 && O.Len * (1.0 - T) > 3.0)
					{
						OutNodes[Ni].Arms.Add({O.Dir, O.Tier});
						OutNodes[Ni].Arms.Add({-O.Dir, O.Tier});
					}
				});
			}
		}
	}

	int32 CountUniqueMajorArms(const FRoadNode& Node)
	{
		TArray<FVector2D> UniqueDirs;
		for (const FRoadArm& A : Node.Arms)
		{
			if (A.Tier > 3)
			{
				continue;
			}
			bool bDup = false;
			for (const FVector2D& B : UniqueDirs)
			{
				if (FVector2D::DotProduct(A.Dir, B) > 0.9)
				{
					bDup = true;
					break;
				}
			}
			if (!bDup)
			{
				UniqueDirs.Add(A.Dir);
			}
		}
		return UniqueDirs.Num();
	}

	void LogSample(const TCHAR* Rule, int32& LoggedCount, const FString& Detail, bool bWarning)
	{
		if (LoggedCount >= kMaxSamplesPerRule)
		{
			return;
		}
		++LoggedCount;
		if (bWarning)
		{
			UE_LOG(LogTemp, Warning, TEXT("CITYVALIDATE sample [%s]: %s"), Rule, *Detail);
		}
		else
		{
			UE_LOG(LogTemp, Display, TEXT("CITYVALIDATE sample [%s]: %s"), Rule, *Detail);
		}
	}
}

namespace MACityValidator
{
	FReport Run(const FMACityLayout& Layout, const FMACityWater& Water, const FMACityTerrain& Terrain)
	{
		FReport Report;

		// Index all building doors and shopfronts once.
		TArray<FDoorEntry> Doors;
		FGrid2D DoorHash(8.0);
		auto AddDoor = [&](const FMACityDoor& D, const FString& OwnerId)
		{
			FDoorEntry E;
			E.Pos = FVector2D(D.AtM.X, D.AtM.Z);
			const double NLen = D.Normal.Size();
			if (NLen > 1e-6)
			{
				E.Normal = D.Normal / NLen;
				E.bHasNormal = true;
			}
			E.OwnerId = OwnerId;
			E.DoorId = D.Id;
			const int32 Id = Doors.Add(MoveTemp(E));
			DoorHash.AddPoint(Doors[Id].Pos, Id);
		};
		for (const FMACityBuilding& B : Layout.Buildings)
		{
			for (const FMACityDoor& D : B.Doors)
			{
				AddDoor(D, B.Id);
			}
			for (const FMACityDoor& S : B.Shopfronts)
			{
				AddDoor(S, B.Id);
			}
		}

		// 1. DoorTree & 8. FloatingTree (mirrors UMACityRuntimeSubsystem::SpawnForest).
		const bool bHasTerrain = Terrain.Heights().Num() > 0;
		int32 DoorTreeSamples = 0;
		int32 FloatTreeSamples = 0;
		const FVector2D TreeDoorPad(4.0, 4.0);
		for (const FMACityTree& Tree : Layout.Forest)
		{
			const FVector2D P(Tree.AtM.X, Tree.AtM.Z);

			bool bHitDoor = false;
			FString HitDesc;
			DoorHash.QueryBox(P - TreeDoorPad, P + TreeDoorPad, [&](int32 DoorIdx)
			{
				if (bHitDoor)
				{
					return;
				}
				const FDoorEntry& D = Doors[DoorIdx];
				if (HitsDoorZone(P, D, 3.5, 2.2, 2.2))
				{
					bHitDoor = true;
					HitDesc = FString::Printf(TEXT("tree=%s at=(%.2f,%.2f) door=%s/%s at=(%.2f,%.2f)"),
						*Tree.Species, P.X, P.Y, *D.OwnerId, *D.DoorId, D.Pos.X, D.Pos.Y);
				}
			});
			if (bHitDoor)
			{
				++Report.DoorTree;
				LogSample(TEXT("door_tree"), DoorTreeSamples, HitDesc, true);
			}

			if (bHasTerrain && !Water.IsWet(P))
			{
				const double GroundY = Terrain.HeightAt(P);
				const double Sink = FMath::Min(FMath::Abs(GroundY - Layout.Ground.YM), 0.25);
				const double SpawnY = GroundY - Sink;
				const double FloatM = SpawnY - GroundY;
				if (FloatM > 0.35)
				{
					++Report.FloatingTree;
					LogSample(TEXT("float_tree"), FloatTreeSamples,
						FString::Printf(TEXT("tree=%s at=(%.2f,%.2f) spawn_y=%.2f ground_y=%.2f gap=%.2f"),
							*Tree.Species, P.X, P.Y, SpawnY, GroundY, FloatM),
						false);
				}
			}
		}

		// 2. DoorProp & 10. Quality counts.
		int32 DoorPropSamples = 0;
		const FVector2D PropDoorPad(3.5, 3.5);
		for (const FMACityProp& Prop : Layout.Props)
		{
			if (Prop.Category == TEXT("road"))
			{
				++Report.PropsRoad;
			}
			else if (Prop.Category == TEXT("alley"))
			{
				++Report.PropsAlley;
			}
			else if (Prop.Category == TEXT("plaza"))
			{
				++Report.PropsPlaza;
			}
			else if (Prop.Category == TEXT("forest"))
			{
				++Report.PropsForest;
			}

			if (Prop.Subtype == TEXT("alley_wire"))
			{
				continue;
			}
			const FVector2D P(Prop.AtM.X, Prop.AtM.Z);
			bool bHitDoor = false;
			FString HitDesc;
			DoorHash.QueryBox(P - PropDoorPad, P + PropDoorPad, [&](int32 DoorIdx)
			{
				if (bHitDoor)
				{
					return;
				}
				const FDoorEntry& D = Doors[DoorIdx];
				if (HitsDoorZone(P, D, 3.0, 1.8, 2.2))
				{
					bHitDoor = true;
					HitDesc = FString::Printf(TEXT("prop=%s/%s at=(%.2f,%.2f) door=%s/%s at=(%.2f,%.2f)"),
						*Prop.Category, *Prop.Subtype, P.X, P.Y, *D.OwnerId, *D.DoorId, D.Pos.X, D.Pos.Y);
				}
			});
			if (bHitDoor)
			{
				++Report.DoorProp;
				LogSample(TEXT("door_prop"), DoorPropSamples, HitDesc, true);
			}
		}

		// 3. DoorLamp.
		int32 DoorLampSamples = 0;
		const FVector2D LampDoorPad(2.6, 2.6);
		for (const FMACityLamp& Lamp : Layout.Lamps)
		{
			const FVector2D P(Lamp.AtM.X, Lamp.AtM.Z);
			bool bHitDoor = false;
			FString HitDesc;
			DoorHash.QueryBox(P - LampDoorPad, P + LampDoorPad, [&](int32 DoorIdx)
			{
				if (bHitDoor)
				{
					return;
				}
				const FDoorEntry& D = Doors[DoorIdx];
				if ((P - D.Pos).SizeSquared() <= 2.5 * 2.5)
				{
					bHitDoor = true;
					HitDesc = FString::Printf(TEXT("lamp at=(%.2f,%.2f) door=%s/%s at=(%.2f,%.2f)"),
						P.X, P.Y, *D.OwnerId, *D.DoorId, D.Pos.X, D.Pos.Y);
				}
			});
			if (bHitDoor)
			{
				++Report.DoorLamp;
				LogSample(TEXT("door_lamp"), DoorLampSamples, HitDesc, true);
			}
		}

		// 4. FootprintGap (< 0.95 m between any two building footprints with >= 3 verts).
		{
			const int32 NumB = Layout.Buildings.Num();
			TArray<FBox2> FpBounds;
			FpBounds.SetNum(NumB);
			FGrid2D FpHash(20.0);
			const FVector2D GapPad(0.95, 0.95);
			for (int32 I = 0; I < NumB; ++I)
			{
				const FMACityBuilding& B = Layout.Buildings[I];
				if (B.Footprint.Num() < 3)
				{
					continue;
				}
				FpBounds[I] = BoundsOf(B.Footprint);
				FpHash.AddBox(FpBounds[I].Min - GapPad, FpBounds[I].Max + GapPad, I);
			}

			TSet<uint64> Checked;
			int32 GapSamples = 0;
			for (int32 I = 0; I < NumB; ++I)
			{
				const FMACityBuilding& A = Layout.Buildings[I];
				if (A.Footprint.Num() < 3)
				{
					continue;
				}
				FpHash.QueryBox(FpBounds[I].Min, FpBounds[I].Max, [&](int32 J)
				{
					if (J <= I)
					{
						return;
					}
					const uint64 Key = PairKey(I, J);
					if (Checked.Contains(Key))
					{
						return;
					}
					Checked.Add(Key);
					if (!BoxesOverlap(FpBounds[I], FpBounds[J], 0.95))
					{
						return;
					}
					const double Dist = PolyPolyDist(A.Footprint, Layout.Buildings[J].Footprint);
					// P370: walls that touch (a terrace, 4 cm apart) let nothing in between; overlapping ones (0) stay an error
					if (Dist < 0.95 && !(Dist > 0.005 && Dist < 0.09))
					{
						++Report.FootprintGap;
						LogSample(TEXT("fp_gap"), GapSamples,
							FString::Printf(TEXT("%s <-> %s dist=%.2fm at=(%.1f,%.1f)"),
								*A.Id, *Layout.Buildings[J].Id, Dist, A.OriginM.X, A.OriginM.Z),
							true);
					}
				});
			}
		}

		// 5. LimitOverlap (strictly disjoint in MACityGenCity.cpp:1368 & MACityGenTown.cpp:532).
		{
			const int32 NumB = Layout.Buildings.Num();
			TArray<FBox2> LimBounds;
			LimBounds.SetNum(NumB);
			FGrid2D LimHash(20.0);
			for (int32 I = 0; I < NumB; ++I)
			{
				const FMACityBuilding& B = Layout.Buildings[I];
				if (B.LimitBox.Num() < 3)
				{
					continue;
				}
				LimBounds[I] = BoundsOf(B.LimitBox);
				LimHash.AddBox(LimBounds[I].Min, LimBounds[I].Max, I);
			}

			TSet<uint64> Checked;
			int32 LimSamples = 0;
			for (int32 I = 0; I < NumB; ++I)
			{
				const FMACityBuilding& A = Layout.Buildings[I];
				if (A.LimitBox.Num() < 3)
				{
					continue;
				}
				LimHash.QueryBox(LimBounds[I].Min, LimBounds[I].Max, [&](int32 J)
				{
					if (J <= I)
					{
						return;
					}
					const uint64 Key = PairKey(I, J);
					if (Checked.Contains(Key))
					{
						return;
					}
					Checked.Add(Key);
					if (!BoxesOverlap(LimBounds[I], LimBounds[J], 0.0))
					{
						return;
					}
					if (ConvexPolysOverlap(A.LimitBox, Layout.Buildings[J].LimitBox, 0.05))
					{
						++Report.LimitOverlap;
						LogSample(TEXT("limit_ov"), LimSamples,
							FString::Printf(TEXT("%s <-> %s at=(%.1f,%.1f)"),
								*A.Id, *Layout.Buildings[J].Id, A.OriginM.X, A.OriginM.Z),
							true);
					}
				});
			}
		}

		// 6. TrafficLightBend: inspect ALL road nodes within 18.0 m and take the node with the maximum CountUniqueMajorArms
		//    (prevents false-matching a real 3/4-way junction light to a nearby curve split node).
		{
			TArray<FRoadNode> Nodes;
			FGrid2D NodeHash(24.0);
			bool bNodesBuilt = false;
			int32 TlSamples = 0;
			const double MaxSearchM = 18.0;
			const double MaxSearchSq = MaxSearchM * MaxSearchM;
			const FVector2D SearchPad(MaxSearchM, MaxSearchM);

			for (const FMACityProp& Prop : Layout.Props)
			{
				if (Prop.Subtype != TEXT("traffic_light"))
				{
					continue;
				}
				if (!bNodesBuilt)
				{
					bNodesBuilt = true;
					BuildRoadNodes(Layout, Nodes);
					for (int32 Ni = 0; Ni < Nodes.Num(); ++Ni)
					{
						NodeHash.AddPoint(Nodes[Ni].P, Ni);
					}
				}
				const FVector2D P(Prop.AtM.X, Prop.AtM.Z);
				int32 BestIdx = -1;
				int32 BestArms = -1;
				double BestDistSq = MaxSearchSq;
				NodeHash.QueryBox(P - SearchPad, P + SearchPad, [&](int32 Ni)
				{
					const double DSq = (Nodes[Ni].P - P).SizeSquared();
					if (DSq <= MaxSearchSq)
					{
						const int32 Arms = CountUniqueMajorArms(Nodes[Ni]);
						if (Arms > BestArms || (Arms == BestArms && DSq < BestDistSq))
						{
							BestArms = Arms;
							BestDistSq = DSq;
							BestIdx = Ni;
						}
					}
				});
				const int32 Arms = BestIdx >= 0 ? BestArms : 0;
				if (BestIdx < 0 || Arms < 3)
				{
					++Report.TrafficLightBend;
					LogSample(TEXT("tl_bend"), TlSamples,
						FString::Printf(TEXT("at=(%.2f,%.2f) best_node_dist=%.1fm arms=%d"),
							P.X, P.Y, BestIdx >= 0 ? std::sqrt(BestDistSq) : -1.0, Arms),
						true);
				}
			}
		}

		// 7. MilitaryOrigin: no military_pad plaza, yet military barricade pieces within 145 m of (0, 0).
		{
			bool bHasMilitaryPad = false;
			for (const FMACityPlaza& Pl : Layout.Plazas)
			{
				if (Pl.Kind == TEXT("military_pad"))
				{
					bHasMilitaryPad = true;
					break;
				}
			}
			if (!bHasMilitaryPad)
			{
				int32 MilSamples = 0;
				for (const FMACityBarricade& B : Layout.Barricades)
				{
					const bool bMilitary =
						B.Kind == TEXT("checkpoint_gate") ||
						B.Kind == TEXT("checkpoint_booth") ||
						B.Kind == TEXT("razor_wire") ||
						B.Kind == TEXT("sandbag_wall") ||
						B.Kind == TEXT("military") ||
						B.Model.Contains(TEXT("military"), ESearchCase::IgnoreCase) ||
						B.Cluster.Contains(TEXT("military"), ESearchCase::IgnoreCase);
					if (!bMilitary)
					{
						continue;
					}
					const FVector2D P(B.AtM.X, B.AtM.Z);
					// P370: an army checkpoint on its own street may well be near the middle of the map
					const FMACityRoad* Street = B.Road.IsEmpty() ? nullptr
						: Layout.Roads.FindByPredicate([&B](const FMACityRoad& R) { return R.Id == B.Road; });
					const bool bOnStreet = Street && PointSegDist(P, Street->A, Street->B) < Street->RoadWidthM * 0.5 + Street->CurbWidthM + 2.0;
					if (!bOnStreet && P.SizeSquared() <= 145.0 * 145.0)
					{
						++Report.MilitaryOrigin;
						LogSample(TEXT("mil_origin"), MilSamples,
							FString::Printf(TEXT("id=%s kind=%s model=%s at=(%.1f,%.1f) r=%.1fm"),
								*B.Id, *B.Kind, *B.Model, P.X, P.Y, P.Size()),
							true);
					}
				}
			}
		}

		// 9. WetFarm: farm polygon centroid inside water when Water.HasWater().
		if (Water.HasWater())
		{
			int32 WetSamples = 0;
			for (const FMACityFarm& Farm : Layout.Farms)
			{
				if (Farm.Polygon.Num() == 0)
				{
					continue;
				}
				const FVector2D Centroid = PolyCentroid(Farm.Polygon);
				if (Water.IsWet(Centroid))
				{
					++Report.WetFarm;
					LogSample(TEXT("wet_farm"), WetSamples,
						FString::Printf(TEXT("farm=%s centroid=(%.1f,%.1f)"), *Farm.Id, Centroid.X, Centroid.Y),
						true);
				}
			}
		}

		// 10. Quality warnings.
		if (Report.PropsRoad < 30) ++Report.Warnings;
		if (Report.PropsAlley < 150) ++Report.Warnings;
		if (Report.PropsPlaza < 15) ++Report.Warnings;
		if (Report.PropsForest < 30) ++Report.Warnings;

		// P367: every building has a looted level, 0..4.
		for (const FMACityBuilding& Building : Layout.Buildings)
		{
			if (Building.Looted >= 0 && Building.Looted < MACityLooted::Levels)
			{
				++Report.Looted[Building.Looted];
			}
			else
			{
				++Report.Warnings;
			}
		}

		// 11. Aggregate errors (LimitOverlap is strictly disjoint in Fits()).
		Report.Errors = Report.DoorTree
			+ Report.DoorProp
			+ Report.DoorLamp
			+ Report.FootprintGap
			+ Report.LimitOverlap
			+ Report.TrafficLightBend
			+ Report.MilitaryOrigin
			+ Report.WetFarm;

		// 12. Summary log.
		UE_LOG(LogTemp, Display,
			TEXT("CITYVALIDATE errors=%d warnings=%d door_tree=%d door_prop=%d door_lamp=%d fp_gap=%d limit_ov=%d tl_bend=%d mil_origin=%d float_tree=%d wet_farm=%d props_road=%d props_alley=%d props_plaza=%d props_forest=%d looted=%d/%d/%d/%d/%d"),
			Report.Errors, Report.Warnings,
			Report.DoorTree, Report.DoorProp, Report.DoorLamp,
			Report.FootprintGap, Report.LimitOverlap,
			Report.TrafficLightBend, Report.MilitaryOrigin,
			Report.FloatingTree, Report.WetFarm,
			Report.PropsRoad, Report.PropsAlley, Report.PropsPlaza, Report.PropsForest,
			Report.Looted[0], Report.Looted[1], Report.Looted[2], Report.Looted[3], Report.Looted[4]);

		return Report;
	}
}
