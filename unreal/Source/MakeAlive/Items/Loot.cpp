#include "Items/Loot.h"

#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/StaticMeshComponent.h"
#include "Data/MADataRegistry.h"
#include "Data/MALootTableData.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Net/UnrealNetwork.h"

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
				const FBox Box = It->GetReachBox();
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
	// it never moves; only whether it was searched goes over the network
	bReplicates = true;
	SetReplicateMovement(false);
}

void ALootContainer::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ALootContainer, bLooted);
}

void ALootContainer::OnRep_Looted()
{
	if (bLooted && LootedMesh)
	{
		GetStaticMeshComponent()->SetStaticMesh(LootedMesh);
	}
}

FBox ALootContainer::GetReachBox() const
{
	if (const UStaticMeshComponent* Mesh = GetStaticMeshComponent())
	{
		return Mesh->Bounds.GetBox();
	}
	const FVector At = GetActorLocation();
	return FBox(At, At);
}

bool ALootContainer::TrySearch(AActor* Interactor)
{
	if (!HasAuthority() || bLooted || (!LootedMesh && !bAllowSearchWithoutLootedMesh))
	{
		return false;
	}
	bLooted = true;
	OnRep_Looted(); // the server is not told of its own change
	UE_LOG(LogTemp, Display, TEXT("LOOT %s -> %s"), *GetName(), LootedMesh ? *LootedMesh->GetName() : TEXT("(no mesh to swap)"));
	OnLootSearched.Broadcast(this, Interactor);
	return true;
}

const UMALootTableData* ALootContainer::ResolveLootTable() const
{
	if (!LootTable.IsNull())
	{
		if (const UMALootTableData* Direct = LootTable.LoadSynchronous())
		{
			return Direct;
		}
	}
	if (!LootTableId.IsNone())
	{
		if (const UMALootTableData* ById = MAData::FindLootTable(LootTableId))
		{
			return ById;
		}
	}
	return MAData::FindLootTable(FName(TEXT("Default")));
}

void ALootContainer::Search()
{
	TrySearch(nullptr);
}

ALootContainer* ALootContainer::Reached(const UWorld* World, const FVector& From, const FVector& Forward,
	const AActor* Self)
{
	if (!World)
	{
		return nullptr;
	}
	// Only what is around: a sphere wide enough for any container within reach, one floor up or down.
	TArray<FOverlapResult> Overlaps;
	FCollisionObjectQueryParams Objects(FCollisionObjectQueryParams::AllStaticObjects);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	World->OverlapMultiByObjectType(Overlaps, From, FQuat::Identity, Objects, FCollisionShape::MakeSphere(Reach + 180.f),
		FCollisionQueryParams(SCENE_QUERY_STAT(Loot), false, Self));
	TSet<ALootContainer*> Around; // once each, however many of its shapes were touched
	for (const FOverlapResult& Overlap : Overlaps)
	{
		if (ALootContainer* Container = Cast<ALootContainer>(Overlap.GetActor()))
		{
			Around.Add(Container);
		}
	}
	ALootContainer* Best = nullptr;
	float BestAway = Reach;
	const FVector2D Ahead = FVector2D(Forward).GetSafeNormal();
	for (ALootContainer* It : Around)
	{
		if (It->IsLooted())
		{
			continue;
		}
		const FBox Box = It->GetReachBox();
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
		if (!It->bReachableThroughShell)
		{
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
		}
		// P241: a through-shell spot (a vehicle spot inside its hull, reached at arm's length) skips that trace:
		// the hull would always wall it off, and Reach above already bounds how far away it may be.
		Best = It;
		BestAway = Away;
	}
	return Best;
}
