// P060 (ZOM-26 / S052): the survivor's side of a zombie bite grapple, plus the ankle-bite slow.
//
// UMASurvivorGrappleComponent sits on a survivor pawn (added by the pawn's owner; see the P060 report for the
// one-line hookups). It owns everything that is felt in the survivor's body and HUD:
//
//   Grapple lock   While a zombie holds the survivor (UMAZombieCombatComponent on the zombie drives the hold and
//                  its 1.8 s timer), this component mirrors the replicated grapple state, stops the pawn's ground
//                  movement (MaxWalkSpeed 0, on the authority and on the owning client alike) and counts the
//                  struggle taps. The struggle key (E/Space, bound by the pawn) calls RequestStruggleTap(): a
//                  client's tap goes to the server (Server_RequestStruggleTap), where it only counts when the
//                  survivor is not Exhausted (P105) and the tap's stamina spend (SpendStamina) succeeds. At
//                  StruggleTapsToBreak counted taps the zombie combat component breaks the hold with a shove;
//                  when the 1.8 s run out first, it lands the neck bite through P104 instead (ApplyBite). Any
//                  hit on the grappling zombie also breaks the hold (the zombie side listens), and every
//                  break-out grants the survivor GrappleImmunitySeconds (12 s) during which no zombie may start
//                  a new grapple on this survivor -- the anti-chain rule of the plan entry.
//
//   Ankle slow     A crawler's ankle bite (zombie side) calls ApplyAnkleSlow(0.55, 3 s). The slow is replicated
//                  and re-applied here every tick over whatever ApplyGroundSpeed last set (the base speeds are
//                  re-cached whenever something else changes them, so sprint/crouch/exhausted changes mid-slow
//                  keep working and the slow never compounds). This component is the one place that scales the
//                  survivor's speed for zombie attacks; ASurvivorCharacter::ApplyGroundSpeed is not touched.
//
//   Camera punch   The zombie side calls NotifyCameraPunch(Power, Direction) on a claw/ankle/neck hit. The punch
//                  rides replicated serial numbers; the delegate fires on the victim's own machine only (the
//                  safe hook for a camera shake/punch in the HUD or camera layer, which owns the actual shake).
//
// Server-authoritative: every state change is made on the server (the zombie combat component calls the
// Authority* functions here); clients only mirror and send taps. Replicated state: the grapple lock, the tap
// count, the slow window and scale, the immunity window and the punch serial.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "MASurvivorGrappleComponent.generated.h"

class AActor;
class APawn;

/** How a grapple hold ended (also the zombie combat component's vocabulary). */
UENUM(BlueprintType)
enum class EMAGrappleBreakReason : uint8
{
	None,
	TappedOut,     // the survivor mashed the struggle key free: a shove follows (zombie side)
	Hit,           // a bullet or melee hit landed on the grappling zombie
	Knockdown,     // the grappling zombie was knocked down
	GrapplerDied,  // the grappling zombie died (or was pooled) mid-hold
	BiteLanded,    // the 1.8 s ran out: the neck bite landed and the hold let go
	Ended          // any other end (pool reset, forced break): no bite, no immunity of its own
};

/** A grapple lock started on this survivor (every machine that owns the pawn's view; authority on a listen host). */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FMAGRappleStartedSignature, AActor*, Grappler);
/** The hold ended: how, and whether the neck bite landed (BiteLanded). For the struggle animation / sound hooks. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FMAGRappleEndedSignature, AActor*, Grappler, EMAGrappleBreakReason, Reason, bool, bBiteLanded);
/** A struggle tap counted (the HUD's mash meter). */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FMAGStruggleProgressSignature, int32, Taps, int32, Required);
/** This survivor was hit and its camera should punch: Power 0..1 (claw ~0.5, ankle ~0.35, neck bite 1), Direction the way the blow travelled. Fires on the victim's machine only. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FMAGCameraPunchSignature, float, Power, FVector, Direction);

UCLASS(ClassGroup = (MakeAlive), meta = (BlueprintSpawnableComponent))
class MAKEALIVE_API UMASurvivorGrappleComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UMASurvivorGrappleComponent();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	/** The grapple component of an actor, nullptr when it has none. */
	static UMASurvivorGrappleComponent* FindOn(const AActor* Actor) { return Actor ? Actor->FindComponentByClass<UMASurvivorGrappleComponent>() : nullptr; }

	// ---- Struggle input (any machine) ----------------------------------------------------------------------------

	/**
	 * The struggle key (E/Space while grappled; the pawn binds this, see the report). On the authority (a listen
	 * host's own pawn, an AI companion) the tap is processed at once; on a client it goes to the server, which
	 * decides whether it counts (not Exhausted, stamina for the tap). Returns false when not grappled or when the
	 * tap could not be spent (on a client, only the grapple check is local).
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Grapple")
	bool RequestStruggleTap();

	/** Authority: processes one struggle tap now (the server RPC and AI companions call this). Returns true when the tap counted. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Grapple")
	bool ProcessStruggleTap();

	// ---- Grapple state (the zombie combat component drives these on the server) -----------------------------------

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Grapple")
	bool IsGrappled() const { return bIsGrappled; }

	/** The zombie holding this survivor, nullptr when free. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Grapple")
	AActor* GetGrapplingZombie() const { return GrapplingZombie; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Grapple")
	int32 GetStruggleTapCount() const { return StruggleTapCount; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Grapple")
	bool IsGrappleImmune() const;

	/** Seconds of grapple immunity left (0 when free to be grappled). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Grapple")
	float GetGrappleImmunityRemaining() const;

	/**
	 * Authority (zombie combat): the hold starts. Resets the tap count, records the window, stops the pawn.
	 * DurationSeconds is the zombie side's GrappleDurationSeconds (1.8).
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Grapple")
	void AuthorityBeginGrapple(AActor* Zombie, float DurationSeconds);

	/**
	 * Authority (zombie combat): the hold ends. Restores the pawn's speed at once; grants the immunity window
	 * when bGrantImmunity (every break-out; not when the bite landed).
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Grapple")
	void AuthorityEndGrapple(EMAGrappleBreakReason Reason, bool bGrantImmunity);

	/** Authority: grants GrappleImmunitySeconds of immunity from now (a break-out). */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Grapple")
	void GrantGrappleImmunity();

	// ---- Ankle slow -------------------------------------------------------------------------------------------------

	/**
	 * Authority (zombie combat, ankle bite): slows this survivor to Scale of its ground speeds for DurationSeconds
	 * (0.55 for 3 s). A refresh keeps the longer of the old and new windows.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Grapple|Slow")
	void ApplyAnkleSlow(float Scale, float DurationSeconds);

	/** True while the ankle slow is running (this machine's clock against the replicated window). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Grapple|Slow")
	bool IsSlowed() const { return SlowEndsAt > 0.f && NowSeconds() < SlowEndsAt; }

	/** The slow's speed scale while it runs (1 when not slowed). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Grapple|Slow")
	float GetSlowScale() const { return IsSlowed() ? SlowScale : 1.f; }

	/** Seconds of ankle slow left. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Grapple|Slow")
	float GetSlowRemaining() const { return FMath::Max(0.f, SlowEndsAt - NowSeconds()); }

	// ---- Camera punch hook ------------------------------------------------------------------------------------------

	/**
	 * Authority (zombie combat): this survivor was hit; punch its camera by Power (0..1) along Direction. Rides
	 * the replicated punch serial so only the victim's own machine fires OnCameraPunch.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Grapple|Camera")
	void NotifyCameraPunch(float Power, const FVector& Direction);

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Grapple")
	FMAGRappleStartedSignature OnGrappleStarted;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Grapple")
	FMAGRappleEndedSignature OnGrappleEnded;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Grapple")
	FMAGStruggleProgressSignature OnStruggleProgress;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Grapple|Camera")
	FMAGCameraPunchSignature OnCameraPunch;

	// ---- Tuning -----------------------------------------------------------------------------------------------------

	/** Counted taps that break the hold early (with the zombie-side shove). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Grapple|Struggle", meta = (ClampMin = "1"))
	int32 StruggleTapsToBreak = 3;

	/** Stamina one counted tap spends (through the survivor's SpendStamina: the regen pauses, and 0 starts Exhausted). A tap that cannot be paid does not count. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Grapple|Struggle", meta = (ClampMin = "0"))
	float StruggleTapStaminaCost = 6.f;

	/** Immunity after a break-out, seconds: no zombie may start a grapple on this survivor inside it (the anti-chain rule). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Grapple|Struggle", meta = (ClampMin = "0", Units = "s"))
	float GrappleImmunitySeconds = 12.f;

protected:
	UFUNCTION(Server, Reliable)
	void Server_RequestStruggleTap();

	UFUNCTION()
	void OnRep_GrappleState();

	UFUNCTION()
	void OnRep_Slow();

	UFUNCTION()
	void OnRep_StruggleTaps();

	UFUNCTION()
	void OnRep_CameraPunch();

private:
	float NowSeconds() const;
	APawn* GetPawn() const;
	/** Re-applies the grapple lock (speed 0) and the ankle slow over the movement component's current bases. Called every tick and on every replicated change. */
	void ApplySpeedOverride();
	/** Fires OnCameraPunch when this machine is the victim's own (a locally controlled pawn, listen host included). */
	void FireCameraPunchIfLocal() const;

	// ---- Replicated state (set on the server by the zombie combat component) ----------------------------------------

	/** The hold: replicated with the zombie and the window so clients lock movement and show the struggle. */
	UPROPERTY(ReplicatedUsing = OnRep_GrappleState)
	bool bIsGrappled = false;

	UPROPERTY(ReplicatedUsing = OnRep_GrappleState)
	TObjectPtr<AActor> GrapplingZombie = nullptr;

	/** Server world time the hold ends (the zombie side's timer is the authority; this is for clocks and HUDs). */
	UPROPERTY(Replicated)
	float GrappleEndsAt = 0.f;

	/** How the last hold ended (replicated so the client's OnGrappleEnded can say it). */
	UPROPERTY(Replicated)
	EMAGrappleBreakReason LastGrappleBreakReason = EMAGrappleBreakReason::None;

	/** Counted struggle taps so far in this hold. */
	UPROPERTY(ReplicatedUsing = OnRep_StruggleTaps)
	int32 StruggleTapCount = 0;

	/** Grapple immunity until this server time (0: none). */
	UPROPERTY(Replicated)
	float GrappleImmuneUntil = 0.f;

	/** Ankle slow: scale first, window second, so a client never sees the window without its scale. */
	UPROPERTY(Replicated)
	float SlowScale = 1.f;

	UPROPERTY(ReplicatedUsing = OnRep_Slow)
	float SlowEndsAt = 0.f;

	/** Camera punch serial: bumped on the server per hit; the victim's machine fires the delegate from OnRep. */
	UPROPERTY(ReplicatedUsing = OnRep_CameraPunch)
	int32 CameraPunchSerial = 0;

	UPROPERTY(Replicated)
	float CameraPunchPower = 0.f;

	UPROPERTY(Replicated)
	FVector CameraPunchDirection = FVector::ZeroVector;

	// ---- Local speed-override cache (never replicated) -------------------------------------------------------------

	/** True while the speeds on the movement component are ours (scaled or zeroed), so a base change is recognised. */
	bool bSpeedOverrideApplied = false;
	/** What the replicated grapple state last looked like on this machine (OnRep de-duplication). */
	bool bLocalGrappled = false;
	TWeakObjectPtr<AActor> LocalGrappler;
	bool bHasCachedBase = false;
	float CachedBaseWalk = 0.f;
	float CachedBaseCrouched = 0.f;
	float LastAppliedWalk = 0.f;
	float LastAppliedCrouched = 0.f;
};
