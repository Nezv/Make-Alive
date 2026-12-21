#include "City/Runtime/MACityStreetClutter.h"

#include "City/Generate/MACityGroundMap.h"
#include "City/Generate/MACityLayout.h"
#include "City/Runtime/MACityRuntimeParts.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

using namespace MACityParts;

namespace
{
	TAutoConsoleVariable<int32> ScCVarClutter(TEXT("MA.City.StreetClutter"), 1,
		TEXT("Fallen leaves, twigs, paper and verge overgrowth on the seeded city's streets: 0 off, 1 on (read when the city spawns)."),
		ECVF_Default);
	TAutoConsoleVariable<float> ScCVarDensity(TEXT("MA.City.StreetClutterDensity"), 1.f,
		TEXT("Scales how much debris and overgrowth the streets get (read when the city spawns)."), ECVF_Default);
	TAutoConsoleVariable<int32> ScCVarMax(TEXT("MA.City.StreetClutterMax"), 350000,
		TEXT("The most debris instances over the whole city; denser streets are thinned to fit (read when the city spawns)."), ECVF_Default);

	/** Debris lies this far from the eye at most (cm); it fades in between the two. */
	const int32 ScDebrisCullStartCm = 5200;
	const int32 ScDebrisCullEndCm = 6500;
	const int32 ScGrowthCullStartCm = 5200;
	const int32 ScGrowthCullEndCm = 6800;
	const int32 ScShrubCullStartCm = 7500;
	const int32 ScShrubCullEndCm = 10000;

	enum ScEPiece : int32
	{
		ScLeafDark, ScLeafRust, ScLeafDry, ScLeafOlive, ScTwig, ScPaper, ScLitterBlue, ScLitterRed,
		ScPaperSheet, ScCardboard, ScPuddle, ScPieceCount
	};

	/** Bag and box solid clutter caps (P341), and its cull distances (cm). */
	const int32 ScSolidCap = 12000;
	const int32 ScSolidCullStartCm = 4200;
	const int32 ScSolidCullEndCm = 5400;

	struct ScFLook
	{
		const TCHAR* Name;
		bool bFlat;       // a quad (Plane) rather than a thin stick (Cube)
		FLinearColor Colour; // linear
	};
	const ScFLook ScLooks[ScPieceCount] = {
		{ TEXT("LeafDark"),    true,  { 0.032f, 0.020f, 0.011f, 1.f } },  // dark umber / brown
		{ TEXT("LeafRust"),    true,  { 0.105f, 0.042f, 0.014f, 1.f } },  // rust
		{ TEXT("LeafDry"),     true,  { 0.185f, 0.112f, 0.034f, 1.f } },  // dried amber
		{ TEXT("LeafOlive"),   true,  { 0.062f, 0.064f, 0.021f, 1.f } },  // muted olive
		{ TEXT("Twig"),        false, { 0.020f, 0.014f, 0.010f, 1.f } },
		{ TEXT("Paper"),       true,  { 0.280f, 0.270f, 0.240f, 1.f } },
		{ TEXT("LitterBlue"),  true,  { 0.050f, 0.070f, 0.105f, 1.f } },
		{ TEXT("LitterRed"),   true,  { 0.115f, 0.030f, 0.024f, 1.f } },
		{ TEXT("PaperSheet"),  true,  { 0.235f, 0.225f, 0.200f, 1.f } }, // sodden newspapers / flyers
		{ TEXT("Cardboard"),   true,  { 0.170f, 0.105f, 0.052f, 1.f } }, // flattened carton scraps
		{ TEXT("Puddle"),      true,  { 0.010f, 0.012f, 0.015f, 1.f } }, // shallow wet patches, low roughness
	};
	const float ScRoughness[ScPieceCount] = { 0.92f, 0.92f, 0.92f, 0.92f, 0.92f, 0.92f, 0.92f, 0.92f, 0.88f, 0.90f, 0.06f };

	// Pieces per square metre of lane and of pavement before the patchiness takes its share (about half stays).
	const float ScRoadDensity[ScPieceCount] = { 1.15f, 0.90f, 1.25f, 0.55f, 0.30f, 0.11f, 0.020f, 0.016f, 0.030f, 0.018f, 0.030f };
	const float ScSideDensity[ScPieceCount] = { 1.85f, 1.40f, 1.95f, 1.00f, 0.48f, 0.22f, 0.055f, 0.040f, 0.060f, 0.040f, 0.045f };
	/** How far the patchiness decides where a piece lies (1: only in the drifts; 0: anywhere). */
	const float ScPatchStrength[ScPieceCount] = { 1.f, 1.f, 1.f, 1.f, 0.9f, 0.8f, 0.7f, 0.7f, 0.85f, 0.80f, 0.95f };
	/** The share that gathers in the gutters along the kerbs. */
	const float ScEdgeShare[ScPieceCount] = { 0.40f, 0.40f, 0.40f, 0.40f, 0.30f, 0.35f, 0.35f, 0.35f, 0.50f, 0.50f, 0.85f };

	bool ScIsDenseUrban(const FMACityBuilding& B)
	{
		const FString& D = B.WorldDistrict.IsEmpty() ? B.District : B.WorldDistrict;
		return D == TEXT("downtown") || D == TEXT("old_town") || D == TEXT("commercial_strip")
			|| D == TEXT("civic") || D == TEXT("harbour") || D == TEXT("industrial") || B.HeightM >= 10.0;
	}

	double ScSegDist(const FVector2D& P, const FVector2D& A, const FVector2D& B)
	{
		const FVector2D D = B - A;
		const double L2 = D.SizeSquared();
		const double T = L2 < 1e-9 ? 0.0 : FMath::Clamp(FVector2D::DotProduct(P - A, D) / L2, 0.0, 1.0);
		return FVector2D::Distance(P, A + D * T);
	}

	bool ScInside(const TArray<FVector2D>& Poly, const FVector2D& P)
	{
		bool bIn = false;
		for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
		{
			const FVector2D& A = Poly[I];
			const FVector2D& B = Poly[J];
			if ((A.Y > P.Y) != (B.Y > P.Y) && P.X < (B.X - A.X) * (P.Y - A.Y) / (B.Y - A.Y) + A.X)
			{
				bIn = !bIn;
			}
		}
		return bIn;
	}

	/** 0..1: drifts of litter here, bare there. */
	float ScDrift(const FVector2D& P)
	{
		const float N = 0.5f + 0.55f * FMath::PerlinNoise2D(P / 12.0) + 0.30f * FMath::PerlinNoise2D(P / 3.3 + FVector2D(7.0, 13.0));
		return FMath::Clamp((N - 0.15f) * 1.4f, 0.f, 1.f);
	}

	/** A tilt of Lo..Hi degrees, either way. */
	float ScTilt(FRandomStream& Dice, float Lo, float Hi)
	{
		return FMath::Lerp(Lo, Hi, Dice.FRand()) * (Dice.FRand() < 0.5f ? -1.f : 1.f);
	}

	FTransform ScPiece(int32 Kind, FRandomStream& Dice, const FVector2D& P, double TopM)
	{
		const float Yaw = Dice.FRand() * 360.f;
		const double X = P.X * 100.0, Y = P.Y * 100.0, Z = TopM * 100.0;
		switch (Kind)
		{
		case ScTwig: // a slender dark stick lying on the ground
		{
			const float L = FMath::Lerp(0.10f, 0.40f, Dice.FRand()), W = FMath::Lerp(0.004f, 0.010f, Dice.FRand());
			return FTransform(FRotator(FMath::Lerp(-1.f, 1.f, Dice.FRand()), Yaw, 0.f), FVector(X, Y, Z + W * 50.0 + 0.05), FVector(L, W, W));
		}
		case ScPaper: // a sparse, thin, crumpled off-white scrap
		{
			const float A = FMath::Lerp(0.05f, 0.14f, Dice.FRand()), B = FMath::Lerp(0.04f, 0.10f, Dice.FRand());
			return FTransform(FRotator(ScTilt(Dice, 3.f, 9.f), Yaw, ScTilt(Dice, 3.f, 9.f)),
				FVector(X, Y, Z + 0.3 + Dice.FRand() * 0.2), FVector(A, B, 0.01f));
		}
		case ScLitterBlue:
		case ScLitterRed:
		{
			const float A = FMath::Lerp(0.04f, 0.10f, Dice.FRand()), B = FMath::Lerp(0.03f, 0.08f, Dice.FRand());
			return FTransform(FRotator(ScTilt(Dice, 2.f, 6.f), Yaw, ScTilt(Dice, 2.f, 6.f)),
				FVector(X, Y, Z + 0.3 + Dice.FRand() * 0.2), FVector(A, B, 0.01f));
		}
		case ScPaperSheet: // a sodden newspaper or flyer sheet lying flat
		{
			const float A = FMath::Lerp(0.22f, 0.55f, Dice.FRand()), B = FMath::Lerp(0.18f, 0.38f, Dice.FRand());
			return FTransform(FRotator(ScTilt(Dice, 1.f, 4.f), Yaw, ScTilt(Dice, 1.f, 4.f)),
				FVector(X, Y, Z + 0.45 + Dice.FRand() * 0.25), FVector(A, B, 0.012f));
		}
		case ScCardboard: // flattened carton scrap
		{
			const float A = FMath::Lerp(0.28f, 0.68f, Dice.FRand()), B = FMath::Lerp(0.20f, 0.44f, Dice.FRand());
			return FTransform(FRotator(ScTilt(Dice, 0.5f, 3.f), Yaw, ScTilt(Dice, 0.5f, 3.f)),
				FVector(X, Y, Z + 0.5 + Dice.FRand() * 0.3), FVector(A, B, 0.016f));
		}
		case ScPuddle: // shallow glossy wet patch, kept nearly level just above the surface
		{
			const float A = FMath::Lerp(0.60f, 1.90f, Dice.FRand()), B = A * FMath::Lerp(0.45f, 0.80f, Dice.FRand());
			return FTransform(FRotator(ScTilt(Dice, 0.f, 0.8f), Yaw, ScTilt(Dice, 0.f, 0.8f)),
				FVector(X, Y, Z + 0.7), FVector(A, B, 0.004f));
		}
		default: // a thin flat fallen leaf, 4-11 cm, resting at 2-8 degrees
		{
			const float A = FMath::Lerp(0.04f, 0.11f, Dice.FRand()), B = A * FMath::Lerp(0.55f, 0.80f, Dice.FRand());
			return FTransform(FRotator(ScTilt(Dice, 2.f, 8.f), Yaw, ScTilt(Dice, 2.f, 8.f)),
				FVector(X, Y, Z + 0.25 + Dice.FRand() * 0.2), FVector(A, B, 0.01f));
		}
		}
	}

	UHierarchicalInstancedStaticMeshComponent* ScMake(AActor* Actor, const FString& Name, UStaticMesh* Mesh, int32 CullStart, int32 CullEnd, bool bShadow)
	{
		UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, Name, Mesh, TEXT("NoCollision"), true, bShadow);
		if (Comp)
		{
			Comp->SetCullDistances(CullStart, CullEnd);
			Comp->SetCanEverAffectNavigation(false);
			Comp->bAffectDistanceFieldLighting = false;
			Comp->bAffectDynamicIndirectLighting = false;
			Comp->bReceivesDecals = false;
		}
		return Comp;
	}
}

void MACityStreetClutter::Spawn(UWorld* World, const FMACityLayout& Layout, const FMACityGroundMap& Ground, TArray<TObjectPtr<AActor>>& Out)
{
	if (!World || ScCVarClutter.GetValueOnGameThread() == 0 || Layout.Roads.Num() == 0)
	{
		return;
	}
	const double T0 = FPlatformTime::Seconds();
	FRandomStream Dice(Layout.Seed * 7919 + 31);
	const TArray<FMACityRoad>& Roads = Layout.Roads;
	const double GroundLow = Layout.Ground.YM - 0.2; // below this the ground is a river bed

	// ---- where the roads are, for "is this spot under another street" ----
	const double CellM = 32.0, ReachM = 14.0;
	TMap<FIntPoint, TArray<int32>> Beside;
	for (int32 J = 0; J < Roads.Num(); ++J)
	{
		const FMACityRoad& R = Roads[J];
		if (R.RoadWidthM <= 0.0 || FVector2D::DistSquared(R.A, R.B) < 1e-6)
		{
			continue;
		}
		const FVector2D Lo = FVector2D::Min(R.A, R.B), Hi = FVector2D::Max(R.A, R.B);
		for (int32 X = FMath::FloorToInt32((Lo.X - ReachM) / CellM); X <= FMath::FloorToInt32((Hi.X + ReachM) / CellM); ++X)
		{
			for (int32 Y = FMath::FloorToInt32((Lo.Y - ReachM) / CellM); Y <= FMath::FloorToInt32((Hi.Y + ReachM) / CellM); ++Y)
			{
				Beside.FindOrAdd(FIntPoint(X, Y)).Add(J);
			}
		}
	}
	auto InGround = [&Layout](const FVector2D& P)
	{
		return P.X >= Layout.Ground.MinM.X && P.X <= Layout.Ground.MaxM.X && P.Y >= Layout.Ground.MinM.Y && P.Y <= Layout.Ground.MaxM.Y;
	};
	/** Free of every street but Self: not on a lane (bVerge: nor on a pavement) of another. */
	auto Free = [&](const FVector2D& P, int32 Self, bool bVerge)
	{
		if (!InGround(P))
		{
			return false;
		}
		const TArray<int32>* Close = Beside.Find(FIntPoint(FMath::FloorToInt32(P.X / CellM), FMath::FloorToInt32(P.Y / CellM)));
		if (!Close)
		{
			return true;
		}
		for (const int32 J : *Close)
		{
			if (J == Self)
			{
				continue;
			}
			const FMACityRoad& O = Roads[J];
			const double Margin = O.RoadWidthM * 0.5 + (bVerge ? (O.Kind == TEXT("asphalt") ? O.CurbWidthM : 0.0) + 0.3 : 0.05);
			if (ScSegDist(P, O.A, O.B) < Margin)
			{
				return false;
			}
		}
		return true;
	};

	// ---- the debris ----
	double RoadArea = 0.0, SideArea = 0.0;
	for (const FMACityRoad& R : Roads)
	{
		const double Len = FVector2D::Distance(R.A, R.B);
		RoadArea += Len * R.RoadWidthM;
		if (R.Kind == TEXT("asphalt") && R.Tier <= 4 && R.CurbWidthM > 0.0)
		{
			SideArea += 2.0 * (Len + R.CurbWidthM) * R.CurbWidthM;
		}
	}
	float RoadSum = 0.f, SideSum = 0.f;
	for (int32 K = 0; K < ScPieceCount; ++K)
	{
		RoadSum += ScRoadDensity[K];
		SideSum += ScSideDensity[K];
	}
	const double Wanted = (RoadArea * RoadSum + SideArea * SideSum) * 0.5;
	const double Cap = FMath::Max(1000, ScCVarMax.GetValueOnGameThread());
	const double Scale = FMath::Max(0.f, ScCVarDensity.GetValueOnGameThread()) * FMath::Min(1.0, Cap / FMath::Max(1.0, Wanted));
	const int32 HardCap = static_cast<int32>(Cap * 1.25);

	TArray<FTransform> Debris[ScPieceCount];
	int32 Total = 0;

	// a strip of ground: from Origin along U for S0..S1, across V for L0..L1, its top at TopM
	auto Sprinkle = [&](const FVector2D& Origin, const FVector2D& U, const FVector2D& V, double S0, double S1, double L0, double L1,
		double TopM, bool bRoad, int32 Self, double Thin)
	{
		const double Area = (S1 - S0) * (L1 - L0);
		if (Area <= 0.05)
		{
			return;
		}
		const float* Table = bRoad ? ScRoadDensity : ScSideDensity;
		for (int32 K = 0; K < ScPieceCount; ++K)
		{
			const double Expect = Area * Table[K] * Scale * Thin;
			int32 N = FMath::FloorToInt32(Expect);
			if (Dice.FRand() < Expect - N)
			{
				++N;
			}
			for (int32 I = 0; I < N && Total < HardCap; ++I)
			{
				const double S = S0 + (S1 - S0) * Dice.FRand();
				double R = Dice.FRand();
				if (Dice.FRand() < ScEdgeShare[K])
				{
					const double Band = FMath::Min(0.9, (L1 - L0) * 0.25) / (L1 - L0); // in the gutter
					const double Hug = Dice.FRand() * Dice.FRand() * Band;
					R = Dice.FRand() < 0.5 ? Hug : 1.0 - Hug;
				}
				const FVector2D P = Origin + U * S + V * (L0 + (L1 - L0) * R);
				double WetH = 0.0;
				Ground.At(P, WetH);
				if (!Free(P, Self, false) || WetH <= GroundLow) // not inside a cross-street, nor in water / a river bed
				{
					continue;
				}
				if (Dice.FRand() > FMath::Lerp(1.f, ScDrift(P), ScPatchStrength[K]))
				{
					continue;
				}
				Debris[K].Add(ScPiece(K, Dice, P, TopM));
				++Total;
			}
		}
	};

	for (int32 I = 0; I < Roads.Num(); ++I)
	{
		const FMACityRoad& R = Roads[I];
		const double Len = FVector2D::Distance(R.A, R.B);
		if (R.RoadWidthM <= 0.0 || Len < 0.5)
		{
			continue;
		}
		const FVector2D U = (R.B - R.A) / Len;
		const FVector2D V(-U.Y, U.X);
		const bool bDirt = R.Kind != TEXT("asphalt");
		Sprinkle(R.A, U, V, 0.0, Len, -R.RoadWidthM * 0.5, R.RoadWidthM * 0.5, bDirt ? -0.008 : Layout.RoadY, true, I, bDirt ? 0.5 : 1.0);
		if (!bDirt && R.Tier <= 4 && R.CurbWidthM > 0.0)
		{
			for (int32 Side = -1; Side <= 1; Side += 2)
			{
				const double Off = Side * (R.RoadWidthM + R.CurbWidthM) * 0.5;
				Sprinkle(R.A + V * Off, U, V, -R.CurbWidthM * 0.5, Len + R.CurbWidthM * 0.5, -R.CurbWidthM * 0.5, R.CurbWidthM * 0.5,
					Layout.PavementY, false, I, 1.0);
			}
		}
	}

	AActor* Actor = SpawnStageActor(World);
	if (!Actor)
	{
		return;
	}
	Out.Add(Actor);
	UStaticMesh* Plane = LoadBasicShape(TEXT("Plane"));
	UStaticMesh* Cube = LoadBasicShape(TEXT("Cube"));
	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/CityKit/Materials/MI_CityConcrete.MI_CityConcrete"), nullptr, LOAD_Quiet | LOAD_NoWarn);
	int32 Pieces = 0;
	if (!Base)
	{
		UE_LOG(LogTemp, Warning, TEXT("CITYCLUTTER no ground material for the debris: run tools\\city.ps1 -Only kit"));
	}
	for (int32 K = 0; K < ScPieceCount && Base; ++K)
	{
		UStaticMesh* Mesh = ScLooks[K].bFlat ? Plane : Cube;
		if (Debris[K].Num() == 0 || !Mesh)
		{
			continue;
		}
		if (UHierarchicalInstancedStaticMeshComponent* Comp = ScMake(Actor, FString::Printf(TEXT("Debris_%s"), ScLooks[K].Name), Mesh, ScDebrisCullStartCm, ScDebrisCullEndCm, false))
		{
			// the ground shader with one flat colour (a little broken up), so no new material asset is needed
			const FLinearColor C = ScLooks[K].Colour;
			UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Base, Comp);
			Mid->SetVectorParameterValue(TEXT("ColorA"), C);
			Mid->SetVectorParameterValue(TEXT("ColorB"), C * 1.3f);
			Mid->SetVectorParameterValue(TEXT("ColorC"), C * 0.75f);
			Mid->SetVectorParameterValue(TEXT("SideColor"), C);
			const bool bPuddle = K == ScPuddle;
			Mid->SetScalarParameterValue(TEXT("PatchCm"), bPuddle ? 180.f : 60.f);
			Mid->SetScalarParameterValue(TEXT("GrainCm"), 2.f);
			Mid->SetScalarParameterValue(TEXT("GrainAmount"), bPuddle ? 0.04f : 0.18f);
			Mid->SetScalarParameterValue(TEXT("JointCm"), 0.f);
			Mid->SetScalarParameterValue(TEXT("Roughness"), ScRoughness[K]);
			Comp->SetMaterial(0, Mid);
			Comp->AddInstances(Debris[K], false, true, false);
			Pieces += Debris[K].Num();
		}
	}

	// ---- the overgrowth ----
	const TCHAR* BushPaths[3] = {
		TEXT("/Game/Authored/Environment/Foliage/Bushes/SM_dry_dead_shrub.SM_dry_dead_shrub"),
		TEXT("/Game/Authored/Environment/Foliage/Bushes/SM_forest_bramble.SM_forest_bramble"),
		TEXT("/Game/Authored/Environment/Foliage/Bushes/SM_overgrown_urban_hedge.SM_overgrown_urban_hedge") };
	UStaticMesh* Bushes[3];
	for (int32 K = 0; K < 3; ++K)
	{
		Bushes[K] = LoadObject<UStaticMesh>(nullptr, BushPaths[K], nullptr, LOAD_Quiet | LOAD_NoWarn);
	}
	UStaticMesh* Tuft = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/CityKit/Grass/tall_verge_grass/tall_verge_grass.tall_verge_grass"), nullptr, LOAD_Quiet | LOAD_NoWarn);
	TArray<FTransform> BushAt[3];
	TArray<FTransform> TuftAt;

	// keep growth off doorways
	TMap<FIntPoint, TArray<FVector2D>> Doors;
	auto AddDoor = [&Doors](const FVector& At) { Doors.FindOrAdd(FIntPoint(FMath::FloorToInt32(At.X / 6.0), FMath::FloorToInt32(At.Z / 6.0))).Add(FVector2D(At.X, At.Z)); };
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		for (const FMACityDoor& D : B.Doors)
		{
			AddDoor(D.AtM);
		}
		for (const FMACityDoor& D : B.Shopfronts)
		{
			AddDoor(D.AtM);
		}
		for (const FMACityPhysicsDoor& D : B.PhysicsDoors)
		{
			AddDoor(D.AtM);
		}
	}
	auto NearDoor = [&Doors](const FVector2D& P, double R)
	{
		const FIntPoint C(FMath::FloorToInt32(P.X / 6.0), FMath::FloorToInt32(P.Y / 6.0));
		for (int32 X = -1; X <= 1; ++X)
		{
			for (int32 Y = -1; Y <= 1; ++Y)
			{
				if (const TArray<FVector2D>* List = Doors.Find(C + FIntPoint(X, Y)))
				{
					for (const FVector2D& D : *List)
					{
						if (FVector2D::DistSquared(D, P) < R * R)
						{
							return true;
						}
					}
				}
			}
		}
		return false;
	};
	// buildings' footprints (bounding boxes first) and shopfront segments, to keep growth out of walls and off the shop fronts
	struct FScBox { FVector2D Min, Max; const TArray<FVector2D>* Poly; };
	TArray<FScBox> Boxes;
	TMap<FIntPoint, TArray<FBox2D>> DenseCells;
	const double DenseCellM = 32.0;
	const double DensePadM = 12.0;
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		if (ScIsDenseUrban(B))
		{
			const TArray<FVector2D>& Src = B.Lot.Num() >= 3 ? B.Lot : B.Footprint;
			if (Src.Num() >= 3)
			{
				FBox2D DB(Src);
				DB.Min -= FVector2D(DensePadM, DensePadM);
				DB.Max += FVector2D(DensePadM, DensePadM);
				for (int32 X = FMath::FloorToInt32(DB.Min.X / DenseCellM); X <= FMath::FloorToInt32(DB.Max.X / DenseCellM); ++X)
				{
					for (int32 Y = FMath::FloorToInt32(DB.Min.Y / DenseCellM); Y <= FMath::FloorToInt32(DB.Max.Y / DenseCellM); ++Y)
					{
						DenseCells.FindOrAdd(FIntPoint(X, Y)).Add(DB);
					}
				}
			}
		}
		if (B.Footprint.Num() < 3)
		{
			continue;
		}
		FScBox Box{ B.Footprint[0], B.Footprint[0], &B.Footprint };
		for (const FVector2D& C : B.Footprint)
		{
			Box.Min = FVector2D(FMath::Min(Box.Min.X, C.X), FMath::Min(Box.Min.Y, C.Y));
			Box.Max = FVector2D(FMath::Max(Box.Max.X, C.X), FMath::Max(Box.Max.Y, C.Y));
		}
		Boxes.Add(Box);
	}
	auto InDenseZone = [&DenseCells, DenseCellM](const FVector2D& P)
	{
		if (const TArray<FBox2D>* List = DenseCells.Find(FIntPoint(FMath::FloorToInt32(P.X / DenseCellM), FMath::FloorToInt32(P.Y / DenseCellM))))
		{
			for (const FBox2D& DB : *List)
			{
				if (DB.IsInside(P))
				{
					return true;
				}
			}
		}
		return false;
	};
	auto InAnyBuilding = [&Boxes](const FVector2D& P)
	{
		for (const FScBox& Box : Boxes)
		{
			if (P.X >= Box.Min.X && P.X <= Box.Max.X && P.Y >= Box.Min.Y && P.Y <= Box.Max.Y && ScInside(*Box.Poly, P))
			{
				return true;
			}
		}
		return false;
	};
	TMap<FIntPoint, TArray<TPair<FVector2D, FVector2D>>> ShopSegs;
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		for (const FMACityDoor& D : B.Shopfronts)
		{
			const FVector2D C(D.AtM.X, D.AtM.Z);
			const FVector2D T = FVector2D(-D.Normal.Y, D.Normal.X) * (FMath::Max(D.WidthM, 1.0) * 0.5);
			ShopSegs.FindOrAdd(FIntPoint(FMath::FloorToInt32(C.X / 6.0), FMath::FloorToInt32(C.Y / 6.0))).Emplace(C - T, C + T);
		}
	}
	auto NearShop = [&ShopSegs](const FVector2D& P, double R)
	{
		const FIntPoint C(FMath::FloorToInt32(P.X / 6.0), FMath::FloorToInt32(P.Y / 6.0));
		for (int32 X = -2; X <= 2; ++X)
		{
			for (int32 Y = -2; Y <= 2; ++Y)
			{
				if (const TArray<TPair<FVector2D, FVector2D>>* List = ShopSegs.Find(C + FIntPoint(X, Y)))
				{
					for (const TPair<FVector2D, FVector2D>& Seg : *List)
					{
						if (ScSegDist(P, Seg.Key, Seg.Value) < R)
						{
							return true;
						}
					}
				}
			}
		}
		return false;
	};
	const float Thick = FMath::Clamp(ScCVarDensity.GetValueOnGameThread(), 0.f, 4.f);
	/** The foot of a bush or a tuft on the open ground: false where it is a river bed or off the map. */
	auto Foot = [&](const FVector2D& P, double& OutZ)
	{
		double H = 0.0;
		Ground.At(P, H);
		OutZ = H;
		return InGround(P) && H > GroundLow;
	};
	const int32 TuftCap = static_cast<int32>(Cap * 0.8); // overgrowth shares the debris budget
	auto GrowTuft = [&](const FVector2D& P, double Z, float Low, float High)
	{
		if (TuftAt.Num() >= TuftCap)
		{
			return;
		}
		const float S = FMath::Lerp(Low, High, Dice.FRand());
		TuftAt.Emplace(FQuat(FVector::UpVector, Dice.FRand() * UE_TWO_PI), FVector(P.X * 100.0, P.Y * 100.0, Z * 100.0 - 1.0), FVector(S, S, S * FMath::Lerp(0.9f, 1.2f, Dice.FRand())));
	};
	auto GrowBush = [&](const FVector2D& P, double Z, float Small)
	{
		const float Pick = Dice.FRand();
		const int32 Kind = Pick < 0.40f ? 0 : (Pick < 0.68f ? 1 : 2);
		const float S = Small * (Kind == 0 ? FMath::Lerp(0.75f, 1.25f, Dice.FRand()) : FMath::Lerp(0.5f, 0.85f, Dice.FRand()));
		BushAt[Kind].Emplace(FQuat(FVector::UpVector, Dice.FRand() * UE_TWO_PI), FVector(P.X * 100.0, P.Y * 100.0, Z * 100.0 - 4.0), FVector(S, S, S * FMath::Lerp(0.85f, 1.15f, Dice.FRand())));
		for (int32 T = 0; T < 3; ++T) // a skirt of long grass round its foot
		{
			const float A = Dice.FRand() * UE_TWO_PI, D = FMath::Lerp(0.5f, 1.1f, Dice.FRand());
			GrowTuft(P + FVector2D(FMath::Cos(A), FMath::Sin(A)) * D, Z, 0.8f, 1.4f);
		}
	};

	for (int32 I = 0; I < Roads.Num(); ++I)
	{
		const FMACityRoad& R = Roads[I];
		const double Len = FVector2D::Distance(R.A, R.B);
		if (R.RoadWidthM <= 0.0 || Len < 2.0)
		{
			continue;
		}
		const FVector2D U = (R.B - R.A) / Len;
		const FVector2D V(-U.Y, U.X);
		const bool bPaved = R.Kind == TEXT("asphalt") && R.Tier <= 4 && R.CurbWidthM > 0.0;
		const double Edge = R.RoadWidthM * 0.5 + (bPaved ? R.CurbWidthM : 0.0);
		for (int32 Side = -1; Side <= 1; Side += 2)
		{
			// wild grass in the verge, thick in drifts (suppressed between dense urban buildings)
			for (double S = Dice.FRand() * 1.2; S < Len; S += 0.9 + Dice.FRand() * 0.9)
			{
				const FVector2D P = R.A + U * S + V * (Side * (Edge + 0.45 + Dice.FRand() * 1.2));
				double Z = 0.0;
				const float Keep = FMath::Clamp(ScDrift(P * 0.8) * 1.15f * Thick, 0.f, 1.f);
				if (Dice.FRand() < Keep && !InDenseZone(P) && Foot(P, Z) && Free(P, I, true) && !NearDoor(P, 2.0) && !InAnyBuilding(P))
				{
					GrowTuft(P, Z, 0.9f, 1.7f);
				}
			}
			// brambles, dead shrubs and hedges further out, in clumps (never between multi-story urban buildings)
			for (double S = Dice.FRand() * 8.0; S < Len; S += 7.0 + Dice.FRand() * 9.0)
			{
				const FVector2D P = R.A + U * S + V * (Side * (Edge + 0.9 + Dice.FRand() * 1.6));
				double Z = 0.0;
				const float Keep = FMath::Clamp((ScDrift(P * 0.45 + FVector2D(40.0, 9.0)) - 0.25f) * 1.6f * Thick, 0.f, 1.f);
				if (Dice.FRand() < Keep && !InDenseZone(P) && Foot(P, Z) && Free(P, I, true) && !NearDoor(P, 3.5) && !InAnyBuilding(P) && !NearShop(P, 2.5))
				{
					GrowBush(P, Z, 1.f);
				}
			}
			if (bPaved)
			{
				// weeds along the kerb line, up through the pavement (sparse tiny tufts in dense urban zones)
				for (double S = Dice.FRand() * 2.0; S < Len; S += 0.6 + Dice.FRand() * 1.2)
				{
					const FVector2D P = R.A + U * S + V * (Side * (R.RoadWidthM * 0.5 + 0.1 + Dice.FRand() * 0.7));
					const bool bDenseP = InDenseZone(P);
					const float Keep = FMath::Clamp((0.25f + ScDrift(P)) * (bDenseP ? 0.42f : 1.25f) * Thick, 0.f, 1.f);
					if (Dice.FRand() < Keep && Free(P, I, false) && !NearDoor(P, 1.5))
					{
						GrowTuft(P, Layout.PavementY, bDenseP ? 0.35f : 0.65f, bDenseP ? 0.65f : 1.30f);
					}
				}
			}
			// and in the gutter and the cracks of the lane
			for (double S = Dice.FRand() * 5.0; S < Len; S += 1.2 + Dice.FRand() * 2.4)
			{
				const FVector2D P = R.A + U * S + V * (Side * (R.RoadWidthM * 0.5 - 0.1 - Dice.FRand() * 0.25));
				const bool bDenseP = InDenseZone(P);
				const float Keep = FMath::Clamp((0.2f + ScDrift(P + FVector2D(21.0, 5.0))) * (bDenseP ? 0.38f : 0.85f) * Thick, 0.f, 1.f);
				if (Dice.FRand() < Keep && Free(P, I, false))
				{
					GrowTuft(P, R.Kind == TEXT("asphalt") ? Layout.RoadY : -0.008, bDenseP ? 0.30f : 0.45f, bDenseP ? 0.55f : 1.0f);
				}
			}
		}
	}

	// the bases of the buildings: a hedge or a thicket against the wall on house-level buildings, never across a door
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		const int32 N = B.Footprint.Num();
		if (N < 3)
		{
			continue;
		}
		const bool bDense = ScIsDenseUrban(B);
		for (int32 E = 0; E < N; ++E)
		{
			const FVector2D A = B.Footprint[E], D = B.Footprint[(E + 1) % N];
			const double Len = FVector2D::Distance(A, D);
			if (Len < 3.0)
			{
				continue;
			}
			const FVector2D U = (D - A) / Len;
			FVector2D Out2(-U.Y, U.X);
			// the centroid's outward side is wrong on L / U / courtyard footprints: test the footprint itself
			if (ScInside(B.Footprint, (A + D) * 0.5 + Out2 * 0.35))
			{
				Out2 = -Out2;
			}
			if (!bDense)
			{
				for (double S = 1.0 + Dice.FRand() * 3.0; S < Len - 1.0; S += 5.0 + Dice.FRand() * 7.0)
				{
					const FVector2D P = A + U * S + Out2 * (0.6 + Dice.FRand() * 0.5);
					const float Keep = FMath::Clamp((ScDrift(P * 0.6 + FVector2D(3.0, 77.0)) - 0.2f) * 1.3f * Thick, 0.f, 1.f);
					if (Dice.FRand() >= Keep || !InGround(P) || NearDoor(P, 3.2) || NearShop(P, 2.5) || InAnyBuilding(P) || !Free(P, -1, true))
					{
						continue;
					}
					double Z = 0.0;
					if (ScInside(B.Lot, P))
					{
						Z = Layout.PavementY; // on the lot's pad
					}
					else if (!Foot(P, Z))
					{
						continue;
					}
					GrowBush(P, Z, 0.8f);
				}
			}
			// wild grass tufts in the wall's foot (sparse tiny kerb-crack tufts only for dense urban buildings)
			const double TuftStepBase = bDense ? 2.2 : 0.7;
			const double TuftStepRand = bDense ? 3.0 : 1.0;
			const float TuftScaleMul = bDense ? 0.30f : 1.1f;
			for (double S = 0.4 + Dice.FRand() * 0.8; S < Len - 0.4; S += TuftStepBase + Dice.FRand() * TuftStepRand)
			{
				const FVector2D P = A + U * S + Out2 * (0.15 + Dice.FRand() * (bDense ? 0.35 : 0.65));
				const float Keep = FMath::Clamp((0.3f + ScDrift(P * 0.8 + FVector2D(11.0, 29.0))) * TuftScaleMul * Thick, 0.f, 1.f);
				if (Dice.FRand() >= Keep || !InGround(P) || NearDoor(P, 2.0) || InAnyBuilding(P) || !Free(P, -1, true))
				{
					continue;
				}
				double Z = 0.0;
				if (ScInside(B.Lot, P))
				{
					Z = Layout.PavementY;
				}
				else if (!Foot(P, Z))
				{
					continue;
				}
				GrowTuft(P, Z, bDense ? 0.35f : 0.7f, bDense ? 0.65f : 1.4f);
			}
		}
	}

	int32 Bushes3 = 0, Tufts = 0;
	for (int32 K = 0; K < 3; ++K)
	{
		if (BushAt[K].Num() > 0 && Bushes[K])
		{
			if (UHierarchicalInstancedStaticMeshComponent* Comp = ScMake(Actor, FString::Printf(TEXT("Verge_Bush%d"), K), Bushes[K], ScShrubCullStartCm, ScShrubCullEndCm, false))
			{
				Comp->AddInstances(BushAt[K], false, true, false);
				Bushes3 += BushAt[K].Num();
			}
		}
	}
	if (TuftAt.Num() > 0 && Tuft)
	{
		if (UHierarchicalInstancedStaticMeshComponent* Comp = ScMake(Actor, TEXT("Verge_Grass"), Tuft, ScGrowthCullStartCm, ScGrowthCullEndCm, false))
		{
			for (int32 Slot = 0; Slot < Tuft->GetStaticMaterials().Num(); ++Slot)
			{
				if (UMaterialInterface* Mat = Tuft->GetMaterial(Slot))
				{
					UMaterialInterface* Blade = MutedBlade(Mat, Comp);
					// the verge weeds read as drier, golden-olive wild grass
					if (UMaterialInstanceDynamic* Dyn = Cast<UMaterialInstanceDynamic>(Blade))
					{
						const FLinearColor Tint = Dyn->K2_GetVectorParameterValue(TEXT("Tint"));
						Dyn->SetVectorParameterValue(TEXT("Tint"), FLinearColor(Tint.R * 1.15f, Tint.G * 1.06f, Tint.B * 0.80f));
					}
					Comp->SetMaterial(Slot, Blade);
				}
			}
			Comp->AddInstances(TuftAt, false, true, false);
			Tufts = TuftAt.Num();
		}
	}
	else if (TuftAt.Num() > 0)
	{
		UE_LOG(LogTemp, Warning, TEXT("CITYCLUTTER no tall_verge_grass: run tools\\city.ps1 -Only kit"));
	}

	// ---- P341: solid street clutter: trash bag heaps and abandoned cartons along kerbs and wall feet ----
	UStaticMesh* Sphere = LoadBasicShape(TEXT("Sphere"));
	UStaticMesh* BoxClosed = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Props/cardboard_box_closed/cardboard_box_closed.cardboard_box_closed"), nullptr, LOAD_Quiet | LOAD_NoWarn);
	UStaticMesh* BoxOpen = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Props/cardboard_box_open/cardboard_box_open/cardboard_box_open"), nullptr, LOAD_Quiet | LOAD_NoWarn);
	if (!BoxClosed) { BoxClosed = BoxOpen; }
	if (!BoxOpen) { BoxOpen = BoxClosed; }
	UMaterialInterface* BasicMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"), nullptr, LOAD_Quiet | LOAD_NoWarn);
	TArray<FTransform> Bags[3];
	TArray<FTransform> BoxClosedAt, BoxOpenAt;
	const FLinearColor BagColours[3] = {
		FLinearColor(0.012f, 0.012f, 0.013f), // black bin bag
		FLinearColor(0.015f, 0.026f, 0.014f), // dark green
		FLinearColor(0.012f, 0.019f, 0.034f)  // navy
	};
	auto BagCluster = [&](const FVector2D& P, double Z, int32 Count, double Spread)
	{
		if (!Sphere || !BasicMat)
		{
			return;
		}
		for (int32 I = 0; I < Count; ++I)
		{
			if (Bags[0].Num() + Bags[1].Num() + Bags[2].Num() >= ScSolidCap)
			{
				return;
			}
			const double A = Dice.FRand() * UE_TWO_PI;
			const double D = I == 0 ? 0.0 : Spread * (0.25 + 0.75 * Dice.FRand());
			const FVector2D Q = P + FVector2D(FMath::Cos(A), FMath::Sin(A)) * D;
			if (!InGround(Q) || !Free(Q, -1, false))
			{
				continue;
			}
			const int32 C = Dice.RandRange(0, 2);
			const float Sx = FMath::Lerp(0.40f, 0.62f, Dice.FRand());
			const float Sy = Sx * FMath::Lerp(0.82f, 1.05f, Dice.FRand());
			const float Sz = FMath::Lerp(0.34f, 0.52f, Dice.FRand());
			Bags[C].Emplace(FRotator(FMath::Lerp(-9.f, 9.f, Dice.FRand()), Dice.FRand() * 360.f, FMath::Lerp(-9.f, 9.f, Dice.FRand())),
				FVector(Q.X * 100.0, Q.Y * 100.0, Z * 100.0 + Sz * 46.0), FVector(Sx, Sy, Sz));
		}
	};
	auto BoxCluster = [&](const FVector2D& P, double Z, int32 Count)
	{
		if (!BoxClosed || !BoxOpen)
		{
			return;
		}
		for (int32 I = 0; I < Count; ++I)
		{
			if (BoxClosedAt.Num() + BoxOpenAt.Num() >= ScSolidCap)
			{
				return;
			}
			const double A = Dice.FRand() * UE_TWO_PI;
			const double D = I == 0 ? 0.0 : 0.35 + 0.45 * Dice.FRand();
			const FVector2D Q = P + FVector2D(FMath::Cos(A), FMath::Sin(A)) * D;
			if (!InGround(Q) || !Free(Q, -1, false) || InAnyBuilding(Q))
			{
				continue;
			}
			const bool bOpen = Dice.FRand() < 0.32f;
			UStaticMesh* M = bOpen ? BoxOpen : BoxClosed;
			const float S = FMath::Lerp(0.80f, 1.25f, Dice.FRand());
			const FBoxSphereBounds Bd = M->GetBounds();
			const double Lift = -(Bd.Origin.Z - Bd.BoxExtent.Z) * S;
			(bOpen ? BoxOpenAt : BoxClosedAt).Emplace(FRotator(0.0, Dice.FRand() * 360.0, 0.0),
				FVector(Q.X * 100.0, Q.Y * 100.0, Z * 100.0 + Lift), FVector(S));
		}
	};
	if (Sphere || BoxClosed || BoxOpen)
	{
		// clusters along the pavement's building side of paved streets
		for (int32 I = 0; I < Roads.Num(); ++I)
		{
			const FMACityRoad& R = Roads[I];
			const double Len = FVector2D::Distance(R.A, R.B);
			if (R.Kind != TEXT("asphalt") || R.Tier > 4 || R.CurbWidthM <= 0.0 || Len < 12.0)
			{
				continue;
			}
			const FVector2D U = (R.B - R.A) / Len;
			const FVector2D V(-U.Y, U.X);
			const bool bDenseRoad = InDenseZone((R.A + R.B) * 0.5);
			for (int32 Side = -1; Side <= 1; Side += 2)
			{
				for (double S = 14.0 + Dice.FRand() * 18.0; S < Len - 10.0; S += 24.0 + Dice.FRand() * 26.0)
				{
					const float Keep = FMath::Clamp((bDenseRoad ? 0.60f : 0.40f) * Thick, 0.f, 1.f);
					if (Dice.FRand() > Keep)
					{
						continue;
					}
					const FVector2D P = R.A + U * S + V * (Side * (R.RoadWidthM * 0.5 + R.CurbWidthM * 0.72 + Dice.FRand() * 0.22));
					if (!InGround(P) || !Free(P, I, true) || NearDoor(P, 3.0) || NearShop(P, 1.5) || InAnyBuilding(P))
					{
						continue;
					}
					if (Dice.FRand() < 0.68f)
					{
						BagCluster(P, Layout.PavementY, Dice.RandRange(2, 5), 0.55);
					}
					else
					{
						BoxCluster(P, Layout.PavementY, Dice.RandRange(1, 3));
					}
				}
			}
		}
		// heaps against the buildings' walls, on lots and open ground alike
		for (const FMACityBuilding& B : Layout.Buildings)
		{
			const int32 N = B.Footprint.Num();
			if (N < 3)
			{
				continue;
			}
			const bool bDenseB = ScIsDenseUrban(B);
			for (int32 E = 0; E < N; ++E)
			{
				const FVector2D A = B.Footprint[E], D = B.Footprint[(E + 1) % N];
				const double Len = FVector2D::Distance(A, D);
				if (Len < 4.0)
				{
					continue;
				}
				const FVector2D U = (D - A) / Len;
				FVector2D Out2(-U.Y, U.X);
				if (ScInside(B.Footprint, (A + D) * 0.5 + Out2 * 0.35))
				{
					Out2 = -Out2;
				}
				for (double S = 2.0 + Dice.FRand() * 5.0; S < Len - 2.0; S += 14.0 + Dice.FRand() * 18.0)
				{
					const float Keep = FMath::Clamp((bDenseB ? 0.55f : 0.34f) * Thick, 0.f, 1.f);
					if (Dice.FRand() > Keep)
					{
						continue;
					}
					const FVector2D P = A + U * S + Out2 * (0.45 + Dice.FRand() * 0.55);
					if (!InGround(P) || NearDoor(P, 3.2) || NearShop(P, 2.2) || InAnyBuilding(P) || !Free(P, -1, true))
					{
						continue;
					}
					double Z = 0.0;
					if (ScInside(B.Lot, P))
					{
						Z = Layout.PavementY;
					}
					else if (!Foot(P, Z))
					{
						continue;
					}
					if (Dice.FRand() < 0.55f)
					{
						BagCluster(P, Z, Dice.RandRange(2, 4), 0.45);
					}
					else
					{
						BoxCluster(P, Z, Dice.RandRange(1, 2));
					}
				}
			}
		}
	}
	int32 SolidPieces = 0;
	for (int32 C = 0; C < 3 && Sphere && BasicMat; ++C)
	{
		if (Bags[C].Num() == 0)
		{
			continue;
		}
		if (UHierarchicalInstancedStaticMeshComponent* Comp = ScMake(Actor, FString::Printf(TEXT("Waste_Bags%d"), C), Sphere, ScSolidCullStartCm, ScSolidCullEndCm, false))
		{
			if (UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(BasicMat, Comp))
			{
				Mid->SetVectorParameterValue(TEXT("Color"), BagColours[C]);
				Comp->SetMaterial(0, Mid);
			}
			Comp->AddInstances(Bags[C], false, true, false);
			SolidPieces += Bags[C].Num();
		}
	}
	if (BoxClosed && BoxClosedAt.Num() > 0)
	{
		if (UHierarchicalInstancedStaticMeshComponent* Comp = ScMake(Actor, TEXT("Waste_BoxesClosed"), BoxClosed, ScSolidCullStartCm, ScSolidCullEndCm, false))
		{
			Comp->AddInstances(BoxClosedAt, false, true, false);
			SolidPieces += BoxClosedAt.Num();
		}
	}
	if (BoxOpen && BoxOpenAt.Num() > 0)
	{
		if (UHierarchicalInstancedStaticMeshComponent* Comp = ScMake(Actor, TEXT("Waste_BoxesOpen"), BoxOpen, ScSolidCullStartCm, ScSolidCullEndCm, false))
		{
			Comp->AddInstances(BoxOpenAt, false, true, false);
			SolidPieces += BoxOpenAt.Num();
		}
	}
	UE_LOG(LogTemp, Display, TEXT("CITYCLUTTER debris=%d (scale %.2f) bushes=%d verge_grass=%d solid=%d %.1f ms"), Pieces, Scale, Bushes3, Tufts, SolidPieces,
		(FPlatformTime::Seconds() - T0) * 1000.0);
}
