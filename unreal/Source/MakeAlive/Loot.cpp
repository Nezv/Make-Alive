#include "Loot.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"

namespace
{
	constexpr float Reach = 130.f; // cm, flat, from the searcher's middle to the container's box

	FAutoConsoleCommandWithWorld SearchAll(TEXT("MA.SearchAll"), TEXT("Searches every container, to see looted rooms."),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
		{
			int32 Count = 0;
			for (TActorIterator<ALootContainer> It(World); It; ++It)
			{
				It->Search();
				Count += It->IsLooted() ? 1 : 0;
			}
			UE_LOG(LogTemp, Display, TEXT("LOOT searched: %d"), Count);
		}));

	FAutoConsoleCommandWithWorld Check(TEXT("MA.LootCheck"), TEXT("Is every container reached from in front of it?"),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
		{
			int32 Count = 0, Good = 0;
			for (TActorIterator<ALootContainer> It(World); It; ++It)
			{
				const FBox Box = It->GetStaticMeshComponent()->Bounds.GetBox();
				const FVector Front = It->GetActorRightVector(); // a prop's front at yaw 0
				FVector From = It->GetActorLocation() + Front * 90.f;
				From.Z = Box.Min.Z + 90.f;
				const ALootContainer* Found = ALootContainer::Reached(World, From, -Front, nullptr);
				++Count;
				Good += Found ? 1 : 0;
				UE_LOG(LogTemp, Display, TEXT("SHOT LOOT %s reaches %s"), *It->GetActorNameOrLabel(),
					Found ? *Found->GetActorNameOrLabel() : TEXT("nothing"));
			}
			UE_LOG(LogTemp, Display, TEXT("SHOT LOOT CHECK: %d of %d reached"), Good, Count);
		}));
}

ALootContainer::ALootContainer()
{
	// its mesh changes in play
	GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
}

void ALootContainer::Search()
{
	if (!bLooted && LootedMesh)
	{
		bLooted = true;
		GetStaticMeshComponent()->SetStaticMesh(LootedMesh);
		UE_LOG(LogTemp, Display, TEXT("LOOT %s -> %s"), *GetName(), *LootedMesh->GetName());
	}
}

ALootContainer* ALootContainer::Reached(const UWorld* World, const FVector& From, const FVector& Forward,
	const AActor* Self)
{
	ALootContainer* Best = nullptr;
	float BestAway = Reach;
	const FVector2D Ahead = FVector2D(Forward).GetSafeNormal();
	for (TActorIterator<ALootContainer> It(World); It; ++It)
	{
		if (It->IsLooted())
		{
			continue;
		}
		const FBox Box = It->GetStaticMeshComponent()->Bounds.GetBox();
		if (Box.Max.Z < From.Z - 120.f || Box.Min.Z > From.Z + 120.f)
		{
			continue; // another floor
		}
		const float Away = FVector2D(Box.GetClosestPointTo(From) - From).Size();
		const FVector2D Towards = FVector2D(Box.GetCenter() - From).GetSafeNormal();
		if (Away >= BestAway || FVector2D::DotProduct(Towards, Ahead) < 0.4f)
		{
			continue;
		}
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(Loot), false, Self);
		bool bWalled = false;
		while (!bWalled && World->LineTraceSingleByChannel(Hit, From, Box.GetCenter(), ECC_Visibility, Params))
		{
			// furniture in between (the chair at a desk) does not hide a container; a wall does
			const AActor* Between = Hit.GetActor();
			bWalled = !Between || !Between->ActorHasTag(TEXT("MARooms"));
			if (!bWalled)
			{
				Params.AddIgnoredActor(Between);
			}
		}
		if (bWalled)
		{
			continue;
		}
		Best = *It;
		BestAway = Away;
	}
	return Best;
}
