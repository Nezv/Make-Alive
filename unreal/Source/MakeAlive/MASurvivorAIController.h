#pragma once

#include "CoreMinimal.h"
#include "AIController.h"
#include "MASurvivorAIController.generated.h"

class ASurvivorCharacter;

/**
 * P185 (COOP-01 / S056): what a companion was ordered to do. P187's dialogue sets these; TAB possession
 * switching hands a survivor here in FollowLeader. No StateTree asset (UE 5.8's Python cannot author one,
 * found 12-14): the brain is the small state machine below, one Tick-driven update per state, so a
 * StateTree can wrap these states later without changing the orders.
 */
UENUM(BlueprintType)
enum class EMACompanionOrder : uint8
{
	FollowLeader,       // stay in staggered flank formation on the player-held survivor
	HoldAndGuardSpot,   // go to the guard spot and watch it
	RestAtSafehouse,    // go to the rest spot and rest there (recovery ticks while arrived)
};

/** P185: what the brain is doing this tick, for MA.Companion.Debug and future animation/StateTree hooks. */
UENUM(BlueprintType)
enum class EMACompanionBrainState : uint8
{
	WaitingForLeader, // FollowLeader, but nobody is player-held right now: stand and fidget where you are
	Following,        // moving to (or arrived at) the formation slot
	Holding,          // moving to (or arrived at, watching) the guard spot
	Resting,          // at the rest spot, recovering
	AvoidingZombie,   // a zombie inside the buffer: backing off toward the leader (combat itself is P186)
};

/**
 * P185: the companion brain of one unpossessed survivor. Possesses the pawn whenever no player holds it
 * (spawn in Modes, and the recycled controller in the TAB switch), then every tick on the authority:
 * finds the leader (the player-held survivor), keeps a staggered flank slot 2.8-4.5 m behind/beside them
 * (never in their aim line, never parked in a doorway), mirrors their crouch and gait (walk/run), opens
 * closed doors quietly on the way, backs away from zombies inside 3 m toward the leader, and fidgets and
 * looks around instead of standing frozen when arrived. The rolled persona (P216) and the stress
 * component (P217) only nudge spacing and caution a little; there is no balance work (SPECS 2.16).
 * Combat is P186, not this brain. MA.Companion.Debug 1 draws state and target spot; MA.Companion.Enabled 0
 * parks every companion (the safety switch while this is tuned).
 */
UCLASS()
class MAKEALIVE_API AMASurvivorAIController : public AAIController
{
	GENERATED_BODY()

public:
	AMASurvivorAIController();

	virtual void Tick(float DeltaSeconds) override;

	// ---- Orders (P187's dialogue and the TAB hand-over call these) -------------------------------------------------

	/** The current order. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Companion")
	EMACompanionOrder GetOrder() const { return Order; }

	/**
	 * P185: a new order. HoldAndGuardSpot and RestAtSafehouse take the guard/rest spot from the pawn's
	 * current location (the companion holds where it stands); use SetOrderAtSpot to name another spot.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Companion")
	void SetOrder(EMACompanionOrder NewOrder);

	/** P185: a new order with an explicit spot in cm (the guard spot, or the safehouse rest point). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Companion")
	void SetOrderAtSpot(EMACompanionOrder NewOrder, const FVector& SpotCm);

	/** P185: the state the brain ran last tick (MA.Companion.Debug, animation hooks). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Companion")
	EMACompanionBrainState GetBrainState() const { return State; }

	/** P185: the survivor being followed (the player-held one), null when none is held. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Companion")
	ASurvivorCharacter* GetLeaderPawn() const { return Leader.Get(); }

	/** P185: where the brain is heading (formation slot, guard spot or rest spot), cm. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Companion")
	FVector GetTargetSpot() const { return TargetSpotCm; }

	/** P185: arrived at the target spot (the idle fidgets run from here). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Companion")
	bool IsAtTarget() const { return bAtTarget; }

	/**
	 * P185 TAB hand-over: the player just gave this controller's pawn up for a new held survivor.
	 * Enters FollowLeader on NewLeader at once and restores the pawn's pre-switch velocity (HandlePossessionLost
	 * stopped it), so the hand-over lands mid-stride instead of from a standstill. Called by
	 * AMASurvivorPlayerController::Server_SwitchToSurvivor right after Possess.
	 */
	void BeginFollowAfterHandover(ASurvivorCharacter* NewLeader, const FVector& PreservedVelocityCmS);

	/** The order as one word, for logs and the debug draw. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Companion")
	static FString OrderWord(EMACompanionOrder Order);

	/** The brain state as one word, for logs and the debug draw. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Companion")
	static FString StateWord(EMACompanionBrainState State);

protected:
	virtual void OnPossess(APawn* InPawn) override;
	virtual void OnUnPossess() override;

private:
	/** The possessed survivor pawn, null when unpossessed or not a survivor. */
	ASurvivorCharacter* GetSurvivorPawn() const;
	/** The player-held survivor to follow (cached leader first, then the community, then any survivor in the world). */
	ASurvivorCharacter* FindLeader() const;
	/** True when the survivor is dead for good (the game state's fallen list when there is one, else its health). */
	bool IsPawnDead(const ASurvivorCharacter* Companion) const;

	/** One brain tick on the authority: dispatch to the state's update, then the debug draw. */
	void UpdateBrain(float DeltaSeconds);
	void UpdateFollowing(float DeltaSeconds);
	void UpdateHolding(float DeltaSeconds);
	void UpdateResting(float DeltaSeconds);
	void UpdateAvoidingZombie(float DeltaSeconds);
	void UpdateWaitingForLeader(float DeltaSeconds);

	// ---- Movement primitives shared by the states ------------------------------------------------------------------

	/** Walks/runs the pawn to GoalCm (pathfinding, with a clear-line steering fallback off-navmesh). */
	void DriveTo(const FVector& GoalCm, float AcceptanceRadiusCm);
	/** Arrived: brake, then the idle fidgets (look-around; in Hold, slow guard sweeps). */
	void IdleAtSpot(float DeltaSeconds, bool bGuardSweep);
	/** Turns the pawn toward YawDegrees at TurnDegreesPerSecond (idle looks only; movement orients itself). */
	void FaceYaw(float YawDegrees, float DeltaSeconds, float TurnDegreesPerSecond = 90.f);
	/** Sets the walk/sprint speeds for this tick (exhaustion, stagger and the stress peak respected). */
	void ApplyDesiredSpeed(ASurvivorCharacter* Companion, float StandSpeedCmS, bool bCrouched);
	/** Crouches or stands the pawn, only on a change (the leader's crouch, a threat in Hold). */
	void SetCrouchDesired(ASurvivorCharacter* Companion, bool bWantCrouched);
	/** The formation slot for the leader, cm (staggered flank, persona-scaled, never in a doorway). */
	FVector ComputeFormationSlot(ASurvivorCharacter* LeaderChar) const;
	/** The pawn's stable formation rank among the leader's companions (1-based, by community order). */
	int32 FormationRank(const ASurvivorCharacter* LeaderChar) const;
	/** The persona/stress spacing scale (anxious stays closer, unflappable keeps its distance): about 0.8 to 1.15. */
	float SpacingScale() const;
	/** How close a zombie may come before the companion backs off, cm: 300 scaled by caution (persona and traits). */
	float ZombieBufferCm() const;
	/** Projects a point onto the navmesh (false with no navmesh, or beyond the extent). */
	bool ProjectToNavigation(const FVector& PointCm, FVector& OutCm) const;
	/** True when PointCm stands in a doorway footprint (a door's trigger overlaps it), so no slot may park there. */
	bool IsPointInDoorway(const FVector& PointCm) const;
	/** Opens a closed door quietly when it bars the way to GoalCm (throttled); the door itself gates reach and noise. */
	void TryOpenDoorToward(const FVector& GoalCm);
	/** The stuck catch-up: far behind the leader with no progress, step to the leader's slot on the navmesh. */
	void TryCatchUpTeleport(ASurvivorCharacter* Companion, const FVector& SlotCm);

	/** The throttled nearest-living-zombie scan (ThreatDistCm -1 when none, ThreatLocationCm its place). */
	void RefreshThreatScan(ASurvivorCharacter* Companion, double NowSeconds);
	/** MA.Companion.Debug 1: the state string over the pawn, a marker at the target spot, a line between. */
	void DrawCompanionDebug(ASurvivorCharacter* Companion) const;

	EMACompanionOrder Order = EMACompanionOrder::FollowLeader;
	EMACompanionBrainState State = EMACompanionBrainState::WaitingForLeader;

	TWeakObjectPtr<ASurvivorCharacter> SurvivorPawn;
	TWeakObjectPtr<ASurvivorCharacter> Leader;

	FVector HoldSpotCm = FVector::ZeroVector;   // the guard spot (HoldAndGuardSpot) / rest spot (RestAtSafehouse)
	FVector TargetSpotCm = FVector::ZeroVector; // this tick's goal, for the debug draw
	bool bAtTarget = false;

	FVector LastIssuedGoalCm = FVector::ZeroVector; // the goal last handed to MoveTo (re-issue when it moves)
	double LastMoveIssuedSeconds = -1000.0;
	bool bMoveIssued = false;

	bool bCrouchApplied = false; // what the pawn is actually doing (only call Crouch/UnCrouch on a change)

	double NextThreatScanSeconds = 0.0;   // the zombie scan cadence (0.25 s)
	float ThreatDistCm = -1.f;            // nearest living zombie, cm (-1: none known)
	FVector ThreatLocationCm = FVector::ZeroVector;
	double ThreatClearSinceSeconds = -1.0; // world time the buffer last cleared (the avoid hysteresis)

	double NextDoorScanSeconds = 0.0; // the blocking-door check cadence (0.5 s, while moving)

	double NextFidgetSeconds = 0.0; // when the idle look changes next
	float FidgetYawDegrees = 0.f;   // where the idle look points now
	bool bFidgetReady = false;      // FidgetYawDegrees holds a first look

	FVector ProgressAnchorCm = FVector::ZeroVector; // for the stuck catch-up: place and time of last real progress
	double ProgressAnchorSeconds = 0.0;
};
