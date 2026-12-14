#include "MASurvivorAIController.h"

#include "DrawDebugHelpers.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Navigation/PathFollowingComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "MAGameState.h"
#include "MASurvivorAttributes.h"
#include "MASurvivorCharacter.h"
#include "NavigationSystem.h"
#include "Survival/MASurvivorStressComponent.h"
#include "World/MADoorActor.h"
#include "Zombies/MAZombieCharacter.h"

DEFINE_LOG_CATEGORY_STATIC(LogMACompanion, Log, All);

namespace
{
	// MASurvivorCharacter.cpp's own gait numbers (WalkSpeed/SprintSpeed/CrouchSpeed there): the brain sets the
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

	int32 GCompanionEnabled = 1;
	float GCompanionSpacingScale = 1.f;
	int32 GCompanionDebug = 0;
	FAutoConsoleVariableRef CVarCompanionEnabled(TEXT("MA.Companion.Enabled"), GCompanionEnabled,
		TEXT("1 = companions run their AI (P185, the default); 0 = every companion stands still (the safety switch)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarCompanionSpacing(TEXT("MA.Companion.SpacingScale"), GCompanionSpacingScale,
		TEXT("Scales the formation slot distance (clamped to the 2.8-4.5 m band)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarCompanionDebug(TEXT("MA.Companion.Debug"), GCompanionDebug,
		TEXT("1 = draw each companion's order/state and target spot."), ECVF_Cheat);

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
}

void AMASurvivorAIController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);

	SurvivorPawn = Cast<ASurvivorCharacter>(InPawn);
	Leader.Reset();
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
	SurvivorPawn.Reset();
	Leader.Reset();
	bMoveIssued = false;
	bCrouchApplied = false;
	bAtTarget = false;
	Super::OnUnPossess();
}

void AMASurvivorAIController::BeginFollowAfterHandover(ASurvivorCharacter* NewLeader, const FVector& PreservedVelocityCmS)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	if (!Companion || !NewLeader || NewLeader == Companion)
	{
		return;
	}
	Order = EMACompanionOrder::FollowLeader;
	Leader = NewLeader;
	State = EMACompanionBrainState::Following;
	bMoveIssued = false; // the first tick walks to the slot, from the stride it was already in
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

void AMASurvivorAIController::SetOrder(EMACompanionOrder NewOrder)
{
	SetOrderAtSpot(NewOrder, GetSurvivorPawn() ? GetSurvivorPawn()->GetActorLocation() : FVector::ZeroVector);
}

void AMASurvivorAIController::SetOrderAtSpot(EMACompanionOrder NewOrder, const FVector& SpotCm)
{
	Order = NewOrder;
	bMoveIssued = false;
	bAtTarget = false;
	bFidgetReady = false;
	if (NewOrder != EMACompanionOrder::FollowLeader)
	{
		HoldSpotCm = SpotCm;
	}
	if (State == EMACompanionBrainState::AvoidingZombie)
	{
		State = EMACompanionBrainState::WaitingForLeader; // re-decided next tick, the avoid overlay re-enters if needed
	}
}

FString AMASurvivorAIController::OrderWord(EMACompanionOrder OrderValue)
{
	switch (OrderValue)
	{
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
		return;
	}
	if (const UMASurvivorGrappleComponent* Grapple = Companion->GetGrapple())
	{
		if (Grapple->IsGrappled())
		{
			StopMovement(); // held by a zombie: stand and struggle (the rescue is P186)
			return;
		}
	}
	if (const UMASurvivorStressComponent* Stress = Companion->GetStressComponent())
	{
		if (Stress->IsFrozen())
		{
			StopMovement(); // P217 regression at the peak: frozen in place, no fidgets either
			return;
		}
	}

	RefreshThreatScan(Companion, Now);

	// The zombie overlay (this item: avoid only, combat is P186). Denial at the peak refuses to retreat (P217).
	const UMASurvivorStressComponent* Stress = Companion->GetStressComponent();
	const bool bRefusesRetreat = Stress && Stress->IsRefusesRetreat();
	const float BufferCm = ZombieBufferCm();
	const bool bThreatNow = ThreatDistCm >= 0.f && ThreatDistCm < BufferCm && !bRefusesRetreat;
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

	const FVector SlotCm = ComputeFormationSlot(LeaderChar);
	TargetSpotCm = SlotCm;

	// Mirror the leader: crouch when they crouch, run when they run.
	const bool bLeaderCrouched = LeaderChar->IsCrouched();
	SetCrouchDesired(Companion, bLeaderCrouched);

	const FVector PawnLocation = Companion->GetActorLocation();
	const float DistToSlotCm = static_cast<float>(FVector::Dist2D(PawnLocation, SlotCm));
	bAtTarget = DistToSlotCm <= ArrivalRadiusCm;

	float StandSpeed = WalkSpeedCmS;
	if (!bLeaderCrouched)
	{
		const UCharacterMovementComponent* LeaderMovement = LeaderChar->GetCharacterMovement();
		const float LeaderSpeedCmS = LeaderMovement ? LeaderMovement->Velocity.Size2D() : 0.f;
		if (LeaderSpeedCmS > LeaderSprintCmS || DistToSlotCm > 700.f)
		{
			StandSpeed = SprintSpeedCmS; // running with them, or catching back up to the slot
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
	DriveTo(GoalCm, ArrivalRadiusCm);
	TryCatchUpTeleport(Companion, SlotCm);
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
	FVector HomeSpotCm = HoldSpotCm;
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
		|| Now - LastMoveIssuedSeconds > 1.5;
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
		// No path (no navmesh in this map, or the goal is unreachable): steer straight at it when the
		// way is visibly clear, else stand (the re-issue above retries every 1.5 s).
		FVector ToGoalCm = GoalCm - PawnLocation;
		ToGoalCm.Z = 0.f;
		const float DistCm = ToGoalCm.Size();
		if (DistCm > AcceptanceRadiusCm)
		{
			const FVector StartCm = PawnLocation + FVector(0.f, 0.f, 80.f);
			const FVector EndCm = GoalCm + FVector(0.f, 0.f, 80.f);
			FHitResult Hit;
			FCollisionQueryParams Params(SCENE_QUERY_STAT(MACompanionSteer), false, Companion);
			const bool bBlocked = World->LineTraceSingleByChannel(Hit, StartCm, EndCm, ECC_WorldStatic, Params)
				&& static_cast<float>(FVector::Dist(StartCm, Hit.Location)) < DistCm - 20.f;
			if (!bBlocked)
			{
				Companion->AddMovementInput(ToGoalCm.GetSafeNormal(), 1.f);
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
// Threat scan and the debug draw

void AMASurvivorAIController::RefreshThreatScan(ASurvivorCharacter* Companion, double NowSeconds)
{
	if (!Companion || NowSeconds < NextThreatScanSeconds)
	{
		return;
	}
	NextThreatScanSeconds = NowSeconds + ThreatScanSeconds;

	ThreatDistCm = -1.f;
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	const FVector PawnLocationCm = Companion->GetActorLocation();
	for (TActorIterator<AMAZombieCharacter> It(World); It; ++It)
	{
		AMAZombieCharacter* Zombie = *It;
		if (!Zombie || Zombie->IsDead() || !Zombie->IsActivated())
		{
			continue;
		}
		const float DistCm = static_cast<float>(FVector::Dist(PawnLocationCm, Zombie->GetActorLocation()));
		if (ThreatDistCm < 0.f || DistCm < ThreatDistCm)
		{
			ThreatDistCm = DistCm;
			ThreatLocationCm = Zombie->GetActorLocation();
		}
	}
}

void AMASurvivorAIController::DrawCompanionDebug(ASurvivorCharacter* Companion) const
{
	if (GCompanionDebug == 0 || !Companion)
	{
		return;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	const FVector PawnLocationCm = Companion->GetActorLocation();
	const FString Text = FString::Printf(TEXT("P185 %s / %s%s"), *OrderWord(Order), *StateWord(State), bAtTarget ? TEXT(" (at spot)") : TEXT(""));
	DrawDebugString(World, PawnLocationCm + FVector(0.f, 0.f, 230.f), Text, nullptr, FColor::Cyan, 0.f, true, 13.f);
	DrawDebugSphere(World, TargetSpotCm + FVector(0.f, 0.f, 60.f), 26.f, 10, FColor::Green, false, 0.f);
	DrawDebugLine(World, PawnLocationCm + FVector(0.f, 0.f, 90.f), TargetSpotCm + FVector(0.f, 0.f, 60.f), FColor::Green, false, 0.f, 0, 2.f);
	if (ThreatDistCm >= 0.f)
	{
		DrawDebugSphere(World, ThreatLocationCm + FVector(0.f, 0.f, 90.f), 30.f, 10, FColor::Red, false, 0.f);
	}
}
