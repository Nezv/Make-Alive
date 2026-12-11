#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "MALootTableData.generated.h"

/** One thing a loot table can give. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMALootEntry
{
	GENERATED_BODY()

	/** An entry with no id is never rolled. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Loot")
	FName ItemId;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Loot")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Loot", meta = (ClampMin = "0"))
	int32 MinQty = 1;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Loot", meta = (ClampMin = "0"))
	int32 MaxQty = 1;

	/** Against the other entries' weights; 0 is never rolled. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Loot", meta = (ClampMin = "0"))
	float Weight = 1.f;
};

/** How many of one item came out of a roll. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMALootStack
{
	GENERATED_BODY()

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Loot")
	FName ItemId;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Loot")
	FText DisplayName;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Loot")
	int32 Quantity = 0;
};

/** S123: what a kind of storage can hold. */
UCLASS(BlueprintType)
class MAKEALIVE_API UMALootTableData : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	/** The asset's own name is used when this is not set. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Loot")
	FName TableId;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Loot", meta = (ClampMin = "0"))
	int32 MinRolls = 1;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Loot", meta = (ClampMin = "0"))
	int32 MaxRolls = 3;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Loot")
	TArray<FMALootEntry> Entries;

	/** MinRolls to MaxRolls picks from the entries, by weight, each of MinQty to MaxQty; picks of one item are one stack.
	 *  OutStacks is emptied first. The same stream rolls the same loot. */
	UFUNCTION(BlueprintCallable, BlueprintPure = false, Category = "MakeAlive|Loot")
	void RollLoot(UPARAM(ref) FRandomStream& Random, TArray<FMALootStack>& OutStacks) const;

	virtual FPrimaryAssetId GetPrimaryAssetId() const override;
};
