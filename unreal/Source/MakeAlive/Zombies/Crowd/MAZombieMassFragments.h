// P051 (ZOM-17 / S128): the Mass fragments of a world zombie (up to 300 across Barkhead).
//
// An entity is the cheap form of a zombie; P052 swaps it for an AMAZombieCharacter near the player and back, so the fragments
// carry exactly what FMAZombieSpawnSpec carries (archetype, pool variant, occupation, severed mask, armour mask) plus the
// live state (health, crawler, dead, anger). Position and speed live in the standard FTransformFragment and
// FMassVelocityFragment, which UMAZombieMassTrait requires and adds.
//
// All fragments are POD: no TArray / FString / UObject* inside (TWeakObjectPtr is the one handle, as in Epic's own
// FMassActorFragment). Per-archetype numbers sit in one FMAZombieMassParameters const shared fragment.
#pragma once

#include "CoreMinimal.h"
#include "MassEntityTypes.h"
#include "Data/MAZombieData.h"
#include "MAZombieMassFragments.generated.h"

class AActor;

/** How awake a zombie is. The anger level picks the state: the thresholds are in FMAZombieMassParameters. */
UENUM(BlueprintType)
enum class EMAZombieAngerState : uint8
{
	Dormant,
	Suspicious,
	Hunting,
	Frenzied
};

/** Marks every world zombie entity (for queries that must not touch other Mass agents). */
USTRUCT()
struct MAKEALIVE_API FMAZombieMassTag : public FMassTag
{
	GENERATED_BODY()
};

/** Health, wounds and look: what promotion to the actor (P052) copies across. 20 bytes. */
USTRUCT()
struct MAKEALIVE_API FMAZombieCombatFragment : public FMassFragment
{
	GENERATED_BODY()

	/** Current health in the archetype's units (MaxHealth is in FMAZombieMassParameters). */
	float Health = 100.f;

	/** Variant of UMAZombiePoolSubsystem (mesh, sex, wounds): VariantIndexForZombie(ZombieIndex). */
	uint16 PoolVariantIdx = 0;

	// Only the first promotion of an ambient walker can start on the ground.
	uint8 InitialRise = 0; // 1 lying, 2 seated. Consumed on promotion.

	/** Bit (1 << EMAZombieLimb) per limb that is gone, the same as FMAZombieSpawnSpec::SeveredLimbsMask. */
	uint8 SeveredLimbsMask = 0;

	/** Bits of EMAZombieArmorSlot still worn. */
	uint8 ArmorMask = 0;

	/** EMAZombieClass of the archetype (the index MAData::FindZombie takes). */
	uint8 ArchetypeIdx = static_cast<uint8>(EMAZombieClass::Shambler);

	/** EMAZombieOccupation. */
	uint8 Occupation = static_cast<uint8>(EMAZombieOccupation::Civilian);

	/** Crawls: the Crawler class, or a leg is gone (set by the sever step, never cleared). */
	bool bIsCrawler = false;

	/** Dead: waits for P052's corpse handling and is skipped by the AI. */
	bool bDead = false;

	bool IsLimbSevered(EMAZombieLimb Limb) const { return (SeveredLimbsMask & (1u << static_cast<uint32>(Limb))) != 0; }

	/** 0..1 against the archetype's maximum (what an actor promoted from this entity restores). */
	float HealthFraction(float MaxHealth) const { return MaxHealth > 0.f ? FMath::Clamp(Health / MaxHealth, 0.f, 1.f) : 0.f; }
};

/** Anger 0..100 and what it last heard (SPECS 4.1, 4.2). 48 bytes. */
USTRUCT()
struct MAKEALIVE_API FMAZombieAngerFragment : public FMassFragment
{
	GENERATED_BODY()

	/** 0..100; same scale as UMAZombieAttributeSet::Anger. */
	float AngerLevel = 0.f;

	/** Seconds since a sound or sight last raised it (the anger decays by the archetype's half-life from there). */
	float TimeSinceStimulus = 0.f;

	/** Where the last stimulus came from, world cm. The zombie walks there while Suspicious. */
	FVector LastStimulusLocation = FVector::ZeroVector;

	/** True once LastStimulusLocation holds a real place. FLASH-12: the world origin is a valid stimulus place, so a zero vector no longer means "no memory". Every writer of LastStimulusLocation sets it; forgetting clears it. */
	bool bHasStimulus = false;

	/** Set only while the target actor (a survivor) is in sight; cleared on sight loss so memory governs. May go stale: always check. */
	TWeakObjectPtr<AActor> TargetActorWeak;

	EMAZombieAngerState State = EMAZombieAngerState::Dormant;
};

/**
 * What every zombie of one archetype shares: one copy per class, not per entity (const shared fragment). Filled from
 * UMAZombieArchetypeData by UMAZombieMassTrait. Speeds are cm/s.
 */
USTRUCT()
struct MAKEALIVE_API FMAZombieMassParameters : public FMassConstSharedFragment
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, Category = "Zombie")
	EMAZombieClass ZombieClass = EMAZombieClass::Shambler;

	UPROPERTY(EditAnywhere, Category = "Zombie", meta = (ClampMin = "1"))
	float MaxHealth = 100.f;

	UPROPERTY(EditAnywhere, Category = "Zombie|Movement", meta = (ClampMin = "0", Units = "cm/s"))
	float WalkSpeed = 90.f;

	UPROPERTY(EditAnywhere, Category = "Zombie|Movement", meta = (ClampMin = "0", Units = "cm/s"))
	float ChaseSpeed = 180.f;

	/** Share of its speed a standing class keeps with a leg gone, as AMAZombieCharacter. */
	UPROPERTY(EditAnywhere, Category = "Zombie|Movement", meta = (ClampMin = "0.05", ClampMax = "1"))
	float CrawlSpeedScale = 0.3f;

	UPROPERTY(EditAnywhere, Category = "Zombie|Anger", meta = (ClampMin = "0"))
	float HearingSensitivity = 1.f;

	UPROPERTY(EditAnywhere, Category = "Zombie|Anger", meta = (ClampMin = "0"))
	float AngerGainScale = 1.f;

	UPROPERTY(EditAnywhere, Category = "Zombie|Anger", meta = (ClampMin = "0.1", Units = "s"))
	float AngerHalfLifeSeconds = 12.f;

	/**
	 * Anger at which Dormant becomes Suspicious, Suspicious becomes Hunting, Hunting becomes Frenzied (rising order).
	 * They match P056's defaults (MA.Zombie.AngerSuspicious/Hunting/Frenzied: 15/45/80) so P052's Medium pass and
	 * the anger processor agree on the state of the same zombie.
	 */
	UPROPERTY(EditAnywhere, Category = "Zombie|Anger", meta = (ClampMin = "0", ClampMax = "100"))
	float SuspiciousAnger = 15.f;

	UPROPERTY(EditAnywhere, Category = "Zombie|Anger", meta = (ClampMin = "0", ClampMax = "100"))
	float HuntingAnger = 45.f;

	UPROPERTY(EditAnywhere, Category = "Zombie|Anger", meta = (ClampMin = "0", ClampMax = "100"))
	float FrenziedAnger = 80.f;

	/** The stateless state for an anger level: the highest threshold reached. */
	EMAZombieAngerState StateForAnger(float Anger) const
	{
		if (Anger >= FrenziedAnger) return EMAZombieAngerState::Frenzied;
		if (Anger >= HuntingAnger) return EMAZombieAngerState::Hunting;
		if (Anger >= SuspiciousAnger) return EMAZombieAngerState::Suspicious;
		return EMAZombieAngerState::Dormant;
	}
};

// POD guarantees: Mass copies fragments with memcpy-like moves between chunks.
static_assert(std::is_trivially_copyable_v<FMAZombieCombatFragment>, "FMAZombieCombatFragment must stay trivially copyable");
static_assert(std::is_trivially_copyable_v<FMAZombieAngerFragment>, "FMAZombieAngerFragment must stay trivially copyable");
static_assert(UE::Mass::CFragment<FMAZombieCombatFragment>, "FMAZombieCombatFragment is not a Mass fragment");
static_assert(UE::Mass::CFragment<FMAZombieAngerFragment>, "FMAZombieAngerFragment is not a Mass fragment");
static_assert(UE::Mass::CTag<FMAZombieMassTag>, "FMAZombieMassTag is not a Mass tag");
static_assert(UE::Mass::CConstSharedFragment<FMAZombieMassParameters>, "FMAZombieMassParameters is not a const shared fragment");
