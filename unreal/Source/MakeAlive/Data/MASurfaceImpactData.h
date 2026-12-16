#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "GameplayTagContainer.h"
#include "UObject/SoftObjectPtr.h"
#include "MASurfaceImpactData.generated.h"

class UMaterialInterface;
class UPhysicalMaterial;

/**
 * P016: what a bullet, a foot or a thrown thing can land on. Default is the engine's own "no physical material"
 * (no asset is seeded for it); the other nine each have a UPhysicalMaterial in /Game/Authored/Physics (PM_<Name>).
 */
UENUM(BlueprintType)
enum class EMASurfaceType : uint8
{
	Default,
	Flesh,
	HeadBone,
	Wood,
	Metal,
	Concrete,
	Asphalt,
	Glass,
	DirtGrass,
	Water,
};

/** One surface's numbers: how it feels, what a bullet does to it, and what it shows and sounds like. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMASurfaceImpactEntry
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface")
	EMASurfaceType Surface = EMASurfaceType::Default;

	/** The UPhysicalMaterial that stands for this surface (PM_<Name>). Empty for Default. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface")
	TSoftObjectPtr<UPhysicalMaterial> PhysicalMaterial;

	/** Mirrors the UPhysicalMaterial's friction, so gameplay code reads one place. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface|Physics", meta = (ClampMin = "0"))
	float Friction = 0.7f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface|Physics", meta = (ClampMin = "0", ClampMax = "1"))
	float Restitution = 0.3f;

	/** How much of this surface a bullet crosses before it stops, in cm. 0: never penetrated. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface|Bullet", meta = (ClampMin = "0", Units = "cm"))
	float PenetrationThicknessCm = 0.f;

	/** A bullet that meets the surface at or below this angle to it (degrees, 0 = skimming) ricochets. 0: never. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface|Bullet", meta = (ClampMin = "0", ClampMax = "90", Units = "deg"))
	float RicochetAngleDeg = 0.f;

	/** The bullet hole / splat decal. Empty: none. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface|Cue")
	TSoftObjectPtr<UMaterialInterface> DecalMaterial;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface|Cue", meta = (ClampMin = "0", Units = "cm"))
	float DecalSizeCm = 8.f;

	/** The Niagara systems of the cue. Soft pointers to UNiagaraSystem (typed as UObject so the module needs no Niagara
	 *  dependency; the editor picker is limited to Niagara systems). Empty: none. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface|Cue", meta = (AllowedClasses = "/Script/Niagara.NiagaraSystem"))
	TSoftObjectPtr<UObject> SparkSystem;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface|Cue", meta = (AllowedClasses = "/Script/Niagara.NiagaraSystem"))
	TSoftObjectPtr<UObject> SplinterSystem;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface|Cue", meta = (AllowedClasses = "/Script/Niagara.NiagaraSystem"))
	TSoftObjectPtr<UObject> BloodSystem;

	/** 0..1 scale of the particle bursts above (spark count, splinter count, blood amount). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface|Cue", meta = (ClampMin = "0", ClampMax = "4"))
	float SparkAmount = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface|Cue", meta = (ClampMin = "0", ClampMax = "4"))
	float SplinterAmount = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface|Cue", meta = (ClampMin = "0", ClampMax = "4"))
	float BloodAmount = 0.f;

	/** Which footstep set the sound side plays on this surface, e.g. MA.Footstep.Wood. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface|Sound")
	FGameplayTag FootstepSoundTag;

	/** How loud an impact on this surface is to the acoustic system (the street's reverb and what zombies hear), dB SPL at 1 m. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Surface|Sound", meta = (ClampMin = "0", ClampMax = "140", Units = "dB"))
	float ImpactLoudnessDb = 60.f;
};

/**
 * P016: every surface's FMASurfaceImpactEntry in one asset (/Game/Authored/Physics/DA_SurfaceImpacts, seeded by
 * tools/P015_Physics_WaveOne/physics/seed_physical_materials.py). The PrimaryAssetType is "MASurfaceImpact", for the registry (MAData).
 */
UCLASS(BlueprintType)
class MAKEALIVE_API UMASurfaceImpactData : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	/** The asset's own name is used when this is not set. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Surface")
	FName SetId;

	/** One entry per surface; a surface missing here falls back to Default's entry, then to the struct's defaults. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Surface")
	TArray<FMASurfaceImpactEntry> Entries;

	/** The entry of this surface, nullptr if there is none. */
	const FMASurfaceImpactEntry* FindEntry(EMASurfaceType Surface) const;

	/** The entry of the surface of this physical material (matched on the entry's PhysicalMaterial path), nullptr if none. */
	const FMASurfaceImpactEntry* FindEntryByPhysicalMaterial(const UPhysicalMaterial* Material) const;

	/** The entry of this surface, else Default's, else a default-constructed one. Never fails. */
	UFUNCTION(BlueprintCallable, BlueprintPure, Category = "MakeAlive|Surface")
	FMASurfaceImpactEntry GetEntryOrDefault(EMASurfaceType Surface) const;

	/** The surface a physical material stands for; Default for nullptr or an unknown one. */
	UFUNCTION(BlueprintCallable, BlueprintPure, Category = "MakeAlive|Surface")
	EMASurfaceType GetSurfaceOfPhysicalMaterial(const UPhysicalMaterial* Material) const;

	virtual FPrimaryAssetId GetPrimaryAssetId() const override;
};
