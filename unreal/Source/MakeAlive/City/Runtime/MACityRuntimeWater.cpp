// The ground and the water of the runtime city: the base slab cut along the shores, the sea, lakes and rivers lying
// lower, an unseen wall on the banks, and a deck with parapets wherever a road runs over water.
#include "City/Runtime/MACityRuntime.h"
#include "City/Runtime/MACityRuntimeParts.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

using namespace MACityParts;

namespace
{
	/** Top of the bed under the water, and the bottom of the ground. */
	const double BedY = -2.8;

	/** The set cells of a grid as rectangles, as few as a row-by-row sweep finds. */
	void MergeCells(TArray<uint8> Cells, int32 NumX, int32 NumZ, TArray<FIntRect>& Out)
	{
		for (int32 K = 0; K < NumZ; ++K)
		{
			for (int32 I = 0; I < NumX; ++I)
			{
				if (!Cells[K * NumX + I])
				{
					continue;
				}
				int32 W = 1, H = 1;
				while (I + W < NumX && Cells[K * NumX + I + W]) ++W;
				auto RowSet = [&](int32 Row)
				{
					for (int32 X = I; X < I + W; ++X)
					{
						if (!Cells[Row * NumX + X]) return false;
					}
					return true;
				};
				while (K + H < NumZ && RowSet(K + H)) ++H;
				for (int32 Z = K; Z < K + H; ++Z)
				{
					for (int32 X = I; X < I + W; ++X) Cells[Z * NumX + X] = 0;
				}
				Out.Add(FIntRect(I, K, I + W, K + H));
			}
		}
	}

	void AddRects(UHierarchicalInstancedStaticMeshComponent* Comp, const FMACityWater& Water, const TArray<FIntRect>& Rects,
		double TopM, double ThickM)
	{
		TArray<FTransform> Transforms;
		Transforms.Reserve(Rects.Num());
		for (const FIntRect& R : Rects)
		{
			const FVector2D A = Water.Corner(R.Min.X, R.Min.Y), B = Water.Corner(R.Max.X, R.Max.Y);
			Transforms.Add(RectSlabTransform(A.X, A.Y, B.X, B.Y, TopM, ThickM));
		}
		if (Comp && Transforms.Num() > 0)
		{
			Comp->AddInstances(Transforms, false, false, true);
		}
	}

	/** An unseen wall: it stops bodies, and lets bullets, sight and the camera through. */
	void BlockBodies(UPrimitiveComponent* Comp)
	{
		Comp->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		Comp->SetCollisionObjectType(ECC_WorldStatic);
		Comp->SetCollisionResponseToAllChannels(ECR_Ignore);
		// Survivor and Zombie are the project's channels 6 and 7 (DefaultEngine.ini)
		for (const ECollisionChannel Channel : { ECC_Pawn, ECC_Vehicle, ECC_PhysicsBody, ECC_GameTraceChannel6, ECC_GameTraceChannel7 })
		{
			Comp->SetCollisionResponseToChannel(Channel, ECR_Block);
		}
		Comp->SetCanEverAffectNavigation(false);
	}

	/** The ground a road takes, pavements and all: from Lo to Hi metres along it, Half to each side. An end that
	 *  joins another road reaches Half further, to close the corner; one that joins nothing stops where it is. */
	struct FStrip
	{
		FVector2D A, U;
		double Length = 0.0, Lo = 0.0, Hi = 0.0, Half = 0.0;

		FVector2D At(double S) const { return A + U * S; }
		bool Contains(const FVector2D& P, double Margin) const
		{
			const double S = FVector2D::DotProduct(P - A, U), Off = FMath::Abs(FVector2D::CrossProduct(U, P - A));
			return S > Lo - Margin && S < Hi + Margin && Off < Half + Margin;
		}
	};

	bool OnRoad(const TArray<FStrip>& Strips, const FVector2D& P, double Margin, int32 Skip = INDEX_NONE)
	{
		for (int32 J = 0; J < Strips.Num(); ++J)
		{
			if (J != Skip && Strips[J].Length >= 1.0 && Strips[J].Contains(P, Margin))
			{
				return true;
			}
		}
		return false;
	}

	/** One strip per road, in the roads' order (a road too short to draw keeps an empty one). */
	TArray<FStrip> StripsOf(const TArray<FMACityRoad>& Roads)
	{
		TArray<FStrip> Strips;
		Strips.SetNum(Roads.Num());
		for (int32 R = 0; R < Roads.Num(); ++R)
		{
			const FMACityRoad& Road = Roads[R];
			FStrip& Strip = Strips[R];
			Strip.Length = FVector2D::Distance(Road.A, Road.B);
			Strip.A = Road.A;
			Strip.U = (Road.B - Road.A).GetSafeNormal();
			Strip.Half = Road.RoadWidthM * 0.5 + Road.CurbWidthM;
			Strip.Hi = Strip.Length;
		}
		for (int32 R = 0; R < Strips.Num(); ++R)
		{
			auto Joins = [&Roads, &Strips, R](const FVector2D& End)
			{
				for (int32 J = 0; J < Roads.Num(); ++J)
				{
					if (J != R && FVector2D::Distance(End, FMath::ClosestPointOnSegment2D(End, Roads[J].A, Roads[J].B)) < Strips[J].Half + 0.6)
					{
						return true;
					}
				}
				return false;
			};
			FStrip& Strip = Strips[R];
			Strip.Lo = Joins(Roads[R].A) ? -Strip.Half : -0.5;
			Strip.Hi = Strip.Length + (Joins(Roads[R].B) ? Strip.Half : 0.5);
		}
		return Strips;
	}

	/** The stretches of A-B where Keep holds, tried about every metre. */
	void Stretches(const FVector2D& A, const FVector2D& B, TFunctionRef<bool(const FVector2D&)> Keep,
		TArray<TPair<FVector2D, FVector2D>>& Out)
	{
		const double Len = FVector2D::Distance(A, B);
		const int32 Steps = FMath::Max(1, FMath::CeilToInt32(Len));
		int32 From = INDEX_NONE;
		for (int32 S = 0; S <= Steps; ++S)
		{
			const bool bKeep = Keep(FMath::Lerp(A, B, (S + (S < Steps ? 0.5 : -0.5)) / Steps));
			if (S < Steps && bKeep && From == INDEX_NONE)
			{
				From = S;
			}
			else if ((S == Steps || !bKeep) && From != INDEX_NONE)
			{
				Out.Emplace(FMath::Lerp(A, B, static_cast<double>(From) / Steps), FMath::Lerp(A, B, static_cast<double>(S) / Steps));
				From = INDEX_NONE;
			}
		}
	}
}

void UMACityRuntimeSubsystem::SpawnGround()
{
	const double T0 = FPlatformTime::Seconds();
	const FVector2D Min = Layout.Ground.MinM;
	const FVector2D Max = Layout.Ground.MaxM;
	ShoreEdges.Reset();
	Water.Init(Layout);
	UStaticMesh* Cube = LoadBasicShape(TEXT("Cube"));
	AActor* Actor = (Max.X > Min.X && Max.Y > Min.Y && Cube) ? SpawnStageActor(GetWorld()) : nullptr;
	if (Actor)
	{
		TrackActor(Actor);
		const double Top = Layout.Ground.YM;
		const double Thick = Top - FMath::Min(BedY, Top - 1.0);
		UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("GroundBase"), Cube, TEXT("MA_SimpleWorld"), true, true);
		if (Comp && !Water.HasWater())
		{
			Comp->AddInstances({ RectSlabTransform(Min.X, Min.Y, Max.X, Max.Y, Top, Thick) }, false, false, true);
			Stats.GroundSlabs = 1;
		}
		else if (Comp)
		{
			// whole cells of land are slabs; a cell the shore runs through gets just its dry part, and a bank
			const int32 NumX = Water.NumX(), NumZ = Water.NumZ();
			TArray<uint8> Solid;
			Solid.Init(0, NumX * NumZ);
			TArray<FVector> Verts, Normals;
			TArray<FVector2D> Uvs;
			TArray<int32> Tris;
			auto Vert = [&](const FVector2D& P, double Y, const FVector& Normal)
			{
				Normals.Add(Normal);
				// the cube's own material, as on the slabs: its pattern follows these, so keep them as wide as a slab's
				Uvs.Add(P / 1000.0);
				return Verts.Add(FVector(P.X, P.Y, Y) * 100.0);
			};
			auto Fan = [&](TConstArrayView<FVector2D> Poly)
			{
				const int32 First = Vert(Poly[0], Top, FVector::UpVector);
				for (int32 N = 1; N < Poly.Num(); ++N) Vert(Poly[N], Top, FVector::UpVector);
				for (int32 N = 1; N + 1 < Poly.Num(); ++N)
				{
					Tris.Append({ First, First + N + 1, First + N });
				}
			};
			auto Bank = [&](const FVector2D& A, const FVector2D& B)
			{
				if (FVector2D::DistSquared(A, B) < 0.01)
				{
					return;
				}
				const FVector2D D = (B - A).GetSafeNormal();
				const FVector Out(D.Y, -D.X, 0.0);
				const int32 At = Vert(A, Top, Out);
				Vert(B, Top, Out);
				Vert(B, BedY, Out);
				Vert(A, BedY, Out);
				Tris.Append({ At, At + 1, At + 2, At, At + 2, At + 3 });
				ShoreEdges.Emplace(A, B);
			};
			for (int32 K = 0; K < NumZ; ++K)
			{
				for (int32 I = 0; I < NumX; ++I)
				{
					const FVector2D C[4] = { Water.Corner(I, K), Water.Corner(I + 1, K), Water.Corner(I + 1, K + 1), Water.Corner(I, K + 1) };
					const float V[4] = { Water.At(I, K), Water.At(I + 1, K), Water.At(I + 1, K + 1), Water.At(I, K + 1) };
					const int32 Dry = (V[0] <= 0.f) + (V[1] <= 0.f) + (V[2] <= 0.f) + (V[3] <= 0.f);
					if (Dry == 4)
					{
						Solid[K * NumX + I] = 1;
						continue;
					}
					if (Dry == 0)
					{
						continue;
					}
					++Stats.ShoreCells;
					// the dry part's outline, going round the cell; a bank runs from each way out of the land to the way back
					TArray<FVector2D, TInlineAllocator<6>> Poly;
					TArray<int32, TInlineAllocator<2>> Leaving;
					for (int32 E = 0; E < 4; ++E)
					{
						const int32 N = (E + 1) % 4;
						if (V[E] <= 0.f)
						{
							Poly.Add(C[E]);
						}
						if ((V[E] <= 0.f) != (V[N] <= 0.f))
						{
							if (V[E] <= 0.f)
							{
								Leaving.Add(Poly.Num());
							}
							Poly.Add(FMath::Lerp(C[E], C[N], static_cast<double>(V[E] / (V[E] - V[N]))));
						}
					}
					if (Leaving.Num() == 2 && V[0] + V[1] + V[2] + V[3] > 0.f)
					{
						// two dry corners facing each other across water
						for (const int32 L : Leaving)
						{
							const FVector2D Corner = Poly[(L + Poly.Num() - 1) % Poly.Num()];
							const FVector2D Out = Poly[L], Back = Poly[(L + Poly.Num() - 2) % Poly.Num()];
							const FVector2D Tri[3] = { Back, Corner, Out };
							Fan(MakeArrayView(Tri, 3));
							Bank(Out, Back);
						}
						continue;
					}
					Fan(MakeArrayView(Poly.GetData(), Poly.Num()));
					for (const int32 L : Leaving)
					{
						Bank(Poly[L], Poly[(L + 1) % Poly.Num()]);
					}
				}
			}
			TArray<FIntRect> Land;
			MergeCells(Solid, NumX, NumZ, Land);
			AddRects(Comp, Water, Land, Top, Thick);
			Stats.GroundSlabs = Land.Num();

			if (Tris.Num() > 0)
			{
				UProceduralMeshComponent* Shore = NewObject<UProceduralMeshComponent>(Actor, TEXT("GroundShore"));
				Actor->AddInstanceComponent(Shore);
				Shore->SetMobility(EComponentMobility::Movable);
				Shore->SetupAttachment(Actor->GetRootComponent());
				Shore->bUseComplexAsSimpleCollision = true;
				Shore->SetCollisionProfileName(TEXT("MA_SimpleWorld"));
				Shore->SetCanEverAffectNavigation(true);
				Shore->CreateMeshSection(0, Verts, Tris, Normals, Uvs, TArray<FColor>(), TArray<FProcMeshTangent>(), true);
				Shore->SetMaterial(0, Cube->GetMaterial(0));
				Shore->RegisterComponent();
			}
		}
	}
	Stats.GroundMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Ground: slabs=%d shore_cells=%d %.1f ms"), Stats.GroundSlabs,
		Stats.ShoreCells, Stats.GroundMs);
}

void UMACityRuntimeSubsystem::SpawnWater()
{
	const double T0 = FPlatformTime::Seconds();
	UStaticMesh* Cube = LoadBasicShape(TEXT("Cube"));
	AActor* Actor = (Water.HasWater() && Cube) ? SpawnStageActor(GetWorld()) : nullptr;
	if (Actor)
	{
		TrackActor(Actor);
		const double SurfaceY = Layout.Waters.Num() > 0 ? Layout.Waters[0].YM : -1.6;

		// the surface and the bed, under every cell that is not wholly land
		const int32 NumX = Water.NumX(), NumZ = Water.NumZ();
		TArray<uint8> Cells;
		Cells.Init(0, NumX * NumZ);
		for (int32 K = 0; K < NumZ; ++K)
		{
			for (int32 I = 0; I < NumX; ++I)
			{
				Cells[K * NumX + I] = Water.At(I, K) > 0.f || Water.At(I + 1, K) > 0.f || Water.At(I, K + 1) > 0.f || Water.At(I + 1, K + 1) > 0.f;
			}
		}
		TArray<FIntRect> Rects;
		MergeCells(Cells, NumX, NumZ, Rects);
		if (UHierarchicalInstancedStaticMeshComponent* Surface = MakeHism(Actor, TEXT("WaterSurface"), Cube, TEXT("NoCollision"), true, false))
		{
			UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr,
				TEXT("/Game/CityKit/Materials/M_CityWater.M_CityWater"), nullptr, LOAD_Quiet | LOAD_NoWarn);
			Surface->SetMaterial(0, Material);
			Surface->SetCanEverAffectNavigation(false);
			AddRects(Surface, Water, Rects, SurfaceY, 0.05);
		}
		if (UHierarchicalInstancedStaticMeshComponent* Bed = MakeHism(Actor, TEXT("WaterBed"), Cube, TEXT("MA_SimpleWorld"), true, false))
		{
			Bed->SetCanEverAffectNavigation(false);
			AddRects(Bed, Water, Rects, BedY, 0.2);
		}

		TArray<FTransform> Walls, Decks, Rails, Piers;
		auto Wall = [&Walls](const FVector2D& A, const FVector2D& B, double TopM, double BottomM)
		{
			const FVector2D D = (B - A).GetSafeNormal() * 0.15;
			Walls.Add(SlabTransform(A - D, B + D, 0.3, TopM, TopM - BottomM));
		};
		// the banks, open where a road goes on over them
		const TArray<FStrip> Strips = StripsOf(Layout.Roads);
		for (const TPair<FVector2D, FVector2D>& Edge : ShoreEdges)
		{
			TArray<TPair<FVector2D, FVector2D>> Open;
			Stretches(Edge.Key, Edge.Value, [&Strips](const FVector2D& P) { return !OnRoad(Strips, P, 0.2); }, Open);
			for (const TPair<FVector2D, FVector2D>& Piece : Open)
			{
				Wall(Piece.Key, Piece.Value, 2.0, BedY);
			}
		}

		// a deck under every stretch of road that has water under it, parapets on the sides that look down on it
		TArray<FVector2D> Ends;
		const double RailTop = Layout.PavementY + 1.1;
		auto Rail = [&](const FVector2D& A, const FVector2D& B, double Top)
		{
			Rails.Add(SlabTransform(A, B, 0.25, RailTop, RailTop - (Top - 0.7)));
			Wall(A, B, 2.4, RailTop);
		};
		for (int32 R = 0; R < Strips.Num(); ++R)
		{
			const FStrip& Strip = Strips[R];
			const double Len = Strip.Length, Half = Strip.Half;
			if (Len < 1.0)
			{
				continue;
			}
			const FVector2D Right(-Strip.U.Y, Strip.U.X);
			auto At = [&Strip](double S) { return Strip.At(S); };
			const int32 Steps = FMath::Max(1, FMath::CeilToInt32(Len / 2.0));
			TArray<TPair<double, double>> Spans;
			for (int32 S = 0; S <= Steps; ++S)
			{
				const double D = Len * S / Steps;
				if (!(Water.IsWet(At(D)) || Water.IsWet(At(D) + Right * Half) || Water.IsWet(At(D) - Right * Half)))
				{
					continue;
				}
				if (Spans.Num() > 0 && D - Spans.Last().Value < 8.0)
				{
					Spans.Last().Value = D;
				}
				else
				{
					Spans.Emplace(D, D);
				}
			}
			const double Top = -0.02 - (R % 5) * 0.002;
			for (const TPair<double, double>& Span : Spans)
			{
				const double S0 = FMath::Max(Strip.Lo, Span.Key - 3.0), S1 = FMath::Min(Strip.Hi, Span.Value + 3.0);
				Decks.Add(SlabTransform(At(S0), At(S1), Half * 2.0 + 0.6, Top, 0.7));
				// a crossing drawn as several road segments is still one bridge
				const bool bSame = Ends.ContainsByPredicate([&](const FVector2D& E)
				{
					return FVector2D::Distance(E, At(S0)) < 10.0 || FVector2D::Distance(E, At(S1)) < 10.0;
				});
				Stats.Bridges += bSame ? 0 : 1;
				Stats.BridgeM += Span.Value - Span.Key;
				Ends.Add(At(S0));
				Ends.Add(At(S1));
				for (double S = Span.Key + 7.0; S < Span.Value - 3.0; S += 16.0)
				{
					if (Water.IsWet(At(S)))
					{
						Piers.Add(SlabTransform(At(S - 0.6), At(S + 0.6), FMath::Max(1.0, Half * 2.0 - 1.0), Top - 0.7, Top - 0.7 - BedY));
					}
				}
				for (const double Side : { -1.0, 1.0 })
				{
					const FVector2D Off = Right * (Side * (Half + 0.15));
					TArray<TPair<FVector2D, FVector2D>> Railed;
					Stretches(At(S0) + Off, At(S1) + Off, [&](const FVector2D& P)
					{
						return (Water.IsWet(P) || Water.IsWet(P + Right * (Side * 1.5))) && !OnRoad(Strips, P, -0.05, R);
					}, Railed);
					for (const TPair<FVector2D, FVector2D>& Piece : Railed)
					{
						Rail(Piece.Key, Piece.Value, Top);
					}
				}
			}
			// a road that stops out over the water gets a parapet across its end
			for (const double End : { 0.0, Len })
			{
				const double Past = End > 0.0 ? 1.0 : -1.0;
				const bool bJoins = End > 0.0 ? Strip.Hi > Len + 1.0 : Strip.Lo < -1.0;
				if (!bJoins && Water.IsWet(At(End + Past)))
				{
					const FVector2D Across = Right * (Half + 0.15), Middle = At(End + Past * 0.6);
					TArray<TPair<FVector2D, FVector2D>> Capped;
					Stretches(Middle - Across, Middle + Across, [&](const FVector2D& P) { return !OnRoad(Strips, P, -0.05, R); }, Capped);
					for (const TPair<FVector2D, FVector2D>& Piece : Capped)
					{
						Rail(Piece.Key, Piece.Value, Top);
					}
				}
			}
		}

		auto Stage = [&](const TCHAR* Name, const TArray<FTransform>& Transforms, bool bNav)
		{
			if (Transforms.Num() == 0)
			{
				return;
			}
			if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, Name, Cube, TEXT("MA_SimpleWorld"), true, true))
			{
				Comp->SetCanEverAffectNavigation(bNav);
				Comp->AddInstances(Transforms, false, false, true);
			}
		};
		Stage(TEXT("BridgeDecks"), Decks, true);
		Stage(TEXT("BridgeParapets"), Rails, true);
		Stage(TEXT("BridgePiers"), Piers, false);
		if (Walls.Num() > 0)
		{
			if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("ShoreWalls"), Cube, TEXT("NoCollision"), false, false))
			{
				BlockBodies(Comp);
				Comp->AddInstances(Walls, false, false, true);
				Stats.ShoreWalls = Walls.Num();
			}
		}

		for (const FMACityBuilding& B : Layout.Buildings)
		{
			const bool bWet = B.Footprint.ContainsByPredicate([this](const FVector2D& P) { return Water.IsWet(P); });
			Stats.WetBuildings += bWet ? 1 : 0;
		}
	}
	Stats.WaterMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Water: walls=%d bridges=%d (%.0f m) wet_buildings=%d wet_trees=%d wet_lamps=%d %.1f ms"),
		Stats.ShoreWalls, Stats.Bridges, Stats.BridgeM, Stats.WetBuildings, Stats.WetTrees, Stats.WetLamps, Stats.WaterMs);
}

bool UMACityRuntimeSubsystem::CheckWater() const
{
	UWorld* World = GetWorld();
	const FCollisionShape Body = FCollisionShape::MakeCapsule(34.f, 88.f);
	int32 Floor = 0, Holes = 0, Walked = 0, Blocked = 0, Banks = 0, Leaks = 0;
	auto Blocks = [&](const FVector2D& A, const FVector2D& B, FString* What = nullptr)
	{
		FHitResult Hit;
		const bool bHit = World->SweepSingleByChannel(Hit, FVector(A.X, A.Y, 1.1) * 100.0, FVector(B.X, B.Y, 1.1) * 100.0,
			FQuat::Identity, ECC_Pawn, Body);
		if (bHit && What && Hit.GetComponent())
		{
			*What = FString::Printf(TEXT("%s at (%.0f, %.0f)"), *Hit.GetComponent()->GetName(), Hit.ImpactPoint.X / 100.0, Hit.ImpactPoint.Y / 100.0);
		}
		return bHit;
	};
	FString First;
	const TArray<FStrip> Strips = StripsOf(Layout.Roads);
	for (int32 R = 0; R < Layout.Roads.Num(); ++R)
	{
		const FMACityRoad& Road = Layout.Roads[R];
		const double Len = FVector2D::Distance(Road.A, Road.B);
		if (Len < 1.0)
		{
			continue;
		}
		const FVector2D U = (Road.B - Road.A) / Len, Right(-U.Y, U.X);
		const double Lane = FMath::Max(0.0, Road.RoadWidthM * 0.5 - 0.6);
		for (double S = 0.0; S + 2.0 <= Len; S += 2.0)
		{
			const FVector2D P = Road.A + U * S;
			if (!Water.IsWet(P))
			{
				continue;
			}
			FHitResult Hit;
			const bool bFloor = World->LineTraceSingleByChannel(Hit, FVector(P.X, P.Y, 2.0) * 100.0, FVector(P.X, P.Y, -3.0) * 100.0, ECC_Pawn)
				&& Hit.ImpactPoint.Z > -15.0;
			++(bFloor ? Floor : Holes);
			for (const double Offset : { -Lane, 0.0, Lane })
			{
				++Walked;
				FString What;
				if (Blocks(P + Right * Offset, P + Right * Offset + U * 2.0, &What))
				{
					++Blocked;
					First = First.IsEmpty() ? What : First;
				}
			}
		}
	}
	for (const TPair<FVector2D, FVector2D>& Edge : ShoreEdges)
	{
		const FVector2D Mid = (Edge.Key + Edge.Value) * 0.5, D = (Edge.Value - Edge.Key).GetSafeNormal(), Out(D.Y, -D.X);
		if (OnRoad(Strips, Mid, 1.5))
		{
			continue;
		}
		++Banks;
		Leaks += Blocks(Mid - Out * 1.2, Mid + Out * 1.2) ? 0 : 1;
	}
	// and off the end of a road that stops over the water
	for (const FStrip& Strip : Strips)
	{
		for (const double End : { 0.0, Strip.Length })
		{
			const double Past = End > 0.0 ? 1.0 : -1.0;
			const bool bJoins = End > 0.0 ? Strip.Hi > Strip.Length + 1.0 : Strip.Lo < -1.0;
			if (Strip.Length >= 1.0 && !bJoins && Water.IsWet(Strip.At(End + Past)))
			{
				++Banks;
				Leaks += Blocks(Strip.At(End - Past * 1.0), Strip.At(End + Past * 1.4)) ? 0 : 1;
			}
		}
	}
	const bool bOk = Holes == 0 && Blocked == 0 && Leaks == 0;
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME water check %s: deck points=%d holes=%d, road sweeps=%d blocked=%d %s, bank pieces=%d open=%d"),
		bOk ? TEXT("OK") : TEXT("FAIL"), Floor, Holes, Walked, Blocked, *First, Banks, Leaks);
	return bOk;
}
