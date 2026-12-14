#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "MAInventoryComponent.generated.h"

/** One stack of items held by a survivor. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAInventoryItem
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Inventory")
	FName ItemId;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Inventory")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Inventory")
	int32 Quantity = 0;
};

/**
 * Replicated per-survivor inventory (S125). Authority mutates stacks; clients observe via OnRep_Items.
 */
UCLASS(ClassGroup = (MakeAlive), meta = (BlueprintSpawnableComponent))
class MAKEALIVE_API UMAInventoryComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UMAInventoryComponent();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Adds Quantity of ItemId on authority, merging into an existing stack if present. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Inventory")
	void AddItem(FName ItemId, const FText& DisplayName, int32 Quantity);

	/**
	 * P187: takes Quantity of ItemId off on authority (the trade swap's give side), dropping the stack at 0.
	 * Returns how many were actually removed (0 when the pack holds none), so a caller adds to the other pack
	 * only what really left this one. Mirrors AddItem: authority mutates, OnRep/clients observe.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Inventory")
	int32 RemoveItem(FName ItemId, int32 Quantity);

	const TArray<FMAInventoryItem>& GetItems() const { return Items; }

	DECLARE_MULTICAST_DELEGATE(FOnInventoryUpdated);
	FOnInventoryUpdated OnInventoryUpdated;

private:
	UPROPERTY(ReplicatedUsing = OnRep_Items, VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Inventory", meta = (AllowPrivateAccess = "true"))
	TArray<FMAInventoryItem> Items;

	UFUNCTION()
	void OnRep_Items();
};
