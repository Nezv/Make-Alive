#pragma once

#include "CoreMinimal.h"
#include "AIController.h"
#include "Survivor/Companions/MACompanionLead.h"
#include "Survivor/Companions/MACompanionCombatEvaluator.h" // P186: the combat evaluator's inputs/decision (pure scoring)
#include "NightGunsEvents.h"               // P186: HandleGunShotEvent's FNightGunEvent parameter
#include "MASurvivorAIController.generated.h"

class ASurvivorCharacter;
class UMACompanionCombatEvaluator;
class UNightGunsComponent;

/**
 * P185 (COOP-01 / S056): what a companion was ordered to do. P187's dialogue sets these; TAB possession
 * switching hands a survivor here in FollowLeader. No StateTree asset (UE 5.8's Python cannot author one,
 * found 12-14): the brain is the small state machine below, one Tick-driven update per state, so a
 * StateTree can wrap these states later without changing the orders.
 */
UENUM(BlueprintType)
enum class EMACompanionOrder : uint8
{
	FollowLeader,       // stay in staggered flank formation on the leader (the player-held survivor, or an explicit AI group leader, P269)
	HoldAndGuardSpot,   // go to the guard spot and watch it
	RestAtSafehouse,    // go to the rest spot and rest there (recovery ticks while arrived)
	Roam,               // P269: walk to the roam goal (set by the NPC group subsystem) and idle there; pause faces a point
};

/** P185: what the brain is doing this tick, for MA.Companion.Debug and future animation/StateTree hooks. */
UENUM(BlueprintType)
enum class EMACompanionBrainState : uint8
{
	WaitingForLeader, // FollowLeader, but nobody is player-held right now: stand and fidget where you are
	Following,        // moving to (or arrived at) the formation slot
	Holding,          // moving to (or arrived at, watching) the guard spot
	Resting,          // at the rest spot, recovering
	AvoidingZombie,   // a zombie inside the buffer and the companion shouldn't fight: backing off toward the leader (P186)
	Fighting,         // P186: melee/shove (or, when the noise rules allow, the gun) on the combat target
	Rescuing,         // P186: the leader is bite-grappled: sprinting to the grappler to get it off
	Bandaging,        // P186: hurt or bleeding, out of swing range: stopping to bandage
	Roaming,          // P269: moving to (or arrived at) the roam goal
	RoamPaused,       // P269: roam held by the group subsystem (the player or another group came close): standing, facing the pause point
	Talking,          // P187: the player is talking to this survivor: standing, facing the speaker, orders/combat paused
};

/**
 * P185: the companion brain of one unpossessed survivor. Possesses the pawn whenever no player holds it
 * (spawn in Modes, and the recycled controller in the TAB switch), then every tick on the authority:
 * finds the leader (the player-held survivor), keeps a staggered flank slot 2.8-4.5 m behind/beside them
 * (never in their aim line, never parked in a doorway), mirrors their crouch and gait (walk/run), opens
 * closed doors quietly on the way, backs away from zombies inside 3 m toward the leader, and fidgets and
 * looks around instead of standing frozen when arrived. The rolled persona (P216) and the stress
 * component (P217) only nudge spacing and caution a little; there is no balance work (SPECS 2.16).
 * P186 adds combat on top of the same state machine (no StateTree assets to author): each tick the
 * UMACompanionCombatEvaluator (AI\MACompanionCombatEvaluator) scores the situation into Fighting
 * (silent melee + shove by default; the gun only suppressed / after the player fired loud / 4+
 * frenzied), Rescuing (the leader is bite-grappled: sprint to the grappler and get it off) or
 * Bandaging (hurt or bleeding, out of swing range, a Bandage in the pack); AvoidingZombie stays for
 * when the companion can't or shouldn't fight (hurt, unarmed, persona). A companion grappled itself
 * does struggle taps. MA.Companion.Debug 1 draws state, combat decision and combat target;
 * MA.Companion.Enabled 0 parks every companion (the safety switch while this is tuned).
 * P269: FollowLeader can follow an explicit AI group leader (SetFollowTarget: a stray NPC group's leader,
 * never player-held and never in the community) instead of the player-held survivor, and a group leader takes
 * the Roam order (SetRoamGoal / SetRoamPaused); while its group stays far from the player the NPC group
 * subsystem suspends the brain entirely (SetBrainSuspended) and moves the group on its own 1 Hz timer.
 * P187: while the player talks to this pawn (BeginTalking) the brain stands and faces the speaker (Talking
 * state); every order, the Roam pause and suspension above resume unchanged on EndTalking (a fresh order,
 * possession, suspension or roam goal also clears a talk).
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

	/** P186: the zombie this tick's combat decision targets (Fighting/Rescuing), null otherwise. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Companion")
	AActor* GetCombatTargetActor() const { return CombatTarget.Get(); }

	/** P186: this tick's combat decision word (None / FightMelee / Shoot / Rescue / BandageSelf / Avoid). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Companion")
	FString GetCombatActionWord() const { return UMACompanionCombatEvaluator::ActionWord(LastCombatDecision.Action); }

	/**
	 * P185 TAB hand-over: the player just gave this controller's pawn up for a new held survivor.
	 * Enters FollowLeader on NewLeader at once and restores the pawn's pre-switch velocity (HandlePossessionLost
	 * stopped it), so the hand-over lands mid-stride instead of from a standstill. Called by
	 * AMASurvivorPlayerController::Server_SwitchToSurvivor right after Possess.
	 */
	void BeginFollowAfterHandover(ASurvivorCharacter* NewLeader, const FVector& PreservedVelocityCmS);

	/**
	 * P269: FollowLeader follows this survivor instead of the player-held one (a stray NPC group's AI leader:
	 * any survivor pawn, player-held or not). FormationRankHint is this pawn's stable slot rank among that
	 * leader's followers (1-based; 0 = fall back to the community rank). Null clears the explicit target.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Companion")
	void SetFollowTarget(ASurvivorCharacter* NewLeader, int32 FormationRankHint = 0);

	/** P269: drops the explicit follow target (the player-held survivor leads again). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Companion")
	void ClearFollowTarget();

	/** P269: the explicit AI leader being followed, null when following the player-held survivor instead. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Companion")
	ASurvivorCharacter* GetExplicitLeader() const { return ExplicitLeader.Get(); }

	/** P269: the leader's roam goal, cm (where Roam walks to; the NPC group subsystem names POIs here). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Companion")
	FVector GetRoamGoal() const { return RoamGoalCm; }

	/**
	 * P269: the leader roams to GoalCm (order Roam, any roam pause cleared). The group subsystem advances the
	 * goal (next POI, rest, search) from IsAtTarget and the pawn's place; combat states still interrupt Roam
	 * exactly as they interrupt the other orders and resume it after (P186).
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Companion")
	void SetRoamGoal(const FVector& GoalCm);

	/**
	 * P269: holds (true) or releases (false) a roaming leader where it stands, facing FacePointCm while held
	 * (the player group or another stray group came within 20 m; P187 talks later). No effect off the Roam order.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Companion")
	void SetRoamPaused(bool bPaused, const FVector& FacePointCm = FVector::ZeroVector);

	/**
	 * P269 far-group suspension: while suspended, Tick does nothing (no threat scan, no MoveTo) and the NPC
	 * group subsystem moves the pawn on its 1 Hz timer instead. Resuming re-issues movement and the threat scan.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Companion")
	void SetBrainSuspended(bool bSuspended);

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Companion")
	bool IsBrainSuspended() const { return bBrainSuspended; }

	/**
	 * P187 (FaceSpeaker / pause-while-talking): the player opened a conversation with this pawn. The brain
	 * pauses where it stands (no movement, no combat overlay, gun trigger released) and faces SpeakerPawn;
	 * the order is untouched and resumes on EndTalking. Called on the authority by the player controller's
	 * dialogue RPCs; a dead/grappled/frozen pawn still runs those early-outs first (UpdateBrain).
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Companion")
	void BeginTalking(ASurvivorCharacter* SpeakerPawn);

	/** P187: the conversation ended: resume the order (movement is re-decided next tick). Idempotent. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Companion")
	void EndTalking();

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Companion")
	bool IsTalking() const { return bTalking; }

	/** P187: the survivor being talked to (the player-held pawn while the dialogue is up), null otherwise. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Companion")
	ASurvivorCharacter* GetTalkSpeaker() const { return TalkSpeaker.Get(); }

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
	/** The leader to follow: the explicit AI leader when one is set (dead explicit leader: nobody, never the player), else the player-held survivor (cached, then the community, then any). */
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
	void UpdateRoaming(float DeltaSeconds);      // P269: roam goal / roam pause (the group leader)
	void UpdateFighting(float DeltaSeconds);   // P186: melee/shove (or the gun, when allowed) on CombatTarget
	void UpdateRescuing(float DeltaSeconds);   // P186: sprint to the grappler, shove/swing it off the leader
	void UpdateBandaging(float DeltaSeconds);  // P186: stand out of swing range and bandage
	void UpdateTalking(float DeltaSeconds);    // P187: stand, face the speaker, nothing else (orders resume after)

	// ---- Movement primitives shared by the states ------------------------------------------------------------------

	/** Walks/runs the pawn to GoalCm (pathfinding, with a clear-line steering fallback off-navmesh). */
	void DriveTo(const FVector& GoalCm, float AcceptanceRadiusCm);
	/** Arrived: brake, then the idle fidgets (look-around; in Hold, slow guard sweeps). */
	void IdleAtSpot(float DeltaSeconds, bool bGuardSweep);
	/** Turns the pawn toward YawDegrees at TurnDegreesPerSecond (idle looks only; movement orients itself). */
	void FaceYaw(float YawDegrees, float DeltaSeconds, float TurnDegreesPerSecond = 90.f);
	/** Sets the speeds for this tick, upright and crouched (exhaustion, stagger and the stress peak respected). */
	void ApplyDesiredSpeed(ASurvivorCharacter* Companion, float StandSpeedCmS, float CrouchScale = 1.f);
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
	/** P272: the companion and the one it follows walk through each other (each capsule's move ignores the other),
	 *  so a companion standing on a stair or in a doorway never stops its leader; nullptr undoes the pair. */
	void PassThroughLeader(ASurvivorCharacter* NewLeader);
	/** P372: following a leader who has stopped, and one who goes. */
	void StopWithLeader(ASurvivorCharacter* Companion, ASurvivorCharacter* LeaderChar, float DeltaSeconds);
	void GoWithLeader(ASurvivorCharacter* Companion, ASurvivorCharacter* LeaderChar);
	/** P372: so far behind a leader that ordinary fights are left alone until caught up. */
	void UpdateLeftBehind(const ASurvivorCharacter* Companion, const ASurvivorCharacter* LeaderChar);

	// ---- P372: weapons ----------------------------------------------------------------------------------------------

	/** One of the player's own group (not a stray, whose group keeps its own ways and shows no guns). */
	bool IsPlayersCompanion(const ASurvivorCharacter* Companion) const;
	/** Gives the companion its guns once, draws or puts away as the leader has, and reloads when there is time. */
	void UpdateWeapon(ASurvivorCharacter* Companion);
	/** The pawn's guns when they are in its hands, else null. */
	UNightGunsComponent* DrawnGun(const ASurvivorCharacter* Companion) const;
	/** The survivors this pawn stands up for: the player's group, or a stray's leader. */
	void GroupMembers(TArray<ASurvivorCharacter*, TInlineAllocator<8>>& Out) const;
	/** No wall and no friend between the gun's eye and the point. */
	bool IsLineOfFireClear(const ASurvivorCharacter* Companion, const AActor* Target, const FVector& EyeCm, const FVector& AimPointCm) const;

	/** P186: gathers this tick's combat inputs (vitals, skills, weapons, leader, the threat scan) for the evaluator. */
	void BuildCombatInputs(ASurvivorCharacter* Companion, ASurvivorCharacter* LeaderChar, double NowSeconds, FMACompanionCombatInputs& OutInputs) const;
	/** P186: closes on TargetZombie to swing/shove range, faces it and attacks (shared by Fighting/Rescuing). */
	void EngageMeleeTarget(ASurvivorCharacter* Companion, AActor* TargetZombie, float DeltaSeconds, bool bRescue);
	/**
	 * Shoots TargetZombie at AimPointCm with the gun in the pawn's hands, from where it stands. False when no gun is
	 * drawn: this never draws one (P372). True when the gun had this tick, firing or not.
	 */
	bool TryShootTarget(ASurvivorCharacter* Companion, AActor* TargetZombie, const FVector& AimPointCm, float DeltaSeconds);
	/** P186: pairs off any trigger/aim this brain set (state exit, unpossess, reload). */
	void ReleaseGunTrigger();
	/** P186: turns toward PointCm quickly (combat facing; idle looks use FaceYaw's slower rate). */
	void FacePoint(ASurvivorCharacter* Companion, const FVector& PointCm, float DeltaSeconds, float TurnDegreesPerSecond = 720.f);
	/** P186: where between chest and head to aim at a zombie (the decision's AimHeadFraction). */
	FVector AimPointOnZombie(AActor* ZombieActor, float HeadFraction) const;
	/** P186: binds/unbinds the world gun events (the "player fired loud first" signal below). */
	void BindGunEvents();
	void UnbindGunEvents();
	/** A gun fired in the world: the leader's shot frees the companions' guns for a while. */
	UFUNCTION()
	void HandleGunShotEvent(const FNightGunEvent& Event);

	/** The throttled nearest-living-zombie scan (ThreatDistCm -1 when none, ThreatLocationCm its place). */
	void RefreshThreatScan(ASurvivorCharacter* Companion, double NowSeconds);
	/** P281: true when nothing solid blocks the line from the companion's eyes to the target's chest. */
	bool IsTargetInSight(const ASurvivorCharacter* Companion, const AActor* Target) const;
	/** P281: the MA.Debug.Companions status line (throttled): distance to leader, state, target. */
	void LogCompanionDebugLine(const ASurvivorCharacter* Companion);
	/** MA.Companion.Debug 1: the state string over the pawn, a marker at the target spot, a line between. */
	void DrawCompanionDebug(ASurvivorCharacter* Companion);

	EMACompanionOrder Order = EMACompanionOrder::FollowLeader;
	EMACompanionBrainState State = EMACompanionBrainState::WaitingForLeader;

	TWeakObjectPtr<ASurvivorCharacter> SurvivorPawn;
	TWeakObjectPtr<ASurvivorCharacter> Leader;
	TWeakObjectPtr<ASurvivorCharacter> PassLeader; // P272: the leader whose capsule ours ignores (PassThroughLeader)

	// P269: an explicit AI group leader for FollowLeader (SetFollowTarget), the roam goal/pause (SetRoamGoal/
	// SetRoamPaused) and far-group suspension (SetBrainSuspended; the group subsystem moves the pawn instead).
	TWeakObjectPtr<ASurvivorCharacter> ExplicitLeader;
	bool bHasExplicitLeader = false;
	int32 ExplicitFormationRank = 0;
	FVector RoamGoalCm = FVector::ZeroVector;
	bool bRoamPaused = false;
	FVector RoamFacePointCm = FVector::ZeroVector;
	bool bBrainSuspended = false;

	// P187: pause-while-talking (BeginTalking/EndTalking): the speaker pawn faced this tick, order untouched.
	TWeakObjectPtr<ASurvivorCharacter> TalkSpeaker;
	bool bTalking = false;

	FVector HoldSpotCm = FVector::ZeroVector;   // the guard spot (HoldAndGuardSpot) / rest spot (RestAtSafehouse)
	FVector TargetSpotCm = FVector::ZeroVector; // this tick's goal, for the debug draw
	bool bAtTarget = false;

	// P372: what the leader does, copied a moment later.
	FMACompanionLead Copy;
	bool bStopped = false;     // standing because the leader does
	bool bCatchingUp = false;  // one gait faster, until back at the slot
	bool bLeftBehind = false;  // no ordinary fights until caught up
	double NextShoveAsideSeconds = 0.0;

	FVector LastIssuedGoalCm = FVector::ZeroVector; // the goal last handed to MoveTo (re-issue when it moves)
	double LastMoveIssuedSeconds = -1000.0;
	bool bMoveIssued = false;

	bool bCrouchApplied = false; // what the pawn is actually doing (only call Crouch/UnCrouch on a change)

	double NextThreatScanSeconds = 0.0;   // the zombie scan cadence (0.25 s)
	float ThreatDistCm = -1.f;            // nearest living zombie in sight, cm (-1: none known)
	FVector ThreatLocationCm = FVector::ZeroVector;
	double ThreatClearSinceSeconds = -1.0; // world time the buffer last cleared (the avoid hysteresis)

	// P186: what the same scan counts for the evaluator (all from RefreshThreatScan's one pass).
	TWeakObjectPtr<AActor> ThreatZombie;        // the nearest zombie actor (CombatTarget until the evaluator picks another)
	TWeakObjectPtr<AActor> LeaderThreatZombie;  // nearest zombie to the leader (the "help the leader" target)
	FVector LeaderThreatLocationCm = FVector::ZeroVector;
	float LeaderThreatDistCm = -1.f;
	int32 NearbyZombieCount = 0;    // living activated zombies within the evaluator's CombatScanCm of this pawn
	int32 FrenziedNearbyCount = 0;  // ... of those, frenzied (zombie brain snapshot; actor zombies only)
	int32 CloseZombieCount = 0;     // ... within shove-crowd range (the shove-over-swing choice)
	bool bThreatHunts = false;      // P372: the nearest one is after somebody of the group
	double LastAttackSeconds = -1000.0; // P372: a zombie last held, or was in reach of, somebody of the group it hunts
	double ShoveLandsSeconds = -1.0;    // P372: a rescuing shove is under way and lands then (-1: none)
	TWeakObjectPtr<ASurvivorCharacter> HeldFriend; // P372: the nearest of the group a zombie holds

	// P186: the evaluator and its last word.
	UPROPERTY()
	TObjectPtr<UMACompanionCombatEvaluator> CombatEvaluator = nullptr;
	FMACompanionCombatDecision LastCombatDecision;
	TWeakObjectPtr<AActor> CombatTarget; // the decision's target (the debug draw's orange sphere)
	double LastTargetSeenSeconds = -1000.0; // a fight is dropped 3 s after its targets were last in sight, whichever they were
	double NextDebugCompanionsLogSeconds = 0.0;

	// P186: bandaging (one attempt per injury; the flag clears on recovery or a fresh bleed).
	double BandageStartSeconds = -1.0; // world time this bandage started (-1: not bandaging)
	bool bBandagedForInjury = false;
	bool bBleedingLastTick = false;
	double NextWouldBandageLogSeconds = 0.0; // throttled "would bandage, none in pack" log

	// P186: the gun (trigger bursts through the pawn's NightGuns component; always paired off).
	bool bGunTriggerHeld = false;
	bool bGunAimHeld = false;
	double NextTriggerOffSeconds = 0.0; // when the current burst ends (then the trigger releases)
	double NextTriggerOnSeconds = 0.0;  // when the next one may begin

	// The leader's shots (UNightGunEvents).
	TWeakObjectPtr<UNightGunEvents> BoundGunEvents;
	bool bGunEventsBound = false;
	double LastLeaderLoudShotSeconds = -1000.0;
	double LastLeaderQuietShotSeconds = -1000.0;
	double NextStruggleTapSeconds = 0.0; // this pawn grappled: the struggle-tap cadence

	double NextDoorScanSeconds = 0.0; // the blocking-door check cadence (0.5 s, while moving)

	double NextFidgetSeconds = 0.0; // when the idle look changes next
	float FidgetYawDegrees = 0.f;   // where the idle look points now
	bool bFidgetReady = false;      // FidgetYawDegrees holds a first look

	FVector ProgressAnchorCm = FVector::ZeroVector; // for the stuck catch-up: place and time of last real progress
	double ProgressAnchorSeconds = 0.0;
};
