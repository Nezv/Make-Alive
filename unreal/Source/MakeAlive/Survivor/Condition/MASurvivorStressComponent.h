// P217 (SPECS 2.15, MIND-03): stress, panic and morale driven by the persona profile.
//
// UMASurvivorStressComponent sits on a survivor pawn (added by the pawn's owner; see the P217 report for
// the one-line hookups). It owns one replicated value, Stress 0 to 100, fed on the authority by bites,
// near misses (a zombie within 1 m), companion deaths, hunger, exhaustion and darkness, and decaying
// out in safety. Neuroticism (P215/P216) scales every rise: an unflappable 0.0 rises at 0.55x, a
// perpetual-alarm 1.0 at 1.45x (GetRiseScale). Decay is not scaled.
//
// At the peak (Stress reaches PeakStressStart, default 80) the survivor reacts by their dominant
// defence mechanism (EMAPersonaDefence, the one table in GetDefenceInfo below): humour jokes and
// keeps going, suppression goes quiet with steadier aim, regression freezes briefly with worse aim,
// denial refuses to retreat (IsRefusesRetreat, for the companion AI), and the other six each have
// their own duration, relief, sway/stamina factors and bark line. The persona's mantra fires as
// self-talk at the peak, through OnVoiceLineRequested keyed by VoiceBankId and line id ("mantra"
// for the mantra itself; the defence's own catalogue line for the bark), so P218's bark component
// can play it without this component knowing any audio. Suppression fires the mantra (inner
// self-talk) but no outward bark: it goes quiet.
//
// Multipliers the owning systems read (never written from here): aim sway (the guns/scope) and
// stamina regen (the survivor's TickStamina). Both worsen with the stress level itself and are
// then multiplied by the defence's factor while peaking, so suppression at the peak aims steadier
// than a calm survivor while regression aims far worse. HUD (P116) binds OnStressChanged or polls
// the getters; companions (P185) read IsPeaking/IsFrozen/IsRefusesRetreat/IsQuiet and the peak
// delegates. Morale is the mirror: GetMorale01() is 1 - Stress/100.
//
// Continuous feeds (hunger, darkness, a zombie's distance) arrive through AdvanceStress with
// FMAStressInputs, the same shape as the attribute set's AdvanceVitals: the owner should call it
// about every 0.25 s on the authority. Exhaustion is read from the survivor's own Fatigue when the
// inputs leave it at -1 (there is no hunger attribute yet, so hunger is caller-fed until one
// lands). If nobody calls AdvanceStress for over a second the component's tick feeds it the last
// inputs again (decay by default), so merely adding the component gives calm-down behaviour.
// Bites, near misses and companion deaths are events: NotifyBite, NotifyNearMiss,
// NotifyCompanionDied, or the generic scaled AddStress.
//
// InitFromProfile/InitFromPersonaRoll/InitFromPersonaData/InitWithPersona are the spawn hookups
// (authority): they copy neuroticism, defence, voice bank and mantra from the P216 roll (or the
// P215 asset, or the pawn's replicated profile, which the tick fallback also reads, like the
// skills component). A survivor with no persona still gets the defaults (Suppression, 0.2).
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Data/MASurvivorPersonaData.h"
#include "MASurvivorStressComponent.generated.h"

struct FMAPersonaRoll;
class UMASurvivorAttributeSet;
class UMASurvivorPersonaData;
struct FRolledSurvivor;

/** Stress crossed a value (authority after a change, or a client's OnRep). The HUD binds this (P116). */
DECLARE_MULTICAST_DELEGATE_TwoParams(FMAStressChanged, float /*OldStress*/, float /*NewStress*/);
/** Stress reached the peak: the defence reaction started. Companions (P185) and the HUD bind this. */
DECLARE_MULTICAST_DELEGATE_TwoParams(FMAStressPeakStarted, EMAPersonaDefence /*Defence*/, float /*StressAtPeak*/);
/** The defence reaction ran its course (stress already relieved). */
DECLARE_MULTICAST_DELEGATE_OneParam(FMAStressPeakEnded, EMAPersonaDefence /*Defence*/);
/**
 * A voice line to play (every machine, from the peak): the voice bank, the catalogue line id
 * ("mantra" for the persona's mantra self-talk, or the defence's line from GetDefenceInfo), the
 * defence that fired it and the mantra text (the subtitle/fallback until P218 renders the banks).
 */
DECLARE_MULTICAST_DELEGATE_FourParams(FMAStressVoiceLine, FName /*VoiceBankId*/, FName /*LineId*/, EMAPersonaDefence /*Defence*/, FText /*Mantra*/);

/** What the peak does, per defence mechanism (the one table: GetDefenceInfo). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAStressDefenceInfo
{
	GENERATED_BODY()

	EMAPersonaDefence Defence = EMAPersonaDefence::Suppression;
	/** How long the reaction lasts, s. Regression's freeze is this whole span. */
	float PeakSeconds = 8.f;
	/** Stress taken off when the reaction ends: coping that works (humour, compartmentalisation) relieves most. */
	float StressRelief = 20.f;
	/** Aim sway as a share of the stress-level sway while peaking (below 1: steadier, above 1: worse). */
	float AimSwayFactor = 1.f;
	/** Stamina regen as a share of the stress-level regen while peaking. */
	float StaminaRegenFactor = 1.f;
	/** Movement speed as a share while peaking (0 for regression's freeze). */
	float MovementSpeedFactor = 1.f;
	/** The catalogue line of the defence's bark (tools/P197_Voices_WaveOne/voices lines, all 20 catalogues), NAME_None when it goes quiet. */
	FName VoiceLineId;
	/** True when the reaction is silence outwardly (suppression): no bark, the mantra stays inner self-talk. */
	bool bGoesQuiet = false;
};

/** One AdvanceStress tick's caller-fed feeds (hunger and darkness have no attribute yet). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAStressInputs
{
	GENERATED_BODY()

	/** 0 (fed) to 1 (starving). There is no hunger attribute yet: the caller feeds this when one lands. */
	float Hunger = 0.f;
	/** 0 (lit) to 1 (pitch dark) at the survivor. */
	float Darkness = 0.f;
	/** 0 to 1 exhaustion, or -1 to read the survivor's Fatigue share from their attributes (the default). */
	float Exhaustion = -1.f;
	/** Distance to the nearest zombie in cm, or -1 when none is known. Under 100 cm feeds the near-presence rate. */
	float NearestZombieCm = -1.f;
	/** In a safehouse (or otherwise safe): the fast decay applies. */
	bool bInSafety = false;
};

UCLASS(ClassGroup = (MakeAlive), meta = (BlueprintSpawnableComponent))
class MAKEALIVE_API UMASurvivorStressComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UMASurvivorStressComponent();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	/** The stress component of an actor, nullptr when it has none. */
	static UMASurvivorStressComponent* FindOn(const AActor* Actor) { return Actor ? Actor->FindComponentByClass<UMASurvivorStressComponent>() : nullptr; }

	/** How fast stress rises for a neuroticism: 0.55 at 0, 1.0 at 0.5, 1.45 at 1 (the one scale). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress")
	static float GetRiseScale(float Neuroticism);

	/** The peak reaction of one defence (the one table; see FMAStressDefenceInfo). */
	static FMAStressDefenceInfo GetDefenceInfo(EMAPersonaDefence Defence);

	/** The catalogue line id of the mantra self-talk (P218 renders it from the persona's Mantra). */
	static FName GetMantraLineId() { return TEXT("mantra"); }

	// ---- Spawn (authority) ------------------------------------------------------------------------------------

	/** Authority: starts from the persona of a rolled survivor profile (FRolledSurvivor::Persona). */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Stress")
	void InitFromProfile(const FRolledSurvivor& Profile);

	/** Authority: starts from a P216 persona roll. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Stress")
	void InitFromPersonaRoll(const FMAPersonaRoll& Roll);

	/** Authority: starts from a seeded P215 persona asset (a stray NPC spawned from one directly). */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Stress")
	void InitFromPersonaData(const UMASurvivorPersonaData* Persona);

	/** Authority: the low-level spawn values the three above copy (also the test's entry). Resets stress. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Stress")
	void InitWithPersona(FName PersonaId, FName VoiceBankId, EMAPersonaDefence Defence, float Neuroticism, const FText& Mantra);

	/** True once an Init ran on the authority (local bookkeeping; clients read the replicated fields). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress")
	bool IsInitialized() const { return bInitialized; }

	// ---- Feeds (authority) --------------------------------------------------------------------------------------

	/** A bite landed (the grapple's ApplyBite site): BiteStress, scaled by neuroticism. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Stress|Feeds")
	void NotifyBite();

	/**
	 * A zombie came within 1 m (perception/hookup may call this every tick while close; the
	 * NearMissCooldownSeconds gate keeps it one hit per encounter). The continuous
	 * near-presence rate in AdvanceStress does the lingering part.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Stress|Feeds")
	void NotifyNearMiss();

	/** A companion of this survivor died: CompanionDeathStress, scaled. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Stress|Feeds")
	void NotifyCompanionDied();

	/** Any other scare (a screamer's shriek, a horde spotted): BaseAmount scaled by neuroticism. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Stress|Feeds")
	void AddStress(float BaseAmount);

	/** Unscaled relief (being reassured, a quiet moment): takes Amount off, never below 0. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Stress|Feeds")
	void RelieveStress(float Amount);

	/**
	 * Time (call about every 0.25 s on the authority): hunger, darkness, exhaustion and a
	 * zombie inside 1 m feed stress at their per-second rates (scaled by neuroticism);
	 * otherwise it decays, fast in safety, slow out of it. Also runs the peak timer.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Stress|Feeds")
	void AdvanceStress(float DeltaSeconds, const FMAStressInputs& Inputs);

	// ---- Reads (every machine) ----------------------------------------------------------------------------------

	/** Stress 0 to 100 (replicated). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress")
	float GetStress() const { return Stress; }

	/** Stress as a share, 0 to 1 (the HUD bar). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress")
	float GetStress01() const { return FMath::Clamp(Stress / 100.f, 0.f, 1.f); }

	/** Morale, the mirror of stress: 1 calm to 0 at the peak's ceiling. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress")
	float GetMorale01() const { return 1.f - GetStress01(); }

	/** The persona's defence mechanism (replicated; what the peak will do). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress")
	EMAPersonaDefence GetDefence() const { return Defence; }

	/** The persona's neuroticism 0 to 1 (replicated). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress")
	float GetNeuroticism() const { return Neuroticism; }

	/** The persona's voice bank (replicated; P218 keys the banks by it). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress")
	FName GetVoiceBankId() const { return VoiceBankId; }

	/** The persona's mantra (replicated; the self-talk fired at the peak). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress")
	FText GetMantra() const { return Mantra; }

	/** The peak reaction is running (replicated). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress")
	bool IsPeaking() const { return bPeaking; }

	/** Seconds of the peak reaction left (replicated; 0 when not peaking). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress")
	float GetPeakSecondsRemaining() const { return bPeaking ? PeakSecondsRemaining : 0.f; }

	/** Regression at the peak: frozen (the owner stops the pawn; companions read this, P185). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress")
	bool IsFrozen() const { return bPeaking && Defence == EMAPersonaDefence::Regression; }

	/** Denial at the peak: refuses to retreat (the companion AI reads this instead of falling back, P185). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress")
	bool IsRefusesRetreat() const { return bPeaking && Defence == EMAPersonaDefence::Denial; }

	/** Suppression at the peak: quiet outwardly (no bark; the mantra stays inner self-talk). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress")
	bool IsQuiet() const { return bPeaking && GetDefenceInfo(Defence).bGoesQuiet; }

	/** One line with the mind and the stress, for logs and the test. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress")
	FString DescribeStress() const;

	/** Fired when the stress value changes (server, or a client's OnRep): the HUD binds this (P116). */
	FMAStressChanged OnStressChanged;
	/** Fired at the peak start on every machine: defence reaction begin (P185 companions, P218 barks). */
	FMAStressPeakStarted OnPeakStarted;
	/** Fired when the peak reaction ends, on every machine. */
	FMAStressPeakEnded OnPeakEnded;
	/** Fired at the peak start on every machine: play this voice-bank line (mantra first, then the defence's bark unless it goes quiet). */
	FMAStressVoiceLine OnVoiceLineRequested;

	// ---- Multipliers the owning systems read --------------------------------------------------------------------

	/** Aim sway as a share of the calm sway: worse with stress, then times the defence factor at the peak. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress|Effects")
	float GetAimSwayMultiplier() const;

	/** Stamina regen as a share of the usual: worse with stress, then times the defence factor at the peak. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress|Effects")
	float GetStaminaRegenMultiplier() const;

	/** Movement speed as a share while peaking (0 frozen by regression, 1 otherwise and when calm). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress|Effects")
	float GetMovementSpeedMultiplier() const;

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress|Effects")
	float ScaleAimSway(float BaseSway) const { return BaseSway * GetAimSwayMultiplier(); }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Stress|Effects")
	float ScaleStaminaRegen(float BasePerSecond) const { return BasePerSecond * GetStaminaRegenMultiplier(); }

	/**
	 * The no-PIE test (P217): the same scripted ambush (a bite, a near miss, a zombie inside
	 * 1 m, darkness, hunger and exhaustion, then safety) on two of the 20 personas (m9 the
	 * Denial addict at 0.85 neuroticism, f7 the Suppression senior NCO at 0.20), plus a
	 * suppression peak, a regression freeze and the safety decay. Returns the log with the
	 * stress curves and "CHECKS: n passed, m failed" (MA.StressTest prints it in game).
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Stress")
	static FString RunStressSelfTest();

	// ---- Tuning: sources (base points, before the neuroticism scale) ---------------------------------------------

	/** Stress reaches the peak reaction here. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Peak", meta = (ClampMin = "0", ClampMax = "100"))
	float PeakStressStart = 80.f;
	/** The peak re-arms only once stress has fallen below this (hysteresis, so a peak cannot chain). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Peak", meta = (ClampMin = "0", ClampMax = "100"))
	float PeakRearmBelow = 55.f;
	/** Seconds after a peak ends before the next one may start (with the re-arm above). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Peak", meta = (ClampMin = "0", Units = "s"))
	float PeakCooldownSeconds = 15.f;

	/** One bite. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Sources", meta = (ClampMin = "0"))
	float BiteStress = 30.f;
	/** One near miss (a zombie within 1 m event). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Sources", meta = (ClampMin = "0"))
	float NearMissStress = 12.f;
	/** Seconds between counted near misses (the encounter rate limit). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Sources", meta = (ClampMin = "0", Units = "s"))
	float NearMissCooldownSeconds = 5.f;
	/** A companion's death. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Sources", meta = (ClampMin = "0"))
	float CompanionDeathStress = 35.f;

	/** Per second at hunger 1 (starving). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Rates", meta = (ClampMin = "0"))
	float HungerStressPerSecond = 0.6f;
	/** Per second at darkness 1 (pitch dark). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Rates", meta = (ClampMin = "0"))
	float DarknessStressPerSecond = 0.8f;
	/** Per second at exhaustion 1 (the Fatigue share of MaxStamina). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Rates", meta = (ClampMin = "0"))
	float ExhaustionStressPerSecond = 0.5f;
	/** Per second while a zombie is inside NearZombieCm. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Rates", meta = (ClampMin = "0"))
	float NearPresenceStressPerSecond = 3.f;
	/** A zombie this close feeds the near-presence rate (1 m, in cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Rates", meta = (ClampMin = "0", Units = "cm"))
	float NearZombieCm = 100.f;

	/** Decay per second in safety. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Decay", meta = (ClampMin = "0"))
	float SafetyDecayPerSecond = 2.5f;
	/** Decay per second out of safety when nothing is feeding it. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Decay", meta = (ClampMin = "0"))
	float UnsafeDecayPerSecond = 0.35f;

	// ---- Tuning: neuroticism scale and the level effects ----------------------------------------------------------

	/** Rise scale at neuroticism 0. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Mind", meta = (ClampMin = "0"))
	float NeuroticismBaseRise = 0.55f;
	/** Rise scale added per point of neuroticism (0.9: 1.0 at 0.5, 1.45 at 1). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Mind", meta = (ClampMin = "0"))
	float NeuroticismRisePerPoint = 0.9f;
	/** Aim sway at stress 100 as a share over calm (0.6: 1.6x before the defence factor). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Effects", meta = (ClampMin = "0"))
	float AimSwayAtFullStress = 0.6f;
	/** Stamina regen lost at stress 100 (0.35: 0.65x before the defence factor). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Stress|Effects", meta = (ClampMin = "0", ClampMax = "1"))
	float StaminaRegenLossAtFullStress = 0.35f;

protected:
	UFUNCTION()
	void OnRep_StressState(float OldValue);

	UFUNCTION()
	void OnRep_Peaking(bool OldValue);

private:
	/** True on the server, or when the component has no owner (the test): the feeds apply only then. */
	bool IsAuthoritative() const;
	/** The owner's survivor attributes (the survivor pawn first, else any spawned set), or null. */
	UMASurvivorAttributeSet* FindAttributes() const;
	/** Authority fallback for the spawn hookups: initialises from the owner's replicated profile when it is there. */
	bool TryInitFromReadyProfile();

	/** The exhaustion share: the inputs' value, or the attributes' Fatigue share when they leave it at -1. */
	float ExhaustionShareOf(const FMAStressInputs& Inputs) const;
	/** This component's rise scale (its NeuroticismBaseRise/RisePerPoint tuning at its neuroticism). */
	float RiseScale() const;
	/** One AdvanceStress step without the clock bookkeeping (the public call and the tick fallback share it). */
	void AdvanceInternal(float DeltaSeconds, const FMAStressInputs& Inputs);

	/** Sets Stress (clamped), broadcasts OnStressChanged when it moved, then checks the peak. Authority. */
	void SetStress(float NewStress);
	/** Authority: starts the peak reaction (replicated state first, then the delegates and the voice lines). */
	void StartPeak();
	/** Authority: ends the peak reaction, taking the defence's relief off the stress. */
	void EndPeak();
	/** Broadcasts the peak-started delegates and voice lines (the authority at StartPeak, clients in OnRep). */
	void BroadcastPeakStarted();
	/** One line with this component's mind, for the test log. */
	FString DescribeMind() const;

	// ---- Replicated state (set on the authority by the Init* and the feeds) --------------------------------------

	UPROPERTY(ReplicatedUsing = OnRep_StressState)
	float Stress = 0.f;

	/** The base persona this mind grew from ("m9"), NAME_None when unknown. */
	UPROPERTY(Replicated)
	FName PersonaId;

	UPROPERTY(Replicated)
	FName VoiceBankId;

	UPROPERTY(Replicated)
	EMAPersonaDefence Defence = EMAPersonaDefence::Suppression;

	UPROPERTY(Replicated, meta = (ClampMin = "0", ClampMax = "1"))
	float Neuroticism = 0.2f;

	UPROPERTY(Replicated)
	FText Mantra;

	UPROPERTY(ReplicatedUsing = OnRep_Peaking)
	bool bPeaking = false;

	/** Seconds of the peak reaction left (replicated for the HUD; the authority counts it down). */
	UPROPERTY(Replicated)
	float PeakSecondsRemaining = 0.f;

	/** Authority only: an Init has run. */
	bool bInitialized = false;
	/** Authority only: the peak may start (re-armed below PeakRearmBelow, and once the cooldown is over). */
	bool bPeakArmed = true;
	/** Authority only: component clock (s of AdvanceStress/Tick), for the near-miss and peak cooldowns. */
	float StressClock = 0.f;
	/** Authority only: StressClock when the last near miss counted. */
	float LastNearMissClock = -1000.f;
	/** Authority only: StressClock when the peak cooldown ends. */
	float PeakReadyClock = 0.f;
	/** Authority only: the last inputs AdvanceStress saw (the tick fallback replays them). */
	FMAStressInputs LastInputs;
	/** Authority only: seconds since the last AdvanceStress call (the tick fallback's idle gate). */
	float SecondsSinceAdvance = 0.f;
	/** Authority only: tick time not yet spent by the fallback (its 0.25 s steps). */
	float FallbackAccum = 0.f;
	/** Authority/context only: the tick has run (in game the tick drives StressClock, in the test AdvanceStress does). */
	bool bTickSeen = false;
};
