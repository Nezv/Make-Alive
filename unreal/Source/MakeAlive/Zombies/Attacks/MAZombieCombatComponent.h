// P060 (ZOM-26 / S052): a zombie's three close-quarters attacks -- claw swipe, crawler ankle bite, bite grapple.
//
// UMAZombieCombatComponent sits on an AMAZombieCharacter (added by the pawn's owner; see the P060 report for the
// one-line hookups). The brain's attack hook (P059: AMAZombieAIController::OnTargetInAttackRange, broadcast at
// most once per 1.1 s inside 155 cm) is bound here in BeginPlay; every attack is decided on the authority:
//
//   Claw swipe     Needs an intact arm (AMAZombieCharacter::CanClaw) and its own 1.1 s cooldown. One swept capsule
//                  (ECC_Pawn: survivor capsules block it, walls stop it) from the swinging hand across the target's
//                  chest. Damage is the zombie's ClawDamage attribute (the archetype's number, already zeroed when
//                  both arms are gone) through P104: ApplyWound(Claw), plus a bleed roll against the survivor's
//                  Tuning.ClawBleedChance and the camera-punch hook on the victim's grapple component.
//   Ankle bite     A crawler's (or legless zombie's) attack: a low swept capsule at the survivor's ankles, the
//                  archetype's BiteDamage scaled by AnkleDamageScale through ApplyWound(Bite) -- Trauma, no
//                  Infection, no bleed -- and ApplyAnkleSlow(0.55, 3 s) on the victim's grapple component.
//   Bite grapple   Frenzied (the brain snapshot, else the Anger attribute past FrenziedAngerLevel), or a close
//                  front lunge (inside FrontLungeRangeCm and facing the target): a short lunge locks zombie and
//                  survivor face to face for GrappleDurationSeconds (1.8 s), both ground speeds stopped. The
//                  survivor mashes the struggle key (its grapple component counts taps, spends Stamina, refuses
//                  taps while Exhausted): TappedOut breaks the hold with a shove (a launch plus poise damage).
//                  Running out the clock -- including being at 0 Stamina / Exhausted the whole time -- lands the
//                  neck bite: NeckBiteDamageScale x BiteDamage through P104's ApplyBite (heavy Health, Trauma,
//                  Infection, bleeding). Any zone hit on the grappling zombie (the damage component's OnZoneHit:
//                  bullets, melee, blasts), a knockdown, its death or its pool return ends the hold at once.
//                  Every break-out grants the survivor its 12 s grapple immunity and starts this zombie's own
//                  grapple cooldown, so a crowd cannot chain-lock one survivor.
//
// The direct Try* functions are the same doors the hook uses, for animation notifies and tests: TryClawSwipe /
// TryAnkleBite run their sweeps when called (an anim notify can time the claw to the hand), TryBiteGrapple checks
// eligibility itself. Grapple state (target, window, last attack kind) replicates; the expiry timer, cooldowns
// and immunity checks are server-only. Nothing here ticks a free zombie: the tick is a bind retry and, while
// grappling, the authority speed lock.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "TimerManager.h"
#include "Combat/MASurvivorGrappleComponent.h"
#include "Zombies/Body/MAZombieDamageComponent.h"
#include "Zombies/Crowd/MAZombieMassFragments.h"
#include "MAZombieCombatComponent.generated.h"

class AActor;
class AMAZombieAIController;
class AMAZombieCharacter;
class UMASurvivorAttributeSet;

/** The last attack this zombie performed (replicated: the animation hook reads it). */
UENUM(BlueprintType)
enum class EMAZombieCombatAttackKind : uint8
{
	None,
	Claw,
	AnkleBite,
	Grapple
};

/** An attack resolved on the authority: the kind, who it hit (nullptr on a whiff/grapple start handled separately), and the Health actually taken. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FMAZombieAttackPerformedSignature, EMAZombieCombatAttackKind, Kind, AActor*, Target, float, HealthTaken);
/** A bite grapple locked on (authority; clients see the replicated state). */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FMAZombieGrappleStartedSignature, AActor*, Survivor);
/** A grapple hold ended (authority): the survivor, how it ended, and whether the neck bite landed. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FMAZombieGrappleEndedSignature, AActor*, Survivor, EMAGrappleBreakReason, Reason, bool, bBiteLanded);

UCLASS(ClassGroup = (MakeAlive), meta = (BlueprintSpawnableComponent))
class MAKEALIVE_API UMAZombieCombatComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UMAZombieCombatComponent();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	/** The combat component of an actor, nullptr when it has none. */
	static UMAZombieCombatComponent* FindOn(const AActor* Actor) { return Actor ? Actor->FindComponentByClass<UMAZombieCombatComponent>() : nullptr; }

	// ---- The brain hook (P059) ------------------------------------------------------------------------------------

	/** Binds this zombie's AI controller attack hook. BeginPlay binds on its own (retrying in Tick until the controller exists); P063 may call this directly. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Combat")
	void BindToAIController(AMAZombieAIController* Controller);

	/**
	 * The controller's OnTargetInAttackRange handler (authority): the target is inside 155 cm. Priority: crawler
	 * ankle bite in its range, then an eligible bite grapple, then the claw swipe when an arm is left.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Combat")
	void HandleTargetInAttackRange(AMAZombieCharacter* Zombie, AActor* Target);

	// ---- The three attacks (authority; the hook and animation notifies call these) ----------------------------------

	/** Claw swipe at Target (the sweep decides the hit; a wall in the way is a miss). False: no authority, no arm, on cooldown, not aimed, or the target is not a survivor. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Combat")
	bool TryClawSwipe(AActor* Target);

	/** Crawler ankle bite at Target (low sweep, damage + the 0.55x / 3 s slow). False: not a crawler, on cooldown, out of range, or the target is not a survivor. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Combat")
	bool TryAnkleBite(AActor* Target);

	/**
	 * Bite grapple on Target when eligible: Frenzied, or a close front lunge. False when grappling already, on
	 * this zombie's grapple cooldown, inside the survivor's immunity, out of range, or the target has no grapple
	 * component / is not a survivor. On success the 1.8 s struggle starts (the survivor's taps decide the end).
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Combat")
	bool TryBiteGrapple(AActor* Target);

	/** Authority: ends the hold now (the survivor's tap-out, a hit, a knockdown, death, a forced break). No-op when not grappling. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Combat")
	void BreakGrapple(EMAGrappleBreakReason Reason);

	/** Clean slate for a pooled zombie (cooldowns ended, any hold let go): the pawn's ReturnToPool hookup calls this (see the report). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Combat")
	void ResetForPool();

	// ---- Queries ----------------------------------------------------------------------------------------------------

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Combat")
	bool IsGrappling() const { return bIsGrappling; }

	/** The survivor being held, nullptr when free. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Combat")
	AActor* GetGrappledSurvivor() const { return GrappledSurvivor; }

	/** The last attack performed (replicated; None before the first). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Combat")
	EMAZombieCombatAttackKind GetLastAttack() const { return LastAttackKind; }

	/** True when the claw cooldown has run out and an arm is left (authority clock; on a client, its own). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Combat")
	bool CanClawSwipeNow() const;

	/** Seconds until the claw can swing again. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Combat")
	float GetClawCooldownRemaining() const;

	/** True when this zombie may try a grapple again (its own cooldown; the survivor's immunity is separate). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Combat")
	bool CanGrappleNow() const;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie|Combat")
	FMAZombieAttackPerformedSignature OnAttackPerformed;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie|Combat")
	FMAZombieGrappleStartedSignature OnGrappleStarted;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie|Combat")
	FMAZombieGrappleEndedSignature OnGrappleEnded;

	// ---- Tuning: claw -------------------------------------------------------------------------------------------------

	/** Seconds between claw swipes (the plan's 1.1 s; also the brain hook's throttle). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Claw", meta = (ClampMin = "0.05", Units = "s"))
	float ClawCooldownSeconds = 1.1f;

	/** The claw connects only inside this centre distance (cm); the controller's attack range is 155. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Claw", meta = (ClampMin = "10", Units = "cm"))
	float ClawRangeCm = 165.f;

	/** The swept capsule's radius (cm) and half-length along the zombie's forward (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Claw", meta = (ClampMin = "1", Units = "cm"))
	float ClawSweepRadiusCm = 18.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Claw", meta = (ClampMin = "1", Units = "cm"))
	float ClawSweepHalfLengthCm = 26.f;

	/** Camera-punch power of a claw hit (0..1) on the victim's machine. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Claw", meta = (ClampMin = "0", ClampMax = "1"))
	float ClawCameraPunch = 0.5f;

	// ---- Tuning: ankle bite -------------------------------------------------------------------------------------------

	/** Seconds between ankle bites. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Ankle", meta = (ClampMin = "0.05", Units = "s"))
	float AnkleCooldownSeconds = 1.1f;

	/** The ankle bite connects only inside this centre distance (cm): a crawler must be right at the feet. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Ankle", meta = (ClampMin = "10", Units = "cm"))
	float AnkleRangeCm = 125.f;

	/** Ankle damage as a share of the zombie's BiteDamage. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Ankle", meta = (ClampMin = "0"))
	float AnkleDamageScale = 0.8f;

	/** The hamstring slow: seconds and speed scale (the plan's 3 s at 0.55x). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Ankle", meta = (ClampMin = "0", Units = "s"))
	float AnkleSlowSeconds = 3.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Ankle", meta = (ClampMin = "0.05", ClampMax = "1"))
	float AnkleSlowScale = 0.55f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Ankle", meta = (ClampMin = "0", ClampMax = "1"))
	float AnkleCameraPunch = 0.35f;

	// ---- Tuning: bite grapple -----------------------------------------------------------------------------------------

	/** Locked struggle length, seconds (the plan's 1.8). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Grapple", meta = (ClampMin = "0.1", Units = "s"))
	float GrappleDurationSeconds = 1.8f;

	/** After any hold ends, seconds before this zombie may grapple again. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Grapple", meta = (ClampMin = "0", Units = "s"))
	float GrappleCooldownSeconds = 8.f;

	/** A Frenzied zombie grapples anywhere inside this range (cm; the hook's 155). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Grapple", meta = (ClampMin = "10", Units = "cm"))
	float GrappleRangeCm = 155.f;

	/** A non-Frenzied zombie grapples only as a close front lunge: inside this range (cm) and facing the target. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Grapple", meta = (ClampMin = "10", Units = "cm"))
	float FrontLungeRangeCm = 115.f;

	/** The front-lunge cone: dot(forward, to target) at least this (0.5 = a 60 degree half-cone). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Grapple", meta = (ClampMin = "-1", ClampMax = "1"))
	float FrontLungeDot = 0.5f;

	/** The lunge at grapple start: cm/s toward the survivor (the lock stops it there). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Grapple", meta = (ClampMin = "0", Units = "cm/s"))
	float GrappleLungeSpeedCmS = 260.f;

	/** Neck-bite damage as a multiple of BiteDamage (2.2x: 33 at the default 15), heavy through ApplyBite. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Grapple", meta = (ClampMin = "0"))
	float NeckBiteDamageScale = 2.2f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Grapple", meta = (ClampMin = "0", ClampMax = "1"))
	float NeckBiteCameraPunch = 1.f;

	/** Anger attribute level that counts as Frenzied when no brain snapshot is bound (P056's threshold is 80). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Grapple", meta = (ClampMin = "0", ClampMax = "100"))
	float FrenziedAngerLevel = 80.f;

	/** The tap-out shove: launch speed away from the survivor, up pop, and poise points (a stagger, like the melee shove's 45). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Shove", meta = (ClampMin = "0", Units = "cm/s"))
	float BreakShoveSpeedCmS = 480.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Shove", meta = (ClampMin = "0", Units = "cm/s"))
	float BreakShoveUpCmS = 140.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Combat|Shove", meta = (ClampMin = "0"))
	float BreakShovePoiseDamage = 45.f;

protected:
	UFUNCTION()
	void OnRep_Grapple();

	UFUNCTION()
	void HandleZombieHit(EMAZombieHitZone Zone, float HealthDamage, bool bArmorDeflected);

	UFUNCTION()
	void HandleZombieKnockdown(FName Bone, FVector Impulse);

	UFUNCTION()
	void HandleZombieDied(AMAZombieCharacter* Zombie);

private:
	AMAZombieCharacter* GetZombie() const;
	float NowSeconds() const;
	bool CanAct() const;
	bool ResolveSurvivor(AActor* Target, UMASurvivorAttributeSet*& OutAttributes);
	bool IsFrenzied() const;
	bool SweepHitsSurvivor(const FVector& CentreA, const FVector& CentreB, const FVector& Axis, float RadiusCm, float HalfLengthCm, AActor*& OutVictim);
	void BeginGrapple(AActor* Survivor);
	void EndGrapple(EMAGrappleBreakReason Reason, bool bGrantImmunity, bool bApplyShove);
	float LandNeckBite(AActor* Survivor, UMASurvivorAttributeSet* Attributes);
	void ExpireGrapple();
	void ShoveZombieOff(AActor* Survivor);
	void BindDamageComponent();
	void UnbindAll();

	UPROPERTY(ReplicatedUsing = OnRep_Grapple)
	bool bIsGrappling = false;

	UPROPERTY(ReplicatedUsing = OnRep_Grapple)
	TObjectPtr<AActor> GrappledSurvivor = nullptr;

	/** Server world time the hold ends (HUDs and the animation hook; the timer is the authority). */
	UPROPERTY(Replicated)
	float GrappleEndsAt = 0.f;

	UPROPERTY(Replicated)
	EMAZombieCombatAttackKind LastAttackKind = EMAZombieCombatAttackKind::None;

	/** Bumped per attack so OnRep_Grapple's neighbours never need a second channel: the kind alone is the animation cue. */
	UPROPERTY(Replicated)
	int32 AttackSerial = 0;

	// Server-only state.
	double NextClawTime = -1000.0;
	double NextAnkleTime = -1000.0;
	double NextGrappleTime = -1000.0;
	bool bNextClawLeft = true;
	bool bBoundController = false;
	bool bBoundDamage = false;
	float PreGrappleWalk = 0.f;
	float PreGrappleCrouched = 0.f;
	bool bHasPreGrappleSpeed = false;

	TWeakObjectPtr<AMAZombieAIController> BoundController;
	FTimerHandle GrappleTimer;
};
