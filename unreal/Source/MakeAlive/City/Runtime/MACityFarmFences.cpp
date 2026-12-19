#include "City/Runtime/MACityFarmFences.h"
#include "City/Runtime/MACityRuntimeParts.h"

#include "City/Generate/MACityLayout.h"
#include "City/Generate/MACityTerrain.h"
#include "City/Generate/MACityWater.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

using namespace MACityParts;

namespace
{
	// Tuning (metres).
	constexpr double PostStepM = 3.0;
	constexpr double MinEdgeLenM = 1.5;
	constexpr double DedupMidpointM = 2.5;
	constexpr double DedupEndpointGridM = 0.5;
	constexpr double GateGapRadiusM = 4.5;
	constexpr double PostEmbedM = 0.08;
	constexpr double PostHeightM = 1.25;
	constexpr double PostWidthM = 0.13;
	constexpr double GatePostHeightM = 1.48;
	constexpr double GatePostWidthM = 0.18;
	constexpr double RailHeightsM[2] = { 0.48, 0.94 };
	constexpr double RailThickM = 0.055;
	constexpr double RailHeightM = 0.12;

	FIntPoint QuantizePt(const FVector2D& P, double GridM)
	{
		return FIntPoint(FMath::RoundToInt32(P.X / GridM), FMath::RoundToInt32(P.Y / GridM));
	}

	struct FEdgeKey
	{
		FIntPoint A;
		FIntPoint B;

		FEdgeKey(const FVector2D& P0, const FVector2D& P1)
		{
			const FIntPoint Q0 = QuantizePt(P0, DedupEndpointGridM);
			const FIntPoint Q1 = QuantizePt(P1, DedupEndpointGridM);
			if (Q0.X < Q1.X || (Q0.X == Q1.X && Q0.Y <= Q1.Y))
			{
				A = Q0;
				B = Q1;
			}
			else
			{
				A = Q1;
				B = Q0;
			}
		}

		bool operator==(const FEdgeKey& O) const { return A == O.A && B == O.B; }
	};

	uint32 GetTypeHash(const FEdgeKey& K)
	{
		return HashCombineFast(GetTypeHash(K.A), GetTypeHash(K.B));
	}

	double Cross2D(const FVector2D& A, const FVector2D& B)
	{
		return A.X * B.Y - A.Y * B.X;
	}

	double PointSegDist2D(const FVector2D& P, const FVector2D& A, const FVector2D& B)
	{
		return FVector2D::Distance(P, FMath::ClosestPointOnSegment2D(P, A, B));
	}

	bool ProperIntersect2D(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FVector2D& D)
	{
		const FVector2D Ab = B - A;
		const FVector2D Cd = D - C;
		const double Denom = Cross2D(Ab, Cd);
		if (FMath::Abs(Denom) < 1e-9)
		{
			return false;
		}
		const FVector2D Ac = C - A;
		const double T = Cross2D(Ac, Cd) / Denom;
		const double U = Cross2D(Ac, Ab) / Denom;
		return T >= 0.0 && T <= 1.0 && U >= 0.0 && U <= 1.0;
	}

	double SegSegDist2D(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FVector2D& D)
	{
		if (ProperIntersect2D(A, B, C, D))
		{
			return 0.0;
		}
		const double D0 = PointSegDist2D(A, C, D);
		const double D1 = PointSegDist2D(B, C, D);
		const double D2 = PointSegDist2D(C, A, B);
		const double D3 = PointSegDist2D(D, A, B);
		return FMath::Min(FMath::Min(D0, D1), FMath::Min(D2, D3));
	}

	struct FFenceEdge
	{
		FVector2D A = FVector2D::ZeroVector;
		FVector2D B = FVector2D::ZeroVector;
		FVector2D Mid = FVector2D::ZeroVector;
		FVector2D Dir = FVector2D(1.0, 0.0);
		double Len = 0.0;
	};

	struct FRoadRef
	{
		FVector2D A = FVector2D::ZeroVector;
		FVector2D B = FVector2D::ZeroVector;
		double ClearM = GateGapRadiusM;
		double GateBandM = 8.5;
	};

	struct FRoadGrid
	{
		static constexpr double CellM = 24.0;
		TArray<FRoadRef> Roads;
		TMap<FIntPoint, TArray<int32>> Cells;

		static FIntPoint CellOf(double X, double Z)
		{
			return FIntPoint(FMath::FloorToInt32(X / CellM), FMath::FloorToInt32(Z / CellM));
		}

		void Build(const TArray<FMACityRoad>& InRoads)
		{
			Roads.Reserve(InRoads.Num());
			for (const FMACityRoad& R : InRoads)
			{
				const double Len = FVector2D::Distance(R.A, R.B);
				if (Len < 0.25)
				{
					continue;
				}
				FRoadRef Ref;
				Ref.A = R.A;
				Ref.B = R.B;
				// Strict carriageway clearance so fences running parallel beside a road stay intact.
				Ref.ClearM = R.RoadWidthM * 0.5 + R.CurbWidthM + 0.6;
				Ref.GateBandM = R.RoadWidthM * 0.5 + 5.5;
				const int32 Idx = Roads.Add(Ref);
				const double PadM = Ref.GateBandM;
				const double MinX = FMath::Min(R.A.X, R.B.X) - PadM;
				const double MaxX = FMath::Max(R.A.X, R.B.X) + PadM;
				const double MinZ = FMath::Min(R.A.Y, R.B.Y) - PadM;
				const double MaxZ = FMath::Max(R.A.Y, R.B.Y) + PadM;
				const FIntPoint C0 = CellOf(MinX, MinZ);
				const FIntPoint C1 = CellOf(MaxX, MaxZ);
				for (int32 Z = C0.Y; Z <= C1.Y; ++Z)
				{
					for (int32 X = C0.X; X <= C1.X; ++X)
					{
						Cells.FindOrAdd(FIntPoint(X, Z)).Add(Idx);
					}
				}
			}
		}

		bool HitsPoint(const FVector2D& P) const
		{
			const TArray<int32>* List = Cells.Find(CellOf(P.X, P.Y));
			if (!List)
			{
				return false;
			}
			for (int32 Idx : *List)
			{
				const FRoadRef& R = Roads[Idx];
				if (PointSegDist2D(P, R.A, R.B) < R.ClearM)
				{
					return true;
				}
			}
			return false;
		}

		bool IsRoadside(const FVector2D& P) const
		{
			const TArray<int32>* List = Cells.Find(CellOf(P.X, P.Y));
			if (!List)
			{
				return false;
			}
			for (int32 Idx : *List)
			{
				const FRoadRef& R = Roads[Idx];
				if (PointSegDist2D(P, R.A, R.B) <= R.GateBandM)
				{
					return true;
				}
			}
			return false;
		}

		bool HitsSegment(const FVector2D& A, const FVector2D& B) const
		{
			const FIntPoint C0 = CellOf(FMath::Min(A.X, B.X), FMath::Min(A.Y, B.Y));
			const FIntPoint C1 = CellOf(FMath::Max(A.X, B.X), FMath::Max(A.Y, B.Y));
			for (int32 Z = C0.Y; Z <= C1.Y; ++Z)
			{
				for (int32 X = C0.X; X <= C1.X; ++X)
				{
					const TArray<int32>* List = Cells.Find(FIntPoint(X, Z));
					if (!List)
					{
						continue;
					}
					for (int32 Idx : *List)
					{
						const FRoadRef& R = Roads[Idx];
						if (SegSegDist2D(A, B, R.A, R.B) < R.ClearM)
						{
							return true;
						}
					}
				}
			}
			return false;
		}
	};

	struct FPostEntry
	{
		FVector2D Pos = FVector2D::ZeroVector;
		double YawDeg = 0.0;
		bool bGate = false;
	};

	UMaterialInterface* MakeWeatheredTimber(UObject* Outer)
	{
		if (!Outer)
		{
			return nullptr;
		}
		static const TCHAR* BarkPath = TEXT("/Game/CityKit/Trees/MI_Tree_bark.MI_Tree_bark");
		if (UMaterialInterface* Parent = LoadObject<UMaterialInterface>(nullptr, BarkPath, nullptr, LOAD_Quiet | LOAD_NoWarn))
		{
			if (UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Parent, Outer))
			{
				Mid->SetVectorParameterValue(TEXT("Tint"), FLinearColor(0.085f, 0.068f, 0.052f, 1.0f));
				Mid->SetScalarParameterValue(TEXT("WindStrength"), 0.0f);
				return Mid;
			}
		}
		return nullptr;
	}
}

namespace MACityFarmFences
{
	int32 Spawn(UWorld* World, const FMACityLayout& Layout, const FMACityWater& Water,
		const FMACityTerrain& Terrain, TArray<TObjectPtr<AActor>>& Tracked)
	{
		if (!World || Layout.Farms.Num() == 0)
		{
			return 0;
		}

		// 1. Collect and deduplicate shared parcel boundary edges.
		TSet<FEdgeKey> SeenKeys;
		TArray<FFenceEdge> KeptEdges;
		TMap<FIntPoint, TArray<int32>> EdgeMidGrid;
		constexpr double MidCellM = 8.0;
		auto MidCellOf = [](const FVector2D& P) -> FIntPoint
		{
			return FIntPoint(FMath::FloorToInt32(P.X / MidCellM), FMath::FloorToInt32(P.Y / MidCellM));
		};

		for (const FMACityFarm& Farm : Layout.Farms)
		{
			const int32 N = Farm.Polygon.Num();
			if (N < 3)
			{
				continue;
			}
			for (int32 I = 0; I < N; ++I)
			{
				const FVector2D& A = Farm.Polygon[I];
				const FVector2D& B = Farm.Polygon[(I + 1) % N];
				const double Len = FVector2D::Distance(A, B);
				if (Len < MinEdgeLenM)
				{
					continue;
				}
				const FEdgeKey Key(A, B);
				if (SeenKeys.Contains(Key))
				{
					continue;
				}
				const FVector2D Mid = (A + B) * 0.5;
				const FVector2D Dir = (B - A) / Len;
				const FIntPoint Mc = MidCellOf(Mid);
				bool bDup = false;
				for (int32 Dz = -1; Dz <= 1 && !bDup; ++Dz)
				{
					for (int32 Dx = -1; Dx <= 1 && !bDup; ++Dx)
					{
						const TArray<int32>* List = EdgeMidGrid.Find(FIntPoint(Mc.X + Dx, Mc.Y + Dz));
						if (!List)
						{
							continue;
						}
						for (int32 Ei : *List)
						{
							const FFenceEdge& O = KeptEdges[Ei];
							if (FMath::Abs(FVector2D::DotProduct(Dir, O.Dir)) <= 0.85)
							{
								continue;
							}
							if (FVector2D::Distance(Mid, O.Mid) < DedupMidpointM
								|| PointSegDist2D(Mid, O.A, O.B) < DedupMidpointM)
							{
								bDup = true;
								break;
							}
						}
					}
				}
				if (bDup)
				{
					continue;
				}
				SeenKeys.Add(Key);
				FFenceEdge Edge;
				Edge.A = A;
				Edge.B = B;
				Edge.Mid = Mid;
				Edge.Dir = Dir;
				Edge.Len = Len;
				const int32 Ei = KeptEdges.Add(Edge);
				EdgeMidGrid.FindOrAdd(Mc).Add(Ei);
			}
		}

		// 2. Build spatial road grid for fast 4.5 m gate-opening detection.
		FRoadGrid RoadGrid;
		RoadGrid.Build(Layout.Roads);

		// 3. Generate terrain-grounded posts (deduped at shared corners) and paired rails.
		TArray<FPostEntry> Posts;
		TMap<FIntPoint, int32> PostLookup;
		TArray<FTransform> RailTransforms;
		int32 GateCount = 0;

		auto RecordPost = [&](const FVector2D& Pos, double YawDeg, bool bGate)
		{
			const FIntPoint Pk = QuantizePt(Pos, 0.6);
			if (int32* ExistingIdx = PostLookup.Find(Pk))
			{
				Posts[*ExistingIdx].bGate |= bGate;
				return;
			}
			FPostEntry Entry;
			Entry.Pos = Pos;
			Entry.YawDeg = YawDeg;
			Entry.bGate = bGate;
			PostLookup.Add(Pk, Posts.Add(Entry));
		};

		TArray<FVector2D> SamplePts;
		TArray<bool> SampleWet;
		TArray<bool> SampleRoad;
		TArray<bool> SpanKeep;
		TArray<bool> SpanRoad;

		for (const FFenceEdge& Edge : KeptEdges)
		{
			const int32 NumSpans = FMath::Max(1, FMath::CeilToInt32(Edge.Len / PostStepM));
			const double YawDeg = FMath::RadiansToDegrees(FMath::Atan2(Edge.Dir.Y, Edge.Dir.X));

			SamplePts.SetNum(NumSpans + 1, EAllowShrinking::No);
			SampleWet.SetNum(NumSpans + 1, EAllowShrinking::No);
			SampleRoad.SetNum(NumSpans + 1, EAllowShrinking::No);
			SpanKeep.SetNum(NumSpans, EAllowShrinking::No);
			SpanRoad.SetNum(NumSpans, EAllowShrinking::No);

			for (int32 I = 0; I <= NumSpans; ++I)
			{
				const double T = (double)I / (double)NumSpans;
				const FVector2D P = Edge.A + (Edge.B - Edge.A) * T;
				SamplePts[I] = P;
				SampleWet[I] = Water.HasWater() && Water.IsWet(P);
				SampleRoad[I] = RoadGrid.HitsPoint(P);
			}

			bool bInGateRun = false;
			bool bHasRoadCrossing = false;
			for (int32 S = 0; S < NumSpans; ++S)
			{
				const FVector2D& P0 = SamplePts[S];
				const FVector2D& P1 = SamplePts[S + 1];
				const FVector2D Mid = (P0 + P1) * 0.5;
				const bool bWet = SampleWet[S] || SampleWet[S + 1] || (Water.HasWater() && Water.IsWet(Mid));
				const bool bRoad = SampleRoad[S] || SampleRoad[S + 1] || RoadGrid.HitsSegment(P0, P1);
				SpanRoad[S] = bRoad;
				SpanKeep[S] = !bWet && !bRoad;

				if (bRoad)
				{
					bHasRoadCrossing = true;
					if (!bInGateRun)
					{
						++GateCount;
						bInGateRun = true;
					}
				}
				else
				{
					bInGateRun = false;
				}
			}

			// Punch one clean ~5 m access gate near the middle of each roadside fence edge.
			if (!bHasRoadCrossing && Edge.Len >= 16.0 && NumSpans >= 4 && RoadGrid.IsRoadside(Edge.Mid))
			{
				const int32 G0 = FMath::Clamp(NumSpans / 2 - 1, 1, NumSpans - 2);
				const int32 G1 = FMath::Min(NumSpans - 2, G0 + 1);
				bool bPunched = false;
				for (int32 S = G0; S <= G1; ++S)
				{
					if (SpanKeep[S])
					{
						SpanKeep[S] = false;
						SpanRoad[S] = true;
						bPunched = true;
					}
				}
				if (bPunched)
				{
					++GateCount;
				}
			}

			for (int32 I = 0; I <= NumSpans; ++I)
			{
				if (SampleWet[I] || SampleRoad[I])
				{
					continue;
				}
				const bool bPrevKeep = (I > 0) && SpanKeep[I - 1];
				const bool bNextKeep = (I < NumSpans) && SpanKeep[I];
				if (!bPrevKeep && !bNextKeep)
				{
					continue;
				}
				const bool bGateEnd = (I > 0 && SpanRoad[I - 1]) || (I < NumSpans && SpanRoad[I]);
				RecordPost(SamplePts[I], YawDeg, bGateEnd);
			}

			for (int32 S = 0; S < NumSpans; ++S)
			{
				if (!SpanKeep[S])
				{
					continue;
				}
				const FVector2D& A = SamplePts[S];
				const FVector2D& B = SamplePts[S + 1];
				const double Ha = Terrain.HeightAt(A);
				const double Hb = Terrain.HeightAt(B);
				for (double RailH : RailHeightsM)
				{
					const FVector P0(A.X * 100.0, A.Y * 100.0, (Ha + RailH) * 100.0);
					const FVector P1(B.X * 100.0, B.Y * 100.0, (Hb + RailH) * 100.0);
					const FVector Delta = P1 - P0;
					const double DistCm = Delta.Size();
					if (DistCm < 5.0)
					{
						continue;
					}
					const FVector Dir3 = Delta / DistCm;
					FVector Right = FVector::CrossProduct(FVector::UpVector, Dir3).GetSafeNormal();
					if (Right.IsNearlyZero())
					{
						Right = FVector::RightVector;
					}
					const FRotator Rot = FRotationMatrix::MakeFromXY(Dir3, Right).Rotator();
					RailTransforms.Add(FTransform(Rot, (P0 + P1) * 0.5, FVector(DistCm / 100.0, RailThickM, RailHeightM)));
				}
			}
		}

		TArray<FTransform> PostTransforms;
		TArray<FTransform> GatePostTransforms;
		PostTransforms.Reserve(Posts.Num());
		for (const FPostEntry& Entry : Posts)
		{
			const double GroundH = Terrain.HeightAt(Entry.Pos);
			const double H = Entry.bGate ? GatePostHeightM : PostHeightM;
			const double W = Entry.bGate ? GatePostWidthM : PostWidthM;
			const double CenterZ = (GroundH + H * 0.5 - PostEmbedM) * 100.0;
			const FTransform Xf(FRotator(0.0, Entry.YawDeg, 0.0),
				FVector(Entry.Pos.X * 100.0, Entry.Pos.Y * 100.0, CenterZ),
				FVector(W, W, H));
			if (Entry.bGate)
			{
				GatePostTransforms.Add(Xf);
			}
			else
			{
				PostTransforms.Add(Xf);
			}
		}

		const int32 TotalPosts = PostTransforms.Num() + GatePostTransforms.Num();
		if (TotalPosts > 0 || RailTransforms.Num() > 0)
		{
			if (AActor* Actor = SpawnStageActor(World))
			{
				Tracked.Add(Actor);
				// MESH OVERRIDE HOOK: swap LoadBasicShape(TEXT("Cube")) below with custom weathered fence
				// post/rail static meshes (e.g. /Game/CityKit/Farms/SM_FencePost, SM_FenceRail) when ready.
				if (UStaticMesh* Cube = LoadBasicShape(TEXT("Cube")))
				{
					UMaterialInterface* TimberMat = MakeWeatheredTimber(Actor);
					auto AddFenceHism = [&](const TCHAR* Name, const TArray<FTransform>& Transforms)
					{
						if (Transforms.Num() == 0)
						{
							return;
						}
						if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, Name, Cube, TEXT("BlockAll"), true, true))
						{
							if (TimberMat)
							{
								Comp->SetMaterial(0, TimberMat);
							}
							else
							{
								Dress(Comp, TEXT("Lot"));
							}
							Comp->AddInstances(Transforms, false, false, true);
						}
					};
					AddFenceHism(TEXT("FarmFencePosts"), PostTransforms);
					AddFenceHism(TEXT("FarmFenceGatePosts"), GatePostTransforms);
					AddFenceHism(TEXT("FarmFenceRails"), RailTransforms);
				}
			}
		}

		UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage FarmFences: parcels=%d edges=%d posts=%d rails=%d gates=%d"),
			Layout.Farms.Num(), KeptEdges.Num(), TotalPosts, RailTransforms.Num(), GateCount);

		return TotalPosts + RailTransforms.Num();
	}
}
