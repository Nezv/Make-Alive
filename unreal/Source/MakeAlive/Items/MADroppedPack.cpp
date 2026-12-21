#include "Items/MADroppedPack.h"

#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Items/MALootSettings.h"
#include "Net/UnrealNetwork.h"

namespace
{
	const FName VerbTakePack(TEXT("TakePack"));
	/** How far under the spot the floor is looked for (cm). */
	constexpr float FloorSearchCm = 500.f;
}

AMADroppedPack::AMADroppedPack()
{
	bReplicates = true;

	// The actor stands on the floor: its origin is the pack's underside.
	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	Reach = CreateDefaultSubobject<UBoxComponent>(TEXT("Reach"));
	Reach->SetupAttachment(Root);
	Reach->SetBoxExtent(FVector(22.f, 18.f, 25.f));
	Reach->SetRelativeLocation(FVector(0.f, 0.f, 25.f));
	Reach->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Reach->SetCollisionObjectType(ECC_PhysicsBody); // not a wall or a ledge to whoever sweeps the world
	Reach->SetCollisionResponseToAllChannels(ECR_Ignore);
	Reach->SetCanEverAffectNavigation(false);

	Mesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Mesh"));
	Mesh->SetupAttachment(Root);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCanEverAffectNavigation(false);
}

AMADroppedPack* AMADroppedPack::Drop(UWorld* World, const FVector& At, const TArray<FMAInventoryItem>& Items)
{
	if (!World || World->GetNetMode() == NM_Client || Items.Num() == 0)
	{
		return nullptr;
	}
	FVector Floor = At;
	FHitResult Hit;
	if (World->LineTraceSingleByObjectType(Hit, At + FVector(0.f, 0.f, 50.f), At - FVector(0.f, 0.f, FloorSearchCm),
		FCollisionObjectQueryParams(ECC_WorldStatic)))
	{
		Floor = Hit.ImpactPoint;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AMADroppedPack* Pack = World->SpawnActor<AMADroppedPack>(AMADroppedPack::StaticClass(), FTransform(Floor), Params);
	if (Pack)
	{
		Pack->Items = Items;
		UE_LOG(LogTemp, Display, TEXT("LOOT pack dropped at %s: %d stacks"), *Floor.ToCompactString(), Items.Num());
	}
	return Pack;
}

void AMADroppedPack::BeginPlay()
{
	Super::BeginPlay();
	const TSoftObjectPtr<USkeletalMesh>& Ref = GetDefault<UMALootSettings>()->DroppedPackMesh;
	USkeletalMesh* Asset = Ref.LoadSynchronous();
	if (!Asset)
	{
		UE_LOG(LogTemp, Error, TEXT("LOOT dropped pack mesh is missing (MALootSettings.DroppedPackMesh = %s)"), *Ref.ToString());
		return;
	}
	// The mesh is skinned to a body: at rest it hangs at back height. Stand it on the actor's origin.
	const FBoxSphereBounds Bounds = Asset->GetBounds();
	Mesh->SetSkeletalMeshAsset(Asset);
	Mesh->SetRelativeLocation(FVector(-Bounds.Origin.X, -Bounds.Origin.Y, Bounds.BoxExtent.Z - Bounds.Origin.Z));
}

void AMADroppedPack::GetInteractions(const APawn& User, TArray<FMAInteractionOption>& Out) const
{
	if (Items.Num() == 0)
	{
		return;
	}
	FMAInteractionOption& Option = Out.AddDefaulted_GetRef();
	Option.Verb = VerbTakePack;
	Option.Prompt = NSLOCTEXT("MAInteract", "TakePack", "Take pack");
	Option.Bounds = Reach->Bounds.GetBox();
}

bool AMADroppedPack::ExecuteInteraction(APawn& User, FName Verb, int32 Index)
{
	UMAInventoryComponent* Carried = User.FindComponentByClass<UMAInventoryComponent>();
	if (Verb != VerbTakePack || !Carried || Items.Num() == 0)
	{
		return false;
	}
	for (const FMAInventoryItem& Item : Items)
	{
		Carried->AddItem(Item.ItemId, Item.DisplayName, Item.Quantity);
	}
	UE_LOG(LogTemp, Display, TEXT("LOOT pack taken by %s: %d stacks"), *User.GetName(), Items.Num());
	Items.Reset();
	Destroy();
	return true;
}

void AMADroppedPack::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMADroppedPack, Items);
}
