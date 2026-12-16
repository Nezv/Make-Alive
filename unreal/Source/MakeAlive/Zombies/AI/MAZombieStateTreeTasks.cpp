#include "Zombies/AI/MAZombieStateTreeTasks.h"

#include "AI/Navigation/NavigationTypes.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "NavigationSystem.h"
#include "StateTreeExecutionContext.h"
#include "Zombies/AI/MAZombieAIController.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Zombies/Crowd/MAZombieAngerProcessor.h"
#include "Zombies/Crowd/MAZombieRepresentationProcessor.h"
#include "City/Interactables/MADoorActor.h"

#include UE_INLINE_GENERATED_CPP_BY_NAME(MAZombieStateTreeTasks)

namespace
{
	/** The brain behind a tree tick: the StateTreeAIComponentSchema's context owner is the AIController. */
	AMAZombieAIController* BrainOf(const FStateTreeExecutionContext& Context)
	{
		if (AMAZombieAIController* Controller = Cast<AMAZombieAIController>(Context.GetOwner()))
		{
			return Controller;
		}
		if (UActorComponent* Component = Cast<UActorComponent>(Context.GetOwner()))
		{
			return Cast<AMAZombieAIController>(Component->GetOwner());
		}
		return nullptr;
	}

	bool IsUsable(AMAZombieAIController* Controller, AMAZombieCharacter*& OutPawn)
	{
		OutPawn = Controller ? Controller->GetZombiePawn() : nullptr;
		return Controller && OutPawn && Controller->GetBrainSnapshot().bBrainActive;
	}

	/** On the floor (leg just severed) or in the get-up: it cannot move or act until it is up again. */
	bool IsLaidDown(const AMAZombieCharacter* Pawn)
	{
		return Pawn && (Pawn->IsKnockedDown() || Pawn->IsGettingUp());
	}

	bool IsHunting(const FMAZombieBrainSnapshot& Snapshot)
	{
		return Snapshot.AngerState == EMAZombieAngerState::Hunting || Snapshot.AngerState == EMAZombieAngerState::Frenzied;
	}

	/** Standalone pawn: cancel any path-following move and stop dead. Mass-driven pawns are left to P054. */
	void StopPawn(AMAZombieAIController* Controller, AMAZombieCharacter* Pawn)
	{
		if (Controller)
		{
			Controller->StopMovement();
		}
		if (Pawn)
		{
			if (UCharacterMovementComponent* Movement = Pawn->GetCharacterMovement())
			{
				Movement->StopMovementImmediately();
			}
		}
	}

	float FlatDist(const FVector& A, const FVector& B)
	{
		return static_cast<float>(FVector::Dist2D(A, B));
	}

	void CopySnapshotToOutputs(const FMAZombieBrainSnapshot& Snapshot, FMAZombieAngerEvaluatorInstanceData& Out)
	{
		Out.AngerLevel = Snapshot.AngerLevel;
		Out.AngerState = Snapshot.AngerState;
		Out.bHasTarget = Snapshot.TargetActor.IsValid();
		Out.TargetActor = Snapshot.TargetActor.Get();
		Out.LastStimulusLocation = Snapshot.LastStimulusLocation;
		Out.bHasStimulus = Snapshot.bHasStimulus;
		Out.bIsMassDriven = Snapshot.bMassDriven;
		Out.bHasRingSlot = Snapshot.bHasRingSlot;
		Out.RingSlotLocation = Snapshot.RingSlotLocation;
		Out.TargetDistanceCm = Snapshot.TargetDistanceCm;
		Out.bTargetInAttackRange = Snapshot.bTargetInAttackRange;
		Out.BlockingDoor = Snapshot.BlockingDoor.Get();
		Out.bDoorBlocking = Snapshot.BlockingDoor.IsValid();
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Evaluator

void FMAZombieAngerEvaluator::TreeStart(FStateTreeExecutionContext& Context) const
{
	FMAZombieAngerEvaluatorInstanceData& Out = Context.GetInstanceData(*this);
	if (AMAZombieAIController* Brain = BrainOf(Context))
	{
		Brain->RefreshBrainSnapshot(0.f);
		CopySnapshotToOutputs(Brain->GetBrainSnapshot(), Out);
	}
	else
	{
		Out = FMAZombieAngerEvaluatorInstanceData(); // no brain: no stale state from another owner
	}
}

void FMAZombieAngerEvaluator::Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const
{
	FMAZombieAngerEvaluatorInstanceData& Out = Context.GetInstanceData(*this);
	if (AMAZombieAIController* Brain = BrainOf(Context))
	{
		Brain->RefreshBrainSnapshot(DeltaTime);
		CopySnapshotToOutputs(Brain->GetBrainSnapshot(), Out);
	}
	else
	{
		Out = FMAZombieAngerEvaluatorInstanceData();
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Dormant: twitch, feed, shamble -- in that order (the tree loops), until the anger says otherwise.

EStateTreeRunStatus FMAZombieIdleTwitchTask::EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	if (Brain->GetBrainSnapshot().AngerState != EMAZombieAngerState::Dormant)
	{
		return EStateTreeRunStatus::Failed;
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds = 0.f;
	Instance.DurationSeconds = FMath::FRandRange(Instance.MinSeconds, FMath::Max(Instance.MaxSeconds, Instance.MinSeconds));
	Brain->SetBrainActivity(EMAZombieBrainActivity::IdleTwitch);
	if (!Brain->GetBrainSnapshot().bMassDriven)
	{
		StopPawn(Brain, Pawn);
	}
	return EStateTreeRunStatus::Running;
}

EStateTreeRunStatus FMAZombieIdleTwitchTask::Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	if (Brain->GetBrainSnapshot().AngerState != EMAZombieAngerState::Dormant)
	{
		return EStateTreeRunStatus::Failed;
	}
	if (IsLaidDown(Pawn))
	{
		return EStateTreeRunStatus::Running;
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds += DeltaTime;
	return Instance.ElapsedSeconds >= Instance.DurationSeconds ? EStateTreeRunStatus::Succeeded : EStateTreeRunStatus::Running;
}

void FMAZombieIdleTwitchTask::ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	if (AMAZombieAIController* Brain = BrainOf(Context))
	{
		Brain->SetBrainActivity(EMAZombieBrainActivity::None);
	}
}

// ---- Feed on the ground -------------------------------------------------------------------------------------------

EStateTreeRunStatus FMAZombieFeedOnGroundTask::EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	if (Brain->GetBrainSnapshot().AngerState != EMAZombieAngerState::Dormant)
	{
		return EStateTreeRunStatus::Failed;
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds = 0.f;
	Instance.DurationSeconds = FMath::FRandRange(Instance.MinSeconds, FMath::Max(Instance.MaxSeconds, Instance.MinSeconds));
	Brain->SetBrainActivity(EMAZombieBrainActivity::Feeding);
	if (!Brain->GetBrainSnapshot().bMassDriven)
	{
		StopPawn(Brain, Pawn);
	}
	return EStateTreeRunStatus::Running;
}

EStateTreeRunStatus FMAZombieFeedOnGroundTask::Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	if (Brain->GetBrainSnapshot().AngerState != EMAZombieAngerState::Dormant)
	{
		return EStateTreeRunStatus::Failed;
	}
	if (IsLaidDown(Pawn))
	{
		return EStateTreeRunStatus::Running;
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds += DeltaTime;
	return Instance.ElapsedSeconds >= Instance.DurationSeconds ? EStateTreeRunStatus::Succeeded : EStateTreeRunStatus::Running;
}

void FMAZombieFeedOnGroundTask::ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	if (AMAZombieAIController* Brain = BrainOf(Context))
	{
		Brain->SetBrainActivity(EMAZombieBrainActivity::None);
	}
}

// ---- Slow shamble wander ------------------------------------------------------------------------------------------

EStateTreeRunStatus FMAZombieSlowShambleWanderTask::EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	if (Brain->GetBrainSnapshot().AngerState != EMAZombieAngerState::Dormant)
	{
		return EStateTreeRunStatus::Failed;
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds = 0.f;
	Instance.bHasGoal = false;
	Brain->SetBrainActivity(EMAZombieBrainActivity::Wandering);

	if (!Brain->GetBrainSnapshot().bMassDriven)
	{
		// Nobody else moves this pawn: pick a reachable point round it (P054's own wander pick) and walk there.
		UWorld* World = Pawn->GetWorld();
		UNavigationSystemV1* NavSys = World ? FNavigationSystem::GetCurrent<UNavigationSystemV1>(World) : nullptr;
		FNavLocation NavLocation;
		if (!NavSys || !NavSys->GetRandomReachablePointInRadius(Pawn->GetActorLocation(), Instance.WanderRadiusCm, NavLocation))
		{
			return EStateTreeRunStatus::Failed;
		}
		Instance.GoalCm = NavLocation.Location;
		Instance.bHasGoal = true;
		Brain->MoveToLocation(Instance.GoalCm, Instance.ArriveRadiusCm);
	}
	// Mass-driven: P054 is already wandering this zombie (with its own pauses); the task only times the
	// slice of the dormant loop before the brain twitches and feeds again.
	return EStateTreeRunStatus::Running;
}

EStateTreeRunStatus FMAZombieSlowShambleWanderTask::Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	const FMAZombieBrainSnapshot& Snapshot = Brain->GetBrainSnapshot();
	if (Snapshot.AngerState != EMAZombieAngerState::Dormant)
	{
		return EStateTreeRunStatus::Failed;
	}
	if (IsLaidDown(Pawn))
	{
		return EStateTreeRunStatus::Running;
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds += DeltaTime;

	if (Snapshot.bMassDriven)
	{
		return Instance.ElapsedSeconds >= Instance.MassDrivenSeconds ? EStateTreeRunStatus::Succeeded : EStateTreeRunStatus::Running;
	}
	if (Instance.bHasGoal && FlatDist(Pawn->GetActorLocation(), Instance.GoalCm) <= Instance.ArriveRadiusCm + 20.f)
	{
		return EStateTreeRunStatus::Succeeded;
	}
	return Instance.ElapsedSeconds >= Instance.MaxSeconds ? EStateTreeRunStatus::Succeeded : EStateTreeRunStatus::Running;
}

void FMAZombieSlowShambleWanderTask::ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	AMAZombieAIController* Brain = BrainOf(Context);
	if (Brain)
	{
		Brain->SetBrainActivity(EMAZombieBrainActivity::None);
		if (AMAZombieCharacter* Pawn = Brain->GetZombiePawn())
		{
			if (!Brain->GetBrainSnapshot().bMassDriven)
			{
				StopPawn(Brain, Pawn);
			}
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Suspicious: go to the stimulus, then look around while it cools.

EStateTreeRunStatus FMAZombieMoveToStimulusTask::EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	if (Brain->GetBrainSnapshot().AngerState != EMAZombieAngerState::Suspicious)
	{
		return EStateTreeRunStatus::Failed;
	}
	const FMAZombieBrainSnapshot& Snapshot = Brain->GetBrainSnapshot();
	if (!Snapshot.bHasStimulus)
	{
		return EStateTreeRunStatus::Failed; // nothing heard or seen: the tree falls back to Dormant
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds = 0.f;
	Instance.LastGoalCm = Snapshot.LastStimulusLocation;
	Brain->SetBrainActivity(EMAZombieBrainActivity::Investigating);
	if (!Snapshot.bMassDriven)
	{
		Brain->MoveToLocation(Instance.LastGoalCm, Instance.ArriveRadiusCm);
	}
	return EStateTreeRunStatus::Running;
}

EStateTreeRunStatus FMAZombieMoveToStimulusTask::Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	const FMAZombieBrainSnapshot& Snapshot = Brain->GetBrainSnapshot();
	if (Snapshot.AngerState != EMAZombieAngerState::Suspicious || !Snapshot.bHasStimulus)
	{
		return EStateTreeRunStatus::Failed; // cooled to Dormant, or heated to Hunting: the tree reselects
	}
	if (IsLaidDown(Pawn))
	{
		return EStateTreeRunStatus::Running;
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds += DeltaTime;

	// P054 walks a Suspicious zombie to within its StopRadiusCm (150) of the stimulus; the same radius here.
	if (FlatDist(Pawn->GetActorLocation(), Snapshot.LastStimulusLocation) <= Instance.ArriveRadiusCm)
	{
		return EStateTreeRunStatus::Succeeded;
	}
	if (!Snapshot.bMassDriven && FlatDist(Instance.LastGoalCm, Snapshot.LastStimulusLocation) > Instance.ArriveRadiusCm)
	{
		Instance.LastGoalCm = Snapshot.LastStimulusLocation; // a newer sound: go there instead
		Brain->MoveToLocation(Instance.LastGoalCm, Instance.ArriveRadiusCm);
	}
	// Unreachable in the time (a closed door, a floor it cannot find): look around where it got to.
	return Instance.ElapsedSeconds >= Instance.MaxSeconds ? EStateTreeRunStatus::Succeeded : EStateTreeRunStatus::Running;
}

void FMAZombieMoveToStimulusTask::ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	AMAZombieAIController* Brain = BrainOf(Context);
	if (Brain)
	{
		Brain->SetBrainActivity(EMAZombieBrainActivity::None);
		if (AMAZombieCharacter* Pawn = Brain->GetZombiePawn())
		{
			if (!Brain->GetBrainSnapshot().bMassDriven)
			{
				StopPawn(Brain, Pawn);
			}
		}
	}
}

EStateTreeRunStatus FMAZombieLookAroundTask::EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	if (Brain->GetBrainSnapshot().AngerState != EMAZombieAngerState::Suspicious)
	{
		return EStateTreeRunStatus::Failed;
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds = 0.f;
	// P056's search time, fixed per zombie (8-12 s): the pawn's name hash is its seed.
	Instance.DurationSeconds = MAZombieAnger::GetSearchLookAroundSeconds(static_cast<uint32>(GetTypeHash(Pawn->GetName())));
	Instance.BaseYawDegrees = Pawn->GetActorRotation().Yaw;
	Brain->SetBrainActivity(EMAZombieBrainActivity::LookingAround);
	if (!Brain->GetBrainSnapshot().bMassDriven)
	{
		StopPawn(Brain, Pawn);
	}
	return EStateTreeRunStatus::Running;
}

EStateTreeRunStatus FMAZombieLookAroundTask::Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	const FMAZombieBrainSnapshot& Snapshot = Brain->GetBrainSnapshot();
	if (Snapshot.AngerState != EMAZombieAngerState::Suspicious)
	{
		return EStateTreeRunStatus::Failed; // the anger fell through the threshold: Dormant (or Hunting) takes over
	}
	if (IsLaidDown(Pawn))
	{
		return EStateTreeRunStatus::Running;
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds += DeltaTime;
	if (Instance.ElapsedSeconds >= Instance.DurationSeconds)
	{
		return EStateTreeRunStatus::Succeeded;
	}

	// Sweep the head either side of where it arrived facing. A Medium pawn's rotation is its entity's
	// (P052), P054 turns a standing High pawn to its target: only sweep when the brain owns the facing.
	if (!Snapshot.bMassDriven || !Snapshot.bIsMedium)
	{
		const float Phase = FMath::DegreesToRadians(Instance.SweepRateDegPerSec) * Instance.ElapsedSeconds;
		const float Yaw = Instance.BaseYawDegrees + FMath::Sin(Phase) * Instance.SweepDegrees;
		const FRotator Wanted(0.f, Yaw, 0.f);
		const FRotator Turned = FMath::RInterpTo(Pawn->GetActorRotation(), Wanted, DeltaTime, 6.f);
		Pawn->SetActorRotation(Turned);
	}
	return EStateTreeRunStatus::Running;
}

void FMAZombieLookAroundTask::ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	if (AMAZombieAIController* Brain = BrainOf(Context))
	{
		Brain->SetBrainActivity(EMAZombieBrainActivity::None);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Hunting / Frenzied: pursue (ring slot), bash the door in the way, attack in range.

namespace
{
	void IssuePursuitMove(AMAZombieAIController* Brain, const FMAZombieBrainSnapshot& Snapshot)
	{
		if (Snapshot.bHasRingSlot)
		{
			Brain->MoveToLocation(Snapshot.RingSlotLocation, 30.f);
		}
		else if (AActor* Target = Snapshot.TargetActor.Get())
		{
			Brain->MoveToActor(Target, Brain->AttackRangeCm * 0.5f);
		}
		else if (Snapshot.bHasPursuitGoal)
		{
			Brain->MoveToLocation(Snapshot.PursuitGoal, 30.f);
		}
	}
}

EStateTreeRunStatus FMAZombiePursuitTask::EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	if (!IsHunting(Brain->GetBrainSnapshot()))
	{
		return EStateTreeRunStatus::Failed;
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds = 0.f;
	Instance.GoalCheckSeconds = 0.f;
	Instance.LastGoalCm = Brain->GetBrainSnapshot().PursuitGoal;
	Brain->SetBrainActivity(EMAZombieBrainActivity::Pursuing);
	if (!Brain->GetBrainSnapshot().bMassDriven && Brain->GetBrainSnapshot().bHasPursuitGoal)
	{
		IssuePursuitMove(Brain, Brain->GetBrainSnapshot());
	}
	return EStateTreeRunStatus::Running;
}

EStateTreeRunStatus FMAZombiePursuitTask::Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	const FMAZombieBrainSnapshot& Snapshot = Brain->GetBrainSnapshot();
	if (!IsHunting(Snapshot))
	{
		return EStateTreeRunStatus::Failed; // cooled below Hunting: the evaluator's tree takes it from here
	}
	if (IsLaidDown(Pawn))
	{
		return EStateTreeRunStatus::Running;
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds += DeltaTime;

	// Done pursuing: the tree's transitions (evaluator outputs) choose Attack or Bash Door next.
	if (Snapshot.bTargetInAttackRange || Snapshot.BlockingDoor.IsValid())
	{
		return EStateTreeRunStatus::Succeeded;
	}

	if (!Snapshot.bMassDriven)
	{
		Instance.GoalCheckSeconds -= DeltaTime;
		if (Instance.GoalCheckSeconds <= 0.f)
		{
			Instance.GoalCheckSeconds = 0.5f;
			if (Snapshot.bHasPursuitGoal && FlatDist(Instance.LastGoalCm, Snapshot.PursuitGoal) > Instance.GoalMoveToleranceCm)
			{
				Instance.LastGoalCm = Snapshot.PursuitGoal; // the prey (or its slot) moved: walk after it
				IssuePursuitMove(Brain, Snapshot);
			}
			else if (!Snapshot.bHasPursuitGoal)
			{
				StopPawn(Brain, Pawn); // angry but nothing to chase: stand until the anger cools (root transition)
			}
		}
	}
	// Mass-driven: P054 is walking it to the ring slot / target already; nothing to issue.
	return EStateTreeRunStatus::Running;
}

void FMAZombiePursuitTask::ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	AMAZombieAIController* Brain = BrainOf(Context);
	if (Brain)
	{
		Brain->SetBrainActivity(EMAZombieBrainActivity::None);
		if (AMAZombieCharacter* Pawn = Brain->GetZombiePawn())
		{
			if (!Brain->GetBrainSnapshot().bMassDriven)
			{
				StopPawn(Brain, Pawn);
			}
		}
	}
}

EStateTreeRunStatus FMAZombieBashDoorTask::EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	if (!IsHunting(Brain->GetBrainSnapshot()))
	{
		return EStateTreeRunStatus::Failed;
	}
	if (!Brain->GetBrainSnapshot().BlockingDoor.IsValid())
	{
		return EStateTreeRunStatus::Failed; // the way cleared between the tree's decision and here
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds = 0.f;
	Instance.BashInSeconds = 0.f; // the first blow lands on the first tick
	Brain->SetBrainActivity(EMAZombieBrainActivity::BashingDoor);
	if (!Brain->GetBrainSnapshot().bMassDriven)
	{
		StopPawn(Brain, Pawn);
	}
	// Mass-driven: P054 keeps pressing the zombie against the leaf while it bashes -- that is the stance.
	return EStateTreeRunStatus::Running;
}

EStateTreeRunStatus FMAZombieBashDoorTask::Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	const FMAZombieBrainSnapshot& Snapshot = Brain->GetBrainSnapshot();
	if (!IsHunting(Snapshot))
	{
		return EStateTreeRunStatus::Failed;
	}
	AMADoorActor* Door = Snapshot.BlockingDoor.Get();
	if (!Door || !Door->IsClosed())
	{
		return EStateTreeRunStatus::Succeeded; // broken (or opened): pursue again
	}
	if (IsLaidDown(Pawn))
	{
		return EStateTreeRunStatus::Running;
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds += DeltaTime;

	// Face the middle of the leaf, then bash at the door's own pace and damage. (A Mass-driven zombie is
	// already turned to its prey by P054, and the door stands between them: no second writer.)
	if (!Snapshot.bMassDriven)
	{
		const FVector LeafCentre = Door->GetActorTransform().TransformPosition(FVector(Door->DoorWidth * 0.5f, 0.f, Door->DoorHeight * 0.5f));
		Brain->FaceToward(LeafCentre, 240.f, DeltaTime);
	}

	Instance.BashInSeconds -= DeltaTime;
	if (Instance.BashInSeconds <= 0.f)
	{
		if (Brain->BashDoorNow(Door))
		{
			return EStateTreeRunStatus::Succeeded; // it broke now
		}
		Instance.BashInSeconds = FMath::Max(Door->BashInterval, 0.1f);
	}
	return EStateTreeRunStatus::Running;
}

void FMAZombieBashDoorTask::ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	AMAZombieAIController* Brain = BrainOf(Context);
	if (Brain)
	{
		Brain->SetBrainActivity(EMAZombieBrainActivity::None);
		if (AMAZombieCharacter* Pawn = Brain->GetZombiePawn())
		{
			if (!Brain->GetBrainSnapshot().bMassDriven)
			{
				StopPawn(Brain, Pawn);
			}
		}
	}
}

EStateTreeRunStatus FMAZombieAttackTargetTask::EnterState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	if (!IsHunting(Brain->GetBrainSnapshot()))
	{
		return EStateTreeRunStatus::Failed;
	}
	if (!Brain->GetBrainSnapshot().bTargetInAttackRange)
	{
		return EStateTreeRunStatus::Failed; // already gone: the tree pursues again
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds = 0.f;
	Instance.CooldownInSeconds = 0.f; // fire at once on the first tick
	Brain->SetBrainActivity(EMAZombieBrainActivity::Attacking);
	if (!Brain->GetBrainSnapshot().bMassDriven)
	{
		StopPawn(Brain, Pawn);
	}
	return EStateTreeRunStatus::Running;
}

EStateTreeRunStatus FMAZombieAttackTargetTask::Tick(FStateTreeExecutionContext& Context, const float DeltaTime) const
{
	AMAZombieCharacter* Pawn = nullptr;
	AMAZombieAIController* Brain = BrainOf(Context);
	if (!IsUsable(Brain, Pawn))
	{
		return EStateTreeRunStatus::Running; // parked/dead: soak here, the tree resumes on activation
	}
	const FMAZombieBrainSnapshot& Snapshot = Brain->GetBrainSnapshot();
	if (!IsHunting(Snapshot))
	{
		return EStateTreeRunStatus::Failed;
	}
	AActor* Target = Snapshot.TargetActor.Get();
	if (!Target || !Snapshot.bTargetInAttackRange)
	{
		return EStateTreeRunStatus::Succeeded; // out of reach: the tree goes back to Pursuit
	}
	if (IsLaidDown(Pawn))
	{
		return EStateTreeRunStatus::Running;
	}
	FInstanceDataType& Instance = Context.GetInstanceData(*this);
	Instance.ElapsedSeconds += DeltaTime;
	Brain->FaceToward(Target->GetActorLocation(), 300.f, DeltaTime);

	Instance.CooldownInSeconds -= DeltaTime;
	if (Instance.CooldownInSeconds <= 0.f)
	{
		Brain->NotifyAttackInRange(Target); // P060's hook: claw / lunge / bite grapple lives there
		Instance.CooldownInSeconds = FMath::Max(Brain->AttackCooldownSeconds, 0.05f);
	}
	return EStateTreeRunStatus::Running;
}

void FMAZombieAttackTargetTask::ExitState(FStateTreeExecutionContext& Context, const FStateTreeTransitionResult& Transition) const
{
	AMAZombieAIController* Brain = BrainOf(Context);
	if (Brain)
	{
		Brain->SetBrainActivity(EMAZombieBrainActivity::None);
		if (AMAZombieCharacter* Pawn = Brain->GetZombiePawn())
		{
			if (!Brain->GetBrainSnapshot().bMassDriven)
			{
				StopPawn(Brain, Pawn);
			}
		}
	}
}
