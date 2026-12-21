#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Interaction/MAInteractable.h"
#include "Items/MAInventoryComponent.h" // FMAInventoryItem
#include "MADroppedPack.generated.h"

class UBoxComponent;
class USkeletalMeshComponent;

/** P355: a pack on the ground with what its owner carried (a fallen survivor's, a put-down turned zombie's).
 *  "Take pack" gives all of it to the user and the pack is gone. */
UCLASS()
class MAKEALIVE_API AMADroppedPack : public AActor, public IMAInteractable
{
	GENERATED_BODY()

public:
	AMADroppedPack();

	/** Authority: a pack with Items on the floor under At. Null when there is nothing to carry. */
	static AMADroppedPack* Drop(UWorld* World, const FVector& At, const TArray<FMAInventoryItem>& Items);

	const TArray<FMAInventoryItem>& GetItems() const { return Items; }

	virtual void GetInteractions(const APawn& User, TArray<FMAInteractionOption>& Out) const override;
	virtual bool ExecuteInteraction(APawn& User, FName Verb, int32 Index) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	virtual void BeginPlay() override;

private:
	/** What queries find: it blocks nothing and nobody. */
	UPROPERTY(VisibleAnywhere, Category = "MakeAlive|Pack")
	TObjectPtr<UBoxComponent> Reach;

	UPROPERTY(VisibleAnywhere, Category = "MakeAlive|Pack")
	TObjectPtr<USkeletalMeshComponent> Mesh;

	UPROPERTY(Replicated)
	TArray<FMAInventoryItem> Items;
};
