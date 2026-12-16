// P059 (ZOM-25 / S052): the C++ StateTree nodes of the zombie brain (ST_ZombieBrain, authored by
// tools/P035_ZombieLook_WaveOne/zombies/build_zombie_statetree.py in P063).
//
// One global evaluator, FMAZombieAngerEvaluator, publishes the controller's brain snapshot
// (AMAZombieAIController::RefreshBrainSnapshot) as its outputs every tick. The tree's transitions
// compare those outputs -- AngerState above all -- so every state change is driven by the anger
// state P056 computed (or, for a pawn with no Mass entity, by the same thresholds applied to the
// pawn's own Anger attribute). The tasks read the snapshot directly from the controller (no per-task
// bindings to wire in the asset) and each one fails fast when the snapshot's state is no longer the
// one it belongs to, so a stale tree state can never keep walking a zombie the anger has left behind.
// While the pawn is inactive (parked in the pool, dead) tasks instead soak in Running: the tree
// starts at spawn, long before the pool first activates the pawn, and must still be alive then.
//
// The eight tasks (Mass-driven pawns: P054 moves them, see the controller header; standalone pawns:
// the tasks move them with the controller's MoveTo):
//
//   FMAZombieIdleTwitchTask        Dormant, standing still a few seconds (activity IdleTwitch)
//   FMAZombieFeedOnGroundTask      Dormant, bent to the ground a few seconds (activity Feeding)
//   FMAZombieSlowShambleWanderTask Dormant, slow wander to a reachable point (activity Wandering)
//   FMAZombieMoveToStimulusTask    Suspicious, walk to LastStimulusLocation (activity Investigating)
//   FMAZombieLookAroundTask        Suspicious, arrived: sweep the head for P056's search time
//                                  (activity LookingAround); the anger cooling under it ends the
//                                  Suspicious state through the evaluator, back to Dormant
//   FMAZombiePursuitTask           Hunting/Frenzied: after the target or, while engaged, the P054
//                                  ring slot (activity Pursuing); completes when a closed door
//                                  blocks the way (snapshot) or the target is inside attack range
//   FMAZombieBashDoorTask          Hunting/Frenzied: face the blocking door and bash it for the
//                                  door's own ZombieBashDamage every BashInterval until it breaks
//                                  (activity BashingDoor)
//   FMAZombieAttackTargetTask      Hunting/Frenzied: face the target and fire the controller's
//                                  OnTargetInAttackRange hook (P060 does the claw/bite/grapple)
//                                  (activity Attacking)
#pragma once

#include "CoreMinimal.h"
#include "StateTreeEvaluatorBase.h"
#include "StateTreeTaskBase.h"
#include "Zombies/Crowd/MAZombieMassFragments.h"
#include "MAZombieStateTreeTasks.generated.h"

class AActor;
class AMADoorActor;

USTRUCT()
struct FMAZombieAngerEvaluatorInstanceData
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, Category = "Output")
	float AngerLevel = 0.f;

	UPROPERTY(EditAnywhere, Category = "Output")
	EMAZombieAngerState AngerState = EMAZombieAngerState::Dormant;

	UPROPERTY(EditAnywhere, Category = "Output")
	bool bHasTarget = false;

	UPROPERTY(EditAnywhere, Category = "Output")
	TObjectPtr<AActor> TargetActor = nullptr;

	UPROPERTY(EditAnywhere, Category = "Output")
	FVector LastStimulusLocation = FVector::ZeroVector;

	UPROPERTY(EditAnywhere, Category = "Output")
	bool bHasStimulus = false;

	UPROPERTY(EditAnywhere, Category = "Output")
	bool bIsMassDriven = false;

	UPROPERTY(EditAnywhere, Category = "Output")
	bool bHasRingSlot = false;

	UPROPERTY(EditAnywhere, Category = "Output")
	FVector RingSlotLocation = FVector::ZeroVector;

	UPROPERTY(EditAnywhere, Category = "Output")
	float TargetDistanceCm = -1.f;

	UPROPERTY(EditAnywhere, Category = "Output")
	bool bTargetInAttackRange = false;

	UPROPERTY(EditAnywhere, Category = "Output")
	bool bDoorBlocking = false;

	UPROPERTY(EditAnywhere, Category = "Output")
	TObjectPtr<AMADoorActor> BlockingDoor = nullptr;
};

/**
 * The brain's window on the zombie: copies AMAZombieAIController's snapshot into bound outputs.
 * Transitions in ST_ZombieBrain read AngerState (and the bools below); the tasks read the snapshot
 * itself, so the outputs only have to be right, never re-bound per task.
 */
USTRUCT(meta = (DisplayName = "MA Zombie Anger (evaluator)", Category = "MakeAlive|Zombie"))
struct MAKEALIVE_API FMAZombieAngerEvaluator : public FStateTreeEvaluatorCommonBase
{
	GENERATED_BODY()

	using FInstanceDataType = FMAZombieAngerEvaluatorInstanceData;

	virtual const UStruct* GetInstanceDataType() const override { return FInstanceDataType::StaticStruct(); }
	virtual void TreeStart(FStateTreeExecutionContext& Context) const override;
	virtual void Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const override;
};

// ---- Dormant --------------------------------------------------------------------------------------------------------

USTRUCT()
struct FMAZombieIdleTwitchTaskInstanceData
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, Category = "Parameter", meta = (ClampMin = "0", Units = "s"))
	float MinSeconds = 2.f;

	UPROPERTY(EditAnywhere, Category = "Parameter", meta = (ClampMin = "0", Units = "s"))
	float MaxSeconds = 4.f;

	UPROPERTY()
	float ElapsedSeconds = 0.f;

	UPROPERTY()
	float DurationSeconds = 0.f;
};

/** Dormant: stands and twitches for a few seconds, then the tree moves on to feeding. */
USTRUCT(meta = (DisplayName = "MA Zombie Idle Twitch", Category = "MakeAlive|Zombie|Dormant"))
struct MAKEALIVE_API FMAZombieIdleTwitchTask : public FStateTreeTaskCommonBase
{
	GENERATED_BODY()

	using FInstanceDataType = FMAZombieIdleTwitchTaskInstanceData;

	virtual const UStruct* GetInstanceDataType() const override { return FInstanceDataType::StaticStruct(); }
	virtual EStateTreeRunStatus EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
	virtual EStateTreeRunStatus Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const override;
	virtual void ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
};

USTRUCT()
struct FMAZombieFeedOnGroundTaskInstanceData
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, Category = "Parameter", meta = (ClampMin = "0", Units = "s"))
	float MinSeconds = 3.f;

	UPROPERTY(EditAnywhere, Category = "Parameter", meta = (ClampMin = "0", Units = "s"))
	float MaxSeconds = 6.f;

	UPROPERTY()
	float ElapsedSeconds = 0.f;

	UPROPERTY()
	float DurationSeconds = 0.f;
};

/** Dormant: bent over the ground, feeding, for a few seconds. */
USTRUCT(meta = (DisplayName = "MA Zombie Feed On Ground", Category = "MakeAlive|Zombie|Dormant"))
struct MAKEALIVE_API FMAZombieFeedOnGroundTask : public FStateTreeTaskCommonBase
{
	GENERATED_BODY()

	using FInstanceDataType = FMAZombieFeedOnGroundTaskInstanceData;

	virtual const UStruct* GetInstanceDataType() const override { return FInstanceDataType::StaticStruct(); }
	virtual EStateTreeRunStatus EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
	virtual EStateTreeRunStatus Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const override;
	virtual void ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
};

USTRUCT()
struct FMAZombieSlowShambleWanderTaskInstanceData
{
	GENERATED_BODY()

	/** How far round it picks its wander point (P054's WanderRadiusCm). */
	UPROPERTY(EditAnywhere, Category = "Parameter", meta = (ClampMin = "100", Units = "cm"))
	float WanderRadiusCm = 1500.f;

	/** Within this of the wander point it has arrived (standalone pawns). */
	UPROPERTY(EditAnywhere, Category = "Parameter", meta = (ClampMin = "5", Units = "cm"))
	float ArriveRadiusCm = 60.f;

	/** Gives up and loops back to twitching after this long (a Mass-driven pawn's wander slice). */
	UPROPERTY(EditAnywhere, Category = "Parameter", meta = (ClampMin = "1", Units = "s"))
	float MaxSeconds = 25.f;

	/** Mass-driven: seconds of this slice before looping (P054 wanders on regardless). */
	UPROPERTY(EditAnywhere, Category = "Parameter", meta = (ClampMin = "1", Units = "s"))
	float MassDrivenSeconds = 10.f;

	UPROPERTY()
	float ElapsedSeconds = 0.f;

	UPROPERTY()
	FVector GoalCm = FVector::ZeroVector;

	UPROPERTY()
	bool bHasGoal = false;
};

/** Dormant: the slow shamble. A standalone pawn walks to a random reachable point; a Mass pawn is
 *  already wandering under P054, so this only times the slice before the tree loops to twitching. */
USTRUCT(meta = (DisplayName = "MA Zombie Slow Shamble Wander", Category = "MakeAlive|Zombie|Dormant"))
struct MAKEALIVE_API FMAZombieSlowShambleWanderTask : public FStateTreeTaskCommonBase
{
	GENERATED_BODY()

	using FInstanceDataType = FMAZombieSlowShambleWanderTaskInstanceData;

	virtual const UStruct* GetInstanceDataType() const override { return FInstanceDataType::StaticStruct(); }
	virtual EStateTreeRunStatus EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
	virtual EStateTreeRunStatus Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const override;
	virtual void ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
};

// ---- Suspicious -----------------------------------------------------------------------------------------------------

USTRUCT()
struct FMAZombieMoveToStimulusTaskInstanceData
{
	GENERATED_BODY()

	/** Within this of the stimulus it has arrived (P054's StopRadiusCm for Suspicious). */
	UPROPERTY(EditAnywhere, Category = "Parameter", meta = (ClampMin = "5", Units = "cm"))
	float ArriveRadiusCm = 150.f;

	/** Gives up (and goes to look around) after this long without arriving. */
	UPROPERTY(EditAnywhere, Category = "Parameter", meta = (ClampMin = "1", Units = "s"))
	float MaxSeconds = 30.f;

	UPROPERTY()
	float ElapsedSeconds = 0.f;

	UPROPERTY()
	FVector LastGoalCm = FVector::ZeroVector;
};

/** Suspicious: walk to the last stimulus (the fragment's LastStimulusLocation). */
USTRUCT(meta = (DisplayName = "MA Zombie Move To Stimulus", Category = "MakeAlive|Zombie|Suspicious"))
struct MAKEALIVE_API FMAZombieMoveToStimulusTask : public FStateTreeTaskCommonBase
{
	GENERATED_BODY()

	using FInstanceDataType = FMAZombieMoveToStimulusTaskInstanceData;

	virtual const UStruct* GetInstanceDataType() const override { return FInstanceDataType::StaticStruct(); }
	virtual EStateTreeRunStatus EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
	virtual EStateTreeRunStatus Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const override;
	virtual void ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
};

USTRUCT()
struct FMAZombieLookAroundTaskInstanceData
{
	GENERATED_BODY()

	/** Sweep half-angle, degrees either side of where it arrived facing. */
	UPROPERTY(EditAnywhere, Category = "Parameter", meta = (ClampMin = "0", ClampMax = "180", Units = "deg"))
	float SweepDegrees = 70.f;

	/** Sweep rate, degrees per second of the sine it rides. */
	UPROPERTY(EditAnywhere, Category = "Parameter", meta = (ClampMin = "1", Units = "deg/s"))
	float SweepRateDegPerSec = 45.f;

	UPROPERTY()
	float ElapsedSeconds = 0.f;

	UPROPERTY()
	float DurationSeconds = 0.f;

	UPROPERTY()
	float BaseYawDegrees = 0.f;
};

/** Suspicious, arrived: look around for P056's search time (8-12 s, GetSearchLookAroundSeconds).
 *  The anger decays under it; when it falls through the Suspicious threshold the evaluator moves
 *  the tree back to Dormant (and this task fails at once). */
USTRUCT(meta = (DisplayName = "MA Zombie Look Around", Category = "MakeAlive|Zombie|Suspicious"))
struct MAKEALIVE_API FMAZombieLookAroundTask : public FStateTreeTaskCommonBase
{
	GENERATED_BODY()

	using FInstanceDataType = FMAZombieLookAroundTaskInstanceData;

	virtual const UStruct* GetInstanceDataType() const override { return FInstanceDataType::StaticStruct(); }
	virtual EStateTreeRunStatus EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
	virtual EStateTreeRunStatus Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const override;
	virtual void ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
};

// ---- Hunting / Frenzied ---------------------------------------------------------------------------------------------

USTRUCT()
struct FMAZombiePursuitTaskInstanceData
{
	GENERATED_BODY()

	/** A standalone pawn re-issues its move when the goal has moved this far (the target runs). */
	UPROPERTY(EditAnywhere, Category = "Parameter", meta = (ClampMin = "5", Units = "cm"))
	float GoalMoveToleranceCm = 120.f;

	UPROPERTY()
	float ElapsedSeconds = 0.f;

	UPROPERTY()
	FVector LastGoalCm = FVector::ZeroVector;

	UPROPERTY()
	float GoalCheckSeconds = 0.f;
};

/** Hunting/Frenzied: pursue the target. While engaged in P054's crowd the goal is this zombie's ring
 *  slot (snapshot RingSlotLocation); a lone hunter's goal is the target itself. Completes when a
 *  closed door blocks the way or the target reaches attack range -- the tree's transitions then
 *  pick Bash Door or Attack by the evaluator's bDoorBlocking / bTargetInAttackRange. */
USTRUCT(meta = (DisplayName = "MA Zombie Pursuit Target", Category = "MakeAlive|Zombie|Hunting"))
struct MAKEALIVE_API FMAZombiePursuitTask : public FStateTreeTaskCommonBase
{
	GENERATED_BODY()

	using FInstanceDataType = FMAZombiePursuitTaskInstanceData;

	virtual const UStruct* GetInstanceDataType() const override { return FInstanceDataType::StaticStruct(); }
	virtual EStateTreeRunStatus EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
	virtual EStateTreeRunStatus Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const override;
	virtual void ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
};

USTRUCT()
struct FMAZombieBashDoorTaskInstanceData
{
	GENERATED_BODY()

	UPROPERTY()
	float BashInSeconds = 0.f;

	UPROPERTY()
	float ElapsedSeconds = 0.f;
};

/** Hunting/Frenzied: a closed AMADoorActor blocks the path -- stand at it, face it and bash it for
 *  the door's own ZombieBashDamage every BashInterval until it breaks (or stops being closed). */
USTRUCT(meta = (DisplayName = "MA Zombie Bash Door", Category = "MakeAlive|Zombie|Hunting"))
struct MAKEALIVE_API FMAZombieBashDoorTask : public FStateTreeTaskCommonBase
{
	GENERATED_BODY()

	using FInstanceDataType = FMAZombieBashDoorTaskInstanceData;

	virtual const UStruct* GetInstanceDataType() const override { return FInstanceDataType::StaticStruct(); }
	virtual EStateTreeRunStatus EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
	virtual EStateTreeRunStatus Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const override;
	virtual void ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
};

USTRUCT()
struct FMAZombieAttackTargetTaskInstanceData
{
	GENERATED_BODY()

	UPROPERTY()
	float CooldownInSeconds = 0.f;

	UPROPERTY()
	float ElapsedSeconds = 0.f;
};

/** Hunting/Frenzied: the target is inside AttackRangeCm (155 cm) -- face it and fire the controller's
 *  attack hook at the cooldown (P060's claw swipe / lunge / bite grapple binds OnTargetInAttackRange;
 *  FMAZombieCombatComponent does not exist yet, so the hook is the whole attack for now). Completes
 *  when the target leaves range -- the tree goes back to Pursuit. */
USTRUCT(meta = (DisplayName = "MA Zombie Attack Target", Category = "MakeAlive|Zombie|Hunting"))
struct MAKEALIVE_API FMAZombieAttackTargetTask : public FStateTreeTaskCommonBase
{
	GENERATED_BODY()

	using FInstanceDataType = FMAZombieAttackTargetTaskInstanceData;

	virtual const UStruct* GetInstanceDataType() const override { return FInstanceDataType::StaticStruct(); }
	virtual EStateTreeRunStatus EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
	virtual EStateTreeRunStatus Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const override;
	virtual void ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const override;
};
