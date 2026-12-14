#include "MAZombieAIController.h"

#include "Components/StateTreeAIComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Mass/EntityHandle.h"
#include "MassEntityManager.h"
#include "MassEntityUtils.h"
#include "MassRequirements.h"
#include "StateTree.h"
#include "UObject/UObjectGlobals.h"
#include "UObject/UObjectIterator.h"
#include "../MAZombieAttributeSet.h"
#include "../MAZombieCharacter.h"
#include "../Mass/MAZombieAngerProcessor.h"
#include "../Mass/MAZombieMassFragments.h"
#include "../Mass/MAZombieMovementProcessor.h"
#include "../Mass/MAZombieRepresentationProcessor.h"
#include "../../World/MADoorActor.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAZombieAI, Log, All);

AMAZombieAIController::AMAZombieAIController()
{
	bWantsPlayerState = false;
	bAttachToPawn = false;

	Brain = CreateDefaultSubobject<UStateTreeAIComponent>(TEXT("ZombieBrain"));

	// P063 authors this asset (tools/unreal/zombies/build_zombie_statetree.py); until it exists the brain
	// simply has no tree to run (null-safe: SetStateTree is skipped, the tasks never tick). Load it quietly:
	// FObjectFinder logged a CDO-constructor error for the missing asset at every start (P242), and with no
	// tree the component's own auto-start validation would log an error per zombie, so auto-start stays off
	// until a tree is actually set (OnPossess, for an asset authored after this class loaded).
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
		// One warning for the whole process, not one per zombie (P242): name the manual step and what runs
		// without the tree -- promoted zombies keep their Mass behaviour (P054 movement, P056 anger/chasing),
		// standalone pawns get no MoveTo, door-bash or attack tasks, and the brain activity stays None.
		static bool bMissingTreeWarned = false;
		if (!bMissingTreeWarned)
		{
			bMissingTreeWarned = true;
			UE_LOG(LogMAZombieAI, Warning, TEXT("%s: no zombie StateTree at /Game/Authored/AI/ST_ZombieBrain -- author it with tools/unreal/zombies/build_zombie_statetree.py (manual editor step, P063). Until then promoted zombies keep Mass behaviour only (P054 movement, P056 anger/chasing); standalone pawns idle without the brain's MoveTo, door-bash and attack tasks."),
				*GetName());
		}
	}
}

void AMAZombieAIController::OnUnPossess()
{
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
	Snapshot.bHasStimulus = !Anger->LastStimulusLocation.IsZero();
	Snapshot.TimeSinceStimulus = Anger->TimeSinceStimulus;
	Snapshot.TargetActor = Anger->TargetActorWeak.Get();

	Snapshot.bMassDriven = true;
	if (UMAZombieRepresentationProcessor* Rep = Representation.Get())
	{
		Snapshot.bIsMedium = Rep->GetLodOf(MassEntity) == EMAZombieLod::Medium;
	}

	// The ring slot P054 solved for this zombie (the fragment exists from its first pass on).
	Snapshot.bHasRingSlot = false;
	if (const FMAZombieSteerFragment* Steer = Manager->GetFragmentDataPtr<FMAZombieSteerFragment>(MassEntity))
	{
		if (Steer->bHasSlot)
		{
			Snapshot.bHasRingSlot = true;
			Snapshot.RingSlotLocation = FVector(Steer->SlotCm);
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
	Snapshot.BlockingDoor = PreviousDoor;

	AMAZombieCharacter* Zombie = GetZombiePawn();
	UWorld* World = GetWorld();
	if (!Zombie || !World || !HasAuthority() || !Zombie->IsActivated() || Zombie->IsDead())
	{
		bChasingByBrain = false;
		return;
	}
	Snapshot.bBrainActive = true;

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
		const float Dist = static_cast<float>(FVector::Dist2D(PawnLocation, Target->GetActorLocation()));
		Snapshot.TargetDistanceCm = Dist;
		Snapshot.bTargetInAttackRange = Dist <= AttackRangeCm;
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

		// Doorway space (MADoorActor: hinge at the origin, leaf along +X, normal +Y): distance from the
		// pawn to the closed leaf's footprint, the door's own ReachedBy test with this brain's reach.
		const FTransform& DoorTransform = Door->GetActorTransform();
		const FVector Local = DoorTransform.InverseTransformPosition(PawnLocation);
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
