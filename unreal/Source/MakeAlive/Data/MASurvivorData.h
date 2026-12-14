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

/** P109: whether a rolled trait helps, is a quirk, or hurts (trade-off flaws help in one place and hurt in another). */
UENUM(BlueprintType)
enum class EMASurvivorTraitKind : uint8
{
	Positive,
	Neutral,
	Flaw,
};

/**
 * P109: one rolled survivor trait (SPECS 2.4, 2.15): a grounded strength, quirk or flaw with numbers, never a
 * personal name (SPECS 2.10) and never a persona (P216 builds those). The ids are the keys the dice roll stores
 * on the survivor; ConflictsWith lists trait ids this one cannot roll beside (read both ways, see TraitsConflict).
 * Star modifiers shift the rolled Cardio/Wits/Fighting/Shooting stars; the cap modifiers are points on the
 * preset's base MaxHealth/MaxStamina; the multipliers (1 is no change) scale the matching P108 skill-effect
 * getters at their call sites (see the P109 report for the hookups).
 */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMASurvivorTrait
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	FName Id;

	/** What the cards show. A trait word, never a person's name (SPECS 2.10). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	FText DisplayText;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	EMASurvivorTraitKind Kind = EMASurvivorTraitKind::Neutral;

	/** Trait ids this one never rolls beside (either direction blocks the pair). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	TArray<FName> ConflictsWith;

	/** Stars added to the rolled stars (the dice clamps the result to 0..7; the skills component to 1..7 on spawn). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	int32 CardioModifier = 0;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	int32 WitsModifier = 0;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	int32 FightingModifier = 0;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	int32 ShootingModifier = 0;

	/** Points on the preset base MaxHealth, applied by the spawn hookup in the attributes (P109 report). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	float MaxHealthModifier = 0.f;

	/** Points on the preset base MaxStamina, applied by the spawn hookup in the attributes (P109 report). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	float MaxStaminaModifier = 0.f;

	/** All stamina costs (sprint, swim, climb, melee) as a share of the base; 1 is no change. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits", meta = (ClampMin = "0"))
	float StaminaCostMultiplier = 1.f;

	/** Container search speed as a multiple; 1 is no change. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits", meta = (ClampMin = "0"))
	float SearchSpeedMultiplier = 1.f;

	/** Crouched noise radius as a share of the base; 1 is no change. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits", meta = (ClampMin = "0"))
	float CrouchNoiseMultiplier = 1.f;

	/** Melee dismember/stagger power as a multiple; 1 is no change. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits", meta = (ClampMin = "0"))
	float MeleePowerMultiplier = 1.f;

	/** Recoil kick as a share of the base; 1 is no change. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits", meta = (ClampMin = "0"))
	float RecoilMultiplier = 1.f;

	/** Reload time as a share of the base; 1 is no change. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits", meta = (ClampMin = "0"))
	float ReloadTimeMultiplier = 1.f;

	/** Scope sway as a share of the base; 1 is no change. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits", meta = (ClampMin = "0"))
	float ScopeSwayMultiplier = 1.f;
};

/** P109: the summed modifiers of a survivor's traits: stars and caps add, multipliers multiply (1 is no change). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMASurvivorTraitModifiers
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	int32 CardioModifier = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	int32 WitsModifier = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	int32 FightingModifier = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	int32 ShootingModifier = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	float MaxHealthModifier = 0.f;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	float MaxStaminaModifier = 0.f;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	float StaminaCostMultiplier = 1.f;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	float SearchSpeedMultiplier = 1.f;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	float CrouchNoiseMultiplier = 1.f;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	float MeleePowerMultiplier = 1.f;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	float RecoilMultiplier = 1.f;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	float ReloadTimeMultiplier = 1.f;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	float ScopeSwayMultiplier = 1.f;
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

	/** HS01: wave 2's body (SKM_W2_Female/Male, a welded head under the MetaHuman face) worn in place of BodyMesh while MA.BodyW2 is 1; its material per skin family, [0] White, [1] Black. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TSoftObjectPtr<USkeletalMesh> Wave2Body;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TArray<TSoftObjectPtr<UMaterialInterface>> Wave2BodySkins;

	/** The first of SkinTones that takes Wave2BodySkins[1] (the Black map); the rest take the White one. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	int32 Wave2BlackFromSkin = 3;

	/** HS01: Astra's parametric hair roster, the ten roll slots in order (skeletal meshes on one hair skeleton per sex). When filled, the dice roll the hair over these and the MetaHuman scalp groom stays hidden; empty: the grooms above. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TArray<TSoftObjectPtr<USkeletalMesh>> HairMeshes;

	/** HS01: the style's material instance (M_MAHair_Parametric) for each of HairMeshes, same order. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Look")
	TArray<TSoftObjectPtr<UMaterialInterface>> HairMeshMaterials;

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

	/** P109: the 24 traits a roll may draw (seed_authored_data.py seeds the same table into both presets). Empty before seeding: TraitTable uses the built-in table then. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Survivor|Traits")
	TArray<FMASurvivorTrait> Traits;

	/** The trait table: this preset's Traits when seeded, else the built-in 24 (DefaultTraitTable). */
	const TArray<FMASurvivorTrait>& TraitTable() const;

	/** The 24 traits in code (8 positive, 8 neutral, 8 flaw), mirrored by seed_authored_data.py's TRAITS. */
	static const TArray<FMASurvivorTrait>& DefaultTraitTable();

	/** One trait by id from TraitTable, or nullptr. */
	const FMASurvivorTrait* FindTrait(FName Id) const;

	/** True when either trait names the other in ConflictsWith. */
	static bool TraitsConflict(const FMASurvivorTrait& A, const FMASurvivorTrait& B);

	/** Count non-conflicting trait ids from Table, shuffled by Random (the same stream rolls the same traits). */
	static TArray<FName> RollTraitsFrom(FRandomStream& Random, const TArray<FMASurvivorTrait>& Table, int32 Count);

	/** Count non-conflicting traits from TraitTable (the dice rolls 2 per survivor). */
	TArray<FName> RollTraits(FRandomStream& Random, int32 Count = 2) const;

	/** The summed modifiers of TraitIds looked up in Table; unknown ids are skipped. */
	static FMASurvivorTraitModifiers ModifiersFrom(const TArray<FMASurvivorTrait>& Table, const TArray<FName>& TraitIds);

	/** The summed modifiers of TraitIds looked up in TraitTable. */
	FMASurvivorTraitModifiers ModifiersFor(const TArray<FName>& TraitIds) const;

	/** A star count from MinStars to MaxStars (clamped to 0..5), by SkillStarWeights; the same stream rolls the same stars. */
	int32 RollSkillStars(FRandomStream& Random, int32 MinStars, int32 MaxStars) const;

	/** An index into HairTones, by weight; 0 when there are none to roll. */
	int32 RollHairToneIndex(FRandomStream& Random) const;

	virtual FPrimaryAssetId GetPrimaryAssetId() const override;
};
