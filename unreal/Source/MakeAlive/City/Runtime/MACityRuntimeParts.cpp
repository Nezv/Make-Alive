#include "City/Runtime/MACityRuntimeParts.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

#include <cmath>

namespace MACityParts
{
	UStaticMesh* LoadBasicShape(const TCHAR* Name)
	{
		const FString Path = FString::Printf(TEXT("/Engine/BasicShapes/%s.%s"), Name, Name);
		return LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn);
	}

	AActor* SpawnStageActor(UWorld* World)
	{
		if (!World)
		{
			return nullptr;
		}
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AActor* Actor = World->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity, Params);
		if (!Actor)
		{
			return nullptr;
		}
		USceneComponent* Root = NewObject<USceneComponent>(Actor, TEXT("Root"));
		Root->SetMobility(EComponentMobility::Static);
		Actor->SetRootComponent(Root);
		Root->RegisterComponent();
		Actor->Tags.Add(TEXT("MACityRuntime"));
		return Actor;
	}

	UHierarchicalInstancedStaticMeshComponent* MakeHism(AActor* Actor, const FString& Name, UStaticMesh* Mesh,
		const TCHAR* Profile, bool bVisible, bool bCastShadow)
	{
		if (!Actor || !Mesh)
		{
			return nullptr;
		}
		const FName ComponentName = MakeUniqueObjectName(Actor, UHierarchicalInstancedStaticMeshComponent::StaticClass(), FName(*Name));
		UHierarchicalInstancedStaticMeshComponent* Comp = NewObject<UHierarchicalInstancedStaticMeshComponent>(Actor, ComponentName);
		Actor->AddInstanceComponent(Comp);
		// P360: what never moves is Static, set before it is registered: its bodies stay out of the tree physics keeps up every frame.
		Comp->SetMobility(EComponentMobility::Static);
		Comp->SetStaticMesh(Mesh);
		Comp->SetCollisionProfileName(FName(Profile));
		Comp->SetVisibility(bVisible, false);
		Comp->SetCastShadow(bCastShadow);
		Comp->SetupAttachment(Actor->GetRootComponent());
		Comp->RegisterComponent();
		return Comp;
	}

	namespace
	{
		struct FGroundLook
		{
			const TCHAR* Surface;
			FLinearColor A, B, C, Side;
			float PatchCm, GrainCm, GrainAmount, BareAt, JointCm, Rough;
			float NormalStrength, RoughVar, CrackAmount, OilAmount, WearAmount;
		};

		// M_CityGround's parameters (tools\unreal\city_kit.py GROUNDS and GROUND_EXTRAS, kept in step), linear. Roads: a
		// dark weathered urban asphalt with aggregate, oil and damp patches and polished wheel tracks (ref_city_terrain.jpg);
		// slabs: poured concrete panels with recessed joints, per-slab tone, seam grime and hairline cracks.
		// P339: stronger weathering, damp patches, cracks and roughness contrast on the paved surfaces.
		const FGroundLook GroundLooks[] = {
			{ TEXT("Asphalt"),  { 0.062f, 0.061f, 0.058f, 1.f }, { 0.076f, 0.074f, 0.070f, 1.f }, { 0.095f, 0.092f, 0.086f, 1.f }, { 0.050f, 0.048f, 0.045f, 1.f }, 1100.f, 4.f, 0.22f, 0.62f,   0.f, 0.74f, 1.25f, 0.65f, 0.50f, 0.60f, 0.70f },
			{ TEXT("Pavement"), { 0.172f, 0.170f, 0.162f, 1.f }, { 0.208f, 0.205f, 0.195f, 1.f }, { 0.145f, 0.143f, 0.137f, 1.f }, { 0.130f, 0.128f, 0.122f, 1.f },  700.f, 5.f, 0.32f, 0.46f, 150.f, 0.82f, 1.25f, 0.45f, 0.62f, 0.24f, 0.00f },
			{ TEXT("Plaza"),    { 0.168f, 0.165f, 0.156f, 1.f }, { 0.202f, 0.198f, 0.188f, 1.f }, { 0.142f, 0.139f, 0.132f, 1.f }, { 0.130f, 0.128f, 0.122f, 1.f },  800.f, 5.f, 0.32f, 0.48f, 100.f, 0.78f, 1.25f, 0.45f, 0.48f, 0.18f, 0.00f },
			{ TEXT("Lot"),      { 0.130f, 0.125f, 0.110f, 1.f }, { 0.185f, 0.176f, 0.155f, 1.f }, { 0.100f, 0.105f, 0.070f, 1.f }, { 0.100f, 0.095f, 0.085f, 1.f },  420.f, 6.f, 0.80f, 0.55f,   0.f, 0.93f, 0.85f, 0.32f, 0.18f, 0.18f, 0.00f },
			{ TEXT("Concrete"), { 0.176f, 0.173f, 0.165f, 1.f }, { 0.214f, 0.210f, 0.199f, 1.f }, { 0.148f, 0.145f, 0.138f, 1.f }, { 0.132f, 0.130f, 0.124f, 1.f },  700.f, 5.f, 0.34f, 0.45f, 200.f, 0.80f, 1.25f, 0.50f, 0.78f, 0.30f, 0.00f },
		};
	}

	UMaterialInterface* Weather(UMaterialInterface* Base, UObject* Outer, const TCHAR* Surface)
	{
		if (!Base || !Outer)
		{
			return Base;
		}
		const FString Name(Surface);
		// P326: the land surfaces keep M_CityLand's own tints (tools\unreal\city_land.py) at run time
		if (Name == TEXT("Grass") || Name == TEXT("Lawn") || Name == TEXT("Pasture") || Name == TEXT("Dirt"))
		{
			return Base;
		}
		for (const FGroundLook& L : GroundLooks)
		{
			if (Name == L.Surface)
			{
				UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Base, Outer);
				Mid->SetVectorParameterValue(TEXT("ColorA"), L.A);
				Mid->SetVectorParameterValue(TEXT("ColorB"), L.B);
				Mid->SetVectorParameterValue(TEXT("ColorC"), L.C);
				Mid->SetVectorParameterValue(TEXT("SideColor"), L.Side);
				Mid->SetScalarParameterValue(TEXT("PatchCm"), L.PatchCm);
				Mid->SetScalarParameterValue(TEXT("GrainCm"), L.GrainCm);
				Mid->SetScalarParameterValue(TEXT("GrainAmount"), L.GrainAmount);
				Mid->SetScalarParameterValue(TEXT("BareAt"), L.BareAt);
				Mid->SetScalarParameterValue(TEXT("JointCm"), L.JointCm);
				Mid->SetScalarParameterValue(TEXT("Roughness"), L.Rough);
				Mid->SetScalarParameterValue(TEXT("NormalStrength"), L.NormalStrength);
				Mid->SetScalarParameterValue(TEXT("RoughVar"), L.RoughVar);
				Mid->SetScalarParameterValue(TEXT("CrackAmount"), L.CrackAmount);
				Mid->SetScalarParameterValue(TEXT("OilAmount"), L.OilAmount);
				Mid->SetScalarParameterValue(TEXT("WearAmount"), L.WearAmount);
				return Mid;
			}
		}
		return Base;
	}

	UMaterialInterface* MutedBlade(UMaterialInterface* Base, UObject* Outer)
	{
		if (!Base || !Outer)
		{
			return Base;
		}
		// the kit's blade tints (city_land.py BLADES) are a saturated green; the dead city's grass is cool olive and straw
		const FString Name = Base->GetName();
		FLinearColor Tint;
		if (Name.Contains(TEXT("grass_dark")))
		{
			Tint = FLinearColor(0.060f, 0.070f, 0.040f);
		}
		else if (Name.Contains(TEXT("grass_light")))
		{
			Tint = FLinearColor(0.135f, 0.145f, 0.078f);
		}
		else if (Name.Contains(TEXT("dry")))
		{
			Tint = FLinearColor(0.215f, 0.185f, 0.105f);
		}
		else
		{
			return Base;
		}
		UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Base, Outer);
		Mid->SetVectorParameterValue(TEXT("Tint"), Tint);
		return Mid;
	}

	void Dress(UMeshComponent* Comp, const TCHAR* Surface)
	{
		if (Comp && FCString::Strcmp(Surface, TEXT("Asphalt")) == 0)
		{
			// P339: the photo asphalt (worn + damaged/cracked patches from the ground arrays); M_Road stays the fallback
			UMaterialInterface* Road = LoadObject<UMaterialInterface>(nullptr,
				TEXT("/Game/CityKit/Materials/M_CityRoad.M_CityRoad"), nullptr, LOAD_Quiet | LOAD_NoWarn);
			if (!Road)
			{
				Road = LoadObject<UMaterialInterface>(nullptr,
					TEXT("/Game/Authored/Environment/Road332/M_Road.M_Road"), nullptr, LOAD_Quiet | LOAD_NoWarn);
			}
			if (Road)
			{
				Comp->SetMaterial(0, Road);
				UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME asphalt: %s"), *Road->GetPathName());
				return;
			}
		}
		const FString Path = FString::Printf(TEXT("/Game/CityKit/Materials/MI_City%s.MI_City%s"), Surface, Surface);
		UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn);
		if (Comp && Material)
		{
			Comp->SetMaterial(0, Weather(Material, Comp, Surface));
		}
		else if (!Material)
		{
			UE_LOG(LogTemp, Warning, TEXT("CITYRUNTIME no ground material %s: run tools\\city.ps1 -Only kit"), *Path);
		}
	}

	FTransform SlabTransform(const FVector2D& A, const FVector2D& B, double WidthM, double TopM, double ThickM)
	{
		const double Dx = B.X - A.X;
		const double Dz = B.Y - A.Y;
		const double Len = FMath::Sqrt(Dx * Dx + Dz * Dz);
		const double Yaw = std::atan2(Dz, Dx) * (180.0 / PI);
		const FVector2D Mid((A.X + B.X) * 0.5, (A.Y + B.Y) * 0.5);
		return FTransform(FRotator(0.0, Yaw, 0.0), FVector(Mid.X * 100.0, Mid.Y * 100.0, (TopM - ThickM * 0.5) * 100.0),
			FVector(Len, WidthM, ThickM));
	}

	FTransform RectSlabTransform(double X0, double Z0, double X1, double Z1, double TopM, double ThickM)
	{
		const double W = FMath::Max(0.05, X1 - X0);
		const double D = FMath::Max(0.05, Z1 - Z0);
		return FTransform(FRotator::ZeroRotator,
			FVector((X0 + X1) * 0.5 * 100.0, (Z0 + Z1) * 0.5 * 100.0, (TopM - ThickM * 0.5) * 100.0),
			FVector(W, D, ThickM));
	}
}
