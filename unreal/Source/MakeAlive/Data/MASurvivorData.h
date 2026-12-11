#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "UObject/SoftObjectPtr.h"
#include "GroomAsset.h"
#include "GroomBindingAsset.h"
#include "MASurvivorData.generated.h"

class AActor;
class UMaterialInterface;
class USkeletalMesh;

/** One hair colour of a roll: the groom material's three numbers, and how often it comes up. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMASurvivorHairTone
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor")
	FName Name;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor")
	float Melanin = 0.5f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor")
	float Redness = 0.25f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor")
	float White = 0.f;

	/** Against the other tones' weights; 0 is never rolled. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor", meta = (ClampMin = "0"))
	int32 Weight = 1;
};

/** S123: what one kind of survivor is made of, and the ranges a roll stays within (S104, S117). */
UCLASS(BlueprintType)
class MAKEALIVE_API UMASurvivorPresetData : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	/** The asset's own name is used when this is not set. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor")
	FName PresetId;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor")
	bool bMale = false;

	/** cm */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Height", meta = (ClampMin = "0"))
	float MinHeightCm = 158.f;

	/** cm */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Height", meta = (ClampMin = "0"))
	float MaxHeightCm = 182.f;

	/** The height the model was built at, cm: a rolled height over this is the actor's scale. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Height", meta = (ClampMin = "1"))
	float BuiltHeightCm = 169.8f;

	/** The built person, not yet dressed. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TSoftClassPtr<AActor> CharacterClass;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TSoftObjectPtr<USkeletalMesh> BodyMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TArray<TSoftObjectPtr<UGroomAsset>> HairGrooms;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TArray<TSoftObjectPtr<UGroomAsset>> BeardGrooms;

	/** Stats are stars, 0 to 5. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Stats", meta = (ClampMin = "0", ClampMax = "5"))
	int32 MinCardio = 1;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Stats", meta = (ClampMin = "0", ClampMax = "5"))
	int32 MaxCardio = 5;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Stats", meta = (ClampMin = "0", ClampMax = "5"))
	int32 MinWits = 1;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Stats", meta = (ClampMin = "0", ClampMax = "5"))
	int32 MaxWits = 5;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Stats", meta = (ClampMin = "0", ClampMax = "5"))
	int32 MinFighting = 1;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Stats", meta = (ClampMin = "0", ClampMax = "5"))
	int32 MaxFighting = 5;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Stats", meta = (ClampMin = "0", ClampMax = "5"))
	int32 MinShooting = 1;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Stats", meta = (ClampMin = "0", ClampMax = "5"))
	int32 MaxShooting = 5;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Age", meta = (ClampMin = "0"))
	int32 MinAge = 18;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Age", meta = (ClampMin = "0"))
	int32 MaxAge = 45;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Vitals", meta = (ClampMin = "1"))
	float BaseMaxHealth = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Vitals", meta = (ClampMin = "1"))
	float BaseMaxStamina = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look", meta = (ClampMin = "0", ClampMax = "1"))
	float BeardChance = 0.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look", meta = (ClampMin = "0", ClampMax = "1"))
	float SkirtChance = 0.f;

	/** How often each star count comes up: the index is the star count, 0 to 5. Empty (or none over 0 in the range): even odds. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Stats")
	TArray<int32> SkillStarWeights;

	/** Hair and beard as bound to the body (the groom assets above are the unbound ones). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TArray<TSoftObjectPtr<UGroomBindingAsset>> HairBindings;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TArray<TSoftObjectPtr<UGroomBindingAsset>> BeardBindings;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TSoftObjectPtr<UMaterialInterface> HairMaterial;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TArray<FLinearColor> SkinTones;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TArray<FMASurvivorHairTone> HairTones;

	/** Wave 1's clothes roll (the first clothes, CLAUDE.md Waves): tones, which of them a bottom may take, boots. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TArray<FLinearColor> Wave1ClothTones;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TArray<int32> Wave1BottomToneIndices;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TArray<FLinearColor> Wave1BootTones;

	/** A star count from MinStars to MaxStars (clamped to 0..5), by SkillStarWeights; the same stream rolls the same stars. */
	int32 RollSkillStars(FRandomStream& Random, int32 MinStars, int32 MaxStars) const;

	/** An index into HairTones, by weight; 0 when there are none to roll. */
	int32 RollHairToneIndex(FRandomStream& Random) const;

	virtual FPrimaryAssetId GetPrimaryAssetId() const override;
};
