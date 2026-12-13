#pragma once

#include "CoreMinimal.h"
#include "AbilitySystemComponent.h"
#include "AttributeSet.h"
#include "MASurvivorAttributes.generated.h"

struct FRolledSurvivor;

#ifndef ATTRIBUTE_ACCESSORS
#define ATTRIBUTE_ACCESSORS(ClassName, PropertyName) \
	GAMEPLAYATTRIBUTE_PROPERTY_GETTER(ClassName, PropertyName) \
	GAMEPLAYATTRIBUTE_VALUE_GETTER(PropertyName) \
	GAMEPLAYATTRIBUTE_VALUE_SETTER(PropertyName) \
	GAMEPLAYATTRIBUTE_VALUE_INITTER(PropertyName)
#endif

/** What hurt the survivor: decides how much of the damage lingers as Trauma. */
UENUM(BlueprintType)
enum class EMAWoundKind : uint8
{
	Claw,       // zombie claws, blunt hits: lingers only when heavy
	Bite,       // a zombie bite: heavy, bleeds, can infect (P060 grapple calls ApplyBite)
	Fall,       // a hard landing (P028)
	Explosion,  // blast
	Bile,       // bloated zombie's bile: light damage, infects
};

/**
 * P104: the numbers of the survivor's slow vitals, in one place. SPECS has no figures for them (2.1 and 2.5 only ask for
 * State of Decay 2's logic), so these are the first guess to tune, all per survivor and editable on the set.
 *
 * Mapping to SOD2: Trauma shrinks the Health ceiling until a first-aid kit or a safehouse rest; Fatigue shrinks the Stamina ceiling
 * over an outing (switch survivor with TAB); Infection is the Blood Plague, a clock that only a cure stops.
 */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAVitalsTuning
{
	GENERATED_BODY()

	/** Trauma never takes the Health ceiling below this share of MaxHealth: a traumatised survivor is still alive. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Trauma", meta = (ClampMin = "0", ClampMax = "1"))
	float MinEffectiveHealthShare = 0.1f;
	/** A single hit of at least this share of MaxHealth is "heavy" and leaves Trauma (claws, other blunt hits). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Trauma", meta = (ClampMin = "0", ClampMax = "1"))
	float HeavyHitShare = 0.25f;
	/** Share of the Health damage that becomes Trauma, by kind. Falls keep P028's 0.5. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Trauma", meta = (ClampMin = "0"))
	float ClawTraumaShare = 0.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Trauma", meta = (ClampMin = "0"))
	float BiteTraumaShare = 0.4f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Trauma", meta = (ClampMin = "0"))
	float FallTraumaShare = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Trauma", meta = (ClampMin = "0"))
	float ExplosionTraumaShare = 0.6f;
	/** Trauma a safehouse rest heals per second (a full night of 480 s of rest is 48 points). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Trauma", meta = (ClampMin = "0"))
	float RestTraumaPerSecond = 0.1f;
	/** What one first-aid kit heals of Trauma. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Trauma", meta = (ClampMin = "0"))
	float FirstAidTrauma = 35.f;

	/** Health a safehouse rest heals per second (not while a wound bleeds): 480 s of rest is 96. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Trauma", meta = (ClampMin = "0"))
	float RestHealthPerSecond = 0.2f;

	/** Fatigue never takes the Stamina ceiling below this share of MaxStamina. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fatigue", meta = (ClampMin = "0", ClampMax = "1"))
	float MinEffectiveStaminaShare = 0.25f;
	/** Fatigue gained per second at exertion 1 (sprinting, a swing chain). A mixed outing at 0.3 exertion is ~27 after 10 minutes. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fatigue", meta = (ClampMin = "0"))
	float FatiguePerExertionSecond = 0.15f;
	/** Fatigue gained while symptomatic (Infection over InfectionSymptomatic), per second at any exertion, on top. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fatigue", meta = (ClampMin = "0"))
	float SickFatiguePerSecond = 0.05f;
	/** Fatigue a safehouse rest recovers per second (a 480 s night clears 240: all of it). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fatigue", meta = (ClampMin = "0"))
	float RestFatiguePerSecond = 0.5f;

	/** Infection from a zombie bite, and from a bloated zombie's bile. 0 to 100. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Infection", meta = (ClampMin = "0"))
	float BiteInfection = 25.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Infection", meta = (ClampMin = "0"))
	float BileInfection = 10.f;
	/** Infection grows by this per second once there is any (100 points in ~33 minutes unless cured). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Infection", meta = (ClampMin = "0"))
	float InfectionPerSecond = 0.05f;
	/** From here the survivor shows symptoms (extra fatigue); the HUD can warn. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Infection", meta = (ClampMin = "0", ClampMax = "100"))
	float InfectionSymptomatic = 50.f;

	/** Health lost per second while bleeding (SPECS: 1.5 HP/s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bleeding", meta = (ClampMin = "0"))
	float BleedHealthPerSecond = 1.5f;
	/** A blood drip (the trail) is reported every this many seconds of bleeding. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bleeding", meta = (ClampMin = "0.05", Units = "s"))
	float BleedDripInterval = 0.75f;
	/** Chance table for a claw hit to open a wound: 0 to 1, rolled by the caller; the set only stores the answer. Bites always bleed. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bleeding", meta = (ClampMin = "0", ClampMax = "1"))
	float ClawBleedChance = 0.3f;
};

/** One vital changed, on the server (after any change) or on a client (its OnRep). The HUD can bind instead of polling. */
DECLARE_MULTICAST_DELEGATE_ThreeParams(FMAVitalChanged, const FGameplayAttribute& /*Attribute*/, float /*Old*/, float /*New*/);
/** Server: a drip of blood to leave on the ground (Amount is the Health this drip cost). */
DECLARE_MULTICAST_DELEGATE_OneParam(FMABleedDrip, float /*HealthLost*/);
/** Server: Infection reached 100. Whoever owns the survivor decides what turning means (permadeath, a zombie). */
DECLARE_MULTICAST_DELEGATE(FMAInfectionLethal);

/**
 * Replicated GAS attributes for a survivor (S125): vitals plus the four rolled skills (stars, 0 to 5).
 *
 * P104 vitals (State of Decay 2):
 *  - Health is clamped to [0, EffectiveMaxHealth], EffectiveMaxHealth = MaxHealth - Trauma.
 *  - Stamina is clamped to [0, EffectiveMaxStamina], EffectiveMaxStamina = MaxStamina - Fatigue.
 *  - Infection 0..100, Bleeding 0/1 (drains BleedHealthPerSecond).
 * Damage, bites, exertion and time go through the authority-only functions below, as gameplay effects on the owner's ability
 * system. A set that is not on an actor with one ignores them (GAS fatals on an unowned set).
 */
UCLASS()
class MAKEALIVE_API UMASurvivorAttributeSet : public UAttributeSet
{
	GENERATED_BODY()

public:
	UMASurvivorAttributeSet();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void PreAttributeChange(const FGameplayAttribute& Attribute, float& NewValue) override;
	virtual void PreAttributeBaseChange(const FGameplayAttribute& Attribute, float& NewValue) const override;
	virtual void PostAttributeChange(const FGameplayAttribute& Attribute, float OldValue, float NewValue) override;
	virtual void PostGameplayEffectExecute(const FGameplayEffectModCallbackData& Data) override;

	/** Seeds vitals and skill attributes from a rolled survivor profile (authority). */
	void InitFromProfile(const FRolledSurvivor& Profile);

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Health)
	FGameplayAttributeData Health;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Health)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_MaxHealth)
	FGameplayAttributeData MaxHealth;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, MaxHealth)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Stamina)
	FGameplayAttributeData Stamina;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Stamina)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_MaxStamina)
	FGameplayAttributeData MaxStamina;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, MaxStamina)

	/** 0 to MaxHealth: the injury that stays after the Health is gone. Takes Trauma off the Health ceiling. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Trauma)
	FGameplayAttributeData Trauma;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Trauma)

	/** 0 to MaxStamina: the tiredness of the outing. Takes Fatigue off the Stamina ceiling. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Fatigue)
	FGameplayAttributeData Fatigue;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Fatigue)

	/** 0 to 100: Blood Plague. 100 is lethal (OnInfectionLethal). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Infection)
	FGameplayAttributeData Infection;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Infection)

	/** 1 while a wound bleeds, else 0 (an attribute rather than a tag so it replicates with the others). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Bleeding)
	FGameplayAttributeData Bleeding;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Bleeding)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Cardio)
	FGameplayAttributeData Cardio;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Cardio)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Wits)
	FGameplayAttributeData Wits;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Wits)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Fighting)
	FGameplayAttributeData Fighting;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Fighting)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Attributes", ReplicatedUsing = OnRep_Shooting)
	FGameplayAttributeData Shooting;
	ATTRIBUTE_ACCESSORS(UMASurvivorAttributeSet, Shooting)

	/** The numbers (see FMAVitalsTuning). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Vitals")
	FMAVitalsTuning Tuning;

	// ---- derived values (the bars' ceilings) ---------------------------------------------------------------------

	/** MaxHealth - Trauma, never under Tuning.MinEffectiveHealthShare of MaxHealth. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Vitals")
	float GetEffectiveMaxHealth() const;
	/** MaxStamina - Fatigue, never under Tuning.MinEffectiveStaminaShare of MaxStamina. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Vitals")
	float GetEffectiveMaxStamina() const;
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Vitals")
	bool IsBleeding() const { return GetBleeding() > 0.5f; }
	/** Infection at or over Tuning.InfectionSymptomatic. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Vitals")
	bool IsSymptomatic() const { return GetInfection() >= Tuning.InfectionSymptomatic; }
	/** Infection reached 100. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Vitals")
	bool IsInfectionLethal() const { return GetInfection() >= 100.f; }

	// ---- the hooks (authority) -----------------------------------------------------------------------------------

	/**
	 * Damage of a kind: takes Damage off Health, adds the kind's share of it to Trauma (claws and other blunt hits only when
	 * Damage is a heavy hit), adds Bile infection for Bile. Returns the Health actually taken.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Vitals")
	float ApplyWound(float Damage, EMAWoundKind Kind);

	/** A bite (P060's grapple calls this when it lands): bite damage and Trauma, Tuning.BiteInfection, and it starts bleeding. Returns the Health taken. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Vitals")
	float ApplyBite(float BiteDamage);

	/** An explicit infection dose (bile splash, a bite's own scaling, a tainted bandage...). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Vitals")
	void AddInfection(float Amount);

	/** Starts or stops the bleeding (a claw's roll against Tuning.ClawBleedChance is the caller's). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Vitals")
	void SetBleeding(bool bBleed);

	/** One burst of effort that is not a duration, e.g. a swing or a shove: Fatigue += Amount. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Vitals")
	void AddFatigue(float Amount);

	/** Treats: a bandage stops the bleeding. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Vitals")
	void Bandage();
	/** Treats: a first-aid kit stops the bleeding and heals Tuning.FirstAidTrauma of Trauma (and nothing of Health: that is the kit's own heal). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Vitals")
	void ApplyFirstAid();
	/** Treats: a Plague cure (Amount of Infection off, 100 for all). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Vitals")
	void ApplyPlagueCure(float Amount);
	/** A safehouse rest of Seconds: heals Trauma and Fatigue (not Infection, not an open wound), refills the bars. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Vitals")
	void RestAtSafehouse(float Seconds);

	/**
	 * Time (call every frame or every 0.25 s on the authority): bleeding drains Health, Infection grows, effort adds Fatigue.
	 * Exertion is 0 standing or walking to 1 sprinting or fighting flat out.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Vitals")
	void AdvanceVitals(float DeltaSeconds, float Exertion);

	/** One line with every vital, for logs and the test. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Vitals")
	FString DescribeVitals() const;

	/**
	 * The no-PIE test (P104): a bite, claws, a fall and an explosion, an outing at mixed exertion, a bandage, first aid, a cure
	 * and a rest, on sets that each sit on a transient actor with an ability system (spawned in the open world, destroyed after). Returns the log with the Trauma, Fatigue and Infection curves
	 * and the check results ("CHECKS: n passed, m failed").
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Vitals")
	static FString RunVitalsSelfTest();

	FMAVitalChanged OnVitalChanged;
	FMABleedDrip OnBleedDrip;
	FMAInfectionLethal OnInfectionLethal;

protected:
	UFUNCTION() void OnRep_Health(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_MaxHealth(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_Stamina(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_MaxStamina(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_Trauma(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_Fatigue(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_Infection(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_Bleeding(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_Cardio(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_Wits(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_Fighting(const FGameplayAttributeData& OldValue);
	UFUNCTION() void OnRep_Shooting(const FGameplayAttributeData& OldValue);

private:
	/** Adds Delta to an attribute through the owner's ability system (nothing without one); the clamps run in the set's callbacks. */
	void AddToAttribute(const FGameplayAttribute& Attribute, float Delta);
	/** Several additive changes in one instant gameplay effect (so one wound is one effect). */
	void AddToAttributes(const TArray<TPair<FGameplayAttribute, float>>& Changes);
	/** Re-clamps Health and Stamina under the ceilings, Trauma and Fatigue under theirs. */
	void ReclampVitals();
	void BroadcastRep(const FGameplayAttribute& Attribute, const FGameplayAttributeData& OldValue, const FGameplayAttributeData& NewValue);

	float TraumaShareFor(EMAWoundKind Kind) const;
	/** The limits of every vital: Health and Stamina under their ceilings, Trauma and Fatigue under theirs, Infection 0 to 100, Bleeding 0 or 1. */
	void ClampVital(const FGameplayAttribute& Attribute, float& NewValue) const;
	/** The one wound: Damage off Health, the kind's Trauma, ExtraInfection, and Bleeding when bStartBleed, as one effect. Returns the Health lost. */
	float ApplyWoundInternal(float Damage, EMAWoundKind Kind, float ExtraInfection, bool bStartBleed);
	/** True on the server, or when the set has no owner (the test): the clamps and the broadcast of PostAttributeChange apply. */
	bool IsAuthoritative() const;
	/** The owner actor's ability system, or null when the set is not on an actor. */
	UAbilitySystemComponent* FindAbility() const;

	/** Bleeding time not yet reported as a drip, s. */
	float BleedDripClock = 0.f;
	/** Set once OnInfectionLethal fired, so it fires once per infection. */
	bool bLethalAnnounced = false;
};
