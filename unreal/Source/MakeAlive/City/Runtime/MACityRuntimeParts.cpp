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
		Root->SetMobility(EComponentMobility::Movable);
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
		Comp->SetMobility(EComponentMobility::Movable);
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
			float PatchCm, GrainCm, GrainAmount, BareAt, Rough;
		};

		// M_CityGround's parameters (tools\unreal\city_kit.py), linear. Roads and slabs: dusty mid grey with pale dust and
		// grime patches, as the references (a road under dust and fallen leaves, cracked weathered concrete).
		const FGroundLook GroundLooks[] = {
			{ TEXT("Asphalt"),  { 0.165f, 0.163f, 0.155f, 1.f }, { 0.190f, 0.187f, 0.177f, 1.f }, { 0.212f, 0.205f, 0.188f, 1.f }, { 0.110f, 0.105f, 0.095f, 1.f }, 1200.f, 6.f, 0.08f, 0.60f, 0.93f },
			{ TEXT("Pavement"), { 0.165f, 0.168f, 0.164f, 1.f }, { 0.200f, 0.203f, 0.198f, 1.f }, { 0.140f, 0.142f, 0.138f, 1.f }, { 0.130f, 0.130f, 0.124f, 1.f }, 700.f, 5.f, 0.28f, 0.45f, 0.90f },
			{ TEXT("Plaza"),    { 0.160f, 0.163f, 0.159f, 1.f }, { 0.195f, 0.198f, 0.193f, 1.f }, { 0.138f, 0.140f, 0.136f, 1.f }, { 0.130f, 0.130f, 0.124f, 1.f }, 800.f, 5.f, 0.28f, 0.48f, 0.90f },
			{ TEXT("Lot"),      { 0.130f, 0.125f, 0.110f, 1.f }, { 0.185f, 0.176f, 0.155f, 1.f }, { 0.100f, 0.105f, 0.070f, 1.f }, { 0.100f, 0.095f, 0.085f, 1.f }, 420.f, 6.f, 0.75f, 0.55f, 0.95f },
			{ TEXT("Concrete"), { 0.168f, 0.170f, 0.166f, 1.f }, { 0.205f, 0.207f, 0.201f, 1.f }, { 0.142f, 0.144f, 0.140f, 1.f }, { 0.130f, 0.130f, 0.124f, 1.f }, 700.f, 5.f, 0.28f, 0.45f, 0.90f },
		};

		// M_CityLand's tints per layer (meadow, lawn, dirt, forest, shore, rock): the green photos pulled to cool olive
		// and dry straw. Dirt, shore and rock stay as built.
		const FLinearColor LandTints[4] = {
			{ 0.62f, 0.66f, 0.48f, 1.f }, { 0.56f, 0.60f, 0.46f, 1.f }, { 0.85f, 0.85f, 0.85f, 1.f }, { 0.48f, 0.54f, 0.42f, 1.f } };
	}

	UMaterialInterface* Weather(UMaterialInterface* Base, UObject* Outer, const TCHAR* Surface)
	{
		if (!Base || !Outer)
		{
			return Base;
		}
		const FString Name(Surface);
		if (Name == TEXT("Grass") || Name == TEXT("Lawn") || Name == TEXT("Pasture") || Name == TEXT("Dirt"))
		{
			UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Base, Outer);
			for (int32 I = 0; I < 4; ++I)
			{
				Mid->SetVectorParameterValue(*FString::Printf(TEXT("Tint%d"), I), LandTints[I]);
			}
			return Mid;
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
				Mid->SetScalarParameterValue(TEXT("Roughness"), L.Rough);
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
