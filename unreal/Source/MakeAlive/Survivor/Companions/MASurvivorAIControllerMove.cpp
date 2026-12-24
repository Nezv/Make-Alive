// How a companion moves (P185, P372): beside its leader at the leader's own pace, to a spot, away from a zombie; and the
// walking itself: paths, doors, speeds, the slot in the formation.
#include "Survivor/Companions/MASurvivorAIController.h"

#include "City/Interactables/MADoorActor.h"
#include "Combat/MAMeleeCombatComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "Game/MAGameState.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "NavigationSystem.h"
#include "Navigation/PathFollowingComponent.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Companions/MACompanionTuning.h"
#include "Survivor/Condition/MASurvivorStressComponent.h"

using namespace MACompanion;

extern float GMACompanionSpacingScale; // MA.Companion.SpacingScale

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
	float Scale = FMath::Lerp(1.12f, 0.82f, FMath::Clamp(Neuroticism, 0.f, 1.f));
	if (bCautious)
	{
		Scale *= 0.92f;
	}
	if (bHotTemper)
	{
		Scale *= 1.06f;
	}
	return Scale * FMath::Max(GMACompanionSpacingScale, 0.1f);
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
	SetCrouchDesired(Companion, Copy.IsLow());
	if (Copy.IsMoving())
	{
		GoWithLeader(Companion, LeaderChar);
	}
	else
	{
		StopWithLeader(Companion, LeaderChar, DeltaSeconds);
	}
}

/** The leader stands: so does everyone near. Who is further off, or in a doorway, comes up first, at the pace they all went. */
void AMASurvivorAIController::StopWithLeader(ASurvivorCharacter* Companion, ASurvivorCharacter* LeaderChar, float DeltaSeconds)
{
	const FVector PawnLocation = Companion->GetActorLocation(), LeaderLocation = LeaderChar->GetActorLocation();
	const float DistCm = static_cast<float>(FVector::Dist2D(PawnLocation, LeaderLocation));
	const bool bSameFloor = FMath::Abs(PawnLocation.Z - LeaderLocation.Z) < 200.f;
	if (bStopped)
	{
		bStopped = bSameFloor && DistCm < StartAgainCm;
	}
	else
	{
		bStopped = bSameFloor && DistCm <= StopWithinCm && !IsPointInDoorway(PawnLocation);
	}
	bCatchingUp = !bStopped && DistCm > StartAgainCm && !Copy.IsLow();
	const EMACompanionPace Pace = Copy.IsLow() ? EMACompanionPace::Sneak : Copy.LastMove == EMACompanionPace::Sneak ? EMACompanionPace::Walk : Copy.LastMove;
	ApplyDesiredSpeed(Companion, FMACompanionLead::SpeedOf(Pace, bCatchingUp));
	bAtTarget = bStopped;
	if (bStopped)
	{
		TargetSpotCm = PawnLocation;
		IdleAtSpot(DeltaSeconds, false);
		return;
	}
	// Up to 2.4 m of them, on the slot's side: near enough to talk.
	FVector OffsetCm = ComputeFormationSlot(LeaderChar) - LeaderLocation;
	OffsetCm.Z = 0.f;
	TargetSpotCm = LeaderLocation + OffsetCm.GetClampedToMaxSize(SettledFollowCm);
	FVector GoalCm = TargetSpotCm;
	ProjectToNavigation(TargetSpotCm, GoalCm);
	DriveTo(GoalCm, ArrivalRadiusCm);
	TryCatchUpTeleport(Companion, TargetSpotCm);
}

/** The leader goes: at their pace, in the slot beside and behind them. One gait faster to get back to it, never more. */
void AMASurvivorAIController::GoWithLeader(ASurvivorCharacter* Companion, ASurvivorCharacter* LeaderChar)
{
	bStopped = false;
	bAtTarget = false;
	const FVector PawnLocation = Companion->GetActorLocation();
	const FVector HeadingCm = LeaderChar->GetVelocity().GetSafeNormal2D();
	const FVector SlotCm = ComputeFormationSlot(LeaderChar);
	TargetSpotCm = SlotCm;
	const float SlotDistCm = static_cast<float>(FVector::Dist2D(PawnLocation, SlotCm));
	const float AheadCm = static_cast<float>(FVector::DotProduct(SlotCm - PawnLocation, HeadingCm)); // how far on the slot is
	bCatchingUp = SlotDistCm > (bCatchingUp ? BehindToCm : BehindFromCm) && AheadCm > 0.f;

	// Keeping pace: a little slower or faster than the leader takes up the last of the gap, still in the same gait.
	const float Trim = bCatchingUp ? 1.f : FMath::Clamp(1.f + AheadCm / 700.f, 0.85f, 1.08f);
	ApplyDesiredSpeed(Companion, FMACompanionLead::SpeedOf(Copy.Pace, bCatchingUp) * Trim, bCatchingUp ? 1.1f : Trim);

	// The goal lies ahead of the slot, which moves on, and of whoever is ahead of it (the inner one in a turn): to arrive would be to stop.
	FVector GoalCm = SlotDistCm < BehindFromCm ? SlotCm + HeadingCm * (LeadInCm + FMath::Max(0.f, -AheadCm)) : SlotCm;
	FVector ProjectedCm;
	if (ProjectToNavigation(GoalCm, ProjectedCm))
	{
		GoalCm = ProjectedCm;
	}
	DriveTo(GoalCm, ArrivalRadiusCm * 0.5f);

	// What stands in the way is shoved aside on the go.
	const UWorld* World = GetWorld();
	UMAMeleeCombatComponent* Melee = Companion->GetMelee();
	if (Melee && World && World->GetTimeSeconds() >= NextShoveAsideSeconds && ThreatZombie.IsValid() && ThreatDistCm >= 0.f && ThreatDistCm < Melee->ShoveReachCm)
	{
		const FVector WayCm = (ThreatZombie->GetActorLocation() - PawnLocation).GetSafeNormal2D();
		if (FVector::DotProduct(WayCm, (GoalCm - PawnLocation).GetSafeNormal2D()) > 0.3f && !Melee->IsBusy())
		{
			NextShoveAsideSeconds = World->GetTimeSeconds() + 1.0;
			FacePoint(Companion, ThreatZombie->GetActorLocation(), World->GetDeltaSeconds());
			Melee->RequestShove();
		}
	}
	TryCatchUpTeleport(Companion, SlotCm);
}

void AMASurvivorAIController::UpdateLeftBehind(const ASurvivorCharacter* Companion, const ASurvivorCharacter* LeaderChar)
{
	if (Order != EMACompanionOrder::FollowLeader || !LeaderChar)
	{
		bLeftBehind = false;
		return;
	}
	const float LeashCm = !Copy.IsMoving() ? LeashStandCm : Copy.Pace >= EMACompanionPace::Run ? LeashRunCm : LeashWalkCm;
	const float DistCm = static_cast<float>(FVector::Dist2D(Companion->GetActorLocation(), LeaderChar->GetActorLocation()));
	bLeftBehind = DistCm > (bLeftBehind ? LeashCm * 0.6f : LeashCm); // back most of the way before the next fight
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
	ApplyDesiredSpeed(Companion, ASurvivorCharacter::SpeedOf(DistCm > 700.f ? EMASurvivorGait::Run : EMASurvivorGait::Walk));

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
	ApplyDesiredSpeed(Companion, ASurvivorCharacter::SpeedOf(EMASurvivorGait::Walk));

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
		ApplyDesiredSpeed(Companion, ASurvivorCharacter::SpeedOf(EMASurvivorGait::Walk));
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
	ApplyDesiredSpeed(Companion, ASurvivorCharacter::SpeedOf(EMASurvivorGait::Walk)); // their followers copy it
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

	// Low beside a leader who is; sprint only when it is right on top of us.
	SetCrouchDesired(Companion, Order == EMACompanionOrder::FollowLeader && Copy.IsLow());
	const bool bClose = ThreatDistCm >= 0.f && ThreatDistCm < BufferCm * 0.6f;
	ApplyDesiredSpeed(Companion, ASurvivorCharacter::SpeedOf(bClose ? EMASurvivorGait::Sprint : EMASurvivorGait::Run));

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
	ApplyDesiredSpeed(Companion, ASurvivorCharacter::SpeedOf(EMASurvivorGait::Walk));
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
	ApplyDesiredSpeed(Companion, ASurvivorCharacter::SpeedOf(EMASurvivorGait::Walk));
	IdleAtSpot(DeltaSeconds, false);
}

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
		|| GetMoveStatus() == EPathFollowingStatus::Idle // got there, and the goal has moved on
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

void AMASurvivorAIController::ApplyDesiredSpeed(ASurvivorCharacter* Companion, float StandSpeedCmS, float CrouchScale)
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
		SpeedCmS = FMath::Min(SpeedCmS, ASurvivorCharacter::SpeedOf(EMASurvivorGait::Run) * StaggerScale * StressScale); // P105: no sprint while exhausted
	}
	if (!FMath::IsNearlyEqual(Movement->MaxWalkSpeed, SpeedCmS, 1.f))
	{
		Movement->MaxWalkSpeed = SpeedCmS;
	}
	const float CrouchCmS = ASurvivorCharacter::SpeedOf(EMASurvivorGait::Sneak) * CrouchScale * StaggerScale * StressScale;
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
	// Not through a wall: a slot on the other side of one would be walked to round the block.
	FVector WallCm;
	if (UNavigationSystemV1::NavigationRaycast(GetWorld(), LeaderLocationCm, SlotCm, WallCm))
	{
		SlotCm = LeaderLocationCm + (WallCm - LeaderLocationCm).GetClampedToMaxSize2D(OffsetCm.Size2D()) * 0.85f;
		SlotCm.Z = LeaderLocationCm.Z;
	}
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
