#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "MALootSettings.generated.h"

class UMaterialInterface;
class USkeletalMesh;
class UStaticMesh;

/** P325: where one item lies in a prop, in the prop's own frame (cm; X across the front, Y out of the front, Z up
 *  from the floor, as a prop stands at yaw 0). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMALootSpot
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	FVector Location = FVector::ZeroVector;

	/** Added to the item model's own rest rotation. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	FRotator Rotation = FRotator::ZeroRotator;
};

/** P325: an item a prop always holds, at its own spot (the test loot: guns and ammo in the drawers). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAPlacedLoot
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	FName ItemId;

	/** Empty: the item model's name, else the id. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot", meta = (ClampMin = "1"))
	int32 Quantity = 1;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	FMALootSpot Spot;
};

/** P325: what one item looks like when it lies in a prop. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAItemModel
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	FName ItemId;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	TSoftObjectPtr<UStaticMesh> Mesh;

	/** More pieces drawn with Mesh in its frame (a gun's slide and magazine beside its body). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	TArray<TSoftObjectPtr<UStaticMesh>> Parts;

	/** How the model lies at rest (a gun on its side, flat on a board). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	FRotator Rotation = FRotator::ZeroRotator;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot", meta = (ClampMin = "0.01"))
	float Scale = 1.f;
};

/** P325: one prop model's scavenging: how long it takes, how loud it is, where its items lie. Any value below 0
 *  keeps the container's own default (ALootContainer). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAPropLootProfile
{
	GENERATED_BODY()

	/** The prop's family: its model without _closed/_open ("drawers", "archive_shelving"). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	FString Model;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	float ScavengeSeconds = -1.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	float NoiseRangeMeters = -1.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	float NoiseLoudness = -1.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	float NoiseIntervalSeconds = -1.f;

	/** Where the rolled items go, in order. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	TArray<FMALootSpot> Spots;

	/** Always in it, besides the roll. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	TArray<FMAPlacedLoot> PlacedLoot;

	/** Off: only PlacedLoot is in it. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Loot")
	bool bRollLootTable = true;
};

/** P325: props loot, in DefaultGame.ini [/Script/MakeAlive.MALootSettings] and Project Settings > Game > Props Loot. */
UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "Props Loot"))
class MAKEALIVE_API UMALootSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	/** Per prop model. */
	UPROPERTY(Config, EditAnywhere, Category = "Props")
	TArray<FMAPropLootProfile> Props;

	/** Per item id. */
	UPROPERTY(Config, EditAnywhere, Category = "Items")
	TArray<FMAItemModel> ItemModels;

	/** Drawn for an item with no model of its own. */
	UPROPERTY(Config, EditAnywhere, Category = "Items")
	TSoftObjectPtr<UStaticMesh> FallbackItemMesh;

	/** Laid over every item that can be taken. A Glow scalar, if it has one, is raised on the item looked at. */
	UPROPERTY(Config, EditAnywhere, Category = "Items")
	TSoftObjectPtr<UMaterialInterface> HighlightMaterial;

	/** P355: the pack on the ground (AMADroppedPack), shown at rest. */
	UPROPERTY(Config, EditAnywhere, Category = "Dropped pack")
	TSoftObjectPtr<USkeletalMesh> DroppedPackMesh;

	virtual FName GetCategoryName() const override { return TEXT("Game"); }

	const FMAPropLootProfile* FindProfile(const FString& PropModel) const;
	const FMAItemModel* FindItemModel(FName ItemId) const;
	/** "drawers_closed" -> "drawers". */
	static FString Family(const FString& PropModel);
};
