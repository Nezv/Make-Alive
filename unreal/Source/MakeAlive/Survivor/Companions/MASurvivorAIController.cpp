#include "Survivor/Companions/MASurvivorAIController.h"

#include "DrawDebugHelpers.h"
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
#include "Survivor/Condition/MASurvivorStressComponent.h"
#include "Survivor/Companions/MACompanionCombatEvaluator.h"              // P186: the scoring evaluator (also in the header, for the structs)
#include "NightGunsComponent.h"                          // P186: the player's own gun path (un-holster, aim, trigger)
#include "Survivor/Companions/MACompanionTuning.h"

// The brain: orders, who leads, and which state runs each tick. How it moves is in MASurvivorAIControllerMove.cpp, how it
// fights and what it holds in MASurvivorAIControllerFight.cpp, how it copies the leader in MACompanionLead.cpp.

DEFINE_LOG_CATEGORY(LogMACompanion);

int32 MACompanion::GDebugLog = 0;
float GMACompanionSpacingScale = 1.f; // read in MASurvivorAIControllerMove.cpp

using namespace MACompanion;

namespace
{
	int32 GCompanionEnabled = 1;
	int32 GCompanionDebug = 0;
	FAutoConsoleVariableRef CVarCompanionEnabled(TEXT("MA.Companion.Enabled"), GCompanionEnabled,
		TEXT("1 = companions run their AI (P185, the default); 0 = every companion stands still (the safety switch)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarCompanionSpacing(TEXT("MA.Companion.SpacingScale"), GMACompanionSpacingScale,
		TEXT("Scales the formation slot distance (clamped to the 2.8-4.5 m band)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarCompanionDebug(TEXT("MA.Companion.Debug"), GCompanionDebug,
		TEXT("1 = draw each companion's order/state and target spot."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarDebugCompanions(TEXT("MA.Debug.Companions"), GDebugLog,
		TEXT("1 = log one MA.Debug.Companions line per companion (twice a second): leader distance, state, target."), ECVF_Cheat);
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
	LastTargetSeenSeconds = -1000.0;
	NextDebugCompanionsLogSeconds = 0.0;
	BandageStartSeconds = -1.0;
	bBandagedForInjury = false;
	bBleedingLastTick = false;
	bGunTriggerHeld = false;
	bGunAimHeld = false;
	NextTriggerOffSeconds = 0.0;
	NextStruggleTapSeconds = 0.0;
	NextTriggerOnSeconds = 0.0;
	LastLeaderLoudShotSeconds = LastLeaderQuietShotSeconds = LastAttackSeconds = -1000.0;
	bStopped = bCatchingUp = bLeftBehind = false;
	if (const ASurvivorCharacter* Companion = SurvivorPawn.Get())
	{
		Copy.Start(FMACompanionLead::PaceOf(*Companion), Companion->IsWeaponDrawn());
	}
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
			Movement->MaxWalkSpeed = ASurvivorCharacter::SpeedOf(EMASurvivorGait::Run);
			Movement->MaxWalkSpeedCrouched = ASurvivorCharacter::SpeedOf(EMASurvivorGait::Sneak);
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
	LastTargetSeenSeconds = -1000.0;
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
	LastTargetSeenSeconds = -1000.0;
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
		if (Velocity.Size2D() > 1.f && Velocity.Size2D() <= ASurvivorCharacter::SpeedOf(EMASurvivorGait::Sprint))
		{
			Movement->Velocity = Velocity;
			Copy.Start(FMACompanionLead::PaceOf(*Companion), Copy.bDrawn); // in its stride until it sees what the new leader does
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
	const bool bDead = IsPawnDead(Companion);

	// The leader first: what they do is copied whatever else this pawn is busy with (P372), and the threat scan reads them.
	ASurvivorCharacter* LeaderChar = FindLeader();
	if (LeaderChar)
	{
		Leader = LeaderChar;
		Copy.See(*LeaderChar, Now, FormationRank(LeaderChar), Companion->GetName(), GDebugLog != 0);
	}
	if (bDead)
	{
		if (UNightGunsComponent* Guns = Companion->FindComponentByClass<UNightGunsComponent>())
		{
			Guns->SetCarried(false);
		}
	}
	else
	{
		UpdateWeapon(Companion);
	}

	if (bDead || Companion->IsClimbing())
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

	UpdateLeftBehind(Companion, LeaderChar);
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

	// A fight is dropped when no target of it has been in sight for 3 s. The clock is one for all targets: with one for
	// each, two zombies behind a wall taking turns as the nearest kept it at zero, and the companion there (P372).
	AActor* DecisionTarget = LastCombatDecision.TargetZombie.Get();
	if (DecisionTarget && LastCombatDecision.Action != EMACompanionCombatAction::Rescue)
	{
		if (IsTargetInSight(Companion, DecisionTarget))
		{
			LastTargetSeenSeconds = Now;
		}
		else if (Now - LastTargetSeenSeconds >= CombatLostSightSeconds)
		{
			LastCombatDecision = FMACompanionCombatDecision();
			LastCombatDecision.Reason = TEXT("LostSight");
		}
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
	else if (State == EMACompanionBrainState::AvoidingZombie && !bLeftBehind)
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

// ---------------------------------------------------------------------------------------------------------------------
// The threat scan and the debug draw

void AMASurvivorAIController::RefreshThreatScan(ASurvivorCharacter* Companion, double NowSeconds)
{
	if (!Companion || NowSeconds < NextThreatScanSeconds)
	{
		return;
	}
	NextThreatScanSeconds = NowSeconds + ThreatScanSeconds;

	ThreatDistCm = -1.f;
	ThreatZombie.Reset();
	bThreatHunts = false;
	LeaderThreatZombie.Reset();
	LeaderThreatDistCm = -1.f;
	LeaderThreatLocationCm = FVector::ZeroVector;
	HeldFriend.Reset();
	NearbyZombieCount = 0;
	FrenziedNearbyCount = 0;
	CloseZombieCount = 0;
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	const FVector PawnLocationCm = Companion->GetActorLocation();
	const ASurvivorCharacter* LeaderChar = Leader.Get();
	const bool bHasLeader = LeaderChar && !IsPawnDead(LeaderChar);

	TArray<ASurvivorCharacter*, TInlineAllocator<8>> Group;
	GroupMembers(Group);
	float HeldDistCm = UMACompanionCombatEvaluator::RescueRangeCm;
	for (ASurvivorCharacter* Friend : Group)
	{
		const UMASurvivorGrappleComponent* Grapple = Friend->GetGrapple();
		if (Grapple && Grapple->IsGrappled() && Grapple->GetGrapplingZombie())
		{
			LastAttackSeconds = NowSeconds;
			const float DistCm = Friend == LeaderChar ? 0.f : static_cast<float>(FVector::Dist(PawnLocationCm, Friend->GetActorLocation()));
			if (Friend != Companion && DistCm < HeldDistCm)
			{
				HeldFriend = Friend; // the leader before the others, then the nearest
				HeldDistCm = DistCm;
			}
		}
	}

	struct FSeen { AMAZombieCharacter* Zombie; float DistCm; bool bHunts; };
	TArray<FSeen, TInlineAllocator<32>> Near;
	for (TActorIterator<AMAZombieCharacter> It(World); It; ++It)
	{
		AMAZombieCharacter* Zombie = *It;
		if (!IsTargetable(Zombie))
		{
			continue;
		}
		const FVector ZombieLocationCm = Zombie->GetActorLocation();
		const float DistCm = static_cast<float>(FVector::Dist(PawnLocationCm, ZombieLocationCm));
		const AMAZombieAIController* ZombieAI = Cast<AMAZombieAIController>(Zombie->GetController());
		bool bHunts = false;
		if (ZombieAI)
		{
			const FMAZombieBrainSnapshot& Brain = ZombieAI->GetBrainSnapshot();
			const ASurvivorCharacter* Prey = Cast<ASurvivorCharacter>(Brain.TargetActor.Get());
			bHunts = Prey && Brain.AngerState >= EMAZombieAngerState::Hunting && Group.Contains(Prey);
			if (bHunts && Brain.bTargetInAttackRange)
			{
				LastAttackSeconds = NowSeconds;
			}
			if (Brain.AngerState == EMAZombieAngerState::Frenzied && DistCm <= UMACompanionCombatEvaluator::CombatScanCm)
			{
				++FrenziedNearbyCount;
			}
		}
		NearbyZombieCount += DistCm <= UMACompanionCombatEvaluator::CombatScanCm ? 1 : 0;
		CloseZombieCount += DistCm <= CloseCrowdCm ? 1 : 0;
		if (DistCm <= UMACompanionCombatEvaluator::GunEngageCm)
		{
			Near.Add({ Zombie, DistCm, bHunts });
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

	// The threat is the nearest one in sight: one behind a wall neither holds the companion there nor hides the one in front.
	Near.Sort([](const FSeen& A, const FSeen& B) { return A.DistCm < B.DistCm; });
	for (int32 I = 0; I < FMath::Min(Near.Num(), SightTests); ++I)
	{
		if (IsTargetInSight(Companion, Near[I].Zombie))
		{
			ThreatZombie = Near[I].Zombie;
			ThreatDistCm = Near[I].DistCm;
			ThreatLocationCm = Near[I].Zombie->GetActorLocation();
			bThreatHunts = Near[I].bHunts;
			break;
		}
	}
}

void AMASurvivorAIController::LogCompanionDebugLine(const ASurvivorCharacter* Companion)
{
	if (GDebugLog == 0 || !Companion)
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
	const UCharacterMovementComponent* Movement = Companion->GetCharacterMovement();
	const float SpotDistM = static_cast<float>(FVector::Dist2D(PawnLocationCm, TargetSpotCm)) / 100.f;
	UE_LOG(LogMACompanion, Display,
		TEXT("MA.Debug.Companions %s (%s): leader=%s dist=%.1fm state=%s order=%s target=%s targetDist=%.1fm spot=%.1fm action=%s(%s) pace=%s%s speed=%.0f weapon=%s"),
		*GetName(), *Companion->GetName(), LeaderPawn ? *LeaderPawn->GetName() : TEXT("none"),
		LeaderDistM, *StateWord(State), *OrderWord(Order), *TargetName, TargetDistM, SpotDistM,
		*UMACompanionCombatEvaluator::ActionWord(LastCombatDecision.Action), *LastCombatDecision.Reason.ToString(),
		FMACompanionLead::Word(Copy.Pace), bCatchingUp ? TEXT("+") : TEXT(""), Movement ? Movement->Velocity.Size2D() : 0.0,
		Companion->IsWeaponDrawn() ? TEXT("drawn") : TEXT("away"));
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
