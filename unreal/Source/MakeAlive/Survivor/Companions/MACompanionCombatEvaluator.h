// P186 (COOP-02 / S056): the companion combat evaluator. Pure scoring over one tick's plain inputs:
// the AMASurvivorAIController brain gathers the world into FMACompanionCombatInputs, this evaluator
// picks the action (rescue, bandage, shoot, fight, avoid, or none), and the brain executes it with
// the state's update. Keeping the decision pure (no world reads) makes the priorities testable and a
// future StateTree wrapper a straight copy of Evaluate()'s inputs and outputs.
//
// Priorities and gates are the P186 plan's (SPECS 2.7: "They'd help killing nearby zombies if their
// stats allow"):
//   1. Rescue: a zombie holds a friend within RescueRangeCm: sprint to it and get it off (the window is
//      1.8 s on the zombie side), with the gun when it is in the hands, else with a shove.
//   2. Bandage: bleeding, or Health under BandageHealthShare, with a Bandage in the pack, and no
//      zombie inside swing range: stop and bandage (a zombie closing interrupts, via the next tick).
//   3. Shoot (P372): only a gun already in the hands; the leader's weapon is drawn then too. Beside a
//      sneaking leader not before the leader has shot or a zombie has attacked one of the group. Aim height
//      between chest and head scales with the Shooting stars.
//   4. Fight: melee and shove. Engagement range grows a little with the Fighting stars, so a 1-star
//      companion only fights what is already close. A hurt companion (under HurtAvoidShare) or one
//      with bare hands gets Avoid instead, unless denial (P217) refuses retreat.
//   5. Avoid: a zombie inside the (persona-scaled) buffer and none of the above: the P185 back-off.
// Left behind by a leader on the move, 3 to 5 wait. Beside one who sneaks, 4 waits for an attack too.
// Anything else is None and the P185 order states (follow/hold/rest) run.
//
// The thresholds below are the plan's numbers, not balance tuning (SPECS 2.16): no damage, speed or
// XP numbers live here, and the ranges are engagement geometry, not weapon stats.
#pragma once

#include "CoreMinimal.h"
#include "MACompanionCombatEvaluator.generated.h"

class AActor;

/** P186: what the evaluator decided this tick; the brain maps Shoot/FightMelee to its Fighting state. */
UENUM(BlueprintType)
enum class EMACompanionCombatAction : uint8
{
	None,         // no combat call: the order states run (follow / hold / rest)
	FightMelee,   // silent melee weapon + shove on the target
	Shoot,        // fire the gun on the target (noise rules already passed in Evaluate)
	Rescue,       // the leader is grappled: get the grappler off, shove first (shoot only if suppressed)
	BandageSelf,  // stop out of swing range and bandage
	Avoid,        // inside the buffer and shouldn't fight: the P185 back-off runs
};

/**
 * P186: one tick's world, gathered by the brain. Plain numbers and weak actor refs, no world reads
 * here (the same plain-snapshot shape as FMAZombieBrainSnapshot; a StateTree wrapper copies these).
 */
struct MAKEALIVE_API FMACompanionCombatInputs
{
	// The companion itself.
	FVector CompanionLocationCm = FVector::ZeroVector;
	float HealthShare = 1.f;              // Health over EffectiveMaxHealth (trauma counts)
	bool bIsBleeding = false;
	bool bHasBandageItem = false;         // a "Bandage" stack in the pack (quantity over 0)
	bool bBandagedForInjury = false;      // already bandaged this injury (the brain clears it on recovery / a fresh bleed)
	bool bHasMeleeWeapon = false;         // a melee weapon on the melee component
	bool bMeleeWeaponBroken = false;
	float ShoveReachCm = 140.f;           // the melee component's own reach (the bare-hands gate uses it)
	int32 FightingStars = 1;
	int32 ShootingStars = 1;
	bool bRefusesRetreat = false;         // denial at the stress peak (P217): never Avoid
	bool bCompanionQuiet = false;         // suppression at the stress peak (P217): no loud shot unless the swarm is frenzied

	// The companion's gun, when it is in its hands (P372: put away, it does not exist here).
	bool bHasGun = false;
	bool bGunSuppressed = false;          // fitted silencer, or a built-in suppressed gun (the AS Val)
	int32 RoundsInGun = 0;

	// The leader (the player-held survivor).
	FVector LeaderLocationCm = FVector::ZeroVector;
	bool bLeaderSneaks = false;           // nobody starts anything then
	bool bFireFreed = false;              // the leader has shot, or a zombie has attacked one of the group, a moment ago
	bool bGroupAttacked = false;          // ... the second of these
	bool bLeftBehind = false;             // too far behind a leader on the move: catch up, leave ordinary fights

	// Zombies (actor zombies only, the same limit as P185's threat scan; Mass entities have no actor).
	TWeakObjectPtr<AActor> NearestZombie;
	FVector NearestZombieLocationCm = FVector::ZeroVector;
	float NearestDistCm = -1.f;           // -1: none known
	bool bNearestHunts = false;           // it is after somebody of the group
	TWeakObjectPtr<AActor> LeaderThreatZombie; // nearest zombie to the leader
	FVector LeaderThreatLocationCm = FVector::ZeroVector;
	float LeaderThreatDistCm = -1.f;
	int32 NearbyZombieCount = 0;          // living activated zombies within CombatScanCm of the companion
	int32 FrenziedNearbyCount = 0;        // ... of those, frenzied (the zombie brain snapshot)

	// A friend a zombie holds: the leader before the others.
	bool bFriendHeld = false;
	TWeakObjectPtr<AActor> GrapplingZombie;
	FVector GrapplingZombieLocationCm = FVector::ZeroVector;

	// The persona-scaled buffer from P185 (ZombieBufferCm on the brain).
	float ZombieBufferCm = 300.f;
};

/** P186: the evaluator's call for this tick. TargetZombie is null for None/BandageSelf. */
struct MAKEALIVE_API FMACompanionCombatDecision
{
	EMACompanionCombatAction Action = EMACompanionCombatAction::None;
	TWeakObjectPtr<AActor> TargetZombie;
	FVector TargetLocationCm = FVector::ZeroVector;
	/** Rescue only: a suppressed gun may shoot the grappler instead of closing on it. */
	bool bShootTarget = false;
	/** Shoot (and a suppressed rescue shot): 0 chest, 1 head, scaled by the Shooting stars. */
	float AimHeadFraction = 0.f;
	/** One word for the debug draw and logs (why: "LeaderGrappled", "Suppressed", "Melee", ...). */
	FName Reason = NAME_None;
};

/**
 * P186: scores one tick's inputs into a combat decision. One instance per companion brain (owned by
 * AMASurvivorAIController); Evaluate itself is pure and const, so the priorities above are the whole
 * contract. A StateTree can wrap Evaluate() later without the brain changing.
 */
UCLASS()
class MAKEALIVE_API UMACompanionCombatEvaluator : public UObject
{
	GENERATED_BODY()

public:
	// ---- The plan's numbers (see the file header; engagement geometry, not balance) ---------------------------

	/** Rescue reach, cm: the grapple runs out in 1.8 s, so only a grappler this close can be reached in time. */
	static constexpr float RescueRangeCm = 2500.f;
	/** Counting radius for nearby / frenzied zombies, cm. */
	static constexpr float CombatScanCm = 1500.f;
	/** How far a companion will engage a zombie with its gun, cm. */
	static constexpr float GunEngageCm = 2000.f;
	/** Inside this centre distance a zombie is in swing range (no bandaging; fight instead). */
	static constexpr float SwingRangeCm = 160.f;
	/** Bandage below this Health share (the plan's 55%), or while bleeding. */
	static constexpr float BandageHealthShare = 0.55f;
	/** Under this Health share a companion backs off instead of fighting (hurt), denial aside. */
	static constexpr float HurtAvoidShare = 0.35f;
	/** Frenzied zombies nearby that justify loud fire on their own (the plan's 4). */
	static constexpr int32 FrenziedShootCount = 4;

	/** The decision for one tick's inputs. Pure: reads In, writes only the returned decision. */
	FMACompanionCombatDecision Evaluate(const FMACompanionCombatInputs& In) const;

	/** The action as one word, for logs and the debug draw. */
	static FString ActionWord(EMACompanionCombatAction Action);

private:
	/** How far (cm) past the buffer a companion with FightingStars will step in, before the 700 cm cap. */
	static float EngageRangeCm(const FMACompanionCombatInputs& In);
	/** 0 at 1 Shooting star to 1 at 7: where between chest and head the gun aims. */
	static float HeadFractionFor(int32 ShootingStars);
};
