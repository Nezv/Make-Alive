#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "Math/RandomStream.h"
#include "MAZombieData.generated.h"

/** S045 (SPECS 4.6): the six kinds of zombie. */
UENUM(BlueprintType)
enum class EMAZombieClass : uint8
{
	Shambler,
	FreshRunner,
	Crawler,
	HeavyBloated,
	ArmoredSecurity,
	Screamer
};

/** What the zombie did in life (SPECS 5.34: the clothing sets). */
UENUM(BlueprintType)
enum class EMAZombieOccupation : uint8
{
	Civilian,
	Office,
	Work,
	Security,
	Medical
};

/** Worn armour, as bits of FMAZombieArchetype::ArmorSlotMask. */
UENUM(BlueprintType, meta = (Bitflags, UseEnumValuesAsMaskValuesInEditor = "true"))
enum class EMAZombieArmorSlot : uint8
{
	None = 0,
	Helmet = 1 << 0,
	Vest = 1 << 1
};
ENUM_CLASS_FLAGS(EMAZombieArmorSlot);

/** Weights against each other (0 is never rolled). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAZombieOccupationPool
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Zombie", meta = (ClampMin = "0"))
	float Civilian = 1.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Zombie", meta = (ClampMin = "0"))
	float Office = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Zombie", meta = (ClampMin = "0"))
	float Work = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Zombie", meta = (ClampMin = "0"))
	float Security = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Zombie", meta = (ClampMin = "0"))
	float Medical = 0.f;

	float Total() const { return FMath::Max(Civilian, 0.f) + FMath::Max(Office, 0.f) + FMath::Max(Work, 0.f) + FMath::Max(Security, 0.f) + FMath::Max(Medical, 0.f); }
};

/** Which limb a severing threshold belongs to: the five dismemberment points (SPECS 4.7). */
UENUM(BlueprintType)
enum class EMAZombieLimb : uint8
{
	Head,
	LeftArm,
	RightArm,
	LeftLeg,
	RightLeg
};

/** S045: the numbers of one zombie class. Read-only at run time; look it up with MAData::FindZombie. */
UCLASS(BlueprintType)
class MAKEALIVE_API UMAZombieArchetypeData : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	/** The class this asset describes; its name is also the asset id. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie")
	EMAZombieClass ZombieClass = EMAZombieClass::Shambler;

	// ---- Body ----
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Body", meta = (ClampMin = "1"))
	float MaxHealth = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Body", meta = (ClampMin = "0"))
	float HeadshotMultiplier = 3.f;

	/** Damage one hit-zone must take before its limb comes off, in EMAZombieLimb order (Head, L arm, R arm, L leg, R leg). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Body", meta = (EditFixedSize))
	TArray<float> LimbSeverDamageThresholds;

	/** Damage in one hit that staggers it. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Body", meta = (ClampMin = "0"))
	float PoiseStaggerThreshold = 30.f;

	// ---- Movement (cm/s) ----
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Movement", meta = (ClampMin = "0"))
	float WalkSpeed = 90.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Movement", meta = (ClampMin = "0"))
	float ChaseSpeed = 180.f;

	// ---- Senses and anger (SPECS 4.1, 4.2) ----
	/** Scales how far a noise reaches it (1 = the noise's own radius). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Anger", meta = (ClampMin = "0"))
	float HearingSensitivity = 1.f;

	/** Scales the anger a noise gives. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Anger", meta = (ClampMin = "0"))
	float AngerGainScale = 1.f;

	/** Seconds for the anger to halve once the noise stops. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Anger", meta = (ClampMin = "0.1"))
	float AngerHalfLifeSeconds = 12.f;

	// ---- Attack ----
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Attack", meta = (ClampMin = "0"))
	float BiteDamage = 15.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Attack", meta = (ClampMin = "0"))
	float ClawDamage = 10.f;

	/** Infection added to a survivor by one bite (0-100 scale). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Attack", meta = (ClampMin = "0"))
	float InfectionPerBite = 10.f;

	// ---- Look ----
	/** Bits of EMAZombieArmorSlot (helmet, vest) this class always wears. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Look", meta = (Bitmask, BitmaskEnum = "/Script/MakeAlive.EMAZombieArmorSlot"))
	int32 ArmorSlotMask = 0;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Look")
	FMAZombieOccupationPool OccupationPool;

	/** How far the gaunt body morph goes (0 = the survivor's body, 1 = ref_body_zombie: ribs, collarbones and tendons showing, sunken cheeks). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Look", meta = (ClampMin = "0", ClampMax = "1"))
	float GauntMorphWeight = 0.7f;

	/** Forward lean of the spine in the idle and walk pose, degrees (0 = upright, ~35 = the reference's crouch). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Look", meta = (ClampMin = "0", ClampMax = "90"))
	float HunchPitchDegrees = 20.f;

	/** Chance (0-1) that one spawns with a limb already gone. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Look", meta = (ClampMin = "0", ClampMax = "1"))
	float PreSeveredSpawnChance = 0.f;

	// ---- Deterministic rolls: the same stream rolls the same zombie ----

	/** A stream from the world seed and the zombie's own index (spawn point or horde slot): the same pair always gives the same stream. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie")
	static FRandomStream MakeSeedStream(int32 WorldSeed, int32 ZombieIndex);

	/** An occupation by the pool's weights; Civilian if every weight is 0. Draws one value. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie")
	EMAZombieOccupation RollOccupation(UPARAM(ref) FRandomStream& Random) const;

	/** True when this one spawns pre-severed. Draws one value. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie")
	bool RollPreSevered(UPARAM(ref) FRandomStream& Random) const;

	/** Which limb is already gone, uniform over the five. Draws one value. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie")
	EMAZombieLimb RollSeveredLimb(UPARAM(ref) FRandomStream& Random) const;

	/** Threshold for a limb; the last entry (or 50) when the array is short. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie")
	float GetLimbThreshold(EMAZombieLimb Limb) const;

	bool HasArmor(EMAZombieArmorSlot Slot) const { return (ArmorSlotMask & static_cast<int32>(Slot)) != 0; }

	virtual FPrimaryAssetId GetPrimaryAssetId() const override;
};
