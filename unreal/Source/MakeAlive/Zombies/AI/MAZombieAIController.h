// P059 (ZOM-25 / S052): the zombie brain -- a StateTree on the promoted actor.
// AMAZombieAIController possesses an AMAZombieCharacter (the pooled pawn P045/P052 hand it) and runs
// /Game/Authored/AI/ST_ZombieBrain (authored by tools/P035_ZombieLook_WaveOne/zombies/build_zombie_statetree.py, P063).
// The tree's global evaluator is FMAZombieAngerEvaluator (MAZombieStateTreeTasks.h); every transition in
// the tree reads its outputs, and every task reads the snapshot this controller publishes:
//
//   AngerLevel / AngerState   from the Mass anger fragment (P056) when this pawn is a promoted actor,
//                             else from the pawn's own Anger attribute, mapped through P056's own
//                             thresholds (FMAZombieAngerTuning + MAZombieAnger::StateFor). One scale,
//                             one set of thresholds, on both paths -- that is what "every transition
//                             comes from the anger state" means here.
//   TargetActor / stimulus    the fragment's TargetActorWeak / LastStimulusLocation (P056/P058 write
//                             them; a standalone pawn has neither, so both stay empty).
//   Ring slot                 the P054 steer fragment's slot (SlotCm) while this zombie is engaged in
//                             a crowd round its prey.
//
// Anger sync (P052, followed, not duplicated): when the pawn is promoted, PromoteEntity writes the
// fragment's anger into the pawn's Anger attribute and calls SetChasing; every frame
// SyncEntityFromActor copies the pawn's anger back into the fragment, and P056's PushToActors writes
// the fragment's (authoritative) level and SetChasing into the pawn each anger step. So the attribute
// and the fragment cannot drift, and this brain never writes the anger value itself -- it only mirrors
// the chasing flag through SetChasing when the snapshot's state crosses Hunting, the same call P056
// makes, so a standalone pawn (no fragment) still speeds up and slows down with its state.
//
// Who moves the feet: when the pawn has a Mass entity (promoted, any LOD), P054
// (UMAZombieMovementProcessor) already steers it -- wander, seek the stimulus, ring slots -- by
// velocity for Low/Medium and AddMovementInput for High. Issuing MoveTo as well would fight it, so in
// that mode (bMassDriven) the tasks do not move the pawn at all: they watch the snapshot, bash doors
// and fire the attack hook. A pawn with no entity (spawned straight from the pool) has nobody else to
// move it, so there the tasks drive it themselves with the controller's MoveTo. Both modes run the
// same tree.
//
// Authority only: the brain runs on the server/standalone (the pool actors are spawned there, the
// Mass world is the authority's). On a client the snapshot stays Dormant and every task fails fast.
//
// Native fallback: when no StateTree is runnable (ST_ZombieBrain is absent, or the tree is not
// running), the controller ticks itself and runs the same Dormant/Suspicious/Hunting state machine
// natively: it refreshes the snapshot, sets Activity, bashes doors and fires the attack hook, and
// drives standalone pawns with MoveTo. A running tree owns the brain and turns this off; a parked
// or dead pawn does nothing; a Mass-driven pawn (bMassDriven) is never given a second MoveTo/stop.
#pragma once

#include "CoreMinimal.h"
#include "AIController.h"
#include "Mass/EntityHandle.h"
#include "Zombies/Crowd/MAZombieMassFragments.h"
#include "MAZombieAIController.generated.h"

class AMAZombieCharacter;
class AMADoorActor;
class UStateTree;
class UStateTreeAIComponent;

/** What the brain is doing right now, for the animation blueprint and for P060's attacks. */
UENUM(BlueprintType)
enum class EMAZombieBrainActivity : uint8
{
	None,
	IdleTwitch,    // Dormant: standing, small idle motion
	Feeding,       // Dormant: bent to the ground, feeding
	Wandering,     // Dormant: slow shamble to a wander point
	Investigating, // Suspicious: walking to the last stimulus
	LookingAround, // Suspicious: arrived, searching while the anger cools
	Pursuing,      // Hunting/Frenzied: after the target (or its ring slot)
	BashingDoor,   // Hunting/Frenzied: a closed door is in the way, bashing it down
	Attacking      // Hunting/Frenzied: target inside AttackRangeCm, firing the attack hook
};

/** A target came inside AttackRangeCm (authority, throttled by AttackCooldownSeconds). P060 binds this. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FMAZombieAttackInRangeSignature, AMAZombieCharacter*, Zombie, AActor*, Target);

/** Everything the tree decides from, refreshed by RefreshBrainSnapshot() from the evaluator's tick. Plain data. */
struct FMAZombieBrainSnapshot
{
	bool bBrainActive = false;   // possessed, activated, alive, on the authority
	float AngerLevel = 0.f;      // 0..100, the fragment's or the pawn attribute's
	EMAZombieAngerState AngerState = EMAZombieAngerState::Dormant;
	TWeakObjectPtr<AActor> TargetActor;
	FVector LastStimulusLocation = FVector::ZeroVector; // valid only when bHasStimulus (the fragment's flag; the zero vector is a real place)
	bool bHasStimulus = false;
	float TimeSinceStimulus = 0.f;

	bool bMassDriven = false;    // this pawn is a promoted Mass actor: P054 moves it, tasks must not
	bool bIsMedium = false;      // Medium LOD: the entity teleports it, its rotation is the entity's
	bool bHasRingSlot = false;   // P054 gave this zombie a slot round its prey
	FVector RingSlotLocation = FVector::ZeroVector;

	FVector PursuitGoal = FVector::ZeroVector; // ring slot, else target, else stimulus
	bool bHasPursuitGoal = false;
	float TargetDistanceCm = -1.f; // -1: no target actor
	bool bTargetInAttackRange = false;
	TWeakObjectPtr<AMADoorActor> BlockingDoor; // closed door between the zombie and its goal, in reach
};

/**
 * The StateTree brain of one pooled zombie pawn. Spawned by the pawn's AIControllerClass (the zombie
 * Blueprint sets it to this class -- P063), auto-possesses the pawn (AutoPossessAI on AMAZombieCharacter).
 */
UCLASS()
class MAKEALIVE_API AMAZombieAIController : public AAIController
{
	GENERATED_BODY()

public:
	AMAZombieAIController();

	virtual void Tick(float DeltaSeconds) override;
	virtual void OnPossess(APawn* InPawn) override;
	virtual void OnUnPossess() override;

	// ---- The tree -------------------------------------------------------------------------------------------------

	/** The StateTree component (also the AAIController's brain component). */
	UStateTreeAIComponent* GetBrain() const { return Brain; }

	/** The tree this brain runs. Set it on the Blueprint (default: /Game/Authored/AI/ST_ZombieBrain, P063). */
	UPROPERTY(EditAnywhere, Category = "MakeAlive|Zombie|Brain")
	TObjectPtr<UStateTree> StateTreeAsset;

	// ---- Snapshot (the evaluator refreshes it; the tasks read it) ------------------------------------------------

	/** Rebuilds the snapshot from the fragment (preferred) or the pawn attribute. Called by the evaluator. */
	void RefreshBrainSnapshot(float DeltaTime);

	const FMAZombieBrainSnapshot& GetBrainSnapshot() const { return Snapshot; }

	/** The possessed zombie pawn, null when unpossessed or not a zombie. */
	AMAZombieCharacter* GetZombiePawn() const;

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Brain")
	bool IsBrainActive() const { return Snapshot.bBrainActive; }

	/** True while the controller is running the native fallback brain because no StateTree is running. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Brain")
	bool IsNativeFallbackActive() const { return bNativeFallbackActive; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Brain")
	EMAZombieBrainActivity GetBrainActivity() const { return Activity; }

	/** Tasks call this on Enter/Exit: what the animation blueprint reads. */
	void SetBrainActivity(EMAZombieBrainActivity NewActivity) { Activity = NewActivity; }

	// ---- Door bash and the attack hook (P060) --------------------------------------------------------------------

	/** Attack range, cm (SPECS/P059: a zombie attacks inside 155 cm). */
	UPROPERTY(EditAnywhere, Category = "MakeAlive|Zombie|Brain|Attack", meta = (ClampMin = "10", Units = "cm"))
	float AttackRangeCm = 155.f;

	/** Seconds between attack-hook firings while the target stays in range (P060's claw cooldown is 1.1 s). */
	UPROPERTY(EditAnywhere, Category = "MakeAlive|Zombie|Brain|Attack", meta = (ClampMin = "0", Units = "s"))
	float AttackCooldownSeconds = 1.1f;

	/** Fired by the attack task while the target is in range, at most once per AttackCooldownSeconds. */
	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie|Brain|Attack")
	FMAZombieAttackInRangeSignature OnTargetInAttackRange;

	/** Authority: broadcast OnTargetInAttackRange for Target (the attack task's one door into P060). */
	void NotifyAttackInRange(AActor* Target);

	/** The nearest closed AMADoorActor in reach that stands between the pawn and GoalCm, or null. */
	AMADoorActor* FindBlockingClosedDoor(const FVector& GoalCm) const;

	/** Authority (the door checks): one bash of ZombieBashDamage on Door. True when it broke now. */
	bool BashDoorNow(AMADoorActor* Door);

	/** Turns the pawn toward Point at TurnDegPerSec (the look-around sweep, attack and bash facing). */
	void FaceToward(const FVector& Point, float TurnDegPerSec, float DeltaTime) const;

	// ---- Tuning ---------------------------------------------------------------------------------------------------

	/** How far round the pawn to look for a blocking door (its trigger box reaches about this far). */
	UPROPERTY(EditAnywhere, Category = "MakeAlive|Zombie|Brain|Door", meta = (ClampMin = "50", Units = "cm"))
	float DoorSearchRadiusCm = 300.f;

	/** Flat distance from the pawn to the closed leaf inside which it can bash (the door's own bashers use 70 cm slack). */
	UPROPERTY(EditAnywhere, Category = "MakeAlive|Zombie|Brain|Door", meta = (ClampMin = "10", Units = "cm"))
	float DoorBashReachCm = 120.f;

	/** How often the blocking-door search and the Mass-entity search may run again (seconds). */
	UPROPERTY(EditAnywhere, Category = "MakeAlive|Zombie|Brain", meta = (ClampMin = "0.05", Units = "s"))
	float SnapshotSearchIntervalSeconds = 0.25f;

private:
	/** The Mass entity of this pawn (only while P052 has it promoted), resolved by matching Rep's links. */
	void ResolveMassEntity();
	/** Fragment -> snapshot fields for a resolved entity; false when the entity or its fragments are gone. */
	bool ReadMassFragment();
	AMAZombieCharacter* ResolveZombiePawn() const;
	void ResetSnapshot();

	// ---- Native fallback (no runnable StateTree): ST_ZombieBrain's states without the asset ----
	void UpdateNativeFallback(float DeltaSeconds);
	void TickNativeState(float DeltaSeconds);
	void ChangeNativeState(EMAZombieBrainActivity NewState);
	void ExitNativeState();
	void ResetNativeFallback(bool bStopPawn);
	void StopNativePawn();
	void IssueNativePursuitMove();

	UPROPERTY()
	TObjectPtr<UStateTreeAIComponent> Brain;

	TWeakObjectPtr<AMAZombieCharacter> ZombiePawn;
	FMassEntityHandle MassEntity;
	TWeakObjectPtr<class UMAZombieRepresentationProcessor> Representation;
	bool bRepresentationSearched = false;
	double NextRepresentationSearch = 0.0;
	double NextDoorSearch = 0.0;
	double NextEntitySearch = 0.0;
	bool bChasingByBrain = false;

	FMAZombieBrainSnapshot Snapshot;
	EMAZombieBrainActivity Activity = EMAZombieBrainActivity::None;
	bool bStateTreeLoadTried = false;

	// Native fallback state (valid while bNativeFallbackActive; Activity is its state)
	bool bNativeFallbackActive = false;
	bool bNativeFallbackWasStandalone = false;
	float NativeFallbackElapsedSeconds = 0.f;
	float NativeFallbackDurationSeconds = 0.f;
	float NativeFallbackCooldownSeconds = 0.f;
	float NativeFallbackBashInSeconds = 0.f;
	float NativeFallbackGoalCheckSeconds = 0.f;
	float NativeFallbackBaseYawDegrees = 0.f;
	FVector NativeFallbackGoal = FVector::ZeroVector;
	FVector NativeFallbackLastGoal = FVector::ZeroVector;
	bool bNativeFallbackHasGoal = false;
};
