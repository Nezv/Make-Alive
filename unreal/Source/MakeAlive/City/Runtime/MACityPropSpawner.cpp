#include "City/Runtime/MACityPropSpawner.h"
#include "City/Runtime/MACityRuntimeParts.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UObject/UObjectGlobals.h"

namespace MAPropKit
{
	using MACityParts::LoadBasicShape;

	UStaticMesh* LoadQuiet(const FString& Path)
	{
		return Cast<UStaticMesh>(StaticLoadObject(UStaticMesh::StaticClass(), nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn));
	}

	/** <Pkg>/<Name>/<Name>.<Name> first, then <Pkg>/<Name>.<Name>. */
	UStaticMesh* LoadProjectMesh(const FString& Pkg, const FString& Name)
	{
		if (UStaticMesh* M = LoadQuiet(FString::Printf(TEXT("%s/%s/%s.%s"), *Pkg, *Name, *Name, *Name))) { return M; }
		return LoadQuiet(FString::Printf(TEXT("%s/%s.%s"), *Pkg, *Name, *Name));
	}

	struct FBucket
	{
		UStaticMesh* Mesh = nullptr;
		UMaterialInterface* Material = nullptr; // null: the mesh's own
		double CullCm = 12000.0;
		bool bCollide = false;
		bool bShadow = true;
		TArray<FTransform> Instances;
	};

	struct FSpawner
	{
		UWorld* World;
		TMap<FString, FBucket> Buckets;
		TMap<FString, UMaterialInstanceDynamic*> Mids;
		TMap<FString, UStaticMesh*> MeshCache;
		AActor* Actor = nullptr;
		UMaterialInterface* BaseMat = nullptr;
		UMaterialInterface* BarkMat = nullptr;

		// current prop
		FTransform Frame = FTransform::Identity;
		double Cull = 12000.0;
		bool bCollide = false;

		UMaterialInterface* Colour(const FLinearColor& C)
		{
			const FString Key = C.ToFColor(true).ToHex();
			if (UMaterialInstanceDynamic** F = Mids.Find(Key)) { return *F; }
			UMaterialInstanceDynamic* Mid = nullptr;
			if (BaseMat)
			{
				Mid = UMaterialInstanceDynamic::Create(BaseMat, Actor);
				Mid->SetVectorParameterValue(TEXT("Color"), C);
			}
			Mids.Add(Key, Mid);
			return Mid;
		}

		UStaticMesh* Cached(const FString& Pkg, const FString& Name)
		{
			const FString Key = Pkg + TEXT("/") + Name;
			if (UStaticMesh** F = MeshCache.Find(Key)) { return *F; }
			UStaticMesh* M = LoadProjectMesh(Pkg, Name);
			MeshCache.Add(Key, M);
			return M;
		}

		/** One kit part: a basic shape (Cube, Cylinder, Sphere, Cone) in prop-local cm, coloured. */
		void Part(const TCHAR* Shape, const FLinearColor& C, const FVector& CentreCm, const FVector& SizeCm,
			const FRotator& Rot = FRotator::ZeroRotator, bool bCol = false, bool bShadow = true)
		{
			const FString Key = FString::Printf(TEXT("%s|%s|%d|%d|%d"), Shape, *C.ToFColor(true).ToHex(), (int32)Cull, bCol ? 1 : 0, bShadow ? 1 : 0);
			FBucket* B = Buckets.Find(Key);
			if (!B)
			{
				B = &Buckets.Add(Key);
				B->Mesh = LoadBasicShape(Shape);
				B->Material = Colour(C);
				B->CullCm = Cull;
				B->bCollide = bCol && bCollide;
				B->bShadow = bShadow;
			}
			if (B->Mesh)
			{
				B->Instances.Add(FTransform(Rot, CentreCm, SizeCm / 100.0) * Frame);
			}
		}

		void Cyl(const FLinearColor& C, const FVector& CentreCm, double DiaCm, double HeightCm, const FRotator& Rot = FRotator::ZeroRotator, bool bCol = false)
		{
			Part(TEXT("Cylinder"), C, CentreCm, FVector(DiaCm, DiaCm, HeightCm), Rot, bCol);
		}
		void Box(const FLinearColor& C, const FVector& CentreCm, const FVector& SizeCm, const FRotator& Rot = FRotator::ZeroRotator, bool bCol = false)
		{
			Part(TEXT("Cube"), C, CentreCm, SizeCm, Rot, bCol);
		}

		/** A real mesh set on its base (bounds-corrected), optional extra yaw and offset. */
		bool Real(const FString& Pkg, const FString& Name, double Extra = 0.0, const FVector& OffsetCm = FVector::ZeroVector, double ExtraYaw = 0.0)
		{
			UStaticMesh* M = Cached(Pkg, Name);
			if (!M) { return false; }
			const FString Key = FString::Printf(TEXT("real|%s|%d|%d"), *Name, (int32)Cull, bCollide ? 1 : 0);
			FBucket* B = Buckets.Find(Key);
			if (!B)
			{
				B = &Buckets.Add(Key);
				B->Mesh = M;
				B->CullCm = Cull;
				B->bCollide = bCollide;
			}
			const FBoxSphereBounds Bd = M->GetBounds();
			const double Lift = -(Bd.Origin.Z - Bd.BoxExtent.Z);
			B->Instances.Add(FTransform(FRotator(0.0, ExtraYaw, 0.0), FVector(0.0, 0.0, Lift) + OffsetCm) * Frame);
			(void)Extra;
			return true;
		}

		/** A real mesh as its own static component (keeps its own materials: the vehicle paint/glass instances lack the
		 *  instanced-mesh usage flag, so HISM would warn and fall back to grey). Set on its base, like Real(). */
		bool Static(const FString& Pkg, const FString& Name)
		{
			UStaticMesh* M = Cached(Pkg, Name);
			if (!M || !Actor) { return false; }
			const FBoxSphereBounds Bd = M->GetBounds();
			const double Lift = -(Bd.Origin.Z - Bd.BoxExtent.Z);
			const FName CName = MakeUniqueObjectName(Actor, UStaticMeshComponent::StaticClass(), FName(*FString::Printf(TEXT("PropStatic_%s"), *Name)));
			UStaticMeshComponent* Comp = NewObject<UStaticMeshComponent>(Actor, CName);
			Actor->AddInstanceComponent(Comp);
			Comp->SetMobility(EComponentMobility::Static);
			Comp->SetStaticMesh(M);
			Comp->SetCollisionProfileName(bCollide ? FName(TEXT("BlockAll")) : FName(TEXT("NoCollision")));
			Comp->SetCullDistance((float)Cull);
			Comp->SetupAttachment(Actor->GetRootComponent());
			Comp->SetRelativeTransform(FTransform(FVector(0.0, 0.0, Lift)) * Frame); // the actor stands at the origin
			Comp->RegisterComponent();
			return true;
		}
	};

	// Palette
	const FLinearColor Charcoal(0.018f, 0.018f, 0.020f);
	const FLinearColor DarkSteel(0.045f, 0.047f, 0.052f);
	const FLinearColor RustRed(0.20f, 0.045f, 0.025f);
	const FLinearColor RustBlue(0.03f, 0.07f, 0.14f);
	const FLinearColor RustOrange(0.32f, 0.11f, 0.02f);
	const FLinearColor RimDark(0.025f, 0.020f, 0.018f);
	const FLinearColor Ember(1.0f, 0.42f, 0.04f);
	const FLinearColor WoodGrey(0.17f, 0.13f, 0.095f);
	const FLinearColor WoodDark(0.08f, 0.06f, 0.045f);
	const FLinearColor HazOrange(0.55f, 0.20f, 0.02f);
	const FLinearColor HazWhite(0.62f, 0.60f, 0.55f);
	const FLinearColor ConeOrange(0.60f, 0.16f, 0.02f);
	const FLinearColor Rubber(0.012f, 0.012f, 0.012f);
	const FLinearColor SignalYellow(0.42f, 0.30f, 0.04f);
	const FLinearColor SignGreen(0.03f, 0.12f, 0.07f);
	const FLinearColor GlassDark(0.03f, 0.05f, 0.06f);
	const FLinearColor Straw(0.50f, 0.36f, 0.09f);
	const FLinearColor Galvanised(0.34f, 0.35f, 0.36f);
	const FLinearColor TractorRed(0.26f, 0.04f, 0.03f);
	const FLinearColor TractorGreen(0.05f, 0.15f, 0.06f);
	const FLinearColor Bark(0.060f, 0.045f, 0.032f);
	const FLinearColor CutWood(0.38f, 0.30f, 0.20f);
	const FLinearColor Rock(0.13f, 0.13f, 0.125f);
	const FLinearColor Concrete(0.22f, 0.21f, 0.19f);
	const FLinearColor Cable(0.015f, 0.015f, 0.016f);

	bool IsUrban(const FString& C)
	{
		return C == TEXT("alley") || C == TEXT("sidewalk") || C == TEXT("road") || C == TEXT("plaza") || C == TEXT("industrial");
	}

	/** Deterministic 0..1 from a prop's position. */
	double Rnd(const FVector& P, int32 K)
	{
		const double V = FMath::Sin(P.X * 12.9898 + P.Z * 78.233 + K * 37.719) * 43758.5453;
		return V - FMath::FloorToDouble(V);
	}

	void Barrel(FSpawner& S, const FLinearColor& Body, bool bFire)
	{
		S.Cyl(Body, FVector(0, 0, 45), 58, 90, FRotator::ZeroRotator, true);
		S.Cyl(RimDark, FVector(0, 0, 8), 61, 5);
		S.Cyl(RimDark, FVector(0, 0, 82), 61, 5);
		if (bFire)
		{
			S.Cyl(Ember, FVector(0, 0, 88), 48, 3, FRotator::ZeroRotator, false);
			S.Cyl(FLinearColor(0.02f, 0.015f, 0.01f), FVector(0, 0, 91), 22, 4);
		}
		else
		{
			S.Cyl(DarkSteel, FVector(0, 0, 90), 52, 2);
		}
	}

	void Bag(FSpawner& S, const FVector& P, double R)
	{
		S.Part(TEXT("Sphere"), Charcoal, P, FVector(R * 2.0, R * 1.7, R * 1.2));
	}

	void Cone(FSpawner& S)
	{
		S.Box(Rubber, FVector(0, 0, 2), FVector(40, 40, 4));
		S.Part(TEXT("Cone"), ConeOrange, FVector(0, 0, 36), FVector(30, 30, 64));
		S.Cyl(HazWhite, FVector(0, 0, 38), 20, 8);
	}

	void Sawhorse(FSpawner& S)
	{
		for (int32 Sx = -1; Sx <= 1; Sx += 2)
		{
			for (int32 Sy = -1; Sy <= 1; Sy += 2)
			{
				S.Box(WoodGrey, FVector(Sx * 45, Sy * 14, 40), FVector(6, 6, 92), FRotator(0, 0, Sy * 12.0));
			}
		}
		S.Box(WoodGrey, FVector(0, 0, 85), FVector(130, 10, 8));
		S.Box(HazOrange, FVector(0, -1, 92), FVector(150, 5, 18), FRotator::ZeroRotator, true);
		for (int32 I = -3; I <= 3; I += 2)
		{
			S.Box(HazWhite, FVector(I * 18, -4, 92), FVector(11, 1.5, 18), FRotator(0, 0, 0));
		}
	}

	void TrafficLight(FSpawner& S)
	{
		S.Cyl(DarkSteel, FVector(0, 0, 250), 20, 500, FRotator::ZeroRotator, true);
		S.Cyl(DarkSteel, FVector(0, 0, 10), 36, 20);
		S.Box(DarkSteel, FVector(0, -120, 480), FVector(14, 260, 14)); // arm reaches out over the street (-Y)
		for (int32 I = 0; I < 2; ++I)
		{
			const double Y = -(70 + I * 120);
			S.Box(SignalYellow, FVector(0, Y, 440), FVector(28, 30, 90));
			S.Box(Charcoal, FVector(-16, Y, 462), FVector(10, 36, 8)); // visors
			S.Box(Charcoal, FVector(-16, Y, 440), FVector(10, 36, 8));
			S.Box(Charcoal, FVector(-16, Y, 418), FVector(10, 36, 8));
		}
		S.Box(SignGreen, FVector(0, -230, 475), FVector(6, 70, 24));
	}

	void BusShelter(FSpawner& S)
	{
		for (int32 Sx = -1; Sx <= 1; Sx += 2)
		{
			S.Cyl(DarkSteel, FVector(Sx * 160, 80, 120), 10, 240);
			S.Cyl(DarkSteel, FVector(Sx * 160, -80, 120), 10, 240);
		}
		S.Box(DarkSteel, FVector(0, 0, 245), FVector(350, 190, 8));
		S.Box(GlassDark, FVector(0, -80, 125), FVector(320, 4, 210));
		S.Box(GlassDark, FVector(-160, 0, 125), FVector(4, 160, 210));
		S.Box(GlassDark, FVector(160, 0, 125), FVector(4, 160, 210));
		S.Box(WoodGrey, FVector(0, -50, 48), FVector(240, 40, 6), FRotator::ZeroRotator, true);
		S.Box(DarkSteel, FVector(-100, -50, 24), FVector(6, 30, 48));
		S.Box(DarkSteel, FVector(100, -50, 24), FVector(6, 30, 48));
	}

	void StreetSign(FSpawner& S)
	{
		S.Cyl(DarkSteel, FVector(0, 0, 130), 7, 260, FRotator::ZeroRotator, true);
		S.Box(SignGreen, FVector(0, 4, 235), FVector(70, 3, 24));
		S.Box(FLinearColor(0.35f, 0.04f, 0.03f), FVector(0, 4, 195), FVector(46, 3, 46));
	}

	void Tractor(FSpawner& S)
	{
		S.Box(TractorGreen, FVector(20, 0, 80), FVector(220, 100, 50), FRotator::ZeroRotator, true);
		S.Box(TractorGreen, FVector(110, 0, 105), FVector(110, 90, 55), FRotator::ZeroRotator, true); // hood
		for (int32 Sy = -1; Sy <= 1; Sy += 2)
		{
			S.Box(DarkSteel, FVector(-30, Sy * 42, 170), FVector(8, 8, 110));
			S.Box(DarkSteel, FVector(-90, Sy * 42, 170), FVector(8, 8, 110));
			S.Cyl(Rubber, FVector(-60, Sy * 62, 65), 130, 36, FRotator(90, 0, 0), true);
			S.Cyl(TractorRed, FVector(-60, Sy * 62, 65), 70, 38, FRotator(90, 0, 0));
			S.Cyl(Rubber, FVector(130, Sy * 56, 38), 76, 26, FRotator(90, 0, 0), true);
		}
		S.Box(TractorGreen, FVector(-60, 0, 232), FVector(100, 100, 8));
		S.Box(GlassDark, FVector(-60, 0, 175), FVector(90, 84, 90));
		S.Cyl(DarkSteel, FVector(150, 20, 175), 8, 80);
	}

	void Silo(FSpawner& S)
	{
		S.Cyl(Galvanised, FVector(0, 0, 450), 320, 900, FRotator::ZeroRotator, true);
		S.Part(TEXT("Sphere"), Galvanised, FVector(0, 0, 900), FVector(320, 320, 150));
		S.Cyl(DarkSteel, FVector(0, 0, 985), 30, 30);
		S.Cyl(RimDark, FVector(0, 0, 20), 330, 40);
	}

	void HayBale(FSpawner& S, const FVector& At)
	{
		S.Cyl(Straw, FVector(0, 0, 60), 120, 120, FRotator(90, 0, 0), true);
		S.Cyl(FLinearColor(0.38f, 0.27f, 0.06f), FVector(0, 0, 60), 104, 126, FRotator(90, 0, 0));
		(void)At;
	}

	void Stump(FSpawner& S)
	{
		S.Cyl(Bark, FVector(0, 0, 25), 50, 50, FRotator::ZeroRotator, true);
		S.Cyl(CutWood, FVector(0, 0, 50.5), 44, 2);
		S.Cyl(Bark, FVector(24, 8, 6), 14, 14, FRotator(0, 30, 70));
	}

	void FallenLog(FSpawner& S)
	{
		S.Cyl(Bark, FVector(0, 0, 28), 52, 380, FRotator(90, 0, 0), true);
		S.Cyl(CutWood, FVector(190, 0, 28), 44, 2, FRotator(90, 0, 0));
		S.Cyl(Bark, FVector(-60, 30, 36), 12, 80, FRotator(80, 40, 0));
	}

	void Boulder(FSpawner& S, const FVector& P)
	{
		S.Part(TEXT("Sphere"), Rock, FVector(0, 0, 45), FVector(150, 120, 100), FRotator(0, Rnd(P, 1) * 180, 0), true);
		S.Part(TEXT("Sphere"), FLinearColor(0.10f, 0.10f, 0.095f), FVector(50, 30, 30), FVector(70, 60, 55), FRotator(10, 40, 20));
	}

	void Rubble(FSpawner& S, const FVector& P)
	{
		for (int32 I = 0; I < 7; ++I)
		{
			const double A = Rnd(P, I) * 360.0;
			const double R = Rnd(P, I + 20) * 90.0;
			const double Sz = 25.0 + Rnd(P, I + 40) * 45.0;
			S.Box(I % 3 == 0 ? Rock : Concrete, FVector(FMath::Cos(A) * R, FMath::Sin(A) * R, Sz * 0.4),
				FVector(Sz, Sz * (0.6 + Rnd(P, I + 60)), Sz * 0.8), FRotator(Rnd(P, I + 80) * 30, A, Rnd(P, I + 90) * 25), I == 0);
		}
	}

	void WoodFence(FSpawner& S, const FMACityProp& P, double TerrainY)
	{
		// local frame: +X toward EndM (frame has yaw already; use the segment vector in world cm instead)
		const FVector A(P.AtM.X * 100.0, P.AtM.Z * 100.0, 0.0);
		const FVector B(P.EndM.X * 100.0, P.EndM.Z * 100.0, 0.0);
		const FVector D = B - A;
		const double Len = D.Size();
		if (Len < 50.0) { return; }
		const FTransform Saved = S.Frame;
		const double Yaw = FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X));
		S.Frame = FTransform(FRotator(0, Yaw, 0), FVector(A.X, A.Y, TerrainY * 100.0));
		const int32 N = FMath::Max(1, FMath::RoundToInt(Len / 250.0));
		for (int32 I = 0; I <= N; ++I)
		{
			const double X = Len * I / N;
			const double H = 105.0 + Rnd(P.AtM, I) * 25.0;
			S.Box(WoodGrey, FVector(X, 0, H * 0.5), FVector(12, 12, H), FRotator(0, 0, (Rnd(P.AtM, I + 5) - 0.5) * 8.0), true);
		}
		for (int32 R = 0; R < 2; ++R)
		{
			S.Box(WoodDark, FVector(Len * 0.5, 4, 45 + R * 45), FVector(Len, 4, 12),
				FRotator((Rnd(P.AtM, R + 11) - 0.5) * 2.5, 0, 0));
		}
		S.Frame = Saved;
	}

	void AlleyWire(FSpawner& S, const FMACityProp& P)
	{
		const FVector A(P.AtM.X * 100.0, P.AtM.Z * 100.0, P.AtM.Y * 100.0);
		const FVector B(P.EndM.X * 100.0, P.EndM.Z * 100.0, P.EndM.Y * 100.0);
		const FTransform Saved = S.Frame;
		S.Frame = FTransform::Identity;
		const FVector D = B - A;
		const FVector Side = FVector(-D.Y, D.X, 0.0).GetSafeNormal();
		const double Len = D.Size();
		const double Sag = FMath::Clamp(Len * 0.04, 10.0, 90.0);
		for (int32 W = 0; W < 3; ++W)
		{
			const FVector Off = Side * (W - 1) * 14.0 + FVector(0, 0, W * -4.0);
			FVector Prev = A + Off;
			for (int32 K = 1; K <= 8; ++K)
			{
				const double T = K / 8.0;
				FVector Cur = A + D * T + Off;
				Cur.Z -= Sag * 4.0 * T * (1.0 - T);
				const FVector Seg = Cur - Prev;
				const double SL = Seg.Size();
				if (SL > 1.0)
				{
					S.Part(TEXT("Cylinder"), Cable, (Prev + Cur) * 0.5, FVector(2.5, 2.5, SL), FRotationMatrix::MakeFromZ(Seg).Rotator());
				}
				Prev = Cur;
			}
		}
		S.Frame = Saved;
	}
}

namespace
{
	bool InPolyXZ(const FVector2D& P, const TArray<FVector2D>& Poly)
	{
		bool bIn = false;
		const int32 N = Poly.Num();
		for (int32 I = 0, J = N - 1; I < N; J = I++)
		{
			const FVector2D& A = Poly[I];
			const FVector2D& B = Poly[J];
			if (((A.Y > P.Y) != (B.Y > P.Y)) && (P.X < (B.X - A.X) * (P.Y - A.Y) / (B.Y - A.Y) + A.X)) { bIn = !bIn; }
		}
		return bIn;
	}

	/** True when P (city x, z) falls inside any building footprint. */
	bool InsideBuilding(const FMACityLayout& Layout, const FVector2D& P)
	{
		for (const FMACityBuilding& B : Layout.Buildings)
		{
			if (B.Footprint.Num() < 3) { continue; }
			double X0 = 1e18, Z0 = 1e18, X1 = -1e18, Z1 = -1e18;
			for (const FVector2D& V : B.Footprint)
			{
				X0 = FMath::Min(X0, V.X); Z0 = FMath::Min(Z0, V.Y); X1 = FMath::Max(X1, V.X); Z1 = FMath::Max(Z1, V.Y);
			}
			if (P.X < X0 || P.X > X1 || P.Y < Z0 || P.Y > Z1) { continue; }
			if (InPolyXZ(P, B.Footprint)) { return true; }
		}
		return false;
	}
}

namespace MACityPropSpawner
{
	int32 Spawn(UWorld* World, const FMACityLayout& Layout, const FMACityWater& Water,
		const FMACityTerrain& Terrain, TArray<TObjectPtr<AActor>>& Tracked)
	{
		using namespace MAPropKit;
		const double T0 = FPlatformTime::Seconds();
		if (!World || Layout.Props.Num() == 0) { return 0; }
		FSpawner S;
		S.World = World;
		S.Actor = MACityParts::SpawnStageActor(World);
		if (!S.Actor) { return 0; }
		Tracked.Add(S.Actor);
		S.BaseMat = Cast<UMaterialInterface>(StaticLoadObject(UMaterialInterface::StaticClass(), nullptr,
			TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"), nullptr, LOAD_Quiet | LOAD_NoWarn));

		int32 Total = 0, Alley = 0, Sidewalk = 0, Road = 0, Farm = 0, Plaza = 0, Industrial = 0, Forest = 0;
		for (const FMACityProp& P : Layout.Props)
		{
			const FVector2D Flat(P.AtM.X, P.AtM.Z);
			if (Water.HasWater() && Water.IsWet(Flat)) { continue; }
			if (P.Subtype != TEXT("alley_wire") && InsideBuilding(Layout, Flat)) { continue; }
			const FString& Sub = P.Subtype;
			const double Ground = Terrain.HeightAt(Flat);
			const bool bUrban = IsUrban(P.Category);
			const double Y = (Sub == TEXT("alley_wire")) ? P.AtM.Y : (bUrban ? FMath::Max(P.AtM.Y, Ground) : Ground);
			const double Sc = FMath::Clamp(P.Scale, 0.3, 3.0);
			S.Frame = FTransform(FRotator(0.0, -P.YawDeg, 0.0), FVector(P.AtM.X * 100.0, P.AtM.Z * 100.0, Y * 100.0), FVector(Sc));

			const bool bBig = Sub == TEXT("silo") || Sub == TEXT("alley_wire") || Sub == TEXT("traffic_light");
			const bool bMed = Sub.StartsWith(TEXT("vehicle_")) || Sub == TEXT("tractor") || Sub == TEXT("bus_shelter") || Sub == TEXT("shipping_container")
				|| Sub.StartsWith(TEXT("dumpster")) || Sub == TEXT("jersey_barrier") || Sub == TEXT("sandbag_wall") || Sub == TEXT("wood_fence")
				|| Sub == TEXT("generator") || Sub == TEXT("vending_machine") || Sub == TEXT("fallen_log") || Sub == TEXT("boulder") || Sub == TEXT("rubble_pile");
			S.Cull = bBig ? 32000.0 : (bMed ? 22000.0 : 12000.0);
			S.bCollide = !(Sub == TEXT("trash_bag_pile") || Sub == TEXT("traffic_cone") || Sub == TEXT("alley_wire"));

			const FString Cover = TEXT("/Game/CityKit/Cover");
			const FString Props = TEXT("/Game/Props");
			const FString Veh = TEXT("/Game/Vehicles");
			bool bDone = true;

			if (Sub == TEXT("dumpster_closed") || Sub == TEXT("dumpster_open") || Sub == TEXT("jersey_barrier")
				|| Sub == TEXT("sandbag_wall") || Sub == TEXT("shipping_container"))
			{
				bDone = S.Real(Cover, Sub);
				if (!bDone)
				{
					const FVector Sz = Sub == TEXT("shipping_container") ? FVector(600, 245, 260) : (Sub == TEXT("sandbag_wall") ? FVector(200, 60, 100) : (Sub == TEXT("jersey_barrier") ? FVector(300, 60, 90) : FVector(180, 110, 130)));
					S.Box(Sub == TEXT("sandbag_wall") ? FLinearColor(0.22f, 0.18f, 0.11f) : (Sub == TEXT("shipping_container") ? RustBlue : (Sub == TEXT("jersey_barrier") ? Concrete : TractorGreen)),
						FVector(0, 0, Sz.Z * 0.5), Sz, FRotator::ZeroRotator, true);
					bDone = true;
				}
			}
			else if (Sub == TEXT("trash_can"))
			{
				bDone = S.Real(Props, TEXT("pedal_bin_closed")) || S.Real(Props, TEXT("hazard_bin"));
				if (!bDone) { S.Cyl(DarkSteel, FVector(0, 0, 40), 50, 80, FRotator::ZeroRotator, true); bDone = true; }
			}
			else if (Sub == TEXT("mailbox"))
			{
				bDone = S.Real(Props, TEXT("mail_boxes"));
				if (!bDone) { S.Box(TractorGreen, FVector(0, 0, 60), FVector(50, 40, 120), FRotator::ZeroRotator, true); bDone = true; }
			}
			else if (Sub == TEXT("cardboard_stack"))
			{
				const int32 N = 2 + (int32)(Rnd(P.AtM, 3) * 1.99);
				for (int32 I = 0; I < N; ++I)
				{
					const FTransform Saved = S.Frame;
					S.Frame = FTransform(FRotator(0, (Rnd(P.AtM, I + 7) - 0.5) * 30.0, 0), FVector(0, 0, I * 42.0)) * Saved;
					if (!S.Real(Props, I == N - 1 ? TEXT("cardboard_box_open") : TEXT("cardboard_box_closed")))
					{
						S.Box(FLinearColor(0.30f, 0.20f, 0.10f), FVector(0, 0, 20), FVector(50, 40, 40), FRotator::ZeroRotator, true);
					}
					S.Frame = Saved;
				}
			}
			else if (Sub == TEXT("crate_stack") || Sub == TEXT("farm_crate"))
			{
				const int32 N = Sub == TEXT("crate_stack") ? 2 : 1;
				for (int32 I = 0; I < N; ++I)
				{
					const FTransform Saved = S.Frame;
					S.Frame = FTransform(FRotator(0, (Rnd(P.AtM, I + 9) - 0.5) * 25.0, 0), FVector(0, 0, I * 55.0)) * Saved;
					if (!S.Real(Props, TEXT("crate_legs_closed")))
					{
						S.Box(WoodGrey, FVector(0, 0, 25), FVector(60, 50, 50), FRotator::ZeroRotator, true);
					}
					S.Frame = Saved;
				}
			}
			else if (Sub == TEXT("shopping_cart"))
			{
				if (!S.Real(Props, TEXT("shopping_cart_closed"))) { S.Box(Galvanised, FVector(0, 0, 50), FVector(100, 55, 90), FRotator::ZeroRotator, true); }
			}
			else if (Sub == TEXT("pallet") || Sub == TEXT("bench") || Sub == TEXT("cable_reel") || Sub == TEXT("generator")
				|| Sub == TEXT("vending_machine") || Sub == TEXT("notice_board") || Sub == TEXT("waiting_bench"))
			{
				const bool bOk = S.Real(Props, Sub);
				if (!bOk)
				{
					if (Sub == TEXT("pallet")) { S.Box(WoodGrey, FVector(0, 0, 8), FVector(120, 100, 16), FRotator::ZeroRotator, true); }
					else if (Sub == TEXT("bench")) { S.Box(WoodGrey, FVector(0, 0, 45), FVector(160, 45, 8), FRotator::ZeroRotator, true); S.Box(DarkSteel, FVector(0, 0, 22), FVector(150, 8, 44)); }
					else if (Sub == TEXT("cable_reel")) { S.Cyl(WoodGrey, FVector(0, 0, 45), 90, 90, FRotator(90, 0, 0), true); }
					else if (Sub == TEXT("generator")) { S.Box(TractorGreen, FVector(0, 0, 40), FVector(100, 60, 80), FRotator::ZeroRotator, true); }
					else if (Sub == TEXT("vending_machine")) { S.Box(RustRed, FVector(0, 0, 90), FVector(90, 80, 180), FRotator::ZeroRotator, true); }
					else { S.Box(WoodGrey, FVector(0, 0, 100), FVector(120, 10, 100), FRotator::ZeroRotator, true); }
				}
			}
			else if (Sub.StartsWith(TEXT("vehicle_")))
			{
				const TCHAR* Name = Sub == TEXT("vehicle_truck") ? TEXT("military_truck_crashed")
					: Sub == TEXT("vehicle_sedan") ? TEXT("sedan_crashed")
					: Sub == TEXT("vehicle_pickup") ? TEXT("pickup_crashed")
					: Sub == TEXT("vehicle_van") ? TEXT("van_crashed")
					: Sub == TEXT("vehicle_police") ? TEXT("police_crashed")
					: TEXT("ambulance_crashed");
				if (!S.Static(Veh, Name))
				{
					S.Box(Sub == TEXT("vehicle_police") ? DarkSteel : RustRed, FVector(0, 0, 70), FVector(450, 190, 90), FRotator::ZeroRotator, true);
					S.Box(GlassDark, FVector(-20, 0, 135), FVector(220, 170, 50));
				}
			}
			else if (Sub == TEXT("trash_bag_pile"))
			{
				const int32 N = 3 + (int32)(Rnd(P.AtM, 2) * 2.99);
				for (int32 I = 0; I < N; ++I)
				{
					const double A = I * 2.4 + Rnd(P.AtM, I) * 1.5;
					const double R = I == 0 ? 0.0 : 22.0 + Rnd(P.AtM, I + 4) * 12.0;
					Bag(S, FVector(FMath::Cos(A) * R, FMath::Sin(A) * R, 14 + (I > 3 ? 18 : 0)), 22.0 + Rnd(P.AtM, I + 8) * 8.0);
				}
			}
			else if (Sub == TEXT("barrel_oil")) { Barrel(S, RustRed, false); }
			else if (Sub == TEXT("barrel_hazard")) { Barrel(S, RustBlue, false); }
			else if (Sub == TEXT("barrel_fire")) { Barrel(S, RustOrange, true); }
			else if (Sub == TEXT("sawhorse")) { Sawhorse(S); }
			else if (Sub == TEXT("traffic_cone")) { Cone(S); }
			else if (Sub == TEXT("traffic_light")) { TrafficLight(S); }
			else if (Sub == TEXT("bus_shelter")) { BusShelter(S); }
			else if (Sub == TEXT("street_sign")) { StreetSign(S); }
			else if (Sub == TEXT("planter"))
			{
				S.Box(Concrete, FVector(0, 0, 25), FVector(110, 60, 50), FRotator::ZeroRotator, true);
				S.Part(TEXT("Sphere"), FLinearColor(0.03f, 0.06f, 0.025f), FVector(0, 0, 62), FVector(90, 46, 40));
			}
			else if (Sub == TEXT("bollard")) { S.Cyl(DarkSteel, FVector(0, 0, 45), 16, 90, FRotator::ZeroRotator, true); S.Cyl(HazOrange, FVector(0, 0, 80), 17, 8); }
			else if (Sub == TEXT("alley_wire")) { AlleyWire(S, P); }
			else if (Sub == TEXT("tractor"))
			{
				// P373: the modelled tractor (its front is +Y, the block one's +X); the blocks only where it is not imported
				if (!S.Real(Props, TEXT("tractor"), 0.0, FVector::ZeroVector, -90.0)) { Tractor(S); }
			}
			else if (Sub == TEXT("hay_bale")) { HayBale(S, P.AtM); }
			else if (Sub == TEXT("silo")) { Silo(S); }
			else if (Sub == TEXT("wood_fence")) { WoodFence(S, P, Ground); }
			else if (Sub == TEXT("tree_stump")) { Stump(S); }
			else if (Sub == TEXT("fallen_log")) { FallenLog(S); }
			else if (Sub == TEXT("boulder")) { Boulder(S, P.AtM); }
			else if (Sub == TEXT("rubble_pile")) { Rubble(S, P.AtM); }
			else
			{
				bDone = false;
			}
			if (!bDone) { continue; }

			++Total;
			if (P.Category == TEXT("alley")) { ++Alley; }
			else if (P.Category == TEXT("sidewalk")) { ++Sidewalk; }
			else if (P.Category == TEXT("road")) { ++Road; }
			else if (P.Category == TEXT("farm")) { ++Farm; }
			else if (P.Category == TEXT("plaza")) { ++Plaza; }
			else if (P.Category == TEXT("industrial")) { ++Industrial; }
			else if (P.Category == TEXT("forest")) { ++Forest; }
		}

		int32 Idx = 0;
		for (TPair<FString, FBucket>& KV : S.Buckets)
		{
			FBucket& B = KV.Value;
			if (!B.Mesh || B.Instances.Num() == 0) { continue; }
			UHierarchicalInstancedStaticMeshComponent* Comp = MACityParts::MakeHism(S.Actor,
				FString::Printf(TEXT("Props_%d"), Idx++), B.Mesh, B.bCollide ? TEXT("BlockAll") : TEXT("NoCollision"), true, B.bShadow);
			if (!Comp) { continue; }
			if (B.Material) { Comp->SetMaterial(0, B.Material); }
			Comp->SetCullDistances(0, (int32)B.CullCm);
			Comp->AddInstances(B.Instances, false, false, true);
		}
		const double Ms = (FPlatformTime::Seconds() - T0) * 1000.0;
		UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Props: total=%d (alley=%d sidewalk=%d road=%d farm=%d plaza=%d industrial=%d forest=%d) %.1f ms"),
			Total, Alley, Sidewalk, Road, Farm, Plaza, Industrial, Forest, Ms);
		return Total;
	}
}
