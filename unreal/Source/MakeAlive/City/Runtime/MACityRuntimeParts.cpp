#include "City/Runtime/MACityRuntimeParts.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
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

	void Dress(UMeshComponent* Comp, const TCHAR* Surface)
	{
		const FString Path = FString::Printf(TEXT("/Game/CityKit/Materials/MI_City%s.MI_City%s"), Surface, Surface);
		UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn);
		if (Comp && Material)
		{
			Comp->SetMaterial(0, Material);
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
