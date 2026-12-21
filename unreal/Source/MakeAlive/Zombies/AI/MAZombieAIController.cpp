#include "Zombies/AI/MAZombieAIController.h"

#include "AI/Navigation/NavigationTypes.h"
#include "Components/StateTreeAIComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Mass/EntityHandle.h"
#include "MassEntityManager.h"
#include "MassEntityUtils.h"
#include "MassRequirements.h"
#include "NavigationSystem.h"
#include "Navigation/PathFollowingComponent.h"
#include "StateTree.h"
#include "UObject/UObjectGlobals.h"
#include "UObject/UObjectIterator.h"
#include "Zombies/Body/MAZombieAttributeSet.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Zombies/Crowd/MAZombieAngerProcessor.h"
#include "Zombies/Crowd/MAZombieMassFragments.h"
#include "Zombies/Crowd/MAZombieMovementProcessor.h"
#include "Zombies/Crowd/MAZombieRepresentationProcessor.h"
#include "City/Interactables/MADoorActor.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAZombieAI, Log, All);

namespace
{
	bool IsZombieLaidDown(const AMAZombieCharacter* Zombie)
	{
		return Zombie && (Zombie->IsKnockedDown() || Zombie->IsGettingUp());
	}

	float ZombieFlatDist(const FVector& A, const FVector& B)
	{
		return static_cast<float>(FVector::Dist2D(A, B));
	}

	bool IsDormantActivity(EMAZombieBrainActivity InActivity)
	{
		return InActivity == EMAZombieBrainActivity::IdleTwitch
			|| InActivity == EMAZombieBrainActivity::Feeding
			|| InActivity == EMAZombieBrainActivity::Wandering;
	}

	bool IsSuspiciousActivity(EMAZombieBrainActivity InActivity)
	{
		return InActivity == EMAZombieBrainActivity::Investigating
			|| InActivity == EMAZombieBrainActivity::LookingAround;
	}

	bool IsHuntingActivity(EMAZombieBrainActivity InActivity)
	{
		return InActivity == EMAZombieBrainActivity::Pursuing
			|| InActivity == EMAZombieBrainActivity::BashingDoor
			|| InActivity == EMAZombieBrainActivity::Attacking;
	}
}

AMAZombieAIController::AMAZombieAIController()
{
	PrimaryActorTick.bCanEverTick = true; // native fallback: no StateTree asset to tick the brain for us
	PrimaryActorTick.bStartWithTickEnabled = true;
	bWantsPlayerState = false;
	bAttachToPawn = false;

	Brain = CreateDefaultSubobject<UStateTreeAIComponent>(TEXT("ZombieBrain"));

	// P063 authors this asset (tools/P035_ZombieLook_WaveOne/zombies/build_zombie_statetree.py); until it exists the brain
	// has no tree to run (null-safe: SetStateTree is skipped, the tasks never tick, and Tick runs the native
	// fallback states instead). Load it quietly: FObjectFinder logged a CDO-constructor error for the missing
	// asset at every start (P242), and with no tree the component's own auto-start validation would log an
	// error per zombie, so auto-start stays off until a tree is actually set (OnPossess, for an asset
	// authored after this class loaded).
	static UStateTree* DefaultTree = LoadObject<UStateTree>(nullptr, TEXT("/Game/Authored/AI/ST_ZombieBrain.ST_ZombieBrain"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (DefaultTree)
	{
		StateTreeAsset = DefaultTree;
		Brain->SetStateTree(DefaultTree);
	}
	else
	{
		Brain->SetStartLogicAutomatically(false);
	}
}

void AMAZombieAIController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);

	ZombiePawn = Cast<AMAZombieCharacter>(InPawn);
	if (InPawn && !ZombiePawn.IsValid())
	{
		UE_LOG(LogMAZombieAI, Warning, TEXT("%s: possessing %s, not an AMAZombieCharacter -- the zombie brain does nothing."),
			*GetName(), *InPawn->GetName());
	}
	if (ACharacter* CharPawn = Cast<ACharacter>(InPawn))
	{
		CharPawn->bUseControllerRotationYaw = false; // the movement component orients it (MAZombieCharacter's own setup)
	}

	ResetSnapshot();
	ResetNativeFallback(false);
	Activity = EMAZombieBrainActivity::None;
	MassEntity = FMassEntityHandle();
	bChasingByBrain = false;
	NextEntitySearch = 0.0;
	NextDoorSearch = 0.0;

	// The asset may have been authored after this class was first loaded (P063): pick it up once, here,
	// while the logic is not running yet (SetStateTree refuses a running tree).
	if (!StateTreeAsset && !bStateTreeLoadTried && Brain)
	{
		bStateTreeLoadTried = true;
		if (UStateTree* Loaded = LoadObject<UStateTree>(nullptr, TEXT("/Game/Authored/AI/ST_ZombieBrain.ST_ZombieBrain"), nullptr, LOAD_NoWarn | LOAD_Quiet))
		{
			StateTreeAsset = Loaded;
			Brain->SetStateTree(Loaded);
			Brain->SetStartLogicAutomatically(true);
			if (Brain->HasBegunPlay() && !Brain->IsRunning())
			{
				Brain->StartLogic(); // BeginPlay already passed without a tree: start it now, once
			}
		}
	}
	if (!StateTreeAsset)
	{
		// The native brain is the chosen brain for now (P063, 12-20: UE 5.8 cannot author the StateTree from
		// Python, and a half-built tree would freeze every zombie), so this is a one-line note, not a warning.
		// Once per process, not once per zombie (P242).
		static bool bMissingTreeNoted = false;
		if (!bMissingTreeNoted)
		{
			bMissingTreeNoted = true;
			UE_LOG(LogMAZombieAI, Log, TEXT("%s: native zombie brain (no ST_ZombieBrain asset, by design for now): Dormant/Suspicious/Hunting run in AMAZombieAIController::Tick; Mass-promoted pawns keep P054 movement and P056 anger."),
				*GetName());
		}
	}
}

void AMAZombieAIController::OnUnPossess()
{
	ResetNativeFallback(true);
	if (GetPawn())
	{
		StopMovement();
	}
	ResetSnapshot();
	Activity = EMAZombieBrainActivity::None;
	ZombiePawn.Reset();
	MassEntity = FMassEntityHandle();
	Super::OnUnPossess();
}

AMAZombieCharacter* AMAZombieAIController::GetZombiePawn() const
{
	if (ZombiePawn.IsValid())
	{
		return ZombiePawn.Get();
	}
	return Cast<AMAZombieCharacter>(GetPawn());
}

void AMAZombieAIController::ResetSnapshot()
{
	Snapshot = FMAZombieBrainSnapshot();
}

// ---------------------------------------------------------------------------------------------------------------------
// Mass entity resolution (P052's links are entity -> actor; match them backwards by archetype lists)

void AMAZombieAIController::ResolveMassEntity()
{
	AMAZombieCharacter* Zombie = GetZombiePawn();
	if (!Zombie)
	{
		MassEntity = FMassEntityHandle();
		return;
	}

	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	const double Now = World->GetTimeSeconds();

	UMAZombieRepresentationProcessor* Rep = Representation.Get();
	if (!Rep)
	{
		bRepresentationSearched = false;
	}
	if (!Rep && Now >= NextRepresentationSearch)
	{
		NextRepresentationSearch = Now + 2.0; // the search cadence of P054/P056
		for (TObjectIterator<UMAZombieRepresentationProcessor> It; It; ++It)
		{
			if (!It->HasAnyFlags(RF_ClassDefaultObject) && It->GetWorld() == World)
			{
				Representation = *It;
				Rep = *It;
				bRepresentationSearched = true;
				break;
			}
		}
	}
	if (!Rep)
	{
		return;
	}
	if (MassEntity.IsValid() && Rep->GetActorOf(MassEntity) == Zombie)
	{
		return; // still this pawn's entity
	}
	MassEntity = FMassEntityHandle();
	if (Now < NextEntitySearch)
	{
		return;
	}
	NextEntitySearch = Now + FMath::Max(SnapshotSearchIntervalSeconds, 0.1f);

	FMassEntityManager* Manager = UE::Mass::Utils::GetEntityManager(World);
	if (!Manager)
	{
		return;
	}

	// Every zombie entity carries the anger fragment (P051's trait); walk those archetypes' entity lists
	// (a few hundred at most) and take the one P052 has linked to this pawn. Throttled above, and only
	// until found -- a promoted pawn then resolves in one map lookup per refresh (GetActorOf check).
	FMassFragmentRequirements Requirements;
	Requirements.Initialize(Manager->AsShared());
	Requirements.AddRequirement(FMAZombieAngerFragment::StaticStruct(), EMassFragmentAccess::ReadOnly, EMassFragmentPresence::All);
	TArray<FMassArchetypeHandle> Archetypes;
	Manager->GetMatchingArchetypes(Requirements, Archetypes);

	for (const FMassArchetypeHandle Archetype : Archetypes)
	{
		bool bFound = false;
		FMassEntityManager::ForEachArchetypeChunkEntityList(Archetype, [&](TConstArrayView<FMassEntityHandle> Entities)
		{
			for (const FMassEntityHandle Entity : Entities)
			{
				if (Rep->GetActorOf(Entity) == Zombie)
				{
					MassEntity = Entity;
					bFound = true;
					break;
				}
			}
		});
		if (bFound)
		{
			break;
		}
	}
}

bool AMAZombieAIController::ReadMassFragment()
{
	AMAZombieCharacter* Zombie = GetZombiePawn();
	UWorld* World = GetWorld();
	if (!Zombie || !World || !MassEntity.IsValid())
	{
		return false;
	}
	FMassEntityManager* Manager = UE::Mass::Utils::GetEntityManager(World);
	if (!Manager || !Manager->IsEntityValid(MassEntity))
	{
		return false;
	}
	const FMAZombieAngerFragment* Anger = Manager->GetFragmentDataPtr<FMAZombieAngerFragment>(MassEntity);
	if (!Anger)
	{
		return false;
	}

	Snapshot.AngerLevel = FMath::Clamp(Anger->AngerLevel, 0.f, 100.f);
	Snapshot.AngerState = Anger->State; // P056's state, hysteresis included: the tree's one source
	Snapshot.LastStimulusLocation = Anger->LastStimulusLocation;
	Snapshot.bHasStimulus = Anger->bHasStimulus; // an explicit flag: a stimulus at the world origin is a real one (FLASH-12)
	Snapshot.TimeSinceStimulus = Anger->TimeSinceStimulus;
	Snapshot.TargetActor = Anger->TargetActorWeak.Get();

	Snapshot.bMassDriven = true;
	if (UMAZombieRepresentationProcessor* Rep = Representation.Get())
	{
		Snapshot.bIsMedium = Rep->GetLodOf(MassEntity) == EMAZombieLod::Medium;
	}

	// The ring slot P054 solved for this zombie (the fragment exists from its first pass on). Only a hunting
	// zombie has a ring goal; P054 clears the slot on its next pass after the anger leaves Hunting/Frenzied,
	// so do not expose a stale slot to the brain in between.
	Snapshot.bHasRingSlot = false;
	if (Anger->State >= EMAZombieAngerState::Hunting)
	{
		if (const FMAZombieSteerFragment* Steer = Manager->GetFragmentDataPtr<FMAZombieSteerFragment>(MassEntity))
		{
			if (Steer->bHasSlot)
			{
				Snapshot.bHasRingSlot = true;
				Snapshot.RingSlotLocation = FVector(Steer->SlotCm);
			}
		}
	}
	return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// The snapshot

void AMAZombieAIController::RefreshBrainSnapshot(float DeltaTime)
{
	(void)DeltaTime;
	const EMAZombieAngerState PreviousState = Snapshot.AngerState; // for the fallback path's hysteresis
	const TWeakObjectPtr<AMADoorActor> PreviousDoor = Snapshot.BlockingDoor; // kept between throttled searches
	ResetSnapshot();

	AMAZombieCharacter* Zombie = GetZombiePawn();
	UWorld* World = GetWorld();
	if (!Zombie || !World || !HasAuthority() || !Zombie->IsActivated() || Zombie->IsDead())
	{
		bChasingByBrain = false;
		Snapshot.BlockingDoor.Reset(); // parked/dead: never leave a stale door in the inactive snapshot
		return;
	}
	Snapshot.bBrainActive = true;
	Snapshot.BlockingDoor = PreviousDoor;

	ResolveMassEntity();
	const bool bFromFragment = ReadMassFragment();
	if (!bFromFragment)
	{
		// Standalone pawn (or the entity has not resolved yet): its own Anger attribute through P056's
		// thresholds -- for a promoted pawn the attribute is the fragment's level (P052/P056 sync it),
		// so the two paths agree.
		Snapshot.bMassDriven = false;
		Snapshot.bIsMedium = false;
		float Level = 0.f;
		if (const UMAZombieAttributeSet* Attributes = Zombie->GetAttributes())
		{
			Level = FMath::Clamp(Attributes->GetAnger(), 0.f, 100.f);
		}
		Snapshot.AngerLevel = Level;
		Snapshot.AngerState = MAZombieAnger::StateFor(FMAZombieAngerTuning::FromCVars(), Level, PreviousState);
	}

	// Target distance and the pursuit goal: ring slot, else the target, else the stimulus.
	const FVector PawnLocation = Zombie->GetActorLocation();
	Snapshot.TargetDistanceCm = -1.f;
	Snapshot.bTargetInAttackRange = false;
	AActor* Target = Snapshot.TargetActor.Get();
	if (Target && Target != Zombie)
	{
		const FVector TargetLocation = Target->GetActorLocation();
		const float Dist = static_cast<float>(FVector::Dist2D(PawnLocation, TargetLocation));
		const float VerticalCm = static_cast<float>(FMath::Abs(PawnLocation.Z - TargetLocation.Z));
		Snapshot.TargetDistanceCm = Dist;
		// Reach is not through a floor or a ceiling: the target must also be on roughly the same level.
		Snapshot.bTargetInAttackRange = Dist <= AttackRangeCm && VerticalCm <= AttackRangeCm;
	}
	else
	{
		Snapshot.TargetActor.Reset();
	}

	if (Snapshot.bHasRingSlot)
	{
		Snapshot.PursuitGoal = Snapshot.RingSlotLocation;
		Snapshot.bHasPursuitGoal = true;
	}
	else if (Target && Target != Zombie)
	{
		Snapshot.PursuitGoal = Target->GetActorLocation();
		Snapshot.bHasPursuitGoal = true;
	}
	else if (Snapshot.bHasStimulus)
	{
		Snapshot.PursuitGoal = Snapshot.LastStimulusLocation;
		Snapshot.bHasPursuitGoal = true;
	}

	// A closed door in the way, while Hunting/Frenzied (throttled: an overlap query per zombie is enough at 4 Hz).
	const bool bHunting = Snapshot.AngerState == EMAZombieAngerState::Hunting || Snapshot.AngerState == EMAZombieAngerState::Frenzied;
	const double Now = World->GetTimeSeconds();
	if (bHunting && Snapshot.bHasPursuitGoal && Now >= NextDoorSearch)
	{
		NextDoorSearch = Now + FMath::Max(SnapshotSearchIntervalSeconds, 0.05f);
		Snapshot.BlockingDoor = FindBlockingClosedDoor(Snapshot.PursuitGoal);
	}
	else if (!bHunting)
	{
		Snapshot.BlockingDoor.Reset();
	}

	// Keep the pawn's pace in step with the state. P056 makes this same SetChasing call for promoted
	// pawns; for a standalone pawn this brain is the only caller. SetChasing itself ignores repeats.
	if (bHunting != bChasingByBrain)
	{
		bChasingByBrain = bHunting;
		Zombie->SetChasing(bHunting);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Native fallback (no runnable StateTree): the ST_ZombieBrain states without the asset

void AMAZombieAIController::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (!HasAuthority() || DeltaSeconds <= 0.f)
	{
		return;
	}

	// A running tree owns the snapshot, the tasks and the pawn's movement: never run both brains.
	if (Brain && Brain->IsRunning())
	{
		if (bNativeFallbackActive)
		{
			ResetNativeFallback(true);
		}
		return;
	}

	// No runnable tree: tick the snapshot ourselves (there is no evaluator) and run the native states.
	RefreshBrainSnapshot(DeltaSeconds);
	if (!Snapshot.bBrainActive)
	{
		// Parked/dead/non-authority pawn: no activity, no MoveTo, no StopMovement.
		if (bNativeFallbackActive)
		{
			ResetNativeFallback(true);
		}
		else
		{
			Activity = EMAZombieBrainActivity::None;
		}
		return;
	}

	bNativeFallbackActive = true;
	bNativeFallbackWasStandalone = !Snapshot.bMassDriven;
	UpdateNativeFallback(DeltaSeconds);
}

void AMAZombieAIController::UpdateNativeFallback(float DeltaSeconds)
{
	AMAZombieCharacter* Zombie = GetZombiePawn();
	if (!Zombie || !Snapshot.bBrainActive)
	{
		return;
	}

	// Root transitions read the same snapshot the StateTree's transitions do: anger state only.
	if (Snapshot.AngerState == EMAZombieAngerState::Dormant)
	{
		if (!IsDormantActivity(Activity))
		{
			ChangeNativeState(EMAZombieBrainActivity::IdleTwitch);
		}
	}
	else if (Snapshot.AngerState == EMAZombieAngerState::Suspicious)
	{
		if (!IsSuspiciousActivity(Activity))
		{
			ChangeNativeState(EMAZombieBrainActivity::Investigating);
		}
	}
	else if (Snapshot.AngerState == EMAZombieAngerState::Hunting || Snapshot.AngerState == EMAZombieAngerState::Frenzied)
	{
		if (!IsHuntingActivity(Activity))
		{
			ChangeNativeState(EMAZombieBrainActivity::Pursuing);
		}
	}

	TickNativeState(DeltaSeconds);
}

void AMAZombieAIController::TickNativeState(float DeltaSeconds)
{
	AMAZombieCharacter* Zombie = GetZombiePawn();
	if (!Zombie || !Snapshot.bBrainActive)
	{
		return;
	}

	switch (Activity)
	{
	case EMAZombieBrainActivity::IdleTwitch:
	{
		if (IsZombieLaidDown(Zombie))
		{
			return;
		}
		NativeFallbackElapsedSeconds += DeltaSeconds;
		if (NativeFallbackElapsedSeconds >= NativeFallbackDurationSeconds)
		{
			ChangeNativeState(EMAZombieBrainActivity::Feeding);
		}
		break;
	}
	case EMAZombieBrainActivity::Feeding:
	{
		if (IsZombieLaidDown(Zombie))
		{
			return;
		}
		NativeFallbackElapsedSeconds += DeltaSeconds;
		if (NativeFallbackElapsedSeconds >= NativeFallbackDurationSeconds)
		{
			ChangeNativeState(EMAZombieBrainActivity::Wandering);
		}
		break;
	}
	case EMAZombieBrainActivity::Wandering:
	{
		if (IsZombieLaidDown(Zombie))
		{
			return;
		}
		NativeFallbackElapsedSeconds += DeltaSeconds;
		if (Snapshot.bMassDriven)
		{
			// P054 wanders the Mass pawn; the native state only times the slice, as the tree task does.
			if (NativeFallbackElapsedSeconds >= 10.f)
			{
				ChangeNativeState(EMAZombieBrainActivity::IdleTwitch);
			}
		}
		else if ((bNativeFallbackHasGoal && ZombieFlatDist(Zombie->GetActorLocation(), NativeFallbackGoal) <= 60.f + 20.f)
			|| NativeFallbackElapsedSeconds >= 25.f)
		{
			ChangeNativeState(EMAZombieBrainActivity::IdleTwitch);
		}
		break;
	}
	case EMAZombieBrainActivity::Investigating:
	{
		if (!Snapshot.bHasStimulus)
		{
			ChangeNativeState(EMAZombieBrainActivity::LookingAround);
			break;
		}
		if (IsZombieLaidDown(Zombie))
		{
			return;
		}
		NativeFallbackElapsedSeconds += DeltaSeconds;
		if (ZombieFlatDist(Zombie->GetActorLocation(), Snapshot.LastStimulusLocation) <= 150.f)
		{
			ChangeNativeState(EMAZombieBrainActivity::LookingAround);
			break;
		}
		if (!Snapshot.bMassDriven && ZombieFlatDist(NativeFallbackLastGoal, Snapshot.LastStimulusLocation) > 150.f)
		{
			NativeFallbackLastGoal = Snapshot.LastStimulusLocation; // a newer sound: go there instead
			MoveToLocation(NativeFallbackLastGoal, 150.f);
		}
		else if (!Snapshot.bMassDriven && GetMoveStatus() == EPathFollowingStatus::Idle)
		{
			// The move ended short of the sound (a failed or aborted path): ask again, at most every 0.5 s.
			NativeFallbackGoalCheckSeconds -= DeltaSeconds;
			if (NativeFallbackGoalCheckSeconds <= 0.f)
			{
				NativeFallbackGoalCheckSeconds = 0.5f;
				MoveToLocation(NativeFallbackLastGoal, 150.f);
			}
		}
		if (NativeFallbackElapsedSeconds >= 30.f)
		{
			ChangeNativeState(EMAZombieBrainActivity::LookingAround);
		}
		break;
	}
	case EMAZombieBrainActivity::LookingAround:
	{
		if (IsZombieLaidDown(Zombie))
		{
			return;
		}
		NativeFallbackElapsedSeconds += DeltaSeconds;
		if (NativeFallbackElapsedSeconds >= NativeFallbackDurationSeconds)
		{
			ChangeNativeState(EMAZombieBrainActivity::Investigating);
			break;
		}
		// A Medium pawn's rotation is its entity's (P052); the sweep runs where the brain owns facing.
		if (!Snapshot.bMassDriven || !Snapshot.bIsMedium)
		{
			const float Phase = FMath::DegreesToRadians(45.f) * NativeFallbackElapsedSeconds;
			const float Yaw = NativeFallbackBaseYawDegrees + FMath::Sin(Phase) * 70.f;
			const FRotator Wanted(0.f, Yaw, 0.f);
			const FRotator Turned = FMath::RInterpTo(Zombie->GetActorRotation(), Wanted, DeltaSeconds, 6.f);
			Zombie->SetActorRotation(Turned);
		}
		break;
	}
	case EMAZombieBrainActivity::Pursuing:
	{
		if (IsZombieLaidDown(Zombie))
		{
			return;
		}
		NativeFallbackElapsedSeconds += DeltaSeconds;
		// Attack takes priority over a blocking door, as the tree's high-priority transition does.
		if (Snapshot.bTargetInAttackRange)
		{
			ChangeNativeState(EMAZombieBrainActivity::Attacking);
			break;
		}
		if (Snapshot.BlockingDoor.IsValid())
		{
			ChangeNativeState(EMAZombieBrainActivity::BashingDoor);
			break;
		}
		if (!Snapshot.bMassDriven)
		{
			NativeFallbackGoalCheckSeconds -= DeltaSeconds;
			if (NativeFallbackGoalCheckSeconds <= 0.f)
			{
				NativeFallbackGoalCheckSeconds = 0.5f;
				if (Snapshot.bHasPursuitGoal && ZombieFlatDist(NativeFallbackLastGoal, Snapshot.PursuitGoal) > 120.f)
				{
					NativeFallbackLastGoal = Snapshot.PursuitGoal; // the prey (or its slot) moved: walk after it
					IssueNativePursuitMove();
				}
				else if (Snapshot.bHasPursuitGoal && GetMoveStatus() == EPathFollowingStatus::Idle
					&& ZombieFlatDist(Zombie->GetActorLocation(), Snapshot.PursuitGoal) > 150.f)
				{
					// The last move failed or ended out of reach (prey off the navmesh, a path aborted by a
					// knock-down): without this the zombie stood still until the prey moved 1.2 m.
					NativeFallbackLastGoal = Snapshot.PursuitGoal;
					IssueNativePursuitMove();
				}
				else if (!Snapshot.bHasPursuitGoal)
				{
					StopNativePawn(); // angry with nothing to chase: stand until the anger cools
				}
			}
		}
		break;
	}
	case EMAZombieBrainActivity::BashingDoor:
	{
		AMADoorActor* Door = Snapshot.BlockingDoor.Get();
		if (!Door || !Door->IsClosed())
		{
			ChangeNativeState(EMAZombieBrainActivity::Pursuing);
			break;
		}
		if (IsZombieLaidDown(Zombie))
		{
			return;
		}
		NativeFallbackElapsedSeconds += DeltaSeconds;
		if (!Snapshot.bMassDriven)
		{
			const FVector LeafCentre = Door->GetActorTransform().TransformPosition(FVector(Door->DoorWidth * 0.5f, 0.f, Door->DoorHeight * 0.5f));
			FaceToward(LeafCentre, 240.f, DeltaSeconds);
		}
		NativeFallbackBashInSeconds -= DeltaSeconds;
		if (NativeFallbackBashInSeconds <= 0.f)
		{
			if (BashDoorNow(Door))
			{
				ChangeNativeState(EMAZombieBrainActivity::Pursuing);
				break;
			}
			NativeFallbackBashInSeconds = FMath::Max(Door->BashInterval, 0.1f);
		}
		break;
	}
	case EMAZombieBrainActivity::Attacking:
	{
		AActor* Target = Snapshot.TargetActor.Get();
		if (!Target || !Snapshot.bTargetInAttackRange)
		{
			ChangeNativeState(EMAZombieBrainActivity::Pursuing);
			break;
		}
		if (IsZombieLaidDown(Zombie))
		{
			return;
		}
		NativeFallbackElapsedSeconds += DeltaSeconds;
		FaceToward(Target->GetActorLocation(), 300.f, DeltaSeconds);
		NativeFallbackCooldownSeconds -= DeltaSeconds;
		if (NativeFallbackCooldownSeconds <= 0.f)
		{
			NotifyAttackInRange(Target);
			NativeFallbackCooldownSeconds = FMath::Max(AttackCooldownSeconds, 0.05f);
		}
		break;
	}
	default:
		break;
	}
}

void AMAZombieAIController::ChangeNativeState(EMAZombieBrainActivity NewState)
{
	if (Activity == NewState)
	{
		return;
	}
	ExitNativeState();
	Activity = NewState;

	NativeFallbackElapsedSeconds = 0.f;
	NativeFallbackDurationSeconds = 0.f;
	NativeFallbackCooldownSeconds = 0.f;
	NativeFallbackBashInSeconds = 0.f;
	NativeFallbackGoalCheckSeconds = 0.f;
	NativeFallbackBaseYawDegrees = 0.f;
	NativeFallbackGoal = FVector::ZeroVector;
	NativeFallbackLastGoal = FVector::ZeroVector;
	bNativeFallbackHasGoal = false;

	AMAZombieCharacter* Zombie = GetZombiePawn();
	if (!Zombie)
	{
		Activity = EMAZombieBrainActivity::None;
		return;
	}

	switch (NewState)
	{
	case EMAZombieBrainActivity::IdleTwitch:
		NativeFallbackDurationSeconds = FMath::FRandRange(2.f, 4.f);
		if (!Snapshot.bMassDriven)
		{
			StopNativePawn();
		}
		break;
	case EMAZombieBrainActivity::Feeding:
		NativeFallbackDurationSeconds = FMath::FRandRange(3.f, 6.f);
		if (!Snapshot.bMassDriven)
		{
			StopNativePawn();
		}
		break;
	case EMAZombieBrainActivity::Wandering:
		if (!Snapshot.bMassDriven)
		{
			UWorld* World = Zombie->GetWorld();
			UNavigationSystemV1* NavSys = World ? FNavigationSystem::GetCurrent<UNavigationSystemV1>(World) : nullptr;
			FNavLocation NavLocation;
			if (!NavSys || !NavSys->GetRandomReachablePointInRadius(Zombie->GetActorLocation(), 1500.f, NavLocation))
			{
				ChangeNativeState(EMAZombieBrainActivity::IdleTwitch);
				return;
			}
			NativeFallbackGoal = NavLocation.Location;
			bNativeFallbackHasGoal = true;
			MoveToLocation(NativeFallbackGoal, 60.f);
		}
		break;
	case EMAZombieBrainActivity::Investigating:
		if (!Snapshot.bHasStimulus)
		{
			ChangeNativeState(EMAZombieBrainActivity::LookingAround);
			return;
		}
		NativeFallbackLastGoal = Snapshot.LastStimulusLocation;
		if (!Snapshot.bMassDriven)
		{
			MoveToLocation(NativeFallbackLastGoal, 150.f);
		}
		break;
	case EMAZombieBrainActivity::LookingAround:
		NativeFallbackDurationSeconds = MAZombieAnger::GetSearchLookAroundSeconds(static_cast<uint32>(GetTypeHash(Zombie->GetName())));
		NativeFallbackBaseYawDegrees = Zombie->GetActorRotation().Yaw;
		if (!Snapshot.bMassDriven)
		{
			StopNativePawn();
		}
		break;
	case EMAZombieBrainActivity::Pursuing:
		NativeFallbackGoalCheckSeconds = 0.f;
		NativeFallbackLastGoal = Snapshot.PursuitGoal;
		if (!Snapshot.bMassDriven && Snapshot.bHasPursuitGoal)
		{
			IssueNativePursuitMove();
		}
		break;
	case EMAZombieBrainActivity::BashingDoor:
		if (!Snapshot.BlockingDoor.IsValid())
		{
			ChangeNativeState(EMAZombieBrainActivity::Pursuing);
			return;
		}
		NativeFallbackBashInSeconds = 0.f; // the first blow lands on the first tick
		if (!Snapshot.bMassDriven)
		{
			StopNativePawn();
		}
		break;
	case EMAZombieBrainActivity::Attacking:
		if (!Snapshot.bTargetInAttackRange)
		{
			ChangeNativeState(EMAZombieBrainActivity::Pursuing);
			return;
		}
		NativeFallbackCooldownSeconds = 0.f; // fire on the first tick
		if (!Snapshot.bMassDriven)
		{
			StopNativePawn();
		}
		break;
	default:
		break;
	}
}

void AMAZombieAIController::ExitNativeState()
{
	const EMAZombieBrainActivity OldState = Activity;
	if (OldState == EMAZombieBrainActivity::None)
	{
		return;
	}
	// Same exits as the tree tasks: only the states that walk stop a standalone pawn; Mass pawns are P054's.
	const bool bShouldStop = !Snapshot.bMassDriven
		&& (OldState == EMAZombieBrainActivity::Wandering
			|| OldState == EMAZombieBrainActivity::Investigating
			|| OldState == EMAZombieBrainActivity::Pursuing
			|| OldState == EMAZombieBrainActivity::BashingDoor
			|| OldState == EMAZombieBrainActivity::Attacking);
	if (bShouldStop)
	{
		StopNativePawn();
	}
	Activity = EMAZombieBrainActivity::None;
}

void AMAZombieAIController::ResetNativeFallback(bool bStopPawn)
{
	if (bStopPawn && bNativeFallbackActive && bNativeFallbackWasStandalone)
	{
		StopNativePawn();
	}
	bNativeFallbackActive = false;
	bNativeFallbackWasStandalone = false;
	NativeFallbackElapsedSeconds = 0.f;
	NativeFallbackDurationSeconds = 0.f;
	NativeFallbackCooldownSeconds = 0.f;
	NativeFallbackBashInSeconds = 0.f;
	NativeFallbackGoalCheckSeconds = 0.f;
	NativeFallbackBaseYawDegrees = 0.f;
	NativeFallbackGoal = FVector::ZeroVector;
	NativeFallbackLastGoal = FVector::ZeroVector;
	bNativeFallbackHasGoal = false;
	Activity = EMAZombieBrainActivity::None;
}

void AMAZombieAIController::StopNativePawn()
{
	if (Snapshot.bMassDriven)
	{
		return; // P054 drives a Mass-promoted pawn: never issue a second move/stop
	}
	AMAZombieCharacter* Zombie = GetZombiePawn();
	StopMovement();
	if (Zombie)
	{
		if (UCharacterMovementComponent* Movement = Zombie->GetCharacterMovement())
		{
			Movement->StopMovementImmediately();
		}
	}
}

void AMAZombieAIController::IssueNativePursuitMove()
{
	if (Snapshot.bMassDriven)
	{
		return;
	}
	if (Snapshot.bHasRingSlot)
	{
		MoveToLocation(Snapshot.RingSlotLocation, 30.f);
	}
	else if (AActor* Target = Snapshot.TargetActor.Get())
	{
		MoveToActor(Target, AttackRangeCm * 0.5f);
	}
	else if (Snapshot.bHasPursuitGoal)
	{
		MoveToLocation(Snapshot.PursuitGoal, 30.f);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Doors and facing

AMADoorActor* AMAZombieAIController::FindBlockingClosedDoor(const FVector& GoalCm) const
{
	AMAZombieCharacter* Zombie = GetZombiePawn();
	UWorld* World = GetWorld();
	if (!Zombie || !World)
	{
		return nullptr;
	}
	const FVector PawnLocation = Zombie->GetActorLocation();

	// Candidates: whatever overlaps a sphere round the pawn on the Zombie channel (the door's trigger
	// overlaps it, its leaf box blocks it) -- a handful of actors, then the exact doorway test below.
	TArray<FOverlapResult> Hits;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MAZombieDoorSearch), false, Zombie);
	if (!World->OverlapMultiByChannel(Hits, PawnLocation, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(DoorSearchRadiusCm), Params))
	{
		return nullptr;
	}

	AMADoorActor* Best = nullptr;
	float BestDistCm = TNumericLimits<float>::Max();
	TSet<AMADoorActor*> Seen;
	for (const FOverlapResult& Hit : Hits)
	{
		AMADoorActor* Door = Cast<AMADoorActor>(Hit.GetActor());
		if (!Door || Seen.Contains(Door) || !Door->IsClosed())
		{
			continue;
		}
		Seen.Add(Door);

		// Doorway space (MADoorActor: hinge at the origin, leaf along +X, normal +Y, Z up from the floor):
		// distance from the pawn to the closed leaf's footprint, the door's own ReachedBy test with this
		// brain's reach. The vertical band keeps a door on the floor above or below out of it.
		const FTransform& DoorTransform = Door->GetActorTransform();
		const FVector Local = DoorTransform.InverseTransformPosition(PawnLocation);
		if (Local.Z <= -90.f || Local.Z >= Door->DoorHeight + 90.f)
		{
			continue;
		}
		const float ClampedX = FMath::Clamp(Local.X, 0.f, Door->DoorWidth);
		const float ClampedY = FMath::Clamp(Local.Y, -Door->DoorThickness * 0.5f, Door->DoorThickness * 0.5f);
		const float FlatDistCm = static_cast<float>(FVector2D::Distance(FVector2D(Local.X, Local.Y), FVector2D(ClampedX, ClampedY)));
		if (FlatDistCm > DoorBashReachCm || FlatDistCm >= BestDistCm)
		{
			continue;
		}

		// In the way: the goal is on the other side of the leaf (or in the doorway itself). Same side
		// means the zombie can walk round -- a closed door costs path, it does not bar the way there.
		const FVector GoalLocal = DoorTransform.InverseTransformPosition(GoalCm);
		const bool bOppositeSides = Local.Y * GoalLocal.Y < 0.f;
		const bool bGoalInDoorway = FMath::Abs(GoalLocal.Y) <= Door->DoorThickness;
		if (!bOppositeSides && !bGoalInDoorway)
		{
			continue;
		}

		Best = Door;
		BestDistCm = FlatDistCm;
	}
	return Best;
}

bool AMAZombieAIController::BashDoorNow(AMADoorActor* Door)
{
	AMAZombieCharacter* Zombie = GetZombiePawn();
	if (!Door || !Zombie || !HasAuthority() || !Door->IsClosed())
	{
		return false;
	}
	// The door's own numbers: its ZombieBashDamage, its health, its noise. (The door's trigger also
	// bashes for every zombie in reach -- MADoorActor::Tick -- so a crowd breaks it faster still.)
	return Door->BashDoor(Door->ZombieBashDamage, Zombie);
}

void AMAZombieAIController::FaceToward(const FVector& Point, float TurnDegPerSec, float DeltaTime) const
{
	AMAZombieCharacter* Zombie = GetZombiePawn();
	if (!Zombie || Snapshot.bIsMedium || DeltaTime <= 0.f)
	{
		return; // a Medium pawn's rotation is its entity's (P052 teleports it); P054 turns High/Low ones
	}
	const FVector ToPoint = Point - Zombie->GetActorLocation();
	if (ToPoint.IsNearlyZero())
	{
		return;
	}
	const FRotator Wanted(0.f, ToPoint.Rotation().Yaw, 0.f);
	const FRotator Turned = FMath::RInterpConstantTo(Zombie->GetActorRotation(), Wanted, DeltaTime, FMath::Max(TurnDegPerSec, 1.f));
	Zombie->SetActorRotation(Turned);
}

void AMAZombieAIController::NotifyAttackInRange(AActor* Target)
{
	AMAZombieCharacter* Zombie = GetZombiePawn();
	if (!Zombie || !Target || !HasAuthority())
	{
		return;
	}
	OnTargetInAttackRange.Broadcast(Zombie, Target);
}
