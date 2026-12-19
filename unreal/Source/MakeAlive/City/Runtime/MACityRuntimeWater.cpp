// The ground and the water of the runtime city: one mesh over the lie of the land (City/Generate/MACityTerrain), the
// sea, lakes and rivers lying lower, an unseen wall on the banks, and a deck with parapets wherever a road runs over
// water.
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
	/** The bottom of the piers and of the walls that close the banks. */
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

	/** A closed ring round the map, Out metres past its edge: its points, and where each lies round it (0..4, one per
	 *  side: from the corner at the lowest X and Y towards higher X first, then higher Y, then back). The map's own
	 *  rim (Out 0) is the ground mesh's edge corners, with their grid indices. */
	struct FGroundRing
	{
		TArray<FVector2D> Points;
		TArray<double> Turn;
		TArray<FIntPoint> Corners;
		double Out = 0.0;
	};

	FGroundRing GroundRimRing(const FMACityWater& Water)
	{
		FGroundRing Ring;
		const int32 NumX = Water.NumX(), NumZ = Water.NumZ();
		const FVector2D Lo = Water.Corner(0, 0), Hi = Water.Corner(NumX, NumZ);
		const double W = FMath::Max(Hi.X - Lo.X, 1e-3), H = FMath::Max(Hi.Y - Lo.Y, 1e-3);
		auto Add = [&](int32 I, int32 K, double Turn)
		{
			Ring.Points.Add(Water.Corner(I, K));
			Ring.Turn.Add(Turn);
			Ring.Corners.Add(FIntPoint(I, K));
		};
		for (int32 I = 0; I < NumX; ++I)
		{
			Add(I, 0, (Water.Corner(I, 0).X - Lo.X) / W);
		}
		for (int32 K = 0; K < NumZ; ++K)
		{
			Add(NumX, K, 1.0 + (Water.Corner(NumX, K).Y - Lo.Y) / H);
		}
		for (int32 I = NumX; I > 0; --I)
		{
			Add(I, NumZ, 2.0 + (Hi.X - Water.Corner(I, NumZ).X) / W);
		}
		for (int32 K = NumZ; K > 0; --K)
		{
			Add(0, K, 3.0 + (Hi.Y - Water.Corner(0, K).Y) / H);
		}
		return Ring;
	}

	int32 GroundRingSegments(double Length, double SpacingM)
	{
		return FMath::Max(1, FMath::CeilToInt32(Length / SpacingM));
	}

	FGroundRing GroundOuterRing(const FVector2D& Lo, const FVector2D& Hi, double Out, double SpacingM)
	{
		FGroundRing Ring;
		Ring.Out = Out;
		const FVector2D A(Lo.X - Out, Lo.Y - Out), C(Hi.X + Out, Hi.Y + Out);
		const FVector2D Ends[5] = { A, FVector2D(C.X, A.Y), C, FVector2D(A.X, C.Y), A };
		for (int32 Side = 0; Side < 4; ++Side)
		{
			const int32 Segs = GroundRingSegments(FVector2D::Distance(Ends[Side], Ends[Side + 1]), SpacingM);
			for (int32 J = 0; J < Segs; ++J)
			{
				const double F = static_cast<double>(J) / Segs;
				Ring.Points.Add(FMath::Lerp(Ends[Side], Ends[Side + 1], F));
				Ring.Turn.Add(Side + F);
			}
		}
		return Ring;
	}

	/** Triangles between two rings (indices from their first vertices), walking both round together; and the side of
	 *  the map each triangle is on. */
	void ZipGroundRings(const FGroundRing& A, int32 FirstA, const FGroundRing& B, int32 FirstB, TArray<FIntVector>& Out, TArray<int32>& Sides)
	{
		const int32 NA = A.Points.Num(), NB = B.Points.Num();
		if (NA == 0 || NB == 0)
		{
			return;
		}
		int32 I = 0, J = 0;
		while (I < NA || J < NB)
		{
			const double NextA = I + 1 < NA ? A.Turn[I + 1] : 4.0;
			const double NextB = J + 1 < NB ? B.Turn[J + 1] : 4.0;
			Sides.Add(FMath::Clamp(FMath::FloorToInt32(A.Turn[I % NA]), 0, 3));
			if (I < NA && (J >= NB || NextA <= NextB))
			{
				Out.Add(FIntVector(FirstA + I % NA, FirstB + J % NB, FirstA + (I + 1) % NA));
				++I;
			}
			else
			{
				Out.Add(FIntVector(FirstA + I % NA, FirstB + J % NB, FirstB + (J + 1) % NB));
				++J;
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
	Terrain.Init(Layout, Water);
	GroundMap.Init(Layout, Water, Terrain);
	int32 SlopedCells = 0, OuterChunks = 0, OuterTris = 0;
	AActor* Actor = (Max.X > Min.X && Max.Y > Min.Y) ? SpawnStageActor(GetWorld()) : nullptr;
	if (Actor)
	{
		TrackActor(Actor);
		const int32 NumX = Water.NumX(), NumZ = Water.NumZ();
		const double BaseY = Terrain.BaseSurfaceM();

		// the banks: the line the water grid says the shore takes through each cell
		for (int32 K = 0; K < NumZ; ++K)
		{
			for (int32 I = 0; I < NumX; ++I)
			{
				const FVector2D C[4] = { Water.Corner(I, K), Water.Corner(I + 1, K), Water.Corner(I + 1, K + 1), Water.Corner(I, K + 1) };
				const float V[4] = { Water.At(I, K), Water.At(I + 1, K), Water.At(I + 1, K + 1), Water.At(I, K + 1) };
				const int32 Dry = (V[0] <= 0.f) + (V[1] <= 0.f) + (V[2] <= 0.f) + (V[3] <= 0.f);
				if (Dry < 4)
				{
					const double High = FMath::Max(FMath::Max(Terrain.WaterSurfaceAt(I, K), Terrain.WaterSurfaceAt(I + 1, K)),
						FMath::Max(Terrain.WaterSurfaceAt(I + 1, K + 1), Terrain.WaterSurfaceAt(I, K + 1)));
					SlopedCells += High > BaseY + 0.05 ? 1 : 0;
				}
				if (Dry == 0 || Dry == 4)
				{
					continue;
				}
				++Stats.ShoreCells;
				// where the line leaves the land and comes back to it, going round the cell
				TArray<FVector2D, TInlineAllocator<4>> Cross;
				TArray<bool, TInlineAllocator<4>> Leaves;
				for (int32 E = 0; E < 4; ++E)
				{
					const int32 N = (E + 1) % 4;
					if ((V[E] <= 0.f) != (V[N] <= 0.f))
					{
						Cross.Add(FMath::Lerp(C[E], C[N], static_cast<double>(V[E] / (V[E] - V[N]))));
						Leaves.Add(V[E] <= 0.f);
					}
				}
				// across water that parts two dry corners facing each other, each corner keeps its own bank
				const bool bApart = Cross.Num() == 4 && V[0] + V[1] + V[2] + V[3] > 0.f;
				for (int32 L = 0; L < Cross.Num(); ++L)
				{
					if (!Leaves[L])
					{
						continue;
					}
					const FVector2D To = Cross[(L + (bApart ? Cross.Num() - 1 : 1)) % Cross.Num()];
					if (FVector2D::DistSquared(Cross[L], To) >= 0.01)
					{
						ShoreEdges.Emplace(Cross[L], To);
					}
				}
			}
		}

		// the land's slope at a corner, from its neighbours (the map's rim and the land past it share these)
		auto CornerNormal = [this, NumX, NumZ](int32 I, int32 K)
		{
			const int32 W = FMath::Max(I - 1, 0), E = FMath::Min(I + 1, NumX), S = FMath::Max(K - 1, 0), N = FMath::Min(K + 1, NumZ);
			const double Dx = (Terrain.At(E, K) - Terrain.At(W, K)) / FMath::Max(1.0, Water.Corner(E, K).X - Water.Corner(W, K).X);
			const double Dz = (Terrain.At(I, N) - Terrain.At(I, S)) / FMath::Max(1.0, Water.Corner(I, N).Y - Water.Corner(I, S).Y);
			return FVector(-Dx, -Dz, 1.0).GetSafeNormal();
		};

		// the land itself, in pieces the camera can drop: grass, and the bed where a whole cell is under water
		const int32 Span = 32;
		UMaterialInterface* Grass = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/CityKit/Materials/MI_CityGrass.MI_CityGrass"), nullptr, LOAD_Quiet | LOAD_NoWarn);
		Grass = Weather(Grass, Actor, TEXT("Grass")); // muted olive at run time (MACityRuntimeParts.cpp)
		UMaterialInterface* Bed = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/CityKit/Materials/MI_CityBed.MI_CityBed"), nullptr, LOAD_Quiet | LOAD_NoWarn);
		for (int32 K0 = 0; K0 < NumZ; K0 += Span)
		{
			for (int32 I0 = 0; I0 < NumX; I0 += Span)
			{
				const int32 I1 = FMath::Min(I0 + Span, NumX), K1 = FMath::Min(K0 + Span, NumZ), Row = I1 - I0 + 1;
				TArray<FVector> Verts, Normals;
				TArray<FVector2D> Uvs;
				TArray<FColor> Blends;
				TArray<int32> Land, Under;
				for (int32 K = K0; K <= K1; ++K)
				{
					for (int32 I = I0; I <= I1; ++I)
					{
						const FVector2D P = Water.Corner(I, K);
						Verts.Add(FVector(P.X, P.Y, Terrain.At(I, K)) * 100.0);
						Normals.Add(CornerNormal(I, K));
						Uvs.Add(P / 1000.0);
						Blends.Add(GroundMap.Blend(I, K));
					}
				}
				for (int32 K = K0; K < K1; ++K)
				{
					for (int32 I = I0; I < I1; ++I)
					{
						const int32 A = (K - K0) * Row + (I - I0), B = A + 1, C = B + Row, D = A + Row;
						const bool bUnder = Water.At(I, K) > 0.f && Water.At(I + 1, K) > 0.f && Water.At(I + 1, K + 1) > 0.f && Water.At(I, K + 1) > 0.f;
						(bUnder ? Under : Land).Append({ A, C, B, A, D, C });
					}
				}
				// P326: the lake bed is its own component with navigation off, so the navmesh is built on dry land only
				for (int32 Part = 0; Part < 2; ++Part)
				{
					const TArray<int32>& Tris = Part == 0 ? Land : Under;
					if (Tris.Num() == 0)
					{
						continue;
					}
					const FString MeshName = Part == 0
						? FString::Printf(TEXT("Ground_%d_%d"), I0 / Span, K0 / Span)
						: FString::Printf(TEXT("GroundBed_%d_%d"), I0 / Span, K0 / Span);
					UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(Actor, *MeshName);
					Actor->AddInstanceComponent(Mesh);
					Mesh->SetMobility(EComponentMobility::Movable);
					Mesh->SetupAttachment(Actor->GetRootComponent());
					Mesh->bUseComplexAsSimpleCollision = true;
					Mesh->SetCollisionProfileName(TEXT("MA_SimpleWorld"));
					Mesh->SetCanEverAffectNavigation(Part == 0);
					Mesh->CreateMeshSection(0, Verts, Tris, Normals, Uvs, Blends, TArray<FProcMeshTangent>(), true);
					Mesh->SetMaterial(0, Part == 0 ? Grass : Bed);
					Mesh->RegisterComponent();
				}
				++Stats.GroundChunks;
			}
		}
		// P326: past the map's edge the land runs on to the horizon (3.5 km), with no town, no collision, no navigation:
		// rings round the map, 40 m apart out to 600 m, then 120 m apart. The first is stitched to the ground mesh's
		// own edge corners (same positions, same heights), so there is no crack between the two.
		const int32 OuterBudget = 24000;
		const double OuterReachM = 3500.0, NearReachM = 600.0;
		const FVector2D Lo = Water.Corner(0, 0), Hi = Water.Corner(NumX, NumZ);
		const FGroundRing Rim = GroundRimRing(Water);
		TArray<TPair<double, double>> Rings;
		for (double Scale = 1.0; Scale < 8.0; Scale *= 1.15)
		{
			Rings.Reset();
			for (double D = 40.0 * Scale; D < NearReachM - 1.0; D += 40.0 * Scale)
			{
				Rings.Emplace(D, 40.0 * Scale);
			}
			Rings.Emplace(NearReachM, 40.0 * Scale);
			for (double D = NearReachM + 120.0 * Scale; D < OuterReachM - 1.0; D += 120.0 * Scale)
			{
				Rings.Emplace(D, 120.0 * Scale);
			}
			Rings.Emplace(OuterReachM, 120.0 * Scale);
			// every band between two rings has as many triangles as the two have points
			int32 Estimate = Rim.Points.Num();
			for (int32 R = 0; R < Rings.Num(); ++R)
			{
				const double Wide = Hi.X - Lo.X + 2.0 * Rings[R].Key, Deep = Hi.Y - Lo.Y + 2.0 * Rings[R].Key;
				const int32 Count = 2 * (GroundRingSegments(Wide, Rings[R].Value) + GroundRingSegments(Deep, Rings[R].Value));
				Estimate += Count * (R + 1 < Rings.Num() ? 2 : 1);
			}
			if (Estimate <= OuterBudget)
			{
				break;
			}
		}
		TArray<FGroundRing> Loops;
		Loops.Add(Rim);
		for (const TPair<double, double>& Ring : Rings)
		{
			Loops.Add(GroundOuterRing(Lo, Hi, Ring.Key, Ring.Value));
		}
		// the colours: the rim's own near the edge, then grass, woods on the hillsides and pebbles down by the sea
		const double Sx = (Layout.Seed % 613) * 0.37 + 5.3, Sz = (Layout.Seed % 587) * 0.41 + 2.1;
		auto Byte = [](double V) { return static_cast<uint8>(FMath::RoundToInt32(FMath::Clamp(V, 0.0, 1.0) * 255.0)); };
		auto OuterBlend = [&](const FVector2D& P, double H, double Out)
		{
			const double Shore = 1.0 - FMath::SmoothStep(BaseY + 0.4, BaseY + 3.0, H);
			const double Canopy = 0.6 * FMath::PerlinNoise2D(FVector2D(P.X / 310.0 + Sx, P.Y / 310.0 + Sz))
				+ 0.4 * FMath::PerlinNoise2D(FVector2D(P.X / 95.0 - Sz, P.Y / 95.0 + Sx));
			const double Wood = FMath::Clamp((Canopy + 0.12) * 2.4, 0.0, 1.0) * FMath::SmoothStep(Terrain.PlaneM() + 2.0, Terrain.PlaneM() + 14.0, H) * (1.0 - Shore);
			const double Patch = FMath::Clamp((FMath::PerlinNoise2D(FVector2D(P.X / 57.0 + Sz, P.Y / 57.0 - Sx)) - 0.2) * 2.5, 0.0, 1.0);
			const double Dirt = Patch * 0.7 * (1.0 - Wood) * (1.0 - Shore);
			const FColor Far(0, Byte(Wood), Byte(Shore), Byte(Dirt));
			const int32 Ic = FMath::Clamp(FMath::RoundToInt32((P.X - Lo.X) / Water.Step()), 0, NumX);
			const int32 Kc = FMath::Clamp(FMath::RoundToInt32((P.Y - Lo.Y) / Water.Step()), 0, NumZ);
			const FColor Near = GroundMap.Blend(Ic, Kc);
			const double T = FMath::SmoothStep(0.0, 200.0, Out);
			auto Mix = [T](uint8 A, uint8 B) { return static_cast<uint8>(FMath::RoundToInt32(FMath::Lerp(static_cast<double>(A), static_cast<double>(B), T))); };
			return FColor(Mix(Near.R, Far.R), Mix(Near.G, Far.G), Mix(Near.B, Far.B), Mix(Near.A, Far.A));
		};
		TArray<FVector> OuterVerts, OuterNormals;
		TArray<FVector2D> OuterUvs;
		TArray<FColor> OuterColors;
		TArray<double> OuterHeights;
		TArray<int32> Firsts;
		for (int32 L = 0; L < Loops.Num(); ++L)
		{
			const FGroundRing& Ring = Loops[L];
			Firsts.Add(OuterVerts.Num());
			const double Half = L > 0 ? FMath::Max(10.0, Rings[L - 1].Value * 0.5) : 0.0;
			for (int32 J = 0; J < Ring.Points.Num(); ++J)
			{
				const FVector2D P = Ring.Points[J];
				double H = 0.0;
				if (L == 0)
				{
					// the rim: exactly the ground mesh's own corners
					const FIntPoint C = Ring.Corners[J];
					H = Terrain.At(C.X, C.Y);
					OuterNormals.Add(CornerNormal(C.X, C.Y));
					OuterColors.Add(GroundMap.Blend(C.X, C.Y));
				}
				else
				{
					H = Terrain.SampleOuterHeight(P);
					const double Dx = (Terrain.SampleOuterHeight(P + FVector2D(Half, 0.0)) - Terrain.SampleOuterHeight(P - FVector2D(Half, 0.0))) / (2.0 * Half);
					const double Dz = (Terrain.SampleOuterHeight(P + FVector2D(0.0, Half)) - Terrain.SampleOuterHeight(P - FVector2D(0.0, Half))) / (2.0 * Half);
					OuterNormals.Add(FVector(-Dx, -Dz, 1.0).GetSafeNormal());
					OuterColors.Add(OuterBlend(P, H, Ring.Out));
				}
				OuterVerts.Add(FVector(P.X, P.Y, H) * 100.0);
				OuterUvs.Add(P / 1000.0);
				OuterHeights.Add(H);
			}
		}
		// the bands, in pieces by distance and by side: each its own component, so the camera drops what it cannot see
		TMap<int32, TArray<int32>> Pieces;
		TMap<int32, double> PieceReach;
		TArray<int32> SeaTris;
		for (int32 L = 0; L + 1 < Loops.Num(); ++L)
		{
			TArray<FIntVector> Tris;
			TArray<int32> Sides;
			ZipGroundRings(Loops[L], Firsts[L], Loops[L + 1], Firsts[L + 1], Tris, Sides);
			const int32 Group = L == 0 ? 0 : 1 + (L - 1) / 6;
			for (int32 T = 0; T < Tris.Num(); ++T)
			{
				int32 A = Tris[T].X, B = Tris[T].Y, C = Tris[T].Z;
				const FVector& Pa = OuterVerts[A];
				const FVector& Pb = OuterVerts[B];
				const FVector& Pc = OuterVerts[C];
				// wound the way the ground mesh is (clockwise seen from above)
				const double Turn = (Pb.X - Pa.X) * (Pc.Y - Pa.Y) - (Pb.Y - Pa.Y) * (Pc.X - Pa.X);
				if (FMath::Abs(Turn) < 1.0)
				{
					continue;
				}
				if (Turn > 0.0)
				{
					Swap(B, C);
				}
				const int32 Key = Group * 4 + Sides[T];
				Pieces.FindOrAdd(Key).Append({ A, B, C });
				double& Reach = PieceReach.FindOrAdd(Key);
				Reach = FMath::Max(Reach, Loops[L + 1].Out);
				if (FMath::Min3(OuterHeights[A], OuterHeights[B], OuterHeights[C]) < BaseY - 0.05)
				{
					SeaTris.Append({ A, B, C });
				}
			}
		}
		TArray<int32> Local;
		Local.Init(INDEX_NONE, OuterVerts.Num());
		auto OuterMesh = [&](const FString& MeshName, const TArray<int32>& Tris, UMaterialInterface* Material, bool bShadow, bool bFlatSea)
		{
			TArray<FVector> Verts, Normals;
			TArray<FVector2D> Uvs;
			TArray<FColor> Blends;
			TArray<int32> Indices;
			TArray<int32> Used;
			Indices.Reserve(Tris.Num());
			for (const int32 G : Tris)
			{
				if (Local[G] == INDEX_NONE)
				{
					Local[G] = Verts.Num();
					Used.Add(G);
					const FVector& V = OuterVerts[G];
					Verts.Add(bFlatSea ? FVector(V.X, V.Y, BaseY * 100.0) : V);
					Normals.Add(bFlatSea ? FVector::UpVector : OuterNormals[G]);
					Uvs.Add(bFlatSea ? FVector2D(V.X, V.Y) / 1000.0 : OuterUvs[G]);
					Blends.Add(OuterColors[G]);
				}
				Indices.Add(Local[G]);
			}
			for (const int32 G : Used)
			{
				Local[G] = INDEX_NONE;
			}
			UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(Actor, *MeshName);
			Actor->AddInstanceComponent(Mesh);
			Mesh->SetMobility(EComponentMobility::Movable);
			Mesh->SetupAttachment(Actor->GetRootComponent());
			Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Mesh->SetCollisionProfileName(TEXT("NoCollision"));
			Mesh->SetCanEverAffectNavigation(false);
			Mesh->SetCastShadow(bShadow);
			Mesh->CreateMeshSection(0, Verts, Indices, Normals, Uvs, Blends, TArray<FProcMeshTangent>(), false);
			Mesh->SetMaterial(0, Material);
			Mesh->RegisterComponent();
			++OuterChunks;
			OuterTris += Indices.Num() / 3;
		};
		for (const TPair<int32, TArray<int32>>& Piece : Pieces)
		{
			// the near rings keep their shadows on the hills by the map; the far ones go without
			OuterMesh(FString::Printf(TEXT("GroundOuter_%d_%d"), Piece.Key / 4, Piece.Key % 4), Piece.Value, Grass,
				PieceReach.FindRef(Piece.Key) <= NearReachM + 1.0, false);
		}
		if (SeaTris.Num() > 0)
		{
			// and the sea goes on out over the bed that sinks under it
			UMaterialInterface* SeaMaterial = LoadObject<UMaterialInterface>(nullptr,
				TEXT("/Game/CityKit/Materials/M_CityWater.M_CityWater"), nullptr, LOAD_Quiet | LOAD_NoWarn);
			OuterMesh(TEXT("OuterSea"), SeaTris, SeaMaterial, false, true);
		}
		if (!Grass || !Bed)
		{
			UE_LOG(LogTemp, Warning, TEXT("CITYRUNTIME no ground material: run tools\\city.ps1 -Only kit"));
		}
	}
	Stats.GroundMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Ground: chunks=%d shore_cells=%d top=%.0f m at (%.0f, %.0f) outer_chunks=%d outer_tris=%d sloped_river_cells=%d %.1f ms"),
		Stats.GroundChunks, Stats.ShoreCells, Terrain.TopM(), Terrain.Peak().X, Terrain.Peak().Y, OuterChunks, OuterTris, SlopedCells, Stats.GroundMs);
}

void UMACityRuntimeSubsystem::SpawnWater()
{
	const double T0 = FPlatformTime::Seconds();
	UStaticMesh* Cube = LoadBasicShape(TEXT("Cube"));
	int32 SlopedWaterCells = 0;
	AActor* Actor = (Water.HasWater() && Cube) ? SpawnStageActor(GetWorld()) : nullptr;
	if (Actor)
	{
		TrackActor(Actor);
		const double SurfaceY = Layout.Waters.Num() > 0 ? Layout.Waters[0].YM : -1.6;

		// the surface, over every cell that is not wholly land (the ground mesh is the bed): flat water in merged slabs,
		// the rivers' sloped stretches upstream as one mesh that follows their surface down the valley
		const int32 NumX = Water.NumX(), NumZ = Water.NumZ();
		UMaterialInterface* WaterMaterial = LoadObject<UMaterialInterface>(nullptr,
			TEXT("/Game/CityKit/Materials/M_CityWater.M_CityWater"), nullptr, LOAD_Quiet | LOAD_NoWarn);
		TArray<uint8> Cells;
		Cells.Init(0, NumX * NumZ);
		TArray<FIntPoint> Sloped;
		for (int32 K = 0; K < NumZ; ++K)
		{
			for (int32 I = 0; I < NumX; ++I)
			{
				if (!(Water.At(I, K) > 0.f || Water.At(I + 1, K) > 0.f || Water.At(I, K + 1) > 0.f || Water.At(I + 1, K + 1) > 0.f))
				{
					continue;
				}
				const double High = FMath::Max(FMath::Max(Terrain.WaterSurfaceAt(I, K), Terrain.WaterSurfaceAt(I + 1, K)),
					FMath::Max(Terrain.WaterSurfaceAt(I + 1, K + 1), Terrain.WaterSurfaceAt(I, K + 1)));
				if (High > SurfaceY + 0.05)
				{
					Sloped.Add(FIntPoint(I, K));
				}
				else
				{
					Cells[K * NumX + I] = 1;
				}
			}
		}
		SlopedWaterCells = Sloped.Num();
		TArray<FIntRect> Rects;
		MergeCells(Cells, NumX, NumZ, Rects);
		if (UHierarchicalInstancedStaticMeshComponent* Surface = MakeHism(Actor, TEXT("WaterSurface"), Cube, TEXT("NoCollision"), true, false))
		{
			Surface->SetMaterial(0, WaterMaterial);
			Surface->SetCanEverAffectNavigation(false);
			AddRects(Surface, Water, Rects, SurfaceY, 0.05);
		}
		if (Sloped.Num() > 0)
		{
			TArray<int32> Index;
			Index.Init(INDEX_NONE, (NumX + 1) * (NumZ + 1));
			TArray<FVector> Verts, Normals;
			TArray<FVector2D> Uvs;
			TArray<int32> Tris;
			auto Vertex = [&](int32 I, int32 K)
			{
				const int32 N = K * (NumX + 1) + I;
				if (Index[N] == INDEX_NONE)
				{
					Index[N] = Verts.Num();
					const FVector2D P = Water.Corner(I, K);
					// over a dry corner the water tucks under the bank, so no edge shows above the ground
					const double Y = Terrain.WaterSurfaceAt(I, K) - (Water.At(I, K) > 0.f ? 0.0 : 0.08);
					Verts.Add(FVector(P.X, P.Y, Y) * 100.0);
					Uvs.Add(P / 10.0);
					// the slope down the river, from the surface around the corner
					const double Dx = Terrain.WaterSurfaceAt(FMath::Min(I + 1, NumX), K) - Terrain.WaterSurfaceAt(FMath::Max(I - 1, 0), K);
					const double Dz = Terrain.WaterSurfaceAt(I, FMath::Min(K + 1, NumZ)) - Terrain.WaterSurfaceAt(I, FMath::Max(K - 1, 0));
					Normals.Add(FVector(-Dx / (2.0 * Water.Step()), -Dz / (2.0 * Water.Step()), 1.0).GetSafeNormal());
				}
				return Index[N];
			};
			for (const FIntPoint& Cell : Sloped)
			{
				const int32 A = Vertex(Cell.X, Cell.Y), B = Vertex(Cell.X + 1, Cell.Y), C = Vertex(Cell.X + 1, Cell.Y + 1), D = Vertex(Cell.X, Cell.Y + 1);
				Tris.Append({ A, C, B, A, D, C });
			}
			UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(Actor, TEXT("SlopedWaterSurface"));
			Actor->AddInstanceComponent(Mesh);
			Mesh->SetMobility(EComponentMobility::Movable);
			Mesh->SetupAttachment(Actor->GetRootComponent());
			Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Mesh->SetCollisionProfileName(TEXT("NoCollision"));
			Mesh->SetCanEverAffectNavigation(false);
			Mesh->SetCastShadow(false);
			Mesh->CreateMeshSection(0, Verts, Tris, Normals, Uvs, TArray<FColor>(), TArray<FProcMeshTangent>(), false);
			Mesh->SetMaterial(0, WaterMaterial);
			Mesh->RegisterComponent();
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
				// as high over the water and as deep under it as by the sea, wherever the river's surface is
				const double Sa = Terrain.WaterSurfaceAt(Piece.Key), Sb = Terrain.WaterSurfaceAt(Piece.Value);
				Wall(Piece.Key, Piece.Value, FMath::Max(Sa, Sb) + (2.0 - SurfaceY), FMath::Min(Sa, Sb) + (BedY - SurfaceY));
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
				Dress(Comp, TEXT("Concrete"));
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
				// P326: bank walls are real barriers for the AI's navmesh
				Comp->SetCanEverAffectNavigation(true);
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
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Water: sloped_cells=%d walls=%d bridges=%d (%.0f m) wet_buildings=%d wet_trees=%d wet_lamps=%d %.1f ms"),
		SlopedWaterCells, Stats.ShoreWalls, Stats.Bridges, Stats.BridgeM, Stats.WetBuildings, Stats.WetTrees, Stats.WetLamps, Stats.WaterMs);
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
