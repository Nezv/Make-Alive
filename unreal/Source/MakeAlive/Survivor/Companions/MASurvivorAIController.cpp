#include "Survivor/Companions/MASurvivorAIController.h"

#include "DrawDebugHelpers.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Navigation/PathFollowingComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Game/MAGameState.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "NavigationSystem.h"
#include "Survivor/Condition/MASurvivorStressComponent.h"
#include "Survivor/Companions/MACompanionCombatEvaluator.h"              // P186: the scoring evaluator (also in the header, for the structs)
#include "Combat/MAMeleeCombatComponent.h"               // P186: swing/shove requests, weapon state, shove reach
#include "Components/SkeletalMeshComponent.h"            // P186: the zombie head socket for the aim point
#include "Items/MAInventoryComponent.h"                        // P186: the Bandage-in-pack check
#include "NightGunsComponent.h"                          // P186: the player's own gun path (un-holster, aim, trigger)
#include "Survivor/Condition/MASurvivorSkillsComponent.h"          // P186: Fighting/Shooting stars
#include "City/Interactables/MADoorActor.h"
#include "Zombies/AI/MAZombieAIController.h"             // P186: the frenzied count reads the zombie brain snapshot
#include "Zombies/Crowd/MAZombieMassFragments.h"          // P186: EMAZombieAngerState (the snapshot's anger state)
#include "Zombies/Body/MAZombieCharacter.h"

DEFINE_LOG_CATEGORY_STATIC(LogMACompanion, Log, All);

namespace
{
	// ASurvivorCharacter::SpeedOf's numbers for Run, Sprint and Sneak (P362: Walk is 275, no brain asks for it yet): the brain sets the
	// pawn's speeds directly, and HandlePossessionLost/ApplyGroundSpeed put these back when a player takes over.
	constexpr float WalkSpeedCmS = 500.f;
	constexpr float SprintSpeedCmS = 800.f;
	constexpr float CrouchSpeedCmS = 250.f;
	constexpr float LeaderSprintCmS = 620.f; // leader velocity that reads as running (walk is 500, sprint 800)

	constexpr float SlotMinCm = 280.f;          // formation slot distance from the leader (2.8 m, SPECS 2.7)
	constexpr float SlotMaxCm = 450.f;          // ... to 4.5 m
	constexpr float ArrivalRadiusCm = 70.f;     // close enough to the slot/spot to stand and fidget
	constexpr float CatchUpTeleportCm = 4500.f; // plan: teleport-catch-up only if stuck more than 45 m behind
	constexpr float ThreatScanSeconds = 0.25f;
	constexpr float DoorScanSeconds = 0.5f;
	constexpr float AvoidClearSeconds = 0.75f; // buffer must stay clear this long before resuming the order

	// P281 follow timing and speeds:
	constexpr float MoveRepathSeconds = 0.5f;      // re-issue the move at least this often while away from the slot
	constexpr float LeaderStoppedSpeedCmS = 60.f;  // below this the leader is standing still
	constexpr float SettledFollowCm = 240.f;       // when the leader stops, close in to this radius (within 3 m -> P187 talk 3.2 m)
	constexpr float SettledArrivalRadiusCm = 55.f; // ... parked within 240 + 55 = 295 cm of the leader
	constexpr float RunDistCm = 800.f;             // run when the leader is more than 8 m away (or faster than a walk)
	constexpr float CatchUpSprintCmS = 880.f;      // P362: a tenth over the leader's 800 sprint so a real gap closes; the legs cannot follow much more
	constexpr float CombatLostSightSeconds = 3.0f; // P281: drop combat after 3 s with no line of sight to the target

	// P186 combat constants (engagement geometry and cadences, not balance):
	constexpr float MeleeStopCm = 115.f;          // centre distance a fighter closes to before swinging (blade tip reaches past it)
	constexpr float GunStandoffCm = 500.f;        // a shooter stops this far from its target (no claw range) and fires
	constexpr float CloseCrowdCm = 250.f;         // zombies this close count as a crowd for the shove-over-swing choice
	constexpr float BandageSeconds = 2.f;         // hands busy bandaging before the bleed stops (first guess; no item-use animation exists yet)
	constexpr float StruggleTapSeconds = 0.25f;   // a grappled companion's struggle taps (the component spends stamina per counted tap)
	constexpr float LoudShotWindowSeconds = 8.f;  // companion guns stay licensed this long after the player fires loud
	constexpr float TriggerBurstSeconds = 0.18f;  // one trigger pull's burst, then release (semi guns get one click per pull)

	bool IsZombieFrenzied(const AMAZombieCharacter* Zombie)
	{
		// The zombie brain snapshot's anger state (P059): the one public "frenzied" read for an actor zombie.
		if (!Zombie)
		{
			return false;
		}
		const AMAZombieAIController* ZombieAI = Cast<AMAZombieAIController>(Zombie->GetController());
		return ZombieAI && ZombieAI->GetBrainSnapshot().AngerState == EMAZombieAngerState::Frenzied;
	}

	bool IsZombieTargetable(const AMAZombieCharacter* Zombie)
	{
		// P281: pooled/dormant zombies are not targets: ReturnToPool clears IsActivated and the pool parks
		// the actor hidden with its collision off (P272 guessed a pooled zombie could stay a combat target).
		return Zombie && !Zombie->IsDead() && Zombie->IsActivated() && !Zombie->IsHidden() && Zombie->GetActorEnableCollision();
	}

	int32 GCompanionEnabled = 1;
	float GCompanionSpacingScale = 1.f;
	int32 GCompanionDebug = 0;
	int32 GDebugCompanions = 0;
	FAutoConsoleVariableRef CVarCompanionEnabled(TEXT("MA.Companion.Enabled"), GCompanionEnabled,
		TEXT("1 = companions run their AI (P185, the default); 0 = every companion stands still (the safety switch)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarCompanionSpacing(TEXT("MA.Companion.SpacingScale"), GCompanionSpacingScale,
		TEXT("Scales the formation slot distance (clamped to the 2.8-4.5 m band)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarCompanionDebug(TEXT("MA.Companion.Debug"), GCompanionDebug,
		TEXT("1 = draw each companion's order/state and target spot."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarDebugCompanions(TEXT("MA.Debug.Companions"), GDebugCompanions,
		TEXT("1 = log one MA.Debug.Companions line per companion (twice a second): leader distance, state, target."), ECVF_Cheat);

	float Truthy01(float Value)
	{
		return FMath::Clamp(Value, 0.f, 1.f);
	}
}

AMASurvivorAIController::AMASurvivorAIController()
{
	PrimaryActorTick.bCanEverTick = true; // the C++ brain: no StateTree asset to tick for us (P185)
	bSetControlRotationFromPawnOrientation = false;
	bWantsPlayerState = false;
	bAttachToPawn = false;
	CombatEvaluator = CreateDefaultSubobject<UMACompanionCombatEvaluator>(TEXT("CombatEvaluator")); // P186
}

void AMASurvivorAIController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);

	SurvivorPawn = Cast<ASurvivorCharacter>(InPawn);
	Leader.Reset();
	// P269: a fresh possession (the player taking this pawn, or this controller recycled for a companion)
	// never inherits a stray group's explicit leader, roam pause or far suspension.
	ExplicitLeader.Reset();
	bHasExplicitLeader = false;
	ExplicitFormationRank = 0;
	bRoamPaused = false;
	bBrainSuspended = false;
	EndTalking(); // P187: a fresh possession never inherits a conversation
	TargetSpotCm = InPawn ? InPawn->GetActorLocation() : FVector::ZeroVector;
	if (InPawn)
	{
		HoldSpotCm = InPawn->GetActorLocation(); // a fresh companion holds where it was handed over, until ordered otherwise
	}
	bAtTarget = true;
	bMoveIssued = false;
	bCrouchApplied = SurvivorPawn.IsValid() ? SurvivorPawn->IsCrouched() : false;
	ThreatDistCm = -1.f;
	ThreatClearSinceSeconds = -1.0;
	ThreatZombie.Reset();
	LeaderThreatZombie.Reset();
	LeaderThreatDistCm = -1.f;
	LeaderThreatLocationCm = FVector::ZeroVector;
	NearbyZombieCount = 0;
	FrenziedNearbyCount = 0;
	CloseZombieCount = 0;
	NextThreatScanSeconds = 0.0;
	NextDoorScanSeconds = 0.0;
	// P186: a fresh possession scores combat from scratch (the evaluators' inputs are rebuilt each tick).
	CombatTarget.Reset();
	LastCombatDecision = FMACompanionCombatDecision();
	CombatSightTarget.Reset();
	CombatTargetUnseenSinceSeconds = -1.0;
	NextDebugCompanionsLogSeconds = 0.0;
	BandageStartSeconds = -1.0;
	bBandagedForInjury = false;
	bBleedingLastTick = false;
	bGunTriggerHeld = false;
	bGunAimHeld = false;
	NextTriggerOffSeconds = 0.0;
	NextStruggleTapSeconds = 0.0;
	LastLeaderLoudShotSeconds = -1000.0;
	BindGunEvents();
	bFidgetReady = false;
	ProgressAnchorCm = TargetSpotCm;
	ProgressAnchorSeconds = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	State = EMACompanionBrainState::WaitingForLeader;

	if (ACharacter* Char = Cast<ACharacter>(InPawn))
	{
		Char->bUseControllerRotationYaw = false;
		if (UCharacterMovementComponent* Movement = Char->GetCharacterMovement())
		{
			Movement->bOrientRotationToMovement = true;
			Movement->StopMovementImmediately();
		}
	}
}

void AMASurvivorAIController::OnUnPossess()
{
	if (GetPawn())
	{
		StopMovement();
	}
	// P186: a player is taking this pawn: never leave its gun aiming or its trigger held for them.
	ReleaseGunTrigger();
	UnbindGunEvents();
	// A player is taking this pawn: stand it up and give it the walk speeds back, so nothing of the
	// companion's gait or crouch lingers into the player's hands.
	if (ASurvivorCharacter* Companion = GetSurvivorPawn())
	{
		if (Companion->IsCrouched())
		{
			Companion->UnCrouch();
		}
		if (UCharacterMovementComponent* Movement = Companion->GetCharacterMovement())
		{
			Movement->MaxWalkSpeed = WalkSpeedCmS;
			Movement->MaxWalkSpeedCrouched = CrouchSpeedCmS;
		}
	}
	PassThroughLeader(nullptr);
	SurvivorPawn.Reset();
	Leader.Reset();
	ClearFollowTarget(); // P269: never carry a stray group's explicit leader into the next possession
	EndTalking(); // P187: a player taking this pawn ends any conversation it was in
	bRoamPaused = false;
	bBrainSuspended = false;
	bMoveIssued = false;
	bCrouchApplied = false;
	bAtTarget = false;
	CombatTarget.Reset();
	CombatSightTarget.Reset();
	CombatTargetUnseenSinceSeconds = -1.0;
	Super::OnUnPossess();
}

void AMASurvivorAIController::BeginFollowAfterHandover(ASurvivorCharacter* NewLeader, const FVector& PreservedVelocityCmS)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	if (!Companion || !NewLeader || NewLeader == Companion)
	{
		return;
	}
	ClearFollowTarget(); // P269: a TAB hand-over follows the new held survivor, never a stale stray leader
	EndTalking(); // P187: the hand-over ends any conversation (the new held survivor is the speaker now)
	Order = EMACompanionOrder::FollowLeader;
	Leader = NewLeader;
	State = EMACompanionBrainState::Following;
	bRoamPaused = false;
	bBrainSuspended = false;
	bTalking = false;
	bMoveIssued = false; // the first tick walks to the slot, from the stride it was already in
	CombatTarget.Reset(); // P281: a hand-over starts following at once, never a stale fight
	LastCombatDecision = FMACompanionCombatDecision();
	CombatSightTarget.Reset();
	CombatTargetUnseenSinceSeconds = -1.0;
	BandageStartSeconds = -1.0;
	ThreatDistCm = -1.f;
	ThreatClearSinceSeconds = -1.0;
	ThreatZombie.Reset();
	LeaderThreatZombie.Reset();
	LeaderThreatDistCm = -1.f;
	NearbyZombieCount = 0;
	FrenziedNearbyCount = 0;
	CloseZombieCount = 0;
	NextThreatScanSeconds = 0.0;
	ReleaseGunTrigger();
	PassThroughLeader(NewLeader); // P272/P281: the old player body and the new leader never body-block each other
	TargetSpotCm = ComputeFormationSlot(NewLeader);

	// Mid-stride: HandlePossessionLost stopped the pawn for the hand-over; give its velocity back
	// (horizontal only: the ground guard in the switch already proved it was moving on ground).
	if (UCharacterMovementComponent* Movement = Companion->GetCharacterMovement())
	{
		FVector Velocity = PreservedVelocityCmS;
		Velocity.Z = 0.f;
		if (Velocity.Size2D() > 1.f && Velocity.Size2D() <= SprintSpeedCmS)
		{
			Movement->Velocity = Velocity;
		}
	}
	UE_LOG(LogMACompanion, Display, TEXT("%s: TAB hand-over, following %s mid-stride"), *GetName(), *NewLeader->GetName());
}

void AMASurvivorAIController::SetFollowTarget(ASurvivorCharacter* NewLeader, int32 FormationRankHint)
{
	ExplicitLeader = NewLeader;
	bHasExplicitLeader = NewLeader != nullptr;
	ExplicitFormationRank = NewLeader ? FMath::Max(FormationRankHint, 0) : 0;
	if (!NewLeader)
	{
		return;
	}
	// P269: follow this AI leader (a stray group's leader, never player-held) in FollowLeader. The combat
	// overlay reads the same leader (FindLeader), so a follower also rescues/bandages around its own leader.
	EndTalking(); // P187: a new follow target ends any conversation (group promotion re-points followers here)
	Leader = NewLeader;
	Order = EMACompanionOrder::FollowLeader;
	bRoamPaused = false;
	bMoveIssued = false;
	bAtTarget = false;
	bFidgetReady = false;
	if (State == EMACompanionBrainState::WaitingForLeader)
	{
		State = EMACompanionBrainState::Following;
	}
}

void AMASurvivorAIController::ClearFollowTarget()
{
	ExplicitLeader.Reset();
	bHasExplicitLeader = false;
	ExplicitFormationRank = 0;
}

void AMASurvivorAIController::SetRoamGoal(const FVector& GoalCm)
{
	// P269: the group leader's roam: walk to GoalCm (RoamGoalCm, mirrored into HoldSpotCm so the avoid
	// overlay's home spot is the goal too), pause cleared. The group subsystem advances the goal.
	EndTalking(); // P187: a new roam goal ends any conversation (the NPC subsystem resumes groups here)
	Order = EMACompanionOrder::Roam;
	RoamGoalCm = GoalCm;
	HoldSpotCm = GoalCm;
	bRoamPaused = false;
	bMoveIssued = false;
	bAtTarget = false;
	bFidgetReady = false;
	if (State == EMACompanionBrainState::AvoidingZombie
		|| State == EMACompanionBrainState::Fighting
		|| State == EMACompanionBrainState::Rescuing
		|| State == EMACompanionBrainState::Bandaging)
	{
		State = EMACompanionBrainState::WaitingForLeader; // re-decided next tick, as in SetOrderAtSpot
		BandageStartSeconds = -1.0;
		ReleaseGunTrigger();
	}
}

void AMASurvivorAIController::SetRoamPaused(bool bPaused, const FVector& FacePointCm)
{
	bRoamPaused = bPaused;
	RoamFacePointCm = FacePointCm;
	if (!bPaused)
	{
		bMoveIssued = false; // resume walking to the roam goal at once
	}
}

void AMASurvivorAIController::SetBrainSuspended(bool bSuspended)
{
	if (bBrainSuspended == bSuspended)
	{
		return;
	}
	bBrainSuspended = bSuspended;
	if (bSuspended)
	{
		// P269 far groups: brake and park the gun; the group subsystem owns movement until resumed.
		EndTalking(); // P187: a far group being stepped by its subsystem is not mid-conversation
		if (GetPawn())
		{
			StopMovement();
		}
		ReleaseGunTrigger();
	}
	else
	{
		bMoveIssued = false;          // re-issue the drive to the (possibly teleported) goal
		NextThreatScanSeconds = 0.0;  // rescan zombies from the new place at once
		bFidgetReady = false;
	}
}

void AMASurvivorAIController::BeginTalking(ASurvivorCharacter* SpeakerPawn)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	if (!Companion || !SpeakerPawn || SpeakerPawn == Companion)
	{
		return;
	}
	TalkSpeaker = SpeakerPawn;
	bTalking = true;
	BandageStartSeconds = -1.0; // a bandage in progress is interrupted, like any other order change (P186)
	ReleaseGunTrigger();
	if (Companion->GetCharacterMovement() && Companion->GetCharacterMovement()->Velocity.Size2D() > 10.f)
	{
		StopMovement();
	}
	bMoveIssued = false; // the order re-drives itself when the talk ends
	bFidgetReady = false;
	UE_LOG(LogMACompanion, Display, TEXT("%s: talking to %s (paused, facing them; order %s held)"), *GetName(), *SpeakerPawn->GetName(), *OrderWord(Order));
}

void AMASurvivorAIController::EndTalking()
{
	if (!bTalking && !TalkSpeaker.IsValid())
	{
		return;
	}
	bTalking = false;
	TalkSpeaker.Reset();
	bMoveIssued = false; // resume the order at once on the next tick
	bFidgetReady = false;
}

void AMASurvivorAIController::SetOrder(EMACompanionOrder NewOrder)
{
	SetOrderAtSpot(NewOrder, GetSurvivorPawn() ? GetSurvivorPawn()->GetActorLocation() : FVector::ZeroVector);
}

void AMASurvivorAIController::SetOrderAtSpot(EMACompanionOrder NewOrder, const FVector& SpotCm)
{
	Order = NewOrder;
	EndTalking(); // P187: choosing an order in dialogue ends the talk (the order itself is the reply)
	bRoamPaused = false; // P269: a fresh order never stays roam-paused
	bMoveIssued = false;
	bAtTarget = false;
	bFidgetReady = false;
	if (NewOrder != EMACompanionOrder::FollowLeader)
	{
		HoldSpotCm = SpotCm;
	}
	if (State == EMACompanionBrainState::AvoidingZombie
		|| State == EMACompanionBrainState::Fighting
		|| State == EMACompanionBrainState::Rescuing
		|| State == EMACompanionBrainState::Bandaging)
	{
		// Re-decided next tick; the combat/avoid overlays re-enter on their own if still warranted (P186).
		State = EMACompanionBrainState::WaitingForLeader;
		BandageStartSeconds = -1.0;
		ReleaseGunTrigger();
	}
}

FString AMASurvivorAIController::OrderWord(EMACompanionOrder OrderValue)
{
	switch (OrderValue)
	{
	case EMACompanionOrder::Roam: return TEXT("Roam");
	case EMACompanionOrder::HoldAndGuardSpot: return TEXT("HoldAndGuardSpot");
	case EMACompanionOrder::RestAtSafehouse: return TEXT("RestAtSafehouse");
	case EMACompanionOrder::FollowLeader:
	default: return TEXT("FollowLeader");
	}
}

FString AMASurvivorAIController::StateWord(EMACompanionBrainState StateValue)
{
	switch (StateValue)
	{
	case EMACompanionBrainState::Following: return TEXT("Following");
	case EMACompanionBrainState::Holding: return TEXT("Holding");
	case EMACompanionBrainState::Resting: return TEXT("Resting");
	case EMACompanionBrainState::AvoidingZombie: return TEXT("AvoidingZombie");
	case EMACompanionBrainState::Fighting: return TEXT("Fighting");
	case EMACompanionBrainState::Rescuing: return TEXT("Rescuing");
	case EMACompanionBrainState::Bandaging: return TEXT("Bandaging");
	case EMACompanionBrainState::Roaming: return TEXT("Roaming");
	case EMACompanionBrainState::RoamPaused: return TEXT("RoamPaused");
	case EMACompanionBrainState::Talking: return TEXT("Talking");
	case EMACompanionBrainState::WaitingForLeader:
	default: return TEXT("WaitingForLeader");
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Reads on the pawn

ASurvivorCharacter* AMASurvivorAIController::GetSurvivorPawn() const
{
	if (SurvivorPawn.IsValid())
	{
		return SurvivorPawn.Get();
	}
	return Cast<ASurvivorCharacter>(GetPawn());
}

bool AMASurvivorAIController::IsPawnDead(const ASurvivorCharacter* Companion) const
{
	if (!Companion)
	{
		return true;
	}
	UWorld* World = Companion->GetWorld();
	const AMAGameState* GS = World ? World->GetGameState<AMAGameState>() : nullptr;
	if (GS && GS->IsSurvivorDead(Companion))
	{
		return true;
	}
	const UMASurvivorAttributeSet* Attributes = Companion->GetAttributes();
	return Attributes && Attributes->GetHealth() <= 0.f;
}

ASurvivorCharacter* AMASurvivorAIController::FindLeader() const
{
	ASurvivorCharacter* Me = GetSurvivorPawn();
	if (!Me)
	{
		return nullptr;
	}
	// P269: an explicit AI group leader wins over the player-held survivor, and a dead explicit leader
	// means nobody (a stray follower must never fall through to following the player's survivor unnamed).
	if (bHasExplicitLeader)
	{
		ASurvivorCharacter* Explicit = ExplicitLeader.Get();
		return (Explicit && Explicit != Me && !IsPawnDead(Explicit)) ? Explicit : nullptr;
	}
	auto Usable = [this, Me](ASurvivorCharacter* Candidate) -> bool
	{
		return Candidate && Candidate != Me && Cast<APlayerController>(Candidate->GetController()) != nullptr && !IsPawnDead(Candidate);
	};

	if (ASurvivorCharacter* Cached = Leader.Get())
	{
		if (Usable(Cached))
		{
			return Cached;
		}
	}

	UWorld* World = GetWorld();
	const AMAGameState* GS = World ? World->GetGameState<AMAGameState>() : nullptr;
	if (GS)
	{
		for (const TObjectPtr<ASurvivorCharacter>& Candidate : GS->GetCommunity())
		{
			if (Usable(Candidate.Get()))
			{
				return Candidate.Get();
			}
		}
	}
	if (World)
	{
		for (TActorIterator<ASurvivorCharacter> It(World); It; ++It)
		{
			if (Usable(*It))
			{
				return *It;
			}
		}
	}
	return nullptr;
}

int32 AMASurvivorAIController::FormationRank(const ASurvivorCharacter* LeaderChar) const
{
	// P269: a stray follower's rank is the hint its group gave it (strays are never in the community, so the
	// community walk below would give every follower rank 1 and one shared slot).
	if (bHasExplicitLeader && ExplicitFormationRank > 0)
	{
		return ExplicitFormationRank;
	}
	ASurvivorCharacter* Me = GetSurvivorPawn();
	UWorld* World = GetWorld();
	const AMAGameState* GS = World ? World->GetGameState<AMAGameState>() : nullptr;
	if (!Me || !GS)
	{
		return 1;
	}
	// Rank among the leader's companions, in community order: stable for a given leader, and no two
	// companions share a slot whichever survivor the player currently holds.
	int32 Rank = 1;
	for (const TObjectPtr<ASurvivorCharacter>& Candidate : GS->GetCommunity())
	{
		if (Candidate.Get() == Me)
		{
			return Rank;
		}
		if (Candidate.Get() && Candidate.Get() != LeaderChar)
		{
			++Rank;
		}
	}
	return 1;
}

float AMASurvivorAIController::SpacingScale() const
{
	// P216/P217, a nudge only (SPECS 2.16: no balance): neuroticism 1 (perpetual alarm) stays close,
	// 0 (unflappable) keeps its distance; Cautious stays a touch closer, Hot Temper a touch wider.
	float Neuroticism = 0.5f;
	bool bCautious = false;
	bool bHotTemper = false;
	if (const ASurvivorCharacter* Companion = GetSurvivorPawn())
	{
		if (const UMASurvivorStressComponent* Stress = Companion->GetStressComponent())
		{
			Neuroticism = Stress->GetNeuroticism();
		}
		else if (Companion->GetPersona().bHasPersona)
		{
			Neuroticism = Companion->GetPersona().Neuroticism;
		}
		for (const FName& Trait : Companion->GetProfile().Traits)
		{
			bCautious |= Trait == TEXT("cautious");
			bHotTemper |= Trait == TEXT("hot_temper");
		}
	}
	float Scale = FMath::Lerp(1.12f, 0.82f, Truthy01(Neuroticism));
	if (bCautious)
	{
		Scale *= 0.92f;
	}
	if (bHotTemper)
	{
		Scale *= 1.06f;
	}
	return Scale * FMath::Max(GCompanionSpacingScale, 0.1f);
}

float AMASurvivorAIController::ZombieBufferCm() const
{
	// 3 m (SPECS 2.7's buffer), scaled by caution: anxious backs off earlier, stubborn stands its ground.
	float Neuroticism = 0.5f;
	bool bCautious = false;
	bool bStubborn = false;
	if (const ASurvivorCharacter* Companion = GetSurvivorPawn())
	{
		if (const UMASurvivorStressComponent* Stress = Companion->GetStressComponent())
		{
			Neuroticism = Stress->GetNeuroticism();
		}
		else if (Companion->GetPersona().bHasPersona)
		{
			Neuroticism = Companion->GetPersona().Neuroticism;
		}
		for (const FName& Trait : Companion->GetProfile().Traits)
		{
			bCautious |= Trait == TEXT("cautious");
			bStubborn |= Trait == TEXT("stubborn");
		}
	}
	float Scale = FMath::Lerp(0.85f, 1.3f, Truthy01(Neuroticism));
	if (bCautious)
	{
		Scale *= 1.2f;
	}
	if (bStubborn)
	{
		Scale *= 0.85f;
	}
	return 300.f * Scale;
}

// ---------------------------------------------------------------------------------------------------------------------
// The tick and its states

void AMASurvivorAIController::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!HasAuthority() || DeltaSeconds <= 0.f)
	{
		return; // the brain runs on the server/standalone, like the zombie brain; clients get replicated movement
	}
	if (bBrainSuspended)
	{
		return; // P269: a far stray group: the NPC group subsystem moves this pawn on its 1 Hz timer
	}
	if (GCompanionEnabled == 0)
	{
		if (GetPawn())
		{
			StopMovement();
		}
		return;
	}
	UpdateBrain(DeltaSeconds);
}

void AMASurvivorAIController::UpdateBrain(float DeltaSeconds)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	UWorld* World = GetWorld();
	if (!Companion || !World)
	{
		return;
	}
	const double Now = World->GetTimeSeconds();

	if (IsPawnDead(Companion) || Companion->IsClimbing())
	{
		StopMovement(); // a corpse, or on a fire-escape route the pawn drives itself (no AI climb in P185)
		bMoveIssued = false;
		ReleaseGunTrigger(); // P186
		LogCompanionDebugLine(Companion);
		return;
	}
	if (UMASurvivorGrappleComponent* Grapple = Companion->GetGrapple())
	{
		if (Grapple->IsGrappled())
		{
			StopMovement(); // held by a zombie: stand and struggle (P186: counted taps, authority only here)
			bMoveIssued = false;
			ReleaseGunTrigger();
			if (Now >= NextStruggleTapSeconds)
			{
				NextStruggleTapSeconds = Now + StruggleTapSeconds;
				Grapple->ProcessStruggleTap(); // spends stamina / refuses while Exhausted, inside the component
			}
			LogCompanionDebugLine(Companion);
			return;
		}
	}
	if (const UMASurvivorStressComponent* Stress = Companion->GetStressComponent())
	{
		if (Stress->IsFrozen())
		{
			StopMovement(); // P217 regression at the peak: frozen in place, no fidgets either
			bMoveIssued = false;
			ReleaseGunTrigger(); // P186
			LogCompanionDebugLine(Companion);
			return;
		}
	}

	// P187: mid-conversation the pawn stands and faces the speaker; the order (and every overlay) resumes
	// on EndTalking. The dead/climbing/grappled/frozen early-outs above still win, so a grappled companion
	// keeps struggling through a talk instead of chatting its way into a bite.
	if (bTalking)
	{
		UpdateTalking(DeltaSeconds);
		DrawCompanionDebug(Companion);
		return;
	}

	// The leader first (P186: the threat scan's leader-threat and the evaluator both read it).
	ASurvivorCharacter* LeaderChar = FindLeader();
	if (LeaderChar)
	{
		Leader = LeaderChar;
	}
	RefreshThreatScan(Companion, Now);

	// P186: score the tick. The evaluator decides rescue / bandage / fight / shoot / avoid / none;
	// the order states below run only on None (and during the avoid hysteresis). Denial at the peak
	// refuses to retreat (P217), which the evaluator reads as an input.
	// One bandage attempt per injury: a fresh bleed (or a recovery to full-ish health) re-arms it.
	const UMASurvivorAttributeSet* AttributesNow = Companion->GetAttributes();
	const bool bBleedingNow = AttributesNow && AttributesNow->IsBleeding();
	if ((bBleedingNow && !bBleedingLastTick)
		|| (AttributesNow && AttributesNow->GetHealth() >= UMACompanionCombatEvaluator::BandageHealthShare * FMath::Max(AttributesNow->GetEffectiveMaxHealth(), 1.f) && !bBleedingNow))
	{
		bBandagedForInjury = false;
	}
	bBleedingLastTick = bBleedingNow;

	FMACompanionCombatInputs CombatInputs;
	BuildCombatInputs(Companion, LeaderChar, Now, CombatInputs);
	LastCombatDecision = CombatEvaluator.Get() ? CombatEvaluator->Evaluate(CombatInputs) : FMACompanionCombatDecision();

	// P281: drop a fight whose target has not been in sight for 3 s (an unreachable/occluded zombie,
	// or a target the order states should leave behind), and let the order state run again.
	AActor* DecisionTarget = LastCombatDecision.TargetZombie.Get();
	const bool bTargetedAction = DecisionTarget && LastCombatDecision.Action != EMACompanionCombatAction::None
		&& LastCombatDecision.Action != EMACompanionCombatAction::BandageSelf;
	if (bTargetedAction)
	{
		if (CombatSightTarget.Get() != DecisionTarget)
		{
			CombatSightTarget = DecisionTarget;
			CombatTargetUnseenSinceSeconds = -1.0;
		}
		if (IsTargetInSight(Companion, DecisionTarget))
		{
			CombatTargetUnseenSinceSeconds = -1.0;
		}
		else
		{
			if (CombatTargetUnseenSinceSeconds < 0.0)
			{
				CombatTargetUnseenSinceSeconds = Now;
			}
			else if (Now - CombatTargetUnseenSinceSeconds >= CombatLostSightSeconds)
			{
				// Keep the unseen clock for this actor: every tick the evaluator picks it again it
				// stays dropped, until it is back in sight or the evaluator picks another target.
				LastCombatDecision = FMACompanionCombatDecision();
				LastCombatDecision.Reason = TEXT("LostSight");
			}
		}
	}
	else if (!CombatSightTarget.IsValid())
	{
		CombatTargetUnseenSinceSeconds = -1.0;
	}

	CombatTarget = LastCombatDecision.TargetZombie;
	const EMACompanionCombatAction CombatAction = LastCombatDecision.Action;
	if (CombatAction != EMACompanionCombatAction::BandageSelf)
	{
		BandageStartSeconds = -1.0; // interrupted (or never started): the next bandage starts its clock fresh
	}
	const bool bShootingThisTick = CombatAction == EMACompanionCombatAction::Shoot
		|| (CombatAction == EMACompanionCombatAction::Rescue && LastCombatDecision.bShootTarget);
	if (!bShootingThisTick)
	{
		ReleaseGunTrigger();
	}
	// Injured with nothing to bandage with: say so (throttled) and carry on; no item system is built here.
	if (CombatInputs.bIsBleeding && !CombatInputs.bHasBandageItem && Now >= NextWouldBandageLogSeconds)
	{
		NextWouldBandageLogSeconds = Now + 15.0;
		UE_LOG(LogMACompanion, Display, TEXT("%s: bleeding but no Bandage in the pack: would bandage, skipping (no consumable item-use yet)"), *GetName());
	}

	switch (CombatAction)
	{
	case EMACompanionCombatAction::Rescue:
		State = EMACompanionBrainState::Rescuing;
		UpdateRescuing(DeltaSeconds);
		DrawCompanionDebug(Companion);
		return;
	case EMACompanionCombatAction::BandageSelf:
		State = EMACompanionBrainState::Bandaging;
		UpdateBandaging(DeltaSeconds);
		DrawCompanionDebug(Companion);
		return;
	case EMACompanionCombatAction::FightMelee:
	case EMACompanionCombatAction::Shoot:
		State = EMACompanionBrainState::Fighting;
		UpdateFighting(DeltaSeconds);
		DrawCompanionDebug(Companion);
		return;
	case EMACompanionCombatAction::Avoid:
	case EMACompanionCombatAction::None:
	default:
		break;
	}

	// The avoid overlay (P185's hysteresis, now fed by the evaluator's Avoid instead of the raw
	// buffer test). Denial at the peak refuses to retreat (P217).
	const UMASurvivorStressComponent* Stress = Companion->GetStressComponent();
	const bool bRefusesRetreat = Stress && Stress->IsRefusesRetreat();
	const float BufferCm = ZombieBufferCm();
	const bool bThreatNow = CombatAction == EMACompanionCombatAction::Avoid && !bRefusesRetreat;
	if (bThreatNow)
	{
		ThreatClearSinceSeconds = -1.0;
	}
	else if (State == EMACompanionBrainState::AvoidingZombie)
	{
		const bool bStillClose = !bRefusesRetreat && ThreatDistCm >= 0.f && ThreatDistCm < BufferCm + 100.f;
		if (bStillClose)
		{
			ThreatClearSinceSeconds = -1.0;
		}
		else
		{
			if (ThreatClearSinceSeconds < 0.0)
			{
				ThreatClearSinceSeconds = Now;
			}
			if (Now - ThreatClearSinceSeconds < AvoidClearSeconds)
			{
				UpdateAvoidingZombie(DeltaSeconds); // ride out the hysteresis at the backing-off target
				DrawCompanionDebug(Companion);
				return;
			}
			ThreatClearSinceSeconds = -1.0;
		}
	}
	if (bThreatNow)
	{
		State = EMACompanionBrainState::AvoidingZombie;
		UpdateAvoidingZombie(DeltaSeconds);
		DrawCompanionDebug(Companion);
		return;
	}

	switch (Order)
	{
	case EMACompanionOrder::HoldAndGuardSpot:
		State = EMACompanionBrainState::Holding;
		UpdateHolding(DeltaSeconds);
		break;
	case EMACompanionOrder::RestAtSafehouse:
		State = EMACompanionBrainState::Resting;
		UpdateResting(DeltaSeconds);
		break;
	case EMACompanionOrder::Roam:
		UpdateRoaming(DeltaSeconds); // P269: sets Roaming/RoamPaused itself
		break;
	case EMACompanionOrder::FollowLeader:
	default:
		UpdateFollowing(DeltaSeconds);
		break;
	}
	DrawCompanionDebug(Companion);
}

void AMASurvivorAIController::UpdateFollowing(float DeltaSeconds)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	ASurvivorCharacter* LeaderChar = FindLeader();
	Leader = LeaderChar;
	if (!Companion || !LeaderChar)
	{
		State = EMACompanionBrainState::WaitingForLeader;
		UpdateWaitingForLeader(DeltaSeconds);
		return;
	}
	State = EMACompanionBrainState::Following;

	PassThroughLeader(LeaderChar); // P272: never body-block the leader (the check's stairs, 12-14)

	const FVector PawnLocation = Companion->GetActorLocation();
	const FVector LeaderLocation = LeaderChar->GetActorLocation();
	const float DistToLeaderCm = static_cast<float>(FVector::Dist2D(PawnLocation, LeaderLocation));
	const UCharacterMovementComponent* LeaderMovement = LeaderChar->GetCharacterMovement();
	const float LeaderSpeedCmS = LeaderMovement ? LeaderMovement->Velocity.Size2D() : 0.f;
	const bool bLeaderMoving = LeaderSpeedCmS > LeaderStoppedSpeedCmS;

	// P281: in formation while moving (2.8-4.5 m); when the leader stands still, close in to ~2.4 m
	// so T / right-click talk (3.2 m) reaches and the companions stay in sight beside the leader.
	FVector SlotCm = ComputeFormationSlot(LeaderChar);
	if (!bLeaderMoving)
	{
		FVector OffsetCm = SlotCm - LeaderLocation;
		OffsetCm.Z = 0.f;
		const float OffsetLenCm = OffsetCm.Size();
		if (OffsetLenCm > SettledFollowCm)
		{
			SlotCm = LeaderLocation + OffsetCm * (SettledFollowCm / OffsetLenCm);
			SlotCm.Z = LeaderLocation.Z;
		}
	}
	TargetSpotCm = SlotCm;

	// Mirror the leader: crouch when they crouch, run when they run.
	const bool bLeaderCrouched = LeaderChar->IsCrouched();
	SetCrouchDesired(Companion, bLeaderCrouched);

	const float DistToSlotCm = static_cast<float>(FVector::Dist2D(PawnLocation, SlotCm));
	const float ArrivalCm = bLeaderMoving ? ArrivalRadiusCm : SettledArrivalRadiusCm;
	bAtTarget = DistToSlotCm <= ArrivalCm;

	float StandSpeed = WalkSpeedCmS;
	if (!bLeaderCrouched)
	{
		const bool bLeaderRunning = LeaderSpeedCmS > LeaderSprintCmS;
		const bool bFarBehind = DistToLeaderCm > RunDistCm || DistToSlotCm > RunDistCm;
		if (bFarBehind)
		{
			StandSpeed = CatchUpSprintCmS; // more than 8 m back: run harder than the leader so the gap closes
		}
		else if (bLeaderRunning)
		{
			StandSpeed = SprintSpeedCmS; // running with them
		}
	}
	ApplyDesiredSpeed(Companion, StandSpeed, bLeaderCrouched);

	if (bAtTarget)
	{
		IdleAtSpot(DeltaSeconds, false);
		return;
	}
	FVector GoalCm = SlotCm;
	FVector ProjectedCm;
	if (ProjectToNavigation(SlotCm, ProjectedCm))
	{
		GoalCm = ProjectedCm;
	}
	DriveTo(GoalCm, ArrivalCm);
	TryCatchUpTeleport(Companion, SlotCm);
}

void AMASurvivorAIController::PassThroughLeader(ASurvivorCharacter* NewLeader)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	ASurvivorCharacter* Old = PassLeader.Get();
	if (Old == NewLeader)
	{
		return;
	}
	if (Old && Companion)
	{
		Old->MoveIgnoreActorRemove(Companion);
		Companion->MoveIgnoreActorRemove(Old);
	}
	if (NewLeader && Companion && NewLeader != Companion)
	{
		NewLeader->MoveIgnoreActorAdd(Companion);
		Companion->MoveIgnoreActorAdd(NewLeader);
		PassLeader = NewLeader;
	}
	else
	{
		PassLeader.Reset();
	}
}

void AMASurvivorAIController::UpdateHolding(float DeltaSeconds)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	if (!Companion)
	{
		return;
	}
	TargetSpotCm = HoldSpotCm;

	// A guard crouches on a closing threat, and stands otherwise (the leader is elsewhere by definition).
	const bool bThreatNear = ThreatDistCm >= 0.f && ThreatDistCm < 600.f;
	SetCrouchDesired(Companion, bThreatNear);

	const float DistCm = static_cast<float>(FVector::Dist2D(Companion->GetActorLocation(), HoldSpotCm));
	bAtTarget = DistCm <= ArrivalRadiusCm;
	ApplyDesiredSpeed(Companion, DistCm > 700.f ? SprintSpeedCmS : WalkSpeedCmS, bThreatNear);

	if (bAtTarget)
	{
		IdleAtSpot(DeltaSeconds, true);
		return;
	}
	DriveTo(HoldSpotCm, ArrivalRadiusCm);
}

void AMASurvivorAIController::UpdateResting(float DeltaSeconds)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	if (!Companion)
	{
		return;
	}
	TargetSpotCm = HoldSpotCm;
	SetCrouchDesired(Companion, false);

	const float DistCm = static_cast<float>(FVector::Dist2D(Companion->GetActorLocation(), HoldSpotCm));
	bAtTarget = DistCm <= ArrivalRadiusCm;
	ApplyDesiredSpeed(Companion, WalkSpeedCmS, false);

	if (!bAtTarget)
	{
		DriveTo(HoldSpotCm, ArrivalRadiusCm);
		return;
	}
	IdleAtSpot(DeltaSeconds, false);
	// No safehouse volume exists yet (P117): RestAtSafehouse from here is the ordered rest itself,
	// healing Trauma/Fatigue at its rates while arrived (the attributes gate their own authority).
	if (UMASurvivorAttributeSet* Attributes = Companion->GetAttributes())
	{
		Attributes->RestAtSafehouse(DeltaSeconds);
	}
}

void AMASurvivorAIController::UpdateRoaming(float DeltaSeconds)
{
	// P269: the stray group leader's own travel. The NPC group subsystem owns the goal (POI to POI, search,
	// rest, pauses); this state only walks there (doors, speeds and the combat overlays are the shared ones)
	// or stands facing the pause point while the subsystem holds the group for the player/another group.
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	if (!Companion)
	{
		return;
	}
	if (bRoamPaused)
	{
		State = EMACompanionBrainState::RoamPaused;
		TargetSpotCm = Companion->GetActorLocation();
		bAtTarget = true;
		SetCrouchDesired(Companion, false);
		ApplyDesiredSpeed(Companion, WalkSpeedCmS, false);
		if (Companion->GetCharacterMovement() && Companion->GetCharacterMovement()->Velocity.Size2D() > 10.f)
		{
			StopMovement();
			bMoveIssued = false;
		}
		FacePoint(Companion, RoamFacePointCm, DeltaSeconds); // eyes on whoever the group is holding for
		return;
	}
	State = EMACompanionBrainState::Roaming;
	TargetSpotCm = RoamGoalCm;
	SetCrouchDesired(Companion, false);

	const float DistCm = static_cast<float>(FVector::Dist2D(Companion->GetActorLocation(), RoamGoalCm));
	bAtTarget = DistCm <= ArrivalRadiusCm;
	ApplyDesiredSpeed(Companion, DistCm > 700.f ? SprintSpeedCmS : WalkSpeedCmS, false);
	if (bAtTarget)
	{
		IdleAtSpot(DeltaSeconds, false); // arrived: the subsystem searches/rests from here, then names the next goal
		return;
	}
	FVector GoalCm = RoamGoalCm;
	FVector ProjectedCm;
	if (ProjectToNavigation(RoamGoalCm, ProjectedCm))
	{
		GoalCm = ProjectedCm;
	}
	DriveTo(GoalCm, ArrivalRadiusCm);
}

void AMASurvivorAIController::UpdateAvoidingZombie(float DeltaSeconds)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	if (!Companion)
	{
		return;
	}
	State = EMACompanionBrainState::AvoidingZombie;
	const FVector PawnLocation = Companion->GetActorLocation();
	const float BufferCm = ZombieBufferCm();

	// Back off toward the leader's slot when following; otherwise directly away from the threat.
	// Both candidates are nav-projected and the new spot is whichever lands farther from the zombie.
	FVector AwayCm = PawnLocation - ThreatLocationCm;
	AwayCm.Z = 0.f;
	if (AwayCm.IsNearlyZero())
	{
		AwayCm = -Companion->GetActorForwardVector();
		AwayCm.Z = 0.f;
	}
	AwayCm = AwayCm.GetSafeNormal();

	FVector AwaySpotCm = PawnLocation + AwayCm * FMath::Min(BufferCm - FMath::Max(ThreatDistCm, 0.f) + 180.f, 400.f);
	// P269: a roaming leader backs toward its roam goal, not a stale guard spot (SetRoamGoal mirrors both).
	FVector HomeSpotCm = Order == EMACompanionOrder::Roam ? RoamGoalCm : HoldSpotCm;
	if (Order == EMACompanionOrder::FollowLeader)
	{
		if (ASurvivorCharacter* LeaderChar = FindLeader())
		{
			Leader = LeaderChar;
			HomeSpotCm = ComputeFormationSlot(LeaderChar);
		}
		else
		{
			HomeSpotCm = PawnLocation;
		}
	}
	FVector ProjectedCm;
	if (ProjectToNavigation(AwaySpotCm, ProjectedCm))
	{
		AwaySpotCm = ProjectedCm;
	}
	if (ProjectToNavigation(HomeSpotCm, ProjectedCm))
	{
		HomeSpotCm = ProjectedCm;
	}
	const float AwayThreatCm = static_cast<float>(FVector::Dist2D(AwaySpotCm, ThreatLocationCm));
	const float HomeThreatCm = static_cast<float>(FVector::Dist2D(HomeSpotCm, ThreatLocationCm));
	TargetSpotCm = HomeThreatCm >= AwayThreatCm ? HomeSpotCm : AwaySpotCm;

	// Keep the leader's crouch while backing in formation; run only when it is right on top of us.
	const bool bLeaderCrouched = Order == EMACompanionOrder::FollowLeader && Leader.IsValid() && Leader->IsCrouched();
	SetCrouchDesired(Companion, bLeaderCrouched);
	const bool bClose = ThreatDistCm >= 0.f && ThreatDistCm < BufferCm * 0.6f;
	ApplyDesiredSpeed(Companion, bClose && !bLeaderCrouched ? SprintSpeedCmS : WalkSpeedCmS, bLeaderCrouched);

	bAtTarget = static_cast<float>(FVector::Dist2D(PawnLocation, TargetSpotCm)) <= 50.f;
	if (!bAtTarget)
	{
		DriveTo(TargetSpotCm, 50.f);
	}
	else
	{
		IdleAtSpot(DeltaSeconds, false);
	}
}

void AMASurvivorAIController::UpdateTalking(float DeltaSeconds)
{
	// P187: stand where the conversation found this pawn and face the speaker (the live pawn location, so
	// turning to them works even at point-blank). Speaker gone or dead: the talk is over, the order resumes.
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	if (!Companion)
	{
		EndTalking();
		return;
	}
	ASurvivorCharacter* Speaker = TalkSpeaker.Get();
	if (!Speaker || Speaker == Companion || IsPawnDead(Speaker))
	{
		EndTalking();
		if (Companion->GetCharacterMovement() && Companion->GetCharacterMovement()->Velocity.Size2D() > 10.f)
		{
			StopMovement();
		}
		return;
	}
	State = EMACompanionBrainState::Talking;
	TargetSpotCm = Companion->GetActorLocation();
	bAtTarget = true;
	ReleaseGunTrigger();
	SetCrouchDesired(Companion, false); // standing to talk, face to face
	ApplyDesiredSpeed(Companion, WalkSpeedCmS, false);
	if (Companion->GetCharacterMovement() && Companion->GetCharacterMovement()->Velocity.Size2D() > 10.f)
	{
		StopMovement();
		bMoveIssued = false;
	}
	FacePoint(Companion, Speaker->GetActorLocation(), DeltaSeconds);
}

void AMASurvivorAIController::UpdateWaitingForLeader(float DeltaSeconds)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	if (!Companion)
	{
		return;
	}
	TargetSpotCm = Companion->GetActorLocation();
	bAtTarget = true;
	SetCrouchDesired(Companion, false);
	ApplyDesiredSpeed(Companion, WalkSpeedCmS, false);
	IdleAtSpot(DeltaSeconds, false);
}

// ---------------------------------------------------------------------------------------------------------------------
// P186 combat states: Fighting, Rescuing, Bandaging (the evaluator's call, executed here)

void AMASurvivorAIController::UpdateFighting(float DeltaSeconds)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	AMAZombieCharacter* Target = Cast<AMAZombieCharacter>(LastCombatDecision.TargetZombie.Get());
	if (!Companion || !IsZombieTargetable(Target))
	{
		if (Companion)
		{
			StopMovement(); // the target died/went: next tick's evaluation re-decides
			bMoveIssued = false;
		}
		return;
	}
	TargetSpotCm = Target->GetActorLocation();
	bAtTarget = static_cast<float>(FVector::Dist2D(Companion->GetActorLocation(), TargetSpotCm)) <= MeleeStopCm;

	// Shoot only when the evaluator licensed it (suppressed / leader fired loud / frenzied swarm);
	// TryShootTarget falls back to melee when the shot can't be taken (no gun component, no line).
	if (LastCombatDecision.Action == EMACompanionCombatAction::Shoot)
	{
		if (TryShootTarget(Companion, Target, AimPointOnZombie(Target, LastCombatDecision.AimHeadFraction), DeltaSeconds))
		{
			return;
		}
	}
	EngageMeleeTarget(Companion, Target, DeltaSeconds, false);
}

void AMASurvivorAIController::UpdateRescuing(float DeltaSeconds)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	AMAZombieCharacter* Grappler = Cast<AMAZombieCharacter>(LastCombatDecision.TargetZombie.Get());
	if (!Companion || !IsZombieTargetable(Grappler))
	{
		if (Companion)
		{
			StopMovement(); // the hold ended (or the grappler died): next tick resumes the order
			bMoveIssued = false;
		}
		return;
	}
	TargetSpotCm = Grappler->GetActorLocation();
	bAtTarget = static_cast<float>(FVector::Dist2D(Companion->GetActorLocation(), TargetSpotCm)) <= MeleeStopCm;

	// A suppressed gun shoots the grappler off from range; anything louder keeps the noise rules and
	// the rescue closes in instead (any melee hit on the grappler breaks the hold, zombie-side).
	if (LastCombatDecision.bShootTarget
		&& TryShootTarget(Companion, Grappler, AimPointOnZombie(Grappler, LastCombatDecision.AimHeadFraction), DeltaSeconds))
	{
		return;
	}
	EngageMeleeTarget(Companion, Grappler, DeltaSeconds, true);
}

void AMASurvivorAIController::UpdateBandaging(float DeltaSeconds)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	UWorld* World = GetWorld();
	if (!Companion || !World)
	{
		return;
	}
	TargetSpotCm = Companion->GetActorLocation();
	bAtTarget = true;
	SetCrouchDesired(Companion, false); // standing, hands busy (no bandage animation exists yet)
	ApplyDesiredSpeed(Companion, WalkSpeedCmS, false);
	IdleAtSpot(DeltaSeconds, false); // brakes, and already looks at a threat instead of freezing

	const double Now = World->GetTimeSeconds();
	if (BandageStartSeconds < 0.0)
	{
		BandageStartSeconds = Now;
		const UMASurvivorAttributeSet* Attributes = Companion->GetAttributes();
		UE_LOG(LogMACompanion, Display, TEXT("%s: bandaging (bleeding=%d health=%.0f%%)"),
			*GetName(), Attributes && Attributes->IsBleeding() ? 1 : 0,
			Attributes ? 100.f * Attributes->GetHealth() / FMath::Max(Attributes->GetEffectiveMaxHealth(), 1.f) : 0.f);
	}
	if (ThreatDistCm >= 0.f)
	{
		FacePoint(Companion, ThreatLocationCm, DeltaSeconds); // hands busy, eyes on the threat
	}
	if (Now - BandageStartSeconds >= BandageSeconds)
	{
		// Bandage() stops the bleeding on the attribute set. The pack stack is not spent: the
		// inventory has no remove API yet (P111), so consumption waits for that (see the report).
		if (UMASurvivorAttributeSet* Attributes = Companion->GetAttributes())
		{
			Attributes->Bandage();
		}
		bBandagedForInjury = true; // one attempt per injury (cleared on recovery / a fresh bleed)
		BandageStartSeconds = -1.0;
		UE_LOG(LogMACompanion, Display, TEXT("%s: bandaged (bleeding stopped; pack Bandage not spent: no inventory remove API yet)"), *GetName());
	}
}

void AMASurvivorAIController::EngageMeleeTarget(ASurvivorCharacter* Companion, AActor* TargetZombie, float DeltaSeconds, bool bRescue)
{
	if (!Companion || !TargetZombie)
	{
		return;
	}
	const FVector PawnLocationCm = Companion->GetActorLocation();
	const FVector TargetLocationCm = TargetZombie->GetActorLocation();
	TargetSpotCm = TargetLocationCm;
	const float DistCm = static_cast<float>(FVector::Dist2D(PawnLocationCm, TargetLocationCm));

	SetCrouchDesired(Companion, false); // a fight is stood up (the leader's crouch resumes on the order states)
	const bool bSprint = bRescue || DistCm > 350.f; // rescue is the 1.8 s grapple window: always flat out
	ApplyDesiredSpeed(Companion, bSprint ? SprintSpeedCmS : WalkSpeedCmS, false);

	if (DistCm > MeleeStopCm)
	{
		// Close to a point MeleeStopCm short of the target, on the companion's own side of it.
		FVector ToTargetCm = TargetLocationCm - PawnLocationCm;
		ToTargetCm.Z = 0.f;
		FVector GoalCm = TargetLocationCm - ToTargetCm.GetSafeNormal() * MeleeStopCm;
		FVector ProjectedCm;
		if (ProjectToNavigation(GoalCm, ProjectedCm))
		{
			GoalCm = ProjectedCm;
		}
		DriveTo(GoalCm, 60.f);
		bAtTarget = false;
		return;
	}
	bAtTarget = true;

	// In range: brake, face the target (the swing arc and the shove cone both read the pawn's
	// forward), and attack. The melee component gates stamina, combo and cooldowns itself; calling
	// only when it is not busy keeps a finished swing chaining into the next.
	if (Companion->GetCharacterMovement() && Companion->GetCharacterMovement()->Velocity.Size2D() > 10.f)
	{
		StopMovement();
		bMoveIssued = false;
	}
	FacePoint(Companion, TargetLocationCm, DeltaSeconds);

	UMAMeleeCombatComponent* Melee = Companion->GetMelee();
	if (!Melee || Melee->IsBusy())
	{
		return;
	}
	const bool bHasWeapon = Melee->GetEquippedWeapon() != nullptr;
	const bool bCrowd = CloseZombieCount >= 2 && DistCm <= Melee->ShoveReachCm;
	if (bRescue && DistCm <= Melee->ShoveReachCm)
	{
		Melee->RequestShove(); // first: poise on the grappler (a knockdown/hit breaks the hold)
	}
	else if (bHasWeapon && !Melee->IsWeaponBroken() && !bCrowd)
	{
		Melee->RequestLightAttack();
	}
	else if (DistCm <= Melee->ShoveReachCm)
	{
		Melee->RequestShove(); // bare hands, a broken weapon, or a crowd: the shove needs no weapon
	}
	else if (bHasWeapon)
	{
		Melee->RequestLightAttack(); // broken weapon in reach of the blade but past shove reach
	}
}

bool AMASurvivorAIController::TryShootTarget(ASurvivorCharacter* Companion, AActor* TargetZombie, const FVector& AimPointCm, float DeltaSeconds)
{
	if (!Companion || !TargetZombie)
	{
		return false;
	}
	UNightGunsComponent* Guns = Companion->FindComponentByClass<UNightGunsComponent>();
	if (!Guns)
	{
		// The player's fire path needs the pawn's NightGuns component, which the plugin creates only
		// on the local player's pawn (its Tick also gates on local control). An AI pawn has none, so
		// there is no honest shot to take through it; the melee fallback in the caller covers it.
		if (const UWorld* World = GetWorld())
		{
			const double Now = World->GetTimeSeconds();
			if (Now >= NextWouldShootLogSeconds)
			{
				NextWouldShootLogSeconds = Now + 15.0;
				UE_LOG(LogMACompanion, Display, TEXT("%s: would shoot %s (%s) but the pawn has no NightGuns component (local-player plugin component; AI firing needs a plugin change): melee instead"),
					*GetName(), *TargetZombie->GetName(), *LastCombatDecision.Reason.ToString());
			}
		}
		return false;
	}

	const FVector PawnLocationCm = Companion->GetActorLocation();
	const float DistCm = static_cast<float>(FVector::Dist(PawnLocationCm, AimPointCm));

	// The same one-held-weapon rule as the player: gun out, melee away (guns component side), and
	// the Shooting multipliers pushed the same way the pawn pushes them for itself (W004/W007).
	Guns->SetHolstered(false);
	if (const UMASurvivorSkillsComponent* Skills = Companion->GetSkills())
	{
		const FMASurvivorTraitModifiers& TraitMods = Companion->GetTraitModifiers();
		Guns->SetSkillMultipliers(
			Skills->GetRecoilMultiplier() * TraitMods.RecoilMultiplier,
			Skills->GetReloadTimeMultiplier() * TraitMods.ReloadTimeMultiplier,
			Skills->GetScopeSwayMultiplier() * TraitMods.ScopeSwayMultiplier
				* (Companion->GetStressComponent() ? Companion->GetStressComponent()->GetAimSwayMultiplier() : 1.f));
	}
	Guns->SetAim(true);
	bGunAimHeld = true;

	// Face the aim point with the pawn and the control rotation (the plugin fires the pawn's camera
	// forward; on an AI pawn both follow the facing set here).
	FacePoint(Companion, AimPointCm, DeltaSeconds);
	SetControlRotation((AimPointCm - PawnLocationCm).Rotation());

	if (DistCm > GunStandoffCm)
	{
		// Walk to gun standoff on the companion's side of the target; opening fire waits for range.
		FVector ToTargetCm = TargetZombie->GetActorLocation() - PawnLocationCm;
		ToTargetCm.Z = 0.f;
		FVector GoalCm = TargetZombie->GetActorLocation() - ToTargetCm.GetSafeNormal() * GunStandoffCm;
		FVector ProjectedCm;
		if (ProjectToNavigation(GoalCm, ProjectedCm))
		{
			GoalCm = ProjectedCm;
		}
		ApplyDesiredSpeed(Companion, DistCm > 800.f ? SprintSpeedCmS : WalkSpeedCmS, false);
		DriveTo(GoalCm, 80.f);
		return true;
	}

	// In range: hold still, and fire only down a clear line (the same Visibility trace the gun's own
	// shot uses, eye to aim point; blocked is a wall between us and the zombie, not the zombie).
	if (Companion->GetCharacterMovement() && Companion->GetCharacterMovement()->Velocity.Size2D() > 10.f)
	{
		StopMovement();
		bMoveIssued = false;
	}
	if (UWorld* World = GetWorld())
	{
		const FVector EyeCm = PawnLocationCm + FVector(0.f, 0.f, 150.f);
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(MACompanionShotLine), false, Companion);
		const bool bBlocked = World->LineTraceSingleByChannel(Hit, EyeCm, AimPointCm, ECC_Visibility, Params)
			&& Hit.GetActor() != TargetZombie && Hit.Distance < DistCm - 40.f;
		if (bBlocked)
		{
			ReleaseGunTrigger(); // no shot down a wall; the zombie closing may clear the line
			return true;
		}
	}

	if (Guns->RoundsInGun() <= 0)
	{
		ReleaseGunTrigger(); // dry: reload through the same path, then the evaluator re-decides on rounds
		if (!Guns->IsReloading())
		{
			Guns->Reload();
		}
		return true;
	}

	// Trigger bursts: held for TriggerBurstSeconds (auto fire rides its own rate in the plugin),
	// released for a tick so semi guns get a fresh click edge per pull.
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	if (!bGunTriggerHeld)
	{
		Guns->SetTrigger(true);
		bGunTriggerHeld = true;
		NextTriggerOffSeconds = Now + TriggerBurstSeconds;
	}
	else if (Now >= NextTriggerOffSeconds)
	{
		Guns->SetTrigger(false);
		bGunTriggerHeld = false;
	}
	return true;
}

void AMASurvivorAIController::ReleaseGunTrigger()
{
	if (!bGunTriggerHeld && !bGunAimHeld)
	{
		return;
	}
	bGunTriggerHeld = false;
	bGunAimHeld = false;
	if (ASurvivorCharacter* Companion = GetSurvivorPawn())
	{
		if (UNightGunsComponent* Guns = Companion->FindComponentByClass<UNightGunsComponent>())
		{
			Guns->SetTrigger(false);
			Guns->SetAim(false);
		}
	}
}

void AMASurvivorAIController::FacePoint(ASurvivorCharacter* Companion, const FVector& PointCm, float DeltaSeconds, float TurnDegreesPerSecond)
{
	if (!Companion)
	{
		return;
	}
	FaceYaw((PointCm - Companion->GetActorLocation()).Rotation().Yaw, DeltaSeconds, TurnDegreesPerSecond);
}

FVector AMASurvivorAIController::AimPointOnZombie(AActor* ZombieActor, float HeadFraction) const
{
	const FVector LocationCm = ZombieActor ? ZombieActor->GetActorLocation() : FVector::ZeroVector;
	FVector HeadCm = LocationCm + FVector(0.f, 0.f, 150.f);
	if (const AMAZombieCharacter* Zombie = Cast<AMAZombieCharacter>(ZombieActor))
	{
		if (const USkeletalMeshComponent* Mesh = Zombie->GetMesh())
		{
			if (Mesh->DoesSocketExist(TEXT("head")))
			{
				HeadCm = Mesh->GetSocketLocation(TEXT("head"));
			}
			else if (Zombie->IsCrawler())
			{
				HeadCm = LocationCm + FVector(0.f, 0.f, 70.f); // a crawler's head is at floor height
			}
		}
	}
	const AMAZombieCharacter* ZombiePawn = Cast<AMAZombieCharacter>(ZombieActor);
	const FVector ChestCm = LocationCm + FVector(0.f, 0.f, ZombiePawn && ZombiePawn->IsCrawler() ? 30.f : 110.f);
	return FMath::Lerp(ChestCm, HeadCm, FMath::Clamp(HeadFraction, 0.f, 1.f));
}

void AMASurvivorAIController::BindGunEvents()
{
	UWorld* World = GetWorld();
	UNightGunEvents* Events = World ? World->GetSubsystem<UNightGunEvents>() : nullptr;
	if (Events && BoundGunEvents.Get() != Events)
	{
		UnbindGunEvents();
		Events->OnGunEvent.AddDynamic(this, &AMASurvivorAIController::HandleGunShotEvent);
		BoundGunEvents = Events;
		bGunEventsBound = true;
	}
}

void AMASurvivorAIController::UnbindGunEvents()
{
	if (bGunEventsBound)
	{
		if (UNightGunEvents* Events = BoundGunEvents.Get())
		{
			Events->OnGunEvent.RemoveDynamic(this, &AMASurvivorAIController::HandleGunShotEvent);
		}
		BoundGunEvents.Reset();
		bGunEventsBound = false;
	}
}

void AMASurvivorAIController::HandleGunShotEvent(const FNightGunEvent& Event)
{
	if (Event.Type != ENightGunEvent::Shot || Event.bSuppressed)
	{
		return; // only a loud shot licenses companion guns (the suppressed shot is its own gate)
	}
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	AActor* Shooter = Event.Shooter.Get();
	if (!Companion || !Shooter || Shooter == Companion)
	{
		return;
	}
	// The player firing: a player-held survivor pawn (the shooter actor is the pawn that fired).
	const APawn* ShooterPawn = Cast<APawn>(Shooter);
	if (ShooterPawn && Cast<APlayerController>(ShooterPawn->GetController()) != nullptr)
	{
		if (const UWorld* World = GetWorld())
		{
			LastLeaderLoudShotSeconds = World->GetTimeSeconds();
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Movement primitives

void AMASurvivorAIController::DriveTo(const FVector& GoalCm, float AcceptanceRadiusCm)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	UWorld* World = GetWorld();
	if (!Companion || !World || !Companion->GetCharacterMovement())
	{
		return;
	}
	const double Now = World->GetTimeSeconds();
	const FVector PawnLocation = Companion->GetActorLocation();

	if (static_cast<float>(FVector::Dist2D(PawnLocation, ProgressAnchorCm)) > 150.f)
	{
		ProgressAnchorCm = PawnLocation;
		ProgressAnchorSeconds = Now;
	}

	TryOpenDoorToward(GoalCm);

	const bool bNeedReissue = !bMoveIssued
		|| static_cast<float>(FVector::Dist2D(LastIssuedGoalCm, GoalCm)) > 90.f
		|| Now - LastMoveIssuedSeconds > MoveRepathSeconds;
	bool bPathFailed = false;
	if (bNeedReissue)
	{
		const EPathFollowingRequestResult::Type Result = MoveToLocation(GoalCm, AcceptanceRadiusCm);
		LastIssuedGoalCm = GoalCm;
		LastMoveIssuedSeconds = Now;
		bMoveIssued = Result != EPathFollowingRequestResult::Failed;
		bPathFailed = !bMoveIssued;
	}
	if (bPathFailed)
	{
		// No path (no navmesh in this map, or the goal is unreachable): steer at it when the way is
		// visibly clear, trying a shallow side-step around a blocking obstacle; retried every 0.5 s.
		FVector ToGoalCm = GoalCm - PawnLocation;
		ToGoalCm.Z = 0.f;
		const float DistCm = ToGoalCm.Size();
		const FVector ForwardCm = ToGoalCm.GetSafeNormal();
		if (DistCm > AcceptanceRadiusCm && !ForwardCm.IsNearlyZero())
		{
			const FVector StartCm = PawnLocation + FVector(0.f, 0.f, 80.f);
			const float TraceLenCm = FMath::Min(DistCm, 400.f);
			auto IsClear = [&](const FVector& DirectionCm) -> bool
			{
				const FVector EndCm = StartCm + DirectionCm * TraceLenCm;
				FHitResult Hit;
				FCollisionQueryParams Params(SCENE_QUERY_STAT(MACompanionSteer), false, Companion);
				return !World->LineTraceSingleByChannel(Hit, StartCm, EndCm, ECC_WorldStatic, Params)
					|| static_cast<float>(FVector::Dist(StartCm, Hit.Location)) >= TraceLenCm - 20.f;
			};
			FVector SteerCm = ForwardCm;
			if (!IsClear(SteerCm))
			{
				const FVector LeftCm = ForwardCm.RotateAngleAxis(40.f, FVector::UpVector);
				const FVector RightCm = ForwardCm.RotateAngleAxis(-40.f, FVector::UpVector);
				if (IsClear(LeftCm))
				{
					SteerCm = LeftCm;
				}
				else if (IsClear(RightCm))
				{
					SteerCm = RightCm;
				}
				else
				{
					SteerCm = FVector::ZeroVector;
				}
			}
			if (!SteerCm.IsNearlyZero())
			{
				Companion->AddMovementInput(SteerCm, 1.f);
			}
		}
	}
}

void AMASurvivorAIController::IdleAtSpot(float DeltaSeconds, bool bGuardSweep)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	UWorld* World = GetWorld();
	if (!Companion || !World)
	{
		return;
	}
	if (Companion->GetCharacterMovement() && Companion->GetCharacterMovement()->Velocity.Size2D() > 10.f)
	{
		StopMovement(); // arrived: brake out, then stand like a person, not a statue
		bMoveIssued = false; // P281: the next move request must not wait for the old path's re-path clock
	}

	const double Now = World->GetTimeSeconds();
	if (!bFidgetReady || Now >= NextFidgetSeconds)
	{
		bFidgetReady = true;
		const FVector PawnLocation = Companion->GetActorLocation();
		if (ThreatDistCm >= 0.f && ThreatDistCm < 900.f)
		{
			FidgetYawDegrees = (ThreatLocationCm - PawnLocation).Rotation().Yaw; // watch the threat
		}
		else if (Leader.IsValid() && FMath::FRand() < 0.55f)
		{
			FidgetYawDegrees = (Leader->GetActorLocation() - PawnLocation).Rotation().Yaw; // check on the leader
		}
		else
		{
			FidgetYawDegrees = Companion->GetActorRotation().Yaw + FMath::RandRange(-120.f, 120.f); // glance around
		}
		const float IntervalSeconds = bGuardSweep ? FMath::RandRange(4.f, 7.f) : FMath::RandRange(2.5f, 6.f);
		NextFidgetSeconds = Now + IntervalSeconds;
	}
	FaceYaw(FidgetYawDegrees, DeltaSeconds, bGuardSweep ? 60.f : 90.f);
}

void AMASurvivorAIController::FaceYaw(float YawDegrees, float DeltaSeconds, float TurnDegreesPerSecond)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	if (!Companion || DeltaSeconds <= 0.f)
	{
		return;
	}
	const FRotator Wanted(0.f, YawDegrees, 0.f);
	const FRotator Turned = FMath::RInterpConstantTo(Companion->GetActorRotation(), Wanted, DeltaSeconds, FMath::Max(TurnDegreesPerSecond, 1.f));
	if (!Turned.Equals(Companion->GetActorRotation(), 0.1f))
	{
		Companion->SetActorRotation(Turned);
	}
}

void AMASurvivorAIController::ApplyDesiredSpeed(ASurvivorCharacter* Companion, float StandSpeedCmS, bool /*bCrouched*/)
{
	if (!Companion)
	{
		return;
	}
	UCharacterMovementComponent* Movement = Companion->GetCharacterMovement();
	if (!Movement)
	{
		return;
	}
	const float StaggerScale = Companion->IsStaggered() ? Companion->StaggerSpeedScale : 1.f;
	float StressScale = 1.f;
	if (const UMASurvivorStressComponent* Stress = Companion->GetStressComponent())
	{
		StressScale = FMath::Clamp(Stress->GetMovementSpeedMultiplier(), 0.f, 1.f);
	}
	float SpeedCmS = StandSpeedCmS * StaggerScale * StressScale;
	if (Companion->IsExhausted())
	{
		SpeedCmS = FMath::Min(SpeedCmS, WalkSpeedCmS * StaggerScale * StressScale); // P105: no sprint while exhausted
	}
	if (!FMath::IsNearlyEqual(Movement->MaxWalkSpeed, SpeedCmS, 1.f))
	{
		Movement->MaxWalkSpeed = SpeedCmS;
	}
	const float CrouchCmS = CrouchSpeedCmS * StaggerScale * StressScale;
	if (!FMath::IsNearlyEqual(Movement->MaxWalkSpeedCrouched, CrouchCmS, 1.f))
	{
		Movement->MaxWalkSpeedCrouched = CrouchCmS;
	}
}

void AMASurvivorAIController::SetCrouchDesired(ASurvivorCharacter* Companion, bool bWantCrouched)
{
	if (!Companion)
	{
		return;
	}
	if (bCrouchApplied == bWantCrouched && Companion->IsCrouched() == bWantCrouched)
	{
		return;
	}
	if (bWantCrouched)
	{
		Companion->Crouch();
	}
	else
	{
		Companion->UnCrouch();
	}
	bCrouchApplied = Companion->IsCrouched();
}

FVector AMASurvivorAIController::ComputeFormationSlot(ASurvivorCharacter* LeaderChar) const
{
	if (!LeaderChar)
	{
		return GetSurvivorPawn() ? GetSurvivorPawn()->GetActorLocation() : FVector::ZeroVector;
	}
	const FVector LeaderLocationCm = LeaderChar->GetActorLocation();
	const FRotator LeaderFacing(0.f, LeaderChar->GetActorRotation().Yaw, 0.f);
	FVector ForwardCm = LeaderFacing.RotateVector(FVector(1.f, 0.f, 0.f));
	ForwardCm.Z = 0.f;
	ForwardCm = ForwardCm.IsNearlyZero() ? FVector(1.f, 0.f, 0.f) : ForwardCm.GetSafeNormal();
	FVector RightCm = LeaderFacing.RotateVector(FVector(0.f, 1.f, 0.f));
	RightCm.Z = 0.f;
	RightCm = RightCm.IsNearlyZero() ? FVector(0.f, 1.f, 0.f) : RightCm.GetSafeNormal();

	// Staggered flank by community rank: odd ranks right, even ranks left, deeper ranks further back.
	const int32 Rank = FMath::Max(FormationRank(LeaderChar), 1);
	const float SideSign = (Rank % 2 == 1) ? 1.f : -1.f;
	const int32 Depth = Rank / 2;
	const float BehindCm = 270.f + static_cast<float>(Depth) * 80.f;
	const float SideCm = 230.f + static_cast<float>(Depth) * 40.f;

	FVector OffsetCm = -ForwardCm * BehindCm + RightCm * (SideCm * SideSign);
	// The slot is behind the leader by construction, so it is never in the aim line in front of them;
	// clamp the distance into the 2.8-4.5 m band after the persona spacing scale.
	OffsetCm *= SpacingScale();
	const float OffsetLenCm = OffsetCm.Size();
	if (OffsetLenCm > SlotMaxCm)
	{
		OffsetCm *= SlotMaxCm / OffsetLenCm;
	}
	else if (OffsetLenCm > 1.f && OffsetLenCm < SlotMinCm)
	{
		OffsetCm *= SlotMinCm / OffsetLenCm;
	}

	FVector SlotCm = LeaderLocationCm + OffsetCm;
	SlotCm.Z = LeaderLocationCm.Z;
	// Never parked in a doorway blocking the leader: step the slot further back until it clears.
	for (int32 Attempt = 0; Attempt < 3 && IsPointInDoorway(SlotCm); ++Attempt)
	{
		SlotCm -= ForwardCm * 170.f;
	}
	return SlotCm;
}

bool AMASurvivorAIController::ProjectToNavigation(const FVector& PointCm, FVector& OutCm) const
{
	UWorld* World = GetWorld();
	UNavigationSystemV1* NavSys = World ? FNavigationSystem::GetCurrent<UNavigationSystemV1>(World) : nullptr;
	if (!NavSys)
	{
		return false;
	}
	FNavLocation NavLocation;
	if (!NavSys->ProjectPointToNavigation(PointCm, NavLocation, FVector(200.f, 200.f, 300.f)))
	{
		return false;
	}
	OutCm = NavLocation.Location;
	return true;
}

bool AMASurvivorAIController::IsPointInDoorway(const FVector& PointCm) const
{
	UWorld* World = GetWorld();
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	if (!World || !Companion)
	{
		return false;
	}
	TArray<FOverlapResult> Hits;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MACompanionDoorway), false, Companion);
	if (!World->OverlapMultiByChannel(Hits, PointCm, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(90.f), Params))
	{
		return false;
	}
	TSet<AMADoorActor*> Seen;
	for (const FOverlapResult& Hit : Hits)
	{
		AMADoorActor* Door = Cast<AMADoorActor>(Hit.GetActor());
		if (!Door || Seen.Contains(Door))
		{
			continue;
		}
		Seen.Add(Door);
		// The doorway footprint (MADoorActor: hinge at the origin, leaf along +X, normal +Y), a little slack.
		const FVector LocalCm = Door->GetActorTransform().InverseTransformPosition(PointCm);
		if (LocalCm.X >= -40.f && LocalCm.X <= Door->DoorWidth + 40.f
			&& FMath::Abs(LocalCm.Y) <= 90.f
			&& LocalCm.Z >= -50.f && LocalCm.Z <= Door->DoorHeight)
		{
			return true;
		}
	}
	return false;
}

void AMASurvivorAIController::TryOpenDoorToward(const FVector& GoalCm)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	UWorld* World = GetWorld();
	if (!Companion || !World || !HasAuthority())
	{
		return;
	}
	const double Now = World->GetTimeSeconds();
	if (Now < NextDoorScanSeconds)
	{
		return;
	}
	NextDoorScanSeconds = Now + DoorScanSeconds;

	const FVector PawnLocationCm = Companion->GetActorLocation();
	TArray<FOverlapResult> Hits;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MACompanionDoorSearch), false, Companion);
	if (!World->OverlapMultiByChannel(Hits, PawnLocationCm, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(300.f), Params))
	{
		return;
	}
	TSet<AMADoorActor*> Seen;
	for (const FOverlapResult& Hit : Hits)
	{
		AMADoorActor* Door = Cast<AMADoorActor>(Hit.GetActor());
		if (!Door || Seen.Contains(Door) || !Door->IsClosed())
		{
			continue; // only ever open: the companion never closes a door on the leader (Interact toggles)
		}
		Seen.Add(Door);
		// In the way only when the goal is on the other side of the leaf (the zombie brain's test).
		const FTransform& DoorTransform = Door->GetActorTransform();
		const float PawnSideCm = DoorTransform.InverseTransformPosition(PawnLocationCm).Y;
		const float GoalSideCm = DoorTransform.InverseTransformPosition(GoalCm).Y;
		const bool bOppositeSides = PawnSideCm * GoalSideCm < 0.f;
		const bool bGoalInDoorway = FMath::Abs(GoalSideCm) <= Door->DoorThickness;
		if (!bOppositeSides && !bGoalInDoorway)
		{
			continue;
		}
		// Interact re-checks reach itself, opens quietly at a walk/crouch (8 m creak) and barges only
		// when sprinting into it, like the player (MADoorActor). A sprinting catch-up barges loud, which
		// matches the leader sprinting too.
		if (Door->Interact(Companion))
		{
			bMoveIssued = false; // the leaf swung: let the path re-issue next tick
			return;
		}
	}
}

void AMASurvivorAIController::TryCatchUpTeleport(ASurvivorCharacter* Companion, const FVector& SlotCm)
{
	if (!Companion || !Leader.IsValid())
	{
		return;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	const double Now = World->GetTimeSeconds();
	const FVector PawnLocationCm = Companion->GetActorLocation();
	if (static_cast<float>(FVector::Dist(PawnLocationCm, Leader->GetActorLocation())) < CatchUpTeleportCm)
	{
		return;
	}
	// Stuck, not just far: DriveTo moves the anchor every 150 cm of progress, so an anchor older
	// than 4 s at 45 m+ behind means the pawn is not getting anywhere.
	if (Now - ProgressAnchorSeconds < 4.0)
	{
		return;
	}
	FVector ProjectedCm;
	if (!ProjectToNavigation(SlotCm, ProjectedCm))
	{
		return;
	}
	if (FMath::Abs(ProjectedCm.Z - Leader->GetActorLocation().Z) > 250.f)
	{
		return; // another floor's navmesh: not a catch-up, that is a different building
	}
	if (ThreatDistCm >= 0.f && static_cast<float>(FVector::Dist2D(ProjectedCm, ThreatLocationCm)) < 400.f)
	{
		return; // never step a companion onto a zombie
	}
	StopMovement();
	Companion->SetActorLocationAndRotation(ProjectedCm + FVector(0.f, 0.f, 100.f), Companion->GetActorRotation(), false, nullptr, ETeleportType::TeleportPhysics);
	if (UCharacterMovementComponent* Movement = Companion->GetCharacterMovement())
	{
		Movement->Velocity = FVector::ZeroVector;
	}
	ProgressAnchorCm = Companion->GetActorLocation();
	ProgressAnchorSeconds = Now;
	bMoveIssued = false;
	UE_LOG(LogMACompanion, Display, TEXT("%s: catch-up step to the leader's slot (45 m+, no progress)"), *GetName());
}

// ---------------------------------------------------------------------------------------------------------------------
// P186 combat inputs, the threat scan and the debug draw

void AMASurvivorAIController::BuildCombatInputs(ASurvivorCharacter* Companion, ASurvivorCharacter* LeaderChar, double NowSeconds, FMACompanionCombatInputs& OutInputs) const
{
	OutInputs = FMACompanionCombatInputs();
	if (!Companion)
	{
		return;
	}
	const FVector PawnLocationCm = Companion->GetActorLocation();
	OutInputs.CompanionLocationCm = PawnLocationCm;
	OutInputs.ZombieBufferCm = ZombieBufferCm();

	if (const UMASurvivorAttributeSet* Attributes = Companion->GetAttributes())
	{
		const float EffectiveMax = FMath::Max(Attributes->GetEffectiveMaxHealth(), 1.f);
		OutInputs.HealthShare = FMath::Clamp(Attributes->GetHealth() / EffectiveMax, 0.f, 1.f);
		OutInputs.bIsBleeding = Attributes->IsBleeding();
	}
	OutInputs.bBandagedForInjury = bBandagedForInjury;
	if (const UMAInventoryComponent* Inventory = Companion->GetInventory())
	{
		for (const FMAInventoryItem& Item : Inventory->GetItems())
		{
			if (Item.Quantity > 0 && Item.ItemId == TEXT("Bandage"))
			{
				OutInputs.bHasBandageItem = true;
				break;
			}
		}
	}
	if (const UMAMeleeCombatComponent* Melee = Companion->GetMelee())
	{
		OutInputs.bHasMeleeWeapon = Melee->GetEquippedWeapon() != nullptr;
		OutInputs.bMeleeWeaponBroken = Melee->IsWeaponBroken();
		OutInputs.ShoveReachCm = Melee->ShoveReachCm;
	}
	if (const UMASurvivorSkillsComponent* Skills = Companion->GetSkills())
	{
		OutInputs.FightingStars = Skills->GetFightingStars();
		OutInputs.ShootingStars = Skills->GetShootingStars();
	}
	if (const UMASurvivorStressComponent* Stress = Companion->GetStressComponent())
	{
		OutInputs.bRefusesRetreat = Stress->IsRefusesRetreat();
		OutInputs.bCompanionQuiet = Stress->IsQuiet();
	}

	// The gun, when this pawn carries one (the plugin puts its component only on the local player's
	// pawn today; see TryShootTarget). Suppressed is the plugin's own definition: a fitted silencer
	// (IsSilenced) or a built-in suppressed gun (the AS Val, Flash None in NightGuns).
	if (const UNightGunsComponent* Guns = Companion->FindComponentByClass<UNightGunsComponent>())
	{
		OutInputs.bHasGun = true;
		OutInputs.bGunSuppressed = Guns->IsSilenced() || Guns->GunId() == TEXT("asval");
		OutInputs.RoundsInGun = Guns->RoundsInGun();
	}

	if (LeaderChar)
	{
		OutInputs.LeaderLocationCm = LeaderChar->GetActorLocation();
		OutInputs.bLeaderCrouched = LeaderChar->IsCrouched();
		OutInputs.LeaderDistanceCm = static_cast<float>(FVector::Dist2D(PawnLocationCm, OutInputs.LeaderLocationCm));
		// P281: only a FollowLeader companion leashes ordinary combat to the leader's distance.
		OutInputs.bLeashCombatToLeader = Order == EMACompanionOrder::FollowLeader;
		if (const UMASurvivorGrappleComponent* LeaderGrapple = LeaderChar->GetGrapple())
		{
			OutInputs.bLeaderGrappled = LeaderGrapple->IsGrappled();
			if (AActor* Grappler = LeaderGrapple->GetGrapplingZombie())
			{
				OutInputs.GrapplingZombie = Grappler;
				OutInputs.GrapplingZombieLocationCm = Grappler->GetActorLocation();
			}
		}
	}
	OutInputs.bLeaderFiredLoudRecently = NowSeconds - LastLeaderLoudShotSeconds <= LoudShotWindowSeconds;

	OutInputs.NearestZombie = ThreatZombie.Get();
	OutInputs.NearestZombieLocationCm = ThreatLocationCm;
	OutInputs.NearestDistCm = ThreatDistCm;
	OutInputs.LeaderThreatZombie = LeaderThreatZombie.Get();
	OutInputs.LeaderThreatLocationCm = LeaderThreatLocationCm;
	OutInputs.LeaderThreatDistCm = LeaderThreatDistCm;
	OutInputs.NearbyZombieCount = NearbyZombieCount;
	OutInputs.FrenziedNearbyCount = FrenziedNearbyCount;
}

void AMASurvivorAIController::RefreshThreatScan(ASurvivorCharacter* Companion, double NowSeconds)
{
	if (!Companion || NowSeconds < NextThreatScanSeconds)
	{
		return;
	}
	NextThreatScanSeconds = NowSeconds + ThreatScanSeconds;

	ThreatDistCm = -1.f;
	ThreatZombie.Reset(); // P186: the same pass now also counts for the evaluator
	LeaderThreatZombie.Reset();
	LeaderThreatDistCm = -1.f;
	LeaderThreatLocationCm = FVector::ZeroVector;
	NearbyZombieCount = 0;
	FrenziedNearbyCount = 0;
	CloseZombieCount = 0;
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	const FVector PawnLocationCm = Companion->GetActorLocation();
	const ASurvivorCharacter* LeaderChar = Leader.Get(); // cached by UpdateBrain's FindLeader; may be null
	const bool bHasLeader = LeaderChar && !IsPawnDead(LeaderChar);
	for (TActorIterator<AMAZombieCharacter> It(World); It; ++It)
	{
		AMAZombieCharacter* Zombie = *It;
		if (!IsZombieTargetable(Zombie))
		{
			continue; // pooled/dormant/hidden zombies are never combat targets (P281)
		}
		const FVector ZombieLocationCm = Zombie->GetActorLocation();
		const float DistCm = static_cast<float>(FVector::Dist(PawnLocationCm, ZombieLocationCm));
		if (ThreatDistCm < 0.f || DistCm < ThreatDistCm)
		{
			ThreatDistCm = DistCm;
			ThreatLocationCm = ZombieLocationCm;
			ThreatZombie = Zombie;
		}
		// P186 counts: nearby (the evaluator's scan radius), frenzied among them, and the close
		// crowd for the shove choice. Actor zombies only, like everything above (P185's limit).
		if (DistCm <= UMACompanionCombatEvaluator::CombatScanCm)
		{
			++NearbyZombieCount;
			if (IsZombieFrenzied(Zombie))
			{
				++FrenziedNearbyCount;
			}
		}
		if (DistCm <= CloseCrowdCm)
		{
			++CloseZombieCount;
		}
		if (bHasLeader)
		{
			const float LeaderDistCm = static_cast<float>(FVector::Dist(LeaderChar->GetActorLocation(), ZombieLocationCm));
			if (LeaderThreatDistCm < 0.f || LeaderDistCm < LeaderThreatDistCm)
			{
				LeaderThreatDistCm = LeaderDistCm;
				LeaderThreatLocationCm = ZombieLocationCm;
				LeaderThreatZombie = Zombie;
			}
		}
	}
}

bool AMASurvivorAIController::IsTargetInSight(const ASurvivorCharacter* Companion, const AActor* Target) const
{
	// P281: the zombie must be reachable by eye (walls/buildings block); ignored actors: self and target.
	UWorld* World = GetWorld();
	if (!World || !Companion || !Target || !IsValid(Target))
	{
		return false;
	}
	const FVector EyeCm = Companion->GetActorLocation() + FVector(0.f, 0.f, 120.f);
	const FVector ChestCm = Target->GetActorLocation() + FVector(0.f, 0.f, 100.f);
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MACompanionSight), false, Companion);
	Params.AddIgnoredActor(Target);
	return !World->LineTraceSingleByChannel(Hit, EyeCm, ChestCm, ECC_Visibility, Params);
}

void AMASurvivorAIController::LogCompanionDebugLine(const ASurvivorCharacter* Companion)
{
	if (GDebugCompanions == 0 || !Companion)
	{
		return;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	const double Now = World->GetTimeSeconds();
	if (Now < NextDebugCompanionsLogSeconds)
	{
		return;
	}
	NextDebugCompanionsLogSeconds = Now + 0.5;

	const FVector PawnLocationCm = Companion->GetActorLocation();
	const ASurvivorCharacter* LeaderPawn = Leader.Get();
	const float LeaderDistM = LeaderPawn ? static_cast<float>(FVector::Dist(PawnLocationCm, LeaderPawn->GetActorLocation())) / 100.f : -1.f;
	const AActor* TargetActor = CombatTarget.Get();
	const FString TargetName = TargetActor ? TargetActor->GetName() : FString(TEXT("none"));
	const float TargetDistM = TargetActor ? static_cast<float>(FVector::Dist(PawnLocationCm, TargetActor->GetActorLocation())) / 100.f : -1.f;
	const float SpotDistM = static_cast<float>(FVector::Dist2D(PawnLocationCm, TargetSpotCm)) / 100.f;
	UE_LOG(LogMACompanion, Display,
		TEXT("MA.Debug.Companions %s (%s): leader=%s dist=%.1fm state=%s order=%s target=%s targetDist=%.1fm spot=%.1fm action=%s(%s)"),
		*GetName(), *Companion->GetName(), LeaderPawn ? *LeaderPawn->GetName() : TEXT("none"),
		LeaderDistM, *StateWord(State), *OrderWord(Order), *TargetName, TargetDistM, SpotDistM,
		*UMACompanionCombatEvaluator::ActionWord(LastCombatDecision.Action), *LastCombatDecision.Reason.ToString());
}

void AMASurvivorAIController::DrawCompanionDebug(ASurvivorCharacter* Companion)
{
	if (!Companion)
	{
		return;
	}
	LogCompanionDebugLine(Companion);
	if (GCompanionDebug == 0)
	{
		return;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	const FVector PawnLocationCm = Companion->GetActorLocation();
	// P186: the combat decision and its reason ride along in the combat states (Fighting/Rescuing/Bandaging).
	const bool bCombatState = State == EMACompanionBrainState::Fighting
		|| State == EMACompanionBrainState::Rescuing
		|| State == EMACompanionBrainState::Bandaging;
	const FString CombatText = bCombatState
		? FString::Printf(TEXT(" [%s/%s]"), *UMACompanionCombatEvaluator::ActionWord(LastCombatDecision.Action), *LastCombatDecision.Reason.ToString())
		: FString();
	const FString Text = FString::Printf(TEXT("P186 %s / %s%s%s"), *OrderWord(Order), *StateWord(State), bAtTarget ? TEXT(" (at spot)") : TEXT(""), *CombatText);
	DrawDebugString(World, PawnLocationCm + FVector(0.f, 0.f, 230.f), Text, nullptr, FColor::Cyan, 0.f, true, 13.f);
	DrawDebugSphere(World, TargetSpotCm + FVector(0.f, 0.f, 60.f), 26.f, 10, FColor::Green, false, 0.f);
	DrawDebugLine(World, PawnLocationCm + FVector(0.f, 0.f, 90.f), TargetSpotCm + FVector(0.f, 0.f, 60.f), FColor::Green, false, 0.f, 0, 2.f);
	if (ThreatDistCm >= 0.f)
	{
		DrawDebugSphere(World, ThreatLocationCm + FVector(0.f, 0.f, 90.f), 30.f, 10, FColor::Red, false, 0.f);
	}
	// P186: the combat target (orange) and the line to it: the zombie being fought / rescued from.
	if (const AActor* CombatTargetActor = CombatTarget.Get())
	{
		const FVector CombatTargetCm = CombatTargetActor->GetActorLocation();
		DrawDebugSphere(World, CombatTargetCm + FVector(0.f, 0.f, 90.f), 24.f, 10, FColor::Orange, false, 0.f);
		DrawDebugLine(World, PawnLocationCm + FVector(0.f, 0.f, 90.f), CombatTargetCm + FVector(0.f, 0.f, 90.f), FColor::Orange, false, 0.f, 0, 2.f);
	}
}
