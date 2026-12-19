#include "City/Runtime/MACityRoadMarkings.h"

#include "City/Generate/MACityLayout.h"
#include "City/Runtime/MACityRuntimeParts.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

using namespace MACityParts;

namespace
{
	/** Road ends closer than this are one junction, metres. */
	const double NodeJoinM = 0.8;
	/** A road end this far past another road's half width still joins it (a T into its side), metres. */
	const double SideJoinM = 0.6;
	/** Longitudinal lines stop this far past the widest crossing road's half width, metres. */
	const double TrimPadM = 1.6;
	/** A dead end keeps its lines this far short of the end, metres. */
	const double DeadEndTrimM = 0.5;
	/** Paint: its top this far above the road, and this thick (so its foot is 6 mm above the asphalt), metres. */
	const double MarkTopM = 0.022;
	const double MarkThickM = 0.016;
	/** Two directions this close to opposite are one road running straight on, not a junction. */
	const double StraightDot = -0.94;
	const double CrosswalkMinLenM = 12.0;
	const double CrosswalkDedupeM = 4.5;
	const double ZebraBarWideM = 0.45;
	const double ZebraBarLongM = 2.8;
	const double ZebraPitchM = 0.90;
	const double ZebraBackM = 1.4;
	const double StopBarThickM = 0.40;
	const double StopBarBehindM = 1.1;
	const int32 MaxInstances = 20000;
	/** Road grid for the side-join search, metres. */
	const double GridM = 32.0;

	/** Gap bits: which lines a gap cuts. */
	const uint8 GapRightEdge = 1;
	const uint8 GapLeftEdge = 2;
	const uint8 GapCentre = 4;

	bool IsAsphalt(const FMACityRoad& R)
	{
		return R.Kind == TEXT("asphalt") && !R.bFarmTrack;
	}

	bool IsMarked(const FMACityRoad& R)
	{
		return IsAsphalt(R) && R.Tier <= 3 && !R.bBridge;
	}

	/** The right-hand side of travel along D (city x east, z south). */
	FVector2D RightOf(const FVector2D& D)
	{
		return FVector2D(-D.Y, D.X);
	}

	struct FMember
	{
		int32 Road = INDEX_NONE;
		/** 0 the road's A end, 1 its B end, 2 it runs through the junction. */
		int32 End = 0;
		/** Metres from the road's A along it. */
		double S = 0.0;
	};

	struct FNode
	{
		FVector2D At = FVector2D::ZeroVector;
		TArray<FMember> Members;
	};

	struct FGap
	{
		double S0 = 0.0;
		double S1 = 0.0;
		uint8 Lines = 0;
	};

	struct FRoadPaint
	{
		bool bValid = false;
		double Length = 0.0;
		FVector2D U = FVector2D(1.0, 0.0);
		FVector2D V = FVector2D(0.0, 1.0);
		double Trim[2] = { 0.0, 0.0 };
		bool bJunction[2] = { false, false };
		TArray<FGap> Gaps;
	};

	FIntPoint GridCell(const FVector2D& P, double CellM)
	{
		return FIntPoint(FMath::FloorToInt32(P.X / CellM), FMath::FloorToInt32(P.Y / CellM));
	}

	UMaterialInterface* MarkMaterial(UObject* Outer, const TCHAR* Name, const FLinearColor& Fallback)
	{
		const FString Path = FString::Printf(TEXT("/Game/CityKit/Materials/%s.%s"), Name, Name);
		if (UMaterialInterface* Found = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn))
		{
			return Found;
		}
		UE_LOG(LogTemp, Warning, TEXT("CITYRUNTIME no road paint %s: run tools\\city.ps1 -Only kit (plain paint for now)"), *Path);
		UMaterialInterface* Basic = LoadObject<UMaterialInterface>(nullptr,
			TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"), nullptr, LOAD_Quiet | LOAD_NoWarn);
		if (!Basic)
		{
			return nullptr;
		}
		UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Basic, Outer);
		Mid->SetVectorParameterValue(TEXT("Color"), Fallback);
		return Mid;
	}
}

namespace MACityRoadMarkings
{
	void Spawn(UWorld* World, const FMACityLayout& Layout, TArray<TObjectPtr<AActor>>& Tracked)
	{
		const double T0 = FPlatformTime::Seconds();
		const TArray<FMACityRoad>& Roads = Layout.Roads;
		const int32 NumRoads = Roads.Num();

		// every asphalt road takes part in the junctions; only the urban ones are painted
		TArray<FRoadPaint> Paint;
		Paint.SetNum(NumRoads);
		TMap<FIntPoint, TArray<int32>> RoadGrid;
		for (int32 I = 0; I < NumRoads; ++I)
		{
			const FMACityRoad& R = Roads[I];
			const FVector2D Delta = R.B - R.A;
			if (!IsAsphalt(R) || Delta.SizeSquared() < 1.0)
			{
				continue;
			}
			FRoadPaint& RP = Paint[I];
			RP.bValid = true;
			RP.Length = Delta.Size();
			RP.U = Delta / RP.Length;
			RP.V = RightOf(RP.U);
			const double Reach = R.RoadWidthM * 0.5 + SideJoinM;
			const FIntPoint C0 = GridCell(FVector2D(FMath::Min(R.A.X, R.B.X) - Reach, FMath::Min(R.A.Y, R.B.Y) - Reach), GridM);
			const FIntPoint C1 = GridCell(FVector2D(FMath::Max(R.A.X, R.B.X) + Reach, FMath::Max(R.A.Y, R.B.Y) + Reach), GridM);
			for (int32 Gx = C0.X; Gx <= C1.X; ++Gx)
			{
				for (int32 Gy = C0.Y; Gy <= C1.Y; ++Gy)
				{
					RoadGrid.FindOrAdd(FIntPoint(Gx, Gy)).Add(I);
				}
			}
		}

		// junctions: road ends within NodeJoinM of each other ...
		TArray<FNode> Nodes;
		TMap<FIntPoint, TArray<int32>> NodeGrid;
		for (int32 I = 0; I < NumRoads; ++I)
		{
			if (!Paint[I].bValid)
			{
				continue;
			}
			for (int32 End = 0; End < 2; ++End)
			{
				const FVector2D P = End == 0 ? Roads[I].A : Roads[I].B;
				const FIntPoint Cell = GridCell(P, NodeJoinM * 4.0);
				int32 Found = INDEX_NONE;
				for (int32 Dx = -1; Dx <= 1 && Found == INDEX_NONE; ++Dx)
				{
					for (int32 Dy = -1; Dy <= 1 && Found == INDEX_NONE; ++Dy)
					{
						if (const TArray<int32>* Near = NodeGrid.Find(FIntPoint(Cell.X + Dx, Cell.Y + Dy)))
						{
							for (const int32 NodeIndex : *Near)
							{
								if (FVector2D::DistSquared(Nodes[NodeIndex].At, P) < NodeJoinM * NodeJoinM)
								{
									Found = NodeIndex;
									break;
								}
							}
						}
					}
				}
				if (Found == INDEX_NONE)
				{
					Found = Nodes.AddDefaulted();
					Nodes[Found].At = P;
					NodeGrid.FindOrAdd(Cell).Add(Found);
				}
				FMember Member;
				Member.Road = I;
				Member.End = End;
				Member.S = End == 0 ? 0.0 : Paint[I].Length;
				Nodes[Found].Members.Add(Member);
			}
		}
		// ... and the roads whose side they lie on (a T into the middle of a street)
		for (FNode& Node : Nodes)
		{
			const TArray<int32>* Near = RoadGrid.Find(GridCell(Node.At, GridM));
			if (!Near)
			{
				continue;
			}
			for (const int32 J : *Near)
			{
				bool bMember = false;
				for (const FMember& M : Node.Members)
				{
					bMember = bMember || M.Road == J;
				}
				if (bMember)
				{
					continue;
				}
				const FMACityRoad& R = Roads[J];
				const FRoadPaint& RP = Paint[J];
				const double S = FVector2D::DotProduct(Node.At - R.A, RP.U);
				if (S <= NodeJoinM || S >= RP.Length - NodeJoinM)
				{
					continue;
				}
				const double Off = FMath::Abs(FVector2D::DotProduct(Node.At - R.A, RP.V));
				if (Off < R.RoadWidthM * 0.5 + SideJoinM)
				{
					FMember Member;
					Member.Road = J;
					Member.End = 2;
					Member.S = S;
					Node.Members.Add(Member);
				}
			}
		}

		// what each junction does to the roads in it
		struct FCrossing
		{
			int32 Road = INDEX_NONE;
			int32 End = 0;
		};
		TArray<FCrossing> Crossings;
		for (const FNode& Node : Nodes)
		{
			TArray<FVector2D> Dirs;
			for (const FMember& M : Node.Members)
			{
				const FVector2D& U = Paint[M.Road].U;
				if (M.End != 1)
				{
					Dirs.Add(U);
				}
				if (M.End != 0)
				{
					Dirs.Add(-U);
				}
			}
			if (Dirs.Num() <= 1)
			{
				for (const FMember& M : Node.Members)
				{
					if (M.End < 2)
					{
						FRoadPaint& RP = Paint[M.Road];
						RP.Trim[M.End] = FMath::Max(RP.Trim[M.End], DeadEndTrimM);
					}
				}
				continue;
			}
			if (Dirs.Num() == 2 && FVector2D::DotProduct(Dirs[0], Dirs[1]) <= StraightDot)
			{
				continue; // one street running straight on through a joint in its segments
			}
			for (const FMember& M : Node.Members)
			{
				double CrossHalf = 0.0;
				for (const FMember& Other : Node.Members)
				{
					if (Other.Road != M.Road)
					{
						CrossHalf = FMath::Max(CrossHalf, Roads[Other.Road].RoadWidthM * 0.5);
					}
				}
				const double JunctionTrim = CrossHalf + TrimPadM;
				FRoadPaint& RP = Paint[M.Road];
				if (M.End < 2)
				{
					RP.Trim[M.End] = FMath::Max(RP.Trim[M.End], JunctionTrim);
					RP.bJunction[M.End] = true;
					Crossings.Add(FCrossing{ M.Road, M.End });
					continue;
				}
				// a street running through: its edge lines open where the side streets come in; a full crossing opens all
				uint8 Lines = 0;
				for (const FMember& Other : Node.Members)
				{
					if (Other.Road == M.Road)
					{
						continue;
					}
					const FRoadPaint& OP = Paint[Other.Road];
					const FVector2D Out = Other.End == 0 ? OP.U : (Other.End == 1 ? -OP.U : OP.V);
					const double Side = FVector2D::DotProduct(Out, RP.V);
					if (Other.End == 2)
					{
						Lines = static_cast<uint8>(Lines | GapRightEdge | GapLeftEdge);
					}
					else if (Side > 0.2)
					{
						Lines = static_cast<uint8>(Lines | GapRightEdge);
					}
					else if (Side < -0.2)
					{
						Lines = static_cast<uint8>(Lines | GapLeftEdge);
					}
				}
				if ((Lines & (GapRightEdge | GapLeftEdge)) == (GapRightEdge | GapLeftEdge))
				{
					Lines = static_cast<uint8>(Lines | GapCentre);
				}
				if (Lines != 0)
				{
					FGap Gap;
					Gap.S0 = M.S - JunctionTrim;
					Gap.S1 = M.S + JunctionTrim;
					Gap.Lines = Lines;
					RP.Gaps.Add(Gap);
				}
			}
		}

		TArray<FTransform> White;
		TArray<FTransform> Yellow;
		const double TopM = Layout.RoadY + MarkTopM;
		auto Room = [&White, &Yellow]() { return White.Num() + Yellow.Num() < MaxInstances; };
		auto Bar = [&TopM](TArray<FTransform>& Out, const FVector2D& From, const FVector2D& To, double WidthM)
		{
			Out.Add(SlabTransform(From, To, WidthM, TopM, MarkThickM));
		};

		// zebra crosswalks and stop bars where a street long enough comes into a junction
		TArray<FVector2D> Zebras;
		TArray<double> LineEnd[2];
		LineEnd[0].Init(0.0, NumRoads);
		LineEnd[1].Init(0.0, NumRoads);
		for (int32 I = 0; I < NumRoads; ++I)
		{
			LineEnd[0][I] = Paint[I].Trim[0];
			LineEnd[1][I] = Paint[I].Trim[1];
		}
		for (const FCrossing& X : Crossings)
		{
			const FMACityRoad& R = Roads[X.Road];
			const FRoadPaint& RP = Paint[X.Road];
			if (!IsMarked(R) || R.RoadWidthM < 5.5 || RP.Length - RP.Trim[0] - RP.Trim[1] < CrosswalkMinLenM || !Room())
			{
				continue;
			}
			const FVector2D Origin = X.End == 0 ? R.A : R.B;
			const FVector2D In = X.End == 0 ? RP.U : -RP.U;
			const FVector2D Across = RightOf(In);
			const double Centre = RP.Trim[X.End] + ZebraBackM;
			const FVector2D Mid = Origin + In * Centre;
			bool bTaken = false;
			for (const FVector2D& Z : Zebras)
			{
				bTaken = bTaken || FVector2D::DistSquared(Z, Mid) < CrosswalkDedupeM * CrosswalkDedupeM;
			}
			if (bTaken)
			{
				continue;
			}
			Zebras.Add(Mid);
			const double Half = R.RoadWidthM * 0.5 - 0.5;
			const int32 Count = FMath::Max(1, FMath::FloorToInt32((Half * 2.0 - ZebraBarWideM) / ZebraPitchM) + 1);
			const double Span = (Count - 1) * ZebraPitchM;
			for (int32 K = 0; K < Count; ++K)
			{
				const FVector2D At = Mid + Across * (-Span * 0.5 + K * ZebraPitchM);
				Bar(White, At - In * (ZebraBarLongM * 0.5), At + In * (ZebraBarLongM * 0.5), ZebraBarWideM);
			}
			// the stop bar across the half the traffic comes in on: travelling -In, its right is RightOf(-In)
			const double StopAt = Centre + ZebraBarLongM * 0.5 + StopBarBehindM + StopBarThickM * 0.5;
			const FVector2D Stop = Origin + In * StopAt + RightOf(-In) * (R.RoadWidthM * 0.25);
			Bar(White, Stop - In * (StopBarThickM * 0.5), Stop + In * (StopBarThickM * 0.5), Half);
			LineEnd[X.End][X.Road] = StopAt + StopBarThickM * 0.5 + 0.3;
		}

		// the lines along each street, cut by its junctions
		auto Pieces = [](const FRoadPaint& RP, double S0, double S1, uint8 Line, TArray<FVector2D>& Out)
		{
			Out.Reset();
			if (S1 - S0 > 0.5)
			{
				Out.Add(FVector2D(S0, S1));
			}
			for (const FGap& Gap : RP.Gaps)
			{
				if ((Gap.Lines & Line) == 0)
				{
					continue;
				}
				TArray<FVector2D> Kept;
				for (const FVector2D& Piece : Out)
				{
					if (Gap.S1 <= Piece.X || Gap.S0 >= Piece.Y)
					{
						Kept.Add(Piece);
						continue;
					}
					if (Gap.S0 - Piece.X > 0.5)
					{
						Kept.Add(FVector2D(Piece.X, Gap.S0));
					}
					if (Piece.Y - Gap.S1 > 0.5)
					{
						Kept.Add(FVector2D(Gap.S1, Piece.Y));
					}
				}
				Out = MoveTemp(Kept);
			}
		};
		TArray<FVector2D> Spans;
		for (int32 I = 0; I < NumRoads && Room(); ++I)
		{
			const FMACityRoad& R = Roads[I];
			const FRoadPaint& RP = Paint[I];
			if (!RP.bValid || !IsMarked(R) || R.RoadWidthM < 5.5)
			{
				continue;
			}
			const double S0 = LineEnd[0][I];
			const double S1 = RP.Length - LineEnd[1][I];
			auto Point = [&R, &RP](double S, double Off) { return R.A + RP.U * S + RP.V * Off; };
			auto Solid = [&](TArray<FTransform>& Out, double Off, double WidthM, uint8 Line)
			{
				Pieces(RP, S0, S1, Line, Spans);
				for (const FVector2D& Piece : Spans)
				{
					if (Room())
					{
						Bar(Out, Point(Piece.X, Off), Point(Piece.Y, Off), WidthM);
					}
				}
			};
			auto Dashed = [&](double Off, double WidthM, double DashM, double GapM)
			{
				Pieces(RP, S0, S1, GapCentre, Spans);
				for (const FVector2D& Piece : Spans)
				{
					// centre the dashes in the piece so both ends look alike
					const int32 Dashes = FMath::FloorToInt32((Piece.Y - Piece.X + GapM) / (DashM + GapM));
					const double Start = Piece.X + (Piece.Y - Piece.X - (Dashes * (DashM + GapM) - GapM)) * 0.5;
					for (int32 K = 0; K < Dashes && Room(); ++K)
					{
						const double A = Start + K * (DashM + GapM);
						Bar(White, Point(A, Off), Point(A + DashM, Off), WidthM);
					}
				}
			};
			const double W = R.RoadWidthM;
			if (W >= 8.5 || R.bMainStreet)
			{
				// avenue: double yellow down the middle, solid white edges, and dashed lane lines when it is four lanes wide
				Solid(Yellow, 0.11, 0.12, GapCentre);
				Solid(Yellow, -0.11, 0.12, GapCentre);
				Solid(White, W * 0.5 - 0.35, 0.12, GapRightEdge);
				Solid(White, -(W * 0.5 - 0.35), 0.12, GapLeftEdge);
				if (W >= 10.5)
				{
					Dashed(W * 0.25, 0.13, 3.0, 4.5);
					Dashed(-W * 0.25, 0.13, 3.0, 4.5);
				}
			}
			else
			{
				// a side street: one dashed white centre line
				Dashed(0.0, 0.13, 2.8, 4.2);
			}
		}

		const int32 Total = White.Num() + Yellow.Num();
		if (Total > 0)
		{
			if (AActor* Actor = SpawnStageActor(World))
			{
				Tracked.Add(Actor);
				if (UStaticMesh* Cube = LoadBasicShape(TEXT("Cube")))
				{
					auto Layer = [&](const TCHAR* Name, const TCHAR* MaterialName, const FLinearColor& Fallback, const TArray<FTransform>& Instances)
					{
						if (Instances.Num() == 0)
						{
							return;
						}
						if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, Name, Cube, TEXT("NoCollision"), true, false))
						{
							Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
							Comp->SetCanEverAffectNavigation(false);
							Comp->bAffectDistanceFieldLighting = false;
							if (UMaterialInterface* Material = MarkMaterial(Comp, MaterialName, Fallback))
							{
								Comp->SetMaterial(0, Material);
							}
							Comp->AddInstances(Instances, false, false, true);
						}
					};
					Layer(TEXT("RoadMarksWhite"), TEXT("MI_CityRoadMarkWhite"), FLinearColor(0.72f, 0.71f, 0.67f), White);
					Layer(TEXT("RoadMarksYellow"), TEXT("MI_CityRoadMarkYellow"), FLinearColor(0.72f, 0.48f, 0.08f), Yellow);
				}
			}
		}
		UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage RoadMarkings: white=%d yellow=%d crosswalks=%d %.1f ms"),
			White.Num(), Yellow.Num(), Zebras.Num(), (FPlatformTime::Seconds() - T0) * 1000.0);
	}
}
