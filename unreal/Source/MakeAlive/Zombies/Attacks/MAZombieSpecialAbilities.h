// P061 (ZOM-27 / S047): the two special archetypes' behaviours -- the Screamer's shriek and the HeavyBloated's rupture.
//
// UMAZombieSpecialAbilities sits on an AMAZombieCharacter (added by the pawn's owner; see the P061 report for the
// one-line hookups) and arms itself only when the pawn's archetype is Screamer or HeavyBloated; every other archetype
// is inert. The behaviour per archetype (all numbers are tuning properties below):
//
//   Screamer     Keeps PreferredMinCm..PreferredMaxCm (10-14 m) from its survivor: too close, it backs away with its
//                own movement input; inside the band and shriek-ready, it stands (movement locked, the P060 grapple's
//                speed-cache pattern) and inhales for InhaleSeconds (1.6 s) -- the telegraph: the replicated
//                Inhaling phase, InhaleStartedAt/InhaleEndsAt and the OnInhaleStarted/OnInhaleCancelled delegates are
//                the animation and sound hooks. A clean headshot during the inhale (a Head-zone hit that armour did
//                not deflect) cancels it; so do losing the survivor, a knockdown, death and the pool reset. Finishing
//                the inhale it shrieks: a 150 m UMAAcousticSubsystem event (Custom kind, ShriekPeakEnergy), a flat
//                +ShriekAngerBonus (50) on every zombie that hears it (the bus's own Hear test, walls included:
//                Mass fragments for actor-less entities, the Anger attribute for actor zombies, the screamer itself
//                excluded) on top of the anger processor's own falloff gain for the same event, and a camera punch
//                (the survivor grapple component's NotifyCameraPunch, the existing distortion hook) on survivors
//                inside CameraDistortionRadiusCm, strongest at point blank. Then ShriekCooldownSeconds of cooling
//                down (3 s after a headshot cancel).
//                "Spotting" is the brain snapshot's target when the P059 brain has one; a pawn with no Mass entity
//                has none, so the fallback is this component's own throttled check (the nearest living survivor
//                inside SpotRangeCm, in the 110 degree cone or the 5 m peripheral ring, with a clear ZombieSight
//                trace -- P058's ranges and channel). The fallback also walks the screamer into the band.
//                Distance keeping for Low/Medium Mass zombies is P054's to own (a ring at 10-14 m for this archetype):
//                this component can only steer the actor it sits on, which is also why a Low screamer never shrieks
//                until P054/P063 give the archetype an actor-side rule or a Mass form of this component.
//
//   HeavyBloated 2.2x mass: the skeletal mesh's bodies get SetAllMassScale(MassScale) and the hit reaction's impulse
//                is scaled by BloatedHitReactionImpulseFactor, both restored the moment the pawn is another archetype
//                or back in the pool -- so a light hit shoves and flinches this one far less (the damage component's
//                poise meter itself is unchanged; raising DA_Zombie_HeavyBloated's PoiseStaggerThreshold is the data
//                side of the same resistance, and this component does not edit the damage component). Killed by
//                anything but a clean unarmoured headshot (the killing hit's zone, tracked from the damage
//                component's OnZoneHit; a severed head at death always counts clean) it ruptures: a lingering bile
//                cloud (CloudDurationSeconds) at the torso whose first exposure to a survivor is one Bile wound
//                (BileDamage through P104, so Tuning.BileInfection applies once) plus a camera punch, and whose
//                ticks while they stay inside deal BileTickDamage of plain damage with no further infection dose.
//                The cloud visual is the OnBloatedRuptured hook plus the optional BloatedCloudSystem Niagara spawn
//                (called by name, like the armour spark; empty = hook only). The gore subsystem's own death splatter
//                and puddle already fire on this death through its proxy, pooled as usual.
//
// Authority decides everything (inhale, shriek, rupture, cloud damage); clients mirror the replicated phase, target,
// serials and locations for animation/HUD and spawn the cloud visual. Nothing ticks on a free zombie beyond the
// bind retry, the spot check at SpotCheckIntervalSeconds and, while a cloud lingers, its tick.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "TimerManager.h"
#include "Zombies/Body/MAZombieDamageComponent.h"
#include "MAZombieSpecialAbilities.generated.h"

class AActor;
class AMAZombieCharacter;
class USkeletalMeshComponent;
class USkeletalMesh;
struct FMAAcousticEvent;

/** Which special behaviour this pawn's archetype arms (derived from the pawn, recomputed on every call). */
UENUM(BlueprintType)
enum class EMAZombieSpecialKind : uint8
{
	None,
	Screamer,
	Bloated
};

/** The screamer's replicated phase: the animation hook's main cue. */
UENUM(BlueprintType)
enum class EMAZombieSpecialPhase : uint8
{
	Normal,
	Inhaling,
	CoolingDown
};

/** Why an inhale was cut short (the sound hook stops the gasp on these). */
UENUM(BlueprintType)
enum class EMAZombieInhaleCancelReason : uint8
{
	None,
	Headshot,    // a clean headshot during the inhale: the counterplay window pays off
	TargetLost,  // the survivor died, vanished or left spot range mid-gasp
	Knockdown,   // put on the floor while gasping
	Died,        // killed while gasping (a headshot kill reports Headshot first, this is any other death)
	PoolReset    // parked/reused by the pool
};

/** The inhale began (every machine: authority directly, clients from the replicated phase). Survivor is who it saw. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FMAZombieInhaleStartedSignature, AActor*, Survivor);
/** The inhale was cancelled before the shriek (every machine, as above). */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FMAZombieInhaleCancelledSignature, AActor*, Survivor, EMAZombieInhaleCancelReason, Reason);
/** The shriek went out: where, and its acoustic radius in metres (the sound hook; every machine). */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FMAZombieShriekSignature, FVector, Location, float, RadiusMeters);
/** A bloated ruptured into its bile cloud: where (the torso) and the cloud radius in cm (the visual hook; every machine). */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FMAZombieRuptureSignature, FVector, Location, float, RadiusCm);

UCLASS(ClassGroup = (MakeAlive), meta = (BlueprintSpawnableComponent))
class MAKEALIVE_API UMAZombieSpecialAbilities : public UActorComponent
{
	GENERATED_BODY()

public:
	UMAZombieSpecialAbilities();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	/** The special-abilities component of an actor, nullptr when it has none. */
	static UMAZombieSpecialAbilities* FindOn(const AActor* Actor) { return Actor ? Actor->FindComponentByClass<UMAZombieSpecialAbilities>() : nullptr; }

	// ---- Queries ----------------------------------------------------------------------------------------------------

	/** The behaviour this pawn's archetype arms (None for everyone else). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Special")
	EMAZombieSpecialKind GetSpecialKind() const;

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Special")
	bool IsScreamer() const { return GetSpecialKind() == EMAZombieSpecialKind::Screamer; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Special")
	bool IsBloated() const { return GetSpecialKind() == EMAZombieSpecialKind::Bloated; }

	/** The screamer's replicated phase (Normal when no inhale/shriek cycle is running). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Special|Screamer")
	EMAZombieSpecialPhase GetPhase() const { return Phase; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Special|Screamer")
	bool IsInhaling() const { return Phase == EMAZombieSpecialPhase::Inhaling; }

	/** Seconds of inhale left (0 when not inhaling; this machine's clock against the replicated window). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Special|Screamer")
	float GetInhaleTimeRemaining() const;

	/** Seconds until the next shriek may start (the cooldown; 0 when ready). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Special|Screamer")
	float GetShriekCooldownRemaining() const;

	/** True when a shriek may start now (cooldown run out; the spot/band checks are the tick's). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Special|Screamer")
	bool CanShriekNow() const;

	/** The survivor being inhaled at (nullptr when not inhaling). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Special|Screamer")
	AActor* GetInhaleTarget() const { return InhaleTarget; }

	/** True once this activation has ruptured (clients read the replicated flag). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Special|Bloated")
	bool IsRuptured() const { return bRuptured; }

	/** The last damaging hit was a clean (unarmoured) headshot: the kill-credit the rupture decision reads. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Special|Bloated")
	bool GetLastHitWasCleanHeadshot() const { return bLastHitCleanHeadshot; }

	// ---- Doors (authority; the tick and animation notifies call these) ---------------------------------------------

	/**
	 * Starts the inhale at Target (the spotted survivor; nullptr re-uses the current spot). False: not a screamer,
	 * no authority, dead/knocked down, already inhaling, on cooldown, or no living survivor target.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Special|Screamer")
	bool TryBeginInhale(AActor* Target = nullptr);

	/** Authority: cuts the inhale short now (a headshot calls this internally; an anim notify or a test may too). No-op when not inhaling. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Special|Screamer")
	void CancelInhale(EMAZombieInhaleCancelReason Reason);

	/** Clean slate for a pooled zombie (inhale let go, clouds cleared, mass/restored speeds): the pawn's ReturnToPool hookup calls this (see the report). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Special")
	void ResetForPool();

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie|Special|Screamer")
	FMAZombieInhaleStartedSignature OnInhaleStarted;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie|Special|Screamer")
	FMAZombieInhaleCancelledSignature OnInhaleCancelled;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie|Special|Screamer")
	FMAZombieShriekSignature OnShriekPerformed;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie|Special|Bloated")
	FMAZombieRuptureSignature OnBloatedRuptured;

	// ---- Tuning: screamer distance and spotting ----------------------------------------------------------------------

	/** The band the screamer keeps from its survivor, cm (10-14 m): inside it (and ready) it stops and inhales, closer it backs away. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Screamer|Distance", meta = (ClampMin = "100", Units = "cm"))
	float PreferredMinCm = 1000.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Screamer|Distance", meta = (ClampMin = "100", Units = "cm"))
	float PreferredMaxCm = 1400.f;

	/** The fallback spot's cone range, cm (P058's 18 m cone; the brain snapshot's own target has no range gate here). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Screamer|Spot", meta = (ClampMin = "0", Units = "cm"))
	float SpotRangeCm = 1800.f;

	/** The fallback spot's forward cone, full angle (P058's 110 degrees); inside SpotPeripheralCm any direction counts. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Screamer|Spot", meta = (ClampMin = "0", ClampMax = "360", Units = "deg"))
	float SpotConeDegrees = 110.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Screamer|Spot", meta = (ClampMin = "0", Units = "cm"))
	float SpotPeripheralCm = 500.f;

	/** How often the fallback spot check re-runs (the snapshot target is read every tick). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Screamer|Spot", meta = (ClampMin = "0.05", Units = "s"))
	float SpotCheckIntervalSeconds = 0.25f;

	// ---- Tuning: screamer inhale and shriek --------------------------------------------------------------------------

	/** The telegraph: seconds of inhale before the shriek (the counterplay window). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Screamer|Shriek", meta = (ClampMin = "0.1", Units = "s"))
	float InhaleSeconds = 1.6f;

	/** Seconds between shrieks (the cooling-down phase). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Screamer|Shriek", meta = (ClampMin = "0", Units = "s"))
	float ShriekCooldownSeconds = 8.f;

	/** Cooldown after a headshot cancel: shorter, so interrupting once buys the shooter room but not silence for long. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Screamer|Shriek", meta = (ClampMin = "0", Units = "s"))
	float CancelledInhaleCooldownSeconds = 3.f;

	/** The shriek's acoustic radius, metres (the bus event and the direct anger bonus share it). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Screamer|Shriek", meta = (ClampMin = "1", Units = "m"))
	float ShriekRadiusMeters = 150.f;

	/** The shriek event's loudness at its origin (a gunshot is 1; this drives the anger processor's falloff gain on top of the flat bonus). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Screamer|Shriek", meta = (ClampMin = "0"))
	float ShriekPeakEnergy = 1.f;

	/** Flat anger points added to every zombie that hears the shriek (clamped to 100 by the anger scale). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Screamer|Shriek", meta = (ClampMin = "0"))
	float ShriekAngerBonus = 50.f;

	/** Survivors inside this range get the camera punch/distortion hook (cm; power falls linearly to 0 at the edge). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Screamer|Shriek", meta = (ClampMin = "0", Units = "cm"))
	float CameraDistortionRadiusCm = 3000.f;

	/** Camera punch at point blank (0..1; scaled by the falloff above). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Screamer|Shriek", meta = (ClampMin = "0", ClampMax = "1"))
	float ShriekCameraPunch = 1.f;

	// ---- Tuning: bloated mass and stagger resistance --------------------------------------------------------------------

	/** Body mass scale for a HeavyBloated (2.2x, on the skeletal mesh's bodies: ragdoll and hit-reaction pushes). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Bloated", meta = (ClampMin = "0.1"))
	float BloatedMassScale = 2.2f;

	/** The hit reaction's impulse scale multiplier while bloated (0.45 of the pawn's own: light hits flinch it far less). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Bloated", meta = (ClampMin = "0", ClampMax = "1"))
	float BloatedHitReactionImpulseFactor = 0.45f;

	// ---- Tuning: bloated rupture cloud ----------------------------------------------------------------------------------

	/** Cloud radius, cm (flat distance from the torso point). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Bloated|Cloud", meta = (ClampMin = "10", Units = "cm"))
	float CloudRadiusCm = 350.f;

	/** How long the bile cloud lingers after the rupture, seconds. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Bloated|Cloud", meta = (ClampMin = "0.1", Units = "s"))
	float CloudDurationSeconds = 8.f;

	/** Seconds between cloud damage ticks. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Bloated|Cloud", meta = (ClampMin = "0.05", Units = "s"))
	float CloudTickIntervalSeconds = 0.5f;

	/** First-exposure bile dose: Health damage through ApplyWound(Bile) (Tuning.BileInfection comes with it, once per cloud). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Bloated|Cloud", meta = (ClampMin = "0"))
	float BileDamage = 8.f;

	/** Damage per tick while a survivor stays in the cloud after the first dose (no further infection). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Bloated|Cloud", meta = (ClampMin = "0"))
	float BileTickDamage = 1.5f;

	/** Camera punch of the first bile dose (0..1; the vision hook, with the cloud's own visuals). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Bloated|Cloud", meta = (ClampMin = "0", ClampMax = "1"))
	float BileCameraPunch = 0.4f;

	/** The rupture cloud's Niagara system (called by name through the engine's pooled spawn, skipped when empty or on a dedicated server). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie|Special|Bloated|Cloud", meta = (AllowedClasses = "/Script/Niagara.NiagaraSystem"))
	TSoftObjectPtr<UObject> BloatedCloudSystem;

protected:
	UFUNCTION()
	void OnRep_Phase();

	UFUNCTION()
	void OnRep_Shriek();

	UFUNCTION()
	void OnRep_Rupture();

	UFUNCTION()
	void HandleZombieHit(EMAZombieHitZone Zone, float HealthDamage, bool bArmorDeflected);

	UFUNCTION()
	void HandleZombieKnockdown(FName Bone, FVector Impulse);

	UFUNCTION()
	void HandleZombieDied(AMAZombieCharacter* Zombie);

private:
	/** One lingering bile cloud (authority only; the visual rides the replicated rupture location/serial). */
	struct FLingeringCloud
	{
		FVector Location = FVector::ZeroVector;
		double ExpiresAt = 0.0;
		double NextTickAt = 0.0;
		TArray<TWeakObjectPtr<AActor>> Exposed;
	};

	AMAZombieCharacter* GetZombie() const;
	float NowSeconds() const;
	bool CanAct() const;
	void BindDamageComponent();
	void UnbindDamageComponent();
	void ResetLocalState(bool bNotifyClients);

	// Screamer
	void UpdateSpotCache(AMAZombieCharacter* Zombie);
	AActor* ResolveSnapshotTarget(AMAZombieCharacter* Zombie) const;
	AActor* ScanForSpottedSurvivor(AMAZombieCharacter* Zombie) const;
	void BeginInhale(AActor* Survivor);
	void CompleteInhale();
	void PerformShriek(AActor* Survivor);
	void AddShriekAnger(const FVector& Origin, const FMAAcousticEvent& Event);
	void PunchSurvivorsNearShriek(const FVector& Origin);
	void LockMovement();
	void UnlockMovement();
	void ApplyMovementLock(bool bWantLock);

	// Bloated
	void ApplyBloatedMassIfNeeded(AMAZombieCharacter* Zombie);
	void RuptureBloated(AMAZombieCharacter* Zombie);
	void TickClouds(double Now);
	void ApplyCloudToSurvivors(FLingeringCloud& Cloud);
	void FireRuptureLocally();
	void SpawnCloudVisual(const FVector& At);
	void CheckLocalPhaseTransitions();

	// Replicated state (set on the authority; clients mirror for animation/HUD).
	UPROPERTY(ReplicatedUsing = OnRep_Phase)
	EMAZombieSpecialPhase Phase = EMAZombieSpecialPhase::Normal;

	UPROPERTY(Replicated)
	TObjectPtr<AActor> InhaleTarget = nullptr;

	/** Server time the inhale started/ends (the animation progress hook; the timer is the authority). */
	UPROPERTY(Replicated)
	float InhaleStartedAt = 0.f;

	UPROPERTY(Replicated)
	float InhaleEndsAt = 0.f;

	/** Why the last inhale ended early (None while/after a completed shriek): OnRep_Phase's cancelled cue reads it. */
	UPROPERTY(Replicated)
	EMAZombieInhaleCancelReason LastInhaleCancelReason = EMAZombieInhaleCancelReason::None;

	/** Bumped per shriek so OnRep_Shriek can fire the sound delegate on clients. */
	UPROPERTY(ReplicatedUsing = OnRep_Shriek)
	int32 ShriekSerial = 0;

	UPROPERTY(Replicated)
	FVector ShriekLocation = FVector::ZeroVector;

	/** Bumped per rupture so OnRep_Rupture can spawn the cloud visual on clients. */
	UPROPERTY(ReplicatedUsing = OnRep_Rupture)
	int32 RuptureSerial = 0;

	UPROPERTY(Replicated)
	FVector RuptureLocation = FVector::ZeroVector;

	UPROPERTY(Replicated)
	bool bRuptured = false;

	// Server-only state.
	double NextShriekTime = -1000.0;
	bool bBoundDamage = false;
	bool bWasActivated = false;
	bool bMovementLocked = false;
	bool bHasCachedSpeeds = false;
	float CachedWalkSpeed = 0.f;
	float CachedCrouchedSpeed = 0.f;
	FTimerHandle InhaleTimer;

	// Spot cache (authority; refreshed at SpotCheckIntervalSeconds, the snapshot target every tick).
	double NextSpotCheck = 0.0;
	TWeakObjectPtr<AActor> SpottedSurvivor;
	bool bSpottedByFallback = false;

	// Damage tracking (authority): the kill-credit for the rupture, the headshot cancel for the inhale.
	EMAZombieHitZone LastHitZone = EMAZombieHitZone::Torso;
	bool bLastHitCleanHeadshot = false;

	// Bloated local state (mass/impulse applied on every machine from the replicated archetype).
	TArray<FLingeringCloud> Clouds;
	float AppliedMassScale = 1.f;
	TWeakObjectPtr<USkeletalMeshComponent> MassAppliedMesh;
	TWeakObjectPtr<USkeletalMesh> MassAppliedAsset;
	bool bCapturedImpulseScale = false;
	float OriginalImpulseScale = 0.35f;
	bool bImpulseScaleApplied = false;

	// Local mirror for the phase-transition delegates (fired from Tick, after a replication bunch has fully landed).
	EMAZombieSpecialPhase LocalPhaseSeen = EMAZombieSpecialPhase::Normal;
	TWeakObjectPtr<AActor> LocalInhaleTarget;
	int32 LocalShriekSeen = 0;
	int32 LocalRuptureSeen = 0;
};
