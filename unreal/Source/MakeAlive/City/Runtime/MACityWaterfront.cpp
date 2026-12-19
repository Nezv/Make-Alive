#include "City/Runtime/MACityWaterfront.h"

#include "City/Generate/MACityLayout.h"
#include "City/Generate/MACityTerrain.h"
#include "City/Generate/MACityWater.h"
#include "City/Runtime/MACityRuntimeParts.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UObject/UObjectGlobals.h"

#include <initializer_list>

using namespace MACityParts;

namespace
{
	// Coordinate convention: city metres (x east, y up, z south) -> Unreal cm (x*100, z*100, y*100).
	FORCEINLINE FVector ToUnrealCm(double X, double YUp, double Z)
	{
		return FVector(X * 100.0, Z * 100.0, YUp * 100.0);
	}

	FORCEINLINE FRotator YawFromDir2D(const FVector2D& DirXZ)
	{
		return FRotationMatrix::MakeFromX(FVector(DirXZ.X, DirXZ.Y, 0.0)).Rotator();
	}

	FORCEINLINE int64 CellKey(int32 Ix, int32 Iz)
	{
		return (static_cast<int64>(Ix) << 32) ^ static_cast<int64>(static_cast<uint32>(Iz));
	}

	double Hash01(int32 A, int32 B)
	{
		uint32 H = static_cast<uint32>(A) * 374761393u + static_cast<uint32>(B) * 668265263u;
		H = (H ^ (H >> 13u)) * 1274126177u;
		H ^= (H >> 16u);
		return static_cast<double>(H & 0xFFFFu) / 65535.0;
	}

	UStaticMesh* LoadMeshQuiet(const FString& Path)
	{
		return Cast<UStaticMesh>(StaticLoadObject(UStaticMesh::StaticClass(), nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn));
	}

	UStaticMesh* LoadTreeMesh(const TCHAR* Species)
	{
		const FString Path = FString::Printf(TEXT("/Game/CityKit/Trees/%s/%s.%s"), Species, Species, Species);
		return LoadMeshQuiet(Path);
	}

	struct FSpatialHash2D
	{
		double CellSize = 24.0;
		TMap<int64, TArray<int32>> Cells;

		explicit FSpatialHash2D(double InCellSize) : CellSize(FMath::Max(1.0, InCellSize)) {}

		void AddBox(const FVector2D& MinP, const FVector2D& MaxP, int32 Id)
		{
			const int32 X0 = FMath::FloorToInt32(MinP.X / CellSize);
			const int32 X1 = FMath::FloorToInt32(MaxP.X / CellSize);
			const int32 Z0 = FMath::FloorToInt32(MinP.Y / CellSize);
			const int32 Z1 = FMath::FloorToInt32(MaxP.Y / CellSize);
			for (int32 Ix = X0; Ix <= X1; ++Ix)
			{
				for (int32 Iz = Z0; Iz <= Z1; ++Iz)
				{
					Cells.FindOrAdd(CellKey(Ix, Iz)).Add(Id);
				}
			}
		}

		template <typename Fn>
		void QueryPoint(const FVector2D& P, double Pad, Fn&& Visitor) const
		{
			const int32 X0 = FMath::FloorToInt32((P.X - Pad) / CellSize);
			const int32 X1 = FMath::FloorToInt32((P.X + Pad) / CellSize);
			const int32 Z0 = FMath::FloorToInt32((P.Y - Pad) / CellSize);
			const int32 Z1 = FMath::FloorToInt32((P.Y + Pad) / CellSize);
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
			if ((A.Y > P.Y) != (B.Y > P.Y))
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

	double PointSegDistSq(const FVector2D& P, const FVector2D& A, const FVector2D& B)
	{
		const FVector2D AB = B - A;
		const double LenSq = AB.SizeSquared();
		if (LenSq <= 1e-12)
		{
			return (P - A).SizeSquared();
		}
		const double T = FMath::Clamp(FVector2D::DotProduct(P - A, AB) / LenSq, 0.0, 1.0);
		return (P - (A + AB * T)).SizeSquared();
	}

	struct FClearanceIndex
	{
		const FMACityLayout& Layout;
		TArray<FBox2D> BldgBoxes;
		FSpatialHash2D BldgHash;
		FSpatialHash2D RoadHash;

		explicit FClearanceIndex(const FMACityLayout& InLayout)
			: Layout(InLayout)
			, BldgHash(24.0)
			, RoadHash(24.0)
		{
			BldgBoxes.SetNum(Layout.Buildings.Num());
			for (int32 I = 0; I < Layout.Buildings.Num(); ++I)
			{
				const FMACityBuilding& B = Layout.Buildings[I];
				if (B.Footprint.Num() < 3)
				{
					continue;
				}
				FBox2D Box(B.Footprint);
				BldgBoxes[I] = Box;
				BldgHash.AddBox(Box.Min, Box.Max, I);
			}

			for (int32 I = 0; I < Layout.Roads.Num(); ++I)
			{
				const FMACityRoad& R = Layout.Roads[I];
				if (!R.bBridge && !R.Kind.Equals(TEXT("asphalt"), ESearchCase::IgnoreCase))
				{
					continue;
				}
				const double Half = R.RoadWidthM * 0.5 + (R.bBridge ? R.CurbWidthM : 0.0);
				const FVector2D MinP(FMath::Min(R.A.X, R.B.X) - Half, FMath::Min(R.A.Y, R.B.Y) - Half);
				const FVector2D MaxP(FMath::Max(R.A.X, R.B.X) + Half, FMath::Max(R.A.Y, R.B.Y) + Half);
				RoadHash.AddBox(MinP, MaxP, I);
			}
		}

		bool InsideBuilding(const FVector2D& P, double MarginM = 0.0) const
		{
			bool bHit = false;
			const double MarginSq = MarginM * MarginM;
			BldgHash.QueryPoint(P, MarginM + 0.5, [&](int32 Id)
			{
				if (bHit)
				{
					return;
				}
				const FBox2D& Box = BldgBoxes[Id];
				if (!Box.bIsValid
					|| P.X < Box.Min.X - MarginM || P.X > Box.Max.X + MarginM
					|| P.Y < Box.Min.Y - MarginM || P.Y > Box.Max.Y + MarginM)
				{
					return;
				}
				const TArray<FVector2D>& Poly = Layout.Buildings[Id].Footprint;
				if (PointInPoly(P, Poly))
				{
					bHit = true;
					return;
				}
				if (MarginM > 0.0)
				{
					const int32 N = Poly.Num();
					for (int32 K = 0; K < N; ++K)
					{
						if (PointSegDistSq(P, Poly[K], Poly[(K + 1) % N]) < MarginSq)
						{
							bHit = true;
							return;
						}
					}
				}
			});
			return bHit;
		}

		bool OnRoad(const FVector2D& P, double ExtraMarginM = 0.0) const
		{
			bool bHit = false;
			RoadHash.QueryPoint(P, ExtraMarginM + 1.0, [&](int32 Id)
			{
				if (bHit)
				{
					return;
				}
				const FMACityRoad& R = Layout.Roads[Id];
				const FVector2D AB = R.B - R.A;
				const double Len = AB.Size();
				if (Len < 0.25)
				{
					return;
				}
				const FVector2D U = AB / Len;
				const double S = FVector2D::DotProduct(P - R.A, U);
				const double Half = R.RoadWidthM * 0.5 + (R.bBridge ? R.CurbWidthM : 0.0) + ExtraMarginM;
				const double Cap = ExtraMarginM + (R.bBridge ? 2.0 : 0.25);
				if (S >= -Cap && S <= Len + Cap)
				{
					const double Lat = FMath::Abs(FVector2D::CrossProduct(U, P - R.A));
					if (Lat <= Half)
					{
						bHit = true;
					}
				}
			});
			return bHit;
		}

		bool Blocked(const FVector2D& P, double BldgMarginM = 0.0, double RoadMarginM = 0.0) const
		{
			return InsideBuilding(P, BldgMarginM) || OnRoad(P, RoadMarginM);
		}
	};

	struct FMatPalette
	{
		AActor* Owner = nullptr;
		UMaterialInterface* SolidBase = nullptr;

		UMaterialInterface* PromenadeDeck = nullptr;
		UMaterialInterface* EmbankmentWall = nullptr;
		UMaterialInterface* QuayApron = nullptr;
		UMaterialInterface* ParkPath = nullptr;

		UMaterialInterface* BikeLane = nullptr;
		UMaterialInterface* BikeEdge = nullptr;
		UMaterialInterface* CopingStone = nullptr;
		UMaterialInterface* DarkSteel = nullptr;
		UMaterialInterface* LampGlow = nullptr;
		UMaterialInterface* CedarWood = nullptr;
		UMaterialInterface* PlanterStone = nullptr;
		UMaterialInterface* PlanterSoil = nullptr;
		UMaterialInterface* SaplingGreen = nullptr;
		UMaterialInterface* CrateWood = nullptr;

		UMaterialInterface* MakeSolid(const FLinearColor& Color) const
		{
			if (!SolidBase || !Owner)
			{
				return nullptr;
			}
			UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(SolidBase, Owner);
			if (Mid)
			{
				Mid->SetVectorParameterValue(TEXT("Color"), Color);
			}
			return Mid;
		}

		UMaterialInterface* MakeGround(const TCHAR* AssetName,
			const FLinearColor& ColA, const FLinearColor& ColB, const FLinearColor& ColC, const FLinearColor& Side,
			float PatchCm, float GrainCm, float GrainAmt, float BareAt, float Rough, const FLinearColor& FallbackCol) const
		{
			const FString Path = FString::Printf(TEXT("/Game/CityKit/Materials/%s.%s"), AssetName, AssetName);
			if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn))
			{
				UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Base, Owner);
				if (Mid)
				{
					Mid->SetVectorParameterValue(TEXT("ColorA"), ColA);
					Mid->SetVectorParameterValue(TEXT("ColorB"), ColB);
					Mid->SetVectorParameterValue(TEXT("ColorC"), ColC);
					Mid->SetVectorParameterValue(TEXT("SideColor"), Side);
					Mid->SetScalarParameterValue(TEXT("PatchCm"), PatchCm);
					Mid->SetScalarParameterValue(TEXT("GrainCm"), GrainCm);
					Mid->SetScalarParameterValue(TEXT("GrainAmount"), GrainAmt);
					Mid->SetScalarParameterValue(TEXT("BareAt"), BareAt);
					Mid->SetScalarParameterValue(TEXT("Roughness"), Rough);
					return Mid;
				}
			}
			return MakeSolid(FallbackCol);
		}

		void Init(AActor* InOwner)
		{
			Owner = InOwner;
			SolidBase = LoadObject<UMaterialInterface>(nullptr,
				TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"), nullptr, LOAD_Quiet | LOAD_NoWarn);

			PromenadeDeck = MakeGround(TEXT("MI_CityPavement"),
				{ 0.305f, 0.290f, 0.260f, 1.f }, { 0.365f, 0.345f, 0.305f, 1.f }, { 0.245f, 0.235f, 0.210f, 1.f }, { 0.185f, 0.180f, 0.168f, 1.f },
				650.f, 5.f, 0.20f, 0.50f, 0.87f, { 0.32f, 0.30f, 0.27f, 1.f });
			EmbankmentWall = MakeGround(TEXT("MI_CityConcrete"),
				{ 0.210f, 0.210f, 0.202f, 1.f }, { 0.265f, 0.262f, 0.252f, 1.f }, { 0.155f, 0.155f, 0.148f, 1.f }, { 0.140f, 0.140f, 0.132f, 1.f },
				500.f, 5.f, 0.28f, 0.45f, 0.90f, { 0.22f, 0.22f, 0.21f, 1.f });
			QuayApron = MakeGround(TEXT("MI_CityConcrete"),
				{ 0.125f, 0.123f, 0.118f, 1.f }, { 0.160f, 0.157f, 0.150f, 1.f }, { 0.095f, 0.095f, 0.090f, 1.f }, { 0.090f, 0.088f, 0.082f, 1.f },
				480.f, 5.f, 0.35f, 0.40f, 0.92f, { 0.14f, 0.138f, 0.132f, 1.f });
			ParkPath = MakeGround(TEXT("MI_CityPlaza"),
				{ 0.240f, 0.220f, 0.185f, 1.f }, { 0.290f, 0.265f, 0.220f, 1.f }, { 0.190f, 0.175f, 0.145f, 1.f }, { 0.150f, 0.140f, 0.120f, 1.f },
				400.f, 3.f, 0.38f, 0.50f, 0.95f, { 0.25f, 0.23f, 0.19f, 1.f });

			BikeLane     = MakeSolid({ 0.52f, 0.17f, 0.13f, 1.f });
			BikeEdge     = MakeSolid({ 0.68f, 0.65f, 0.58f, 1.f });
			CopingStone  = MakeSolid({ 0.42f, 0.40f, 0.36f, 1.f });
			DarkSteel    = MakeSolid({ 0.055f, 0.060f, 0.068f, 1.f });
			LampGlow     = MakeSolid({ 0.95f, 0.84f, 0.60f, 1.f });
			CedarWood    = MakeSolid({ 0.26f, 0.145f, 0.075f, 1.f });
			PlanterStone = MakeSolid({ 0.32f, 0.305f, 0.28f, 1.f });
			PlanterSoil  = MakeSolid({ 0.085f, 0.065f, 0.045f, 1.f });
			SaplingGreen = MakeSolid({ 0.11f, 0.19f, 0.08f, 1.f });
			CrateWood    = MakeSolid({ 0.22f, 0.16f, 0.095f, 1.f });
		}
	};

	void CommitHism(AActor* Actor, const FString& Name, UStaticMesh* Mesh, UMaterialInterface* Material,
		const TCHAR* Profile, bool bNav, bool bShadow, double CullCm, const TArray<FTransform>& Transforms)
	{
		if (!Actor || !Mesh || Transforms.Num() == 0)
		{
			return;
		}
		UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, Name, Mesh, Profile, true, bShadow);
		if (!Comp)
		{
			return;
		}
		if (Material)
		{
			Comp->SetMaterial(0, Material);
		}
		Comp->SetCanEverAffectNavigation(bNav);
		if (CullCm > 0.0)
		{
			Comp->SetCullDistances(0, static_cast<int32>(CullCm));
		}
		Comp->AddInstances(Transforms, false, false, true);
	}

	/** Add a local box/cylinder (centre & size in city metres: X=fwd, Y=up, Z=right, relative to Frame) into an array. */
	void AddLocalPart(TArray<FTransform>& Out, const FTransform& Frame,
		const FVector& LocalCentreM, const FVector& LocalSizeM, const FRotator& LocalRot = FRotator::ZeroRotator)
	{
		// City (X fwd, Y up, Z right) -> Unreal (X fwd, Y right, Z up)
		const FVector UnrealScale(LocalSizeM.X, LocalSizeM.Z, LocalSizeM.Y);
		const FTransform Local(LocalRot, ToUnrealCm(LocalCentreM.X, LocalCentreM.Y, LocalCentreM.Z), UnrealScale);
		Out.Add(Local * Frame);
	}

	/** Adds a modern wooden waterfront bench facing +X in Frame (call with Frame facing river: -LandNormal). */
	void AppendBench(const FTransform& Frame, TArray<FTransform>& CedarOut, TArray<FTransform>& SteelBoxOut)
	{
		// Seat: 3 cedar planks spanning 1.80 m wide (along city Z = Unreal Y)
		for (const double OffX : { -0.14, 0.0, 0.14 })
		{
			AddLocalPart(CedarOut, Frame, FVector(OffX, 0.45, 0.0), FVector(0.11, 0.045, 1.80));
		}
		// Backrest: 2 tilted cedar planks at the rear (-X)
		const FRotator BackTilt(14.0, 0.0, 0.0);
		AddLocalPart(CedarOut, Frame, FVector(-0.22, 0.68, 0.0), FVector(0.04, 0.11, 1.80), BackTilt);
		AddLocalPart(CedarOut, Frame, FVector(-0.26, 0.82, 0.0), FVector(0.04, 0.11, 1.80), BackTilt);

		// Two dark steel leg frames + armrests
		for (const double SideZ : { -0.74, 0.74 })
		{
			AddLocalPart(SteelBoxOut, Frame, FVector(0.0, 0.22, SideZ), FVector(0.46, 0.44, 0.07));
			AddLocalPart(SteelBoxOut, Frame, FVector(-0.23, 0.62, SideZ), FVector(0.06, 0.48, 0.07), BackTilt);
			AddLocalPart(SteelBoxOut, Frame, FVector(-0.01, 0.62, SideZ), FVector(0.44, 0.045, 0.065));
		}
	}

	/** Adds a sleek modern column post lamp at base Frame. */
	void AppendColumnLamp(const FTransform& Frame, TArray<FTransform>& SteelBoxOut, TArray<FTransform>& SteelCylOut, TArray<FTransform>& GlowOut)
	{
		// Square plinth base
		AddLocalPart(SteelBoxOut, Frame, FVector(0.0, 0.25, 0.0), FVector(0.24, 0.50, 0.24));
		// Slender cylindrical pole
		AddLocalPart(SteelCylOut, Frame, FVector(0.0, 2.35, 0.0), FVector(0.12, 4.10, 0.12));
		// Collar + modern cap disc + warm lantern cylinder
		AddLocalPart(SteelCylOut, Frame, FVector(0.0, 4.42, 0.0), FVector(0.22, 0.08, 0.22));
		AddLocalPart(GlowOut,     Frame, FVector(0.0, 4.54, 0.0), FVector(0.32, 0.18, 0.32));
		AddLocalPart(SteelCylOut, Frame, FVector(0.0, 4.66, 0.0), FVector(0.46, 0.07, 0.46));
		// Small finial ring
		AddLocalPart(SteelCylOut, Frame, FVector(0.0, 4.72, 0.0), FVector(0.14, 0.06, 0.14));
	}

	/** Adds a heavy cast-iron mooring bollard on a quay wharf. */
	void AppendBollard(const FTransform& Frame, TArray<FTransform>& SteelBoxOut, TArray<FTransform>& SteelCylOut)
	{
		AddLocalPart(SteelBoxOut, Frame, FVector(0.0, 0.04, 0.0), FVector(0.46, 0.08, 0.46));
		AddLocalPart(SteelCylOut, Frame, FVector(0.0, 0.34, 0.0), FVector(0.25, 0.54, 0.25));
		AddLocalPart(SteelCylOut, Frame, FVector(0.0, 0.62, 0.0), FVector(0.34, 0.11, 0.34));
	}

	/** Adds a weathered wooden cargo crate on a quay wharf. */
	void AppendCrate(const FTransform& Frame, TArray<FTransform>& CrateOut, TArray<FTransform>& SteelBoxOut)
	{
		AddLocalPart(CrateOut,    Frame, FVector(0.0, 0.34, 0.0), FVector(0.95, 0.68, 0.78));
		AddLocalPart(SteelBoxOut, Frame, FVector(0.0, 0.69, 0.0), FVector(0.98, 0.04, 0.81));
		AddLocalPart(SteelBoxOut, Frame, FVector(0.0, 0.02, 0.0), FVector(0.98, 0.04, 0.81));
	}

	/** Adds a stone planter box with soil bed and trimmed sapling (or fallback crown sphere). */
	void AppendPlanter(const FTransform& Frame, bool bUseBirch, double TreeScale,
		UStaticMesh* BirchMesh, UStaticMesh* PineMesh,
		TArray<FTransform>& StoneOut, TArray<FTransform>& SoilOut,
		TArray<FTransform>& BirchOut, TArray<FTransform>& PineOut,
		TArray<FTransform>& FallbackTrunkOut, TArray<FTransform>& FallbackCrownOut)
	{
		// Solid stone planter box + wider architectural coping rim
		AddLocalPart(StoneOut, Frame, FVector(0.0, 0.27, 0.0), FVector(1.18, 0.54, 1.18));
		AddLocalPart(StoneOut, Frame, FVector(0.0, 0.57, 0.0), FVector(1.30, 0.09, 1.30));
		// Dark mulch soil bed slightly recessed inside rim
		AddLocalPart(SoilOut,  Frame, FVector(0.0, 0.59, 0.0), FVector(1.04, 0.05, 1.04));

		const FVector SaplingLoc = Frame.TransformPosition(FVector(0.0, 0.0, 58.0));
		const FTransform TreeXf(Frame.Rotator(), SaplingLoc, FVector(TreeScale));

		if (bUseBirch && BirchMesh)
		{
			BirchOut.Add(TreeXf);
		}
		else if (!bUseBirch && PineMesh)
		{
			PineOut.Add(TreeXf);
		}
		else if (BirchMesh)
		{
			BirchOut.Add(TreeXf);
		}
		else if (PineMesh)
		{
			PineOut.Add(TreeXf);
		}
		else
		{
			// Fallback small trimmed trunk + green crown sphere
			AddLocalPart(FallbackTrunkOut, Frame, FVector(0.0, 1.05, 0.0), FVector(0.14, 0.90, 0.14));
			AddLocalPart(FallbackCrownOut, Frame, FVector(0.0, 1.85, 0.0), FVector(1.10, 1.20, 1.10));
		}
	}
}

int32 MACityWaterfront::Spawn(UWorld* World, const FMACityLayout& Layout, const FMACityWater& Water,
	const FMACityTerrain& Terrain, TArray<TObjectPtr<AActor>>& Tracked)
{
	if (!World || Layout.CoastSegments.Num() == 0)
	{
		UE_LOG(LogTemp, Display,
			TEXT("CITYRUNTIME stage Waterfront: segments=0 promenade=0 park=0 quay=0 rails=0 lamps=0 benches=0"));
		return 0;
	}

	int32 NumPromenade = 0;
	int32 NumPark = 0;
	int32 NumQuay = 0;
	for (const FMACityCoastSegment& Seg : Layout.CoastSegments)
	{
		if (Seg.CoastType == TEXT("promenade")) ++NumPromenade;
		else if (Seg.CoastType == TEXT("park_bank")) ++NumPark;
		else if (Seg.CoastType == TEXT("quay")) ++NumQuay;
	}

	const bool bAnyUrban = Layout.CoastSegments.ContainsByPredicate([](const FMACityCoastSegment& Seg)
	{
		return Seg.CoastType != TEXT("wild_bank") && Seg.BankLine.Num() >= 2;
	});
	if (!bAnyUrban)
	{
		UE_LOG(LogTemp, Display,
			TEXT("CITYRUNTIME stage Waterfront: segments=%d promenade=%d park=%d quay=%d rails=0 lamps=0 benches=0"),
			Layout.CoastSegments.Num(), NumPromenade, NumPark, NumQuay);
		return 0;
	}

	UStaticMesh* Cube = LoadBasicShape(TEXT("Cube"));
	UStaticMesh* Cylinder = LoadBasicShape(TEXT("Cylinder"));
	UStaticMesh* Sphere = LoadBasicShape(TEXT("Sphere"));
	if (!Cube)
	{
		return 0;
	}

	AActor* Actor = SpawnStageActor(World);
	if (!Actor)
	{
		return 0;
	}
	Tracked.Add(Actor);

	FMatPalette Pal;
	Pal.Init(Actor);

	UStaticMesh* BirchMesh = LoadTreeMesh(TEXT("birch_slender"));
	UStaticMesh* PineMesh = LoadTreeMesh(TEXT("pine_sapling"));

	const FClearanceIndex Clearance(Layout);
	const double WaterY = Layout.Waters.Num() > 0 ? Layout.Waters[0].YM : -1.6;
	const double TopY = FMath::Max(Layout.PavementY, WaterY + 1.35);
	const double BedBottomY = WaterY - 2.0;
	const double EmbankThick = FMath::Max(0.8, TopY - BedBottomY);

	// Instance buckets
	TArray<FTransform> PromDecks, EmbankWalls, CopingCaps, BikeLanes, BikeStripes;
	TArray<FTransform> ParkPaths, ParkCurbs;
	TArray<FTransform> QuayAprons, AbutmentSlabs;
	TArray<FTransform> RailPosts, RailBarsBlock, RailBarsLow;
	TArray<FTransform> SteelBoxes, SteelCyls, LampGlows, CedarSlats;
	TArray<FTransform> PlanterBoxes, PlanterSoils;
	TArray<FTransform> BirchTrees, PineTrees, FallbackTrunks, FallbackCrowns;
	TArray<FTransform> Crates;

	int32 RailPostCount = 0;
	int32 LampCount = 0;
	int32 BenchCount = 0;

	constexpr double kSlabOverlapM = 0.08;
	constexpr double kRailStepM = 2.2;
	constexpr double kLampStepM = 18.0;
	constexpr double kBenchStepM = 22.0;
	constexpr double kPlanterStepM = 26.0;
	constexpr double kParkBenchStepM = 30.0;
	constexpr double kBollardStepM = 14.0;
	constexpr double kCrateStepM = 32.0;

	for (int32 SegIdx = 0; SegIdx < Layout.CoastSegments.Num(); ++SegIdx)
	{
		const FMACityCoastSegment& Seg = Layout.CoastSegments[SegIdx];
		if (Seg.CoastType == TEXT("wild_bank") || Seg.BankLine.Num() < 2)
		{
			continue;
		}

		const bool bPromenade = (Seg.CoastType == TEXT("promenade"));
		const bool bPark      = (Seg.CoastType == TEXT("park_bank"));
		const bool bQuay      = (Seg.CoastType == TEXT("quay"));
		const bool bAbutment  = (Seg.CoastType == TEXT("bridge_abutment"));
		if (!bPromenade && !bPark && !bQuay && !bAbutment)
		{
			continue;
		}

		const int32 NPts = Seg.BankLine.Num();
		auto NormalAt = [&](int32 I) -> FVector2D
		{
			if (Seg.LandNormals.IsValidIndex(I))
			{
				return Seg.LandNormals[I].SizeSquared() > 1e-12 ? Seg.LandNormals[I].GetSafeNormal() : FVector2D(0.0, 1.0);
			}
			const int32 A = FMath::Max(0, I - 1);
			const int32 B = FMath::Min(NPts - 1, I + 1);
			const FVector2D RawT = Seg.BankLine[B] - Seg.BankLine[A];
			const FVector2D T = RawT.SizeSquared() > 1e-12 ? RawT.GetSafeNormal() : FVector2D(1.0, 0.0);
			return FVector2D(-T.Y, T.X) * static_cast<double>(Seg.Side >= 0 ? 1 : -1);
		};

		double NextRailDist    = 0.0;
		double NextLampDist    = 6.0;
		double NextBenchDist   = 11.0;
		double NextPlanterDist = 20.0;
		double NextParkBench   = 12.0;
		double NextBollardDist = 5.0;
		double NextCrateDist   = 16.0;
		double ArcDist         = 0.0;

		// Track placed benches/lamps on this segment to keep planters well separated.
		TArray<FVector2D> PlacedFurniture;

		auto IsNearFurniture = [&](const FVector2D& P, double MinDistM) -> bool
		{
			const double MinSq = MinDistM * MinDistM;
			for (const FVector2D& F : PlacedFurniture)
			{
				if ((F - P).SizeSquared() < MinSq)
				{
					return true;
				}
			}
			return false;
		};

		for (int32 I = 0; I + 1 < NPts; ++I)
		{
			const FVector2D A = Seg.BankLine[I];
			const FVector2D B = Seg.BankLine[I + 1];
			const FVector2D Diff = B - A;
			const double SegLen = Diff.Size();
			if (SegLen < 0.2)
			{
				continue;
			}
			const FVector2D Tan = Diff / SegLen;
			const FVector2D NA = NormalAt(I);
			const FVector2D NB = NormalAt(I + 1);
			const FVector2D SumN = NA + NB;
			const FVector2D NMid = SumN.SizeSquared() > 1e-12 ? SumN.GetSafeNormal() : NA;
			const FVector2D FaceRiver = -NMid;

			// Helper: slab strip between A+NA*Off and B+NB*Off with slight overlap for watertight joints.
			auto AddStrip = [&](TArray<FTransform>& Bucket, double OffM, double WidthM, double StripTopY, double ThickM)
			{
				const FVector2D PA = A + NA * OffM - Tan * kSlabOverlapM;
				const FVector2D PB = B + NB * OffM + Tan * kSlabOverlapM;
				Bucket.Add(SlabTransform(PA, PB, WidthM, StripTopY, ThickM));
			};

			if (bPromenade)
			{
				const FVector2D DeckMid = (A + B) * 0.5 + NMid * 2.75;
				if (!Clearance.InsideBuilding(DeckMid, 0.2))
				{
					const bool bOnRoad = Clearance.OnRoad(DeckMid, 0.25);

					// 1. Concrete embankment quay wall dropping to riverbed + pale coping stone cap
					AddStrip(EmbankWalls, 0.28, 0.60, TopY, EmbankThick);
					AddStrip(CopingCaps,  0.28, 0.72, TopY + 0.03, 0.12);

					// 2. Wide pale-stone promenade deck (5.5 m wide, nav-enabled!)
					AddStrip(PromDecks, 2.75, 5.50, TopY, 0.85);

					// 3. Crisp terracotta red bike walk lane (2.0 m wide, inset 1.4 m from water edge)
					if (!bOnRoad)
					{
						AddStrip(BikeLanes,   2.40, 2.00, TopY + 0.015, 0.06);
						AddStrip(BikeStripes, 1.38, 0.08, TopY + 0.018, 0.05);
						AddStrip(BikeStripes, 3.42, 0.08, TopY + 0.018, 0.05);
					}

					// 4. Waterfront safety railing along water edge (BlockAll collision!)
					const FVector2D RailA = A + NA * 0.25;
					const FVector2D RailB = B + NB * 0.25;
					const FVector2D RailMid = (RailA + RailB) * 0.5;
					if (!Clearance.OnRoad(RailMid, 0.4))
					{
						const FVector2D RAExt = RailA - Tan * 0.04;
						const FVector2D RBExt = RailB + Tan * 0.04;
						// Top rail & mid rail (BlockAll)
						RailBarsBlock.Add(SlabTransform(RAExt, RBExt, 0.085, TopY + 1.075, 0.055));
						RailBarsBlock.Add(SlabTransform(RAExt, RBExt, 0.055, TopY + 0.58,  0.042));
						// Low rail (visual balustrade detail)
						RailBarsLow.Add(SlabTransform(RAExt, RBExt, 0.045, TopY + 0.22, 0.035));

						while (NextRailDist <= ArcDist + SegLen)
						{
							const double T = FMath::Clamp((NextRailDist - ArcDist) / SegLen, 0.0, 1.0);
							const FVector2D PostP = FMath::Lerp(RailA, RailB, T);
							if (!Clearance.OnRoad(PostP, 0.35) && !Water.IsWet(PostP + NMid * 0.3))
							{
								RailPosts.Add(FTransform(
									YawFromDir2D(Tan),
									ToUnrealCm(PostP.X, TopY + 0.555, PostP.Y),
									FVector(0.085, 0.085, 1.05)));
								++RailPostCount;
							}
							NextRailDist += kRailStepM;
						}
					}
					else
					{
						NextRailDist = ArcDist + SegLen;
					}

					// 5. Modern column post lamps every 18 m along inner promenade edge (d = 5.10 m)
					while (NextLampDist <= ArcDist + SegLen)
					{
						const double T = FMath::Clamp((NextLampDist - ArcDist) / SegLen, 0.0, 1.0);
						const FVector2D P = FMath::Lerp(A + NA * 5.10, B + NB * 5.10, T);
						if (!Clearance.Blocked(P, 0.85, 0.8) && !Water.IsWet(P))
						{
							const FTransform Frame(YawFromDir2D(FaceRiver), ToUnrealCm(P.X, TopY, P.Y));
							AppendColumnLamp(Frame, SteelBoxes, SteelCyls, LampGlows);
							PlacedFurniture.Add(P);
							++LampCount;
						}
						NextLampDist += kLampStepM;
					}

					// 6. Wooden promenade benches facing the river every 22 m (d = 4.35 m)
					while (NextBenchDist <= ArcDist + SegLen)
					{
						const double T = FMath::Clamp((NextBenchDist - ArcDist) / SegLen, 0.0, 1.0);
						const FVector2D P = FMath::Lerp(A + NA * 4.35, B + NB * 4.35, T);
						if (!Clearance.Blocked(P, 0.9, 1.2) && !Water.IsWet(P) && !IsNearFurniture(P, 2.2))
						{
							const FTransform Frame(YawFromDir2D(FaceRiver), ToUnrealCm(P.X, TopY, P.Y));
							AppendBench(Frame, CedarSlats, SteelBoxes);
							PlacedFurniture.Add(P);
							++BenchCount;
						}
						NextBenchDist += kBenchStepM;
					}

					// 7. Stone planters with small trimmed saplings every 26 m on landward side of bike lane (d = 4.45 m)
					while (NextPlanterDist <= ArcDist + SegLen)
					{
						const double T = FMath::Clamp((NextPlanterDist - ArcDist) / SegLen, 0.0, 1.0);
						const FVector2D P = FMath::Lerp(A + NA * 4.45, B + NB * 4.45, T);
						if (!Clearance.Blocked(P, 1.2, 1.5) && !Water.IsWet(P) && !IsNearFurniture(P, 3.2))
						{
							const double Rnd = Hash01(SegIdx * 97 + I, FMath::RoundToInt32(NextPlanterDist));
							const bool bBirch = Rnd < 0.65;
							const double Scale = 0.42 + Hash01(SegIdx * 31 + 7, FMath::RoundToInt32(NextPlanterDist * 3.0)) * 0.18;
							const FTransform Frame(YawFromDir2D(FaceRiver), ToUnrealCm(P.X, TopY, P.Y));
							AppendPlanter(Frame, bBirch, Scale, BirchMesh, PineMesh,
								PlanterBoxes, PlanterSoils, BirchTrees, PineTrees, FallbackTrunks, FallbackCrowns);
							PlacedFurniture.Add(P);
						}
						NextPlanterDist += kPlanterStepM;
					}
				}
			}
			else if (bPark)
			{
				const FVector2D Mid = (A + B) * 0.5 + NMid * 2.0;
				if (!Clearance.Blocked(Mid, 0.5, 0.6))
				{
					const double GroundH = Terrain.HeightAt(Mid);
					const double PathTopY = FMath::Clamp(GroundH + 0.06, WaterY + 0.35, TopY + 0.05);
					AddStrip(ParkPaths, 2.00, 3.00, PathTopY, 0.45);
					AddStrip(ParkCurbs, 0.48, 0.18, PathTopY + 0.04, 0.24);
					AddStrip(ParkCurbs, 3.52, 0.18, PathTopY + 0.04, 0.24);

					while (NextParkBench <= ArcDist + SegLen)
					{
						const double T = FMath::Clamp((NextParkBench - ArcDist) / SegLen, 0.0, 1.0);
						const FVector2D P = FMath::Lerp(A + NA * 4.05, B + NB * 4.05, T);
						if (!Clearance.Blocked(P, 0.9, 1.0) && !Water.IsWet(P))
						{
							const double BenchY = FMath::Clamp(Terrain.HeightAt(P) + 0.04, WaterY + 0.35, TopY + 0.05);
							const FTransform Frame(YawFromDir2D(FaceRiver), ToUnrealCm(P.X, BenchY, P.Y));
							AppendBench(Frame, CedarSlats, SteelBoxes);
							++BenchCount;
						}
						NextParkBench += kParkBenchStepM;
					}
				}
			}
			else if (bQuay)
			{
				const FVector2D Mid = (A + B) * 0.5 + NMid * 3.5;
				if (!Clearance.InsideBuilding(Mid, 0.2))
				{
					// Dark weathered concrete wharf apron (7.0 m wide, nav-enabled!)
					AddStrip(QuayAprons, 3.50, 7.00, TopY, EmbankThick);
					AddStrip(CopingCaps, 0.26, 0.52, TopY + 0.05, 0.16);

					// Iron mooring bollards every 14 m
					while (NextBollardDist <= ArcDist + SegLen)
					{
						const double T = FMath::Clamp((NextBollardDist - ArcDist) / SegLen, 0.0, 1.0);
						const FVector2D P = FMath::Lerp(A + NA * 0.72, B + NB * 0.72, T);
						if (!Clearance.Blocked(P, 0.5, 0.8))
						{
							const FTransform Frame(YawFromDir2D(Tan), ToUnrealCm(P.X, TopY, P.Y));
							AppendBollard(Frame, SteelBoxes, SteelCyls);
						}
						NextBollardDist += kBollardStepM;
					}

					// Occasional weathered wooden crate
					while (NextCrateDist <= ArcDist + SegLen)
					{
						const double T = FMath::Clamp((NextCrateDist - ArcDist) / SegLen, 0.0, 1.0);
						const FVector2D P = FMath::Lerp(A + NA * 5.40, B + NB * 5.40, T);
						if (!Clearance.Blocked(P, 1.0, 1.2) && !Water.IsWet(P))
						{
							const double JitterYaw = (Hash01(SegIdx * 13 + I, FMath::RoundToInt32(NextCrateDist)) - 0.5) * 28.0;
							const FRotator Rot = YawFromDir2D(Tan) + FRotator(0.0, JitterYaw, 0.0);
							const FTransform Frame(Rot, ToUnrealCm(P.X, TopY, P.Y));
							AppendCrate(Frame, Crates, SteelBoxes);
						}
						NextCrateDist += kCrateStepM;
					}
				}
			}
			else if (bAbutment)
			{
				const FVector2D Mid = (A + B) * 0.5 + NMid * 3.5;
				if (!Clearance.InsideBuilding(Mid, 0.2))
				{
					// Clean concrete transition slab linking promenade/quay to bridge approach (no blocking rails!)
					AddStrip(AbutmentSlabs, 3.50, 7.00, TopY, EmbankThick);
				}
			}

			ArcDist += SegLen;
		}
	}

	// Commit batched HISM components.
	CommitHism(Actor, TEXT("WF_PromenadeDecks"),  Cube,     Pal.PromenadeDeck,  TEXT("MA_SimpleWorld"), true,  true,  45000.0, PromDecks);
	CommitHism(Actor, TEXT("WF_EmbankmentWalls"), Cube,     Pal.EmbankmentWall, TEXT("MA_SimpleWorld"), false, true,  45000.0, EmbankWalls);
	CommitHism(Actor, TEXT("WF_CopingCaps"),      Cube,     Pal.CopingStone,    TEXT("MA_SimpleWorld"), false, true,  35000.0, CopingCaps);
	CommitHism(Actor, TEXT("WF_BikeLanes"),       Cube,     Pal.BikeLane,       TEXT("NoCollision"),    false, false, 40000.0, BikeLanes);
	CommitHism(Actor, TEXT("WF_BikeStripes"),     Cube,     Pal.BikeEdge,       TEXT("NoCollision"),    false, false, 30000.0, BikeStripes);

	CommitHism(Actor, TEXT("WF_ParkPaths"),       Cube,     Pal.ParkPath,       TEXT("MA_SimpleWorld"), true,  false, 38000.0, ParkPaths);
	CommitHism(Actor, TEXT("WF_ParkCurbs"),       Cube,     Pal.CopingStone,    TEXT("NoCollision"),    false, false, 24000.0, ParkCurbs);

	CommitHism(Actor, TEXT("WF_QuayAprons"),      Cube,     Pal.QuayApron,      TEXT("MA_SimpleWorld"), true,  true,  45000.0, QuayAprons);
	CommitHism(Actor, TEXT("WF_AbutmentSlabs"),   Cube,     Pal.EmbankmentWall, TEXT("MA_SimpleWorld"), true,  true,  45000.0, AbutmentSlabs);

	CommitHism(Actor, TEXT("WF_RailPosts"),       Cube,     Pal.DarkSteel,      TEXT("BlockAll"),       true,  true,  28000.0, RailPosts);
	CommitHism(Actor, TEXT("WF_RailBarsBlock"),   Cube,     Pal.DarkSteel,      TEXT("BlockAll"),       true,  true,  28000.0, RailBarsBlock);
	CommitHism(Actor, TEXT("WF_RailBarsLow"),     Cube,     Pal.DarkSteel,      TEXT("NoCollision"),    false, false, 20000.0, RailBarsLow);

	CommitHism(Actor, TEXT("WF_SteelBoxes"),      Cube,                       Pal.DarkSteel, TEXT("BlockAll"),    false, true,  24000.0, SteelBoxes);
	CommitHism(Actor, TEXT("WF_SteelCyls"),       Cylinder ? Cylinder : Cube, Pal.DarkSteel, TEXT("BlockAll"),    false, true,  24000.0, SteelCyls);
	CommitHism(Actor, TEXT("WF_LampGlows"),       Cylinder ? Cylinder : Cube, Pal.LampGlow,  TEXT("NoCollision"), false, false, 26000.0, LampGlows);
	CommitHism(Actor, TEXT("WF_CedarBenches"),    Cube,     Pal.CedarWood,      TEXT("NoCollision"),    false, true,  22000.0, CedarSlats);

	CommitHism(Actor, TEXT("WF_PlanterBoxes"),    Cube,     Pal.PlanterStone,   TEXT("BlockAll"),       true,  true,  26000.0, PlanterBoxes);
	CommitHism(Actor, TEXT("WF_PlanterSoils"),    Cube,     Pal.PlanterSoil,    TEXT("NoCollision"),    false, false, 18000.0, PlanterSoils);
	CommitHism(Actor, TEXT("WF_PlanterBirch"),    BirchMesh, nullptr,           TEXT("BlockAll"),       false, true,  32000.0, BirchTrees);
	CommitHism(Actor, TEXT("WF_PlanterPine"),     PineMesh,  nullptr,           TEXT("BlockAll"),       false, true,  32000.0, PineTrees);
	CommitHism(Actor, TEXT("WF_SaplingTrunks"),   Cylinder ? Cylinder : Cube, Pal.CedarWood,    TEXT("NoCollision"), false, true, 24000.0, FallbackTrunks);
	CommitHism(Actor, TEXT("WF_SaplingCrowns"),   Sphere ? Sphere : Cube,     Pal.SaplingGreen, TEXT("NoCollision"), false, true, 28000.0, FallbackCrowns);

	CommitHism(Actor, TEXT("WF_QuayCrates"),      Cube,     Pal.CrateWood,      TEXT("BlockAll"),       true,  true,  24000.0, Crates);

	const int32 TotalInstances = PromDecks.Num() + EmbankWalls.Num() + CopingCaps.Num() + BikeLanes.Num()
		+ BikeStripes.Num() + ParkPaths.Num() + ParkCurbs.Num() + QuayAprons.Num() + AbutmentSlabs.Num()
		+ RailPosts.Num() + RailBarsBlock.Num() + RailBarsLow.Num() + SteelBoxes.Num() + SteelCyls.Num() + LampGlows.Num()
		+ CedarSlats.Num() + PlanterBoxes.Num() + PlanterSoils.Num() + BirchTrees.Num() + PineTrees.Num()
		+ FallbackTrunks.Num() + FallbackCrowns.Num() + Crates.Num();

	UE_LOG(LogTemp, Display,
		TEXT("CITYRUNTIME stage Waterfront: segments=%d promenade=%d park=%d quay=%d rails=%d lamps=%d benches=%d"),
		Layout.CoastSegments.Num(), NumPromenade, NumPark, NumQuay, RailPostCount, LampCount, BenchCount);

	return TotalInstances;
}
