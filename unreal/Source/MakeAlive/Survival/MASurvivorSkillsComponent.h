// P108 (MECH-12 / SPECS 2.4, 2.5): the four State of Decay 2 core skills (Cardio, Wits, Fighting, Shooting).
//
// UMASurvivorSkillsComponent sits on a survivor pawn (added by the pawn's owner; see the P108 report for the
// one-line hookups). It owns the replicated progression the dice only seeded: XP toward the next star and the
// star count itself, 1 to 7 per skill, starting from the rolled stars of FRolledSurvivor (clamped into 1..7,
// so a rolled 0 starts at 1 and a rolled 5 starts at 5, with headroom to grow past the old 5-star card).
//
// Effects are read through the getters below, never written from here into another system's numbers, except the
// two caps the plan states outright: Cardio adds MaxStamina and Fighting adds MaxHealth. Those two are applied
// on the authority through the survivor's ability system (so they replicate with the GAS attributes, and the
// current value gains the same amount: a level-up tops up, and a new survivor starts full at the boosted cap).
// The GAS Cardio/Wits/Fighting/Shooting attributes (the rolled stars) are mirrored to the live star count on
// the authority, so a reader of the attribute set sees the same 1..7. Everything else is a multiplier the owning
// system applies: sprint/swim stamina costs (the survivor's TickStamina), search duration / fast-search crash
// chance / crouch noise (search and stealth), melee stamina cost and dismember/stagger power (the melee
// component), recoil / reload time / scope sway (the guns and the scope). Per star means per star, star 1
// included: a 1-star Cardio survivor already carries +6 MaxStamina and a 0.96 sprint/swim cost multiplier.
//
// XP is authority-only: AddXP (and the named Award* wrappers, whose amounts are the tuning block below) ignore
// calls on clients and at 7 stars. The cost curve is the one table in GetXPRequiredToNextStar. XP carries over
// a level-up (the remainder stays), and is discarded at 7 stars. Reaching a new star fires OnSkillImproved on
// every machine (Multicast_SkillImproved): the HUD binds it for the "Cardio Improved (star string)" toast.
//
// InitFromProfile is the spawn hookup: it expects the GAS attributes just seeded from the same profile (the cap
// bonuses land on the preset's base MaxStamina/MaxHealth), so ASurvivorCharacter::SetSurvivorProfile calls it
// after UMASurvivorAttributeSet::InitFromProfile. Calling it again restarts progression from the new profile.
// As a belt-and-braces fallback the component also initialises itself on the authority from the owner's
// replicated profile once that arrives, so merely adding the component is enough for the rolled starts.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "MASurvivorSkillsComponent.generated.h"

struct FGameplayAttribute;
class UAbilitySystemComponent;
class UMASurvivorAttributeSet;
struct FRolledSurvivor;

/** The four core skills (SPECS 2.5). The order is the New Game / TAB card order (Cards.h). */
UENUM(BlueprintType)
enum class EMASurvivorSkill : uint8
{
	Cardio,
	Wits,
	Fighting,
	Shooting,
};

/**
 * A skill gained a star (every machine, via Multicast_SkillImproved): which skill and its new star count (1 to 7).
 * The HUD binds this for the improvement toast text (SurvivorCards::StarsText renders the stars); it is a plain
 * multicast delegate like the attribute set's, so the C++ HUD can AddRaw it and drop the handle in Show().
 */
DECLARE_MULTICAST_DELEGATE_TwoParams(FMASurvivorSkillImproved, EMASurvivorSkill, int32);

UCLASS(ClassGroup = (MakeAlive), meta = (BlueprintSpawnableComponent))
class MAKEALIVE_API UMASurvivorSkillsComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UMASurvivorSkillsComponent();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	/** The skills component of an actor, nullptr when it has none. */
	static UMASurvivorSkillsComponent* FindOn(const AActor* Actor) { return Actor ? Actor->FindComponentByClass<UMASurvivorSkillsComponent>() : nullptr; }

	static constexpr int32 MinStars = 1;
	static constexpr int32 MaxStars = 7;

	/** The XP still needed to go from CurrentStars to the next star: the one curve (see the .cpp table). 0 at 7. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills")
	static float GetXPRequiredToNextStar(int32 CurrentStars);

	/** A rolled star count (0 to 5 from the dice) as a starting star count here: clamped into 1..7. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills")
	static int32 ClampStartingStars(int32 RolledStars);

	/** "Cardio" / "Wits" / "Fighting" / "Shooting" (the card and toast wording). */
	static FString GetSkillDisplayName(EMASurvivorSkill Skill);

	// ---- Spawn (authority) ------------------------------------------------------------------------------------

	/**
	 * Authority: starts progression from a rolled survivor (stars clamped into 1..7, XP 0), applies the Cardio
	 * and Fighting cap bonuses on top of the preset bases the attribute set just seeded, and mirrors the stars
	 * into the GAS skill attributes. Call after UMASurvivorAttributeSet::InitFromProfile with the same profile;
	 * calling it again restarts from the new profile.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Skills")
	void InitFromProfile(const FRolledSurvivor& Profile);

	/** True once InitFromProfile ran on the authority (local bookkeeping; clients read the replicated stars). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills")
	bool IsInitialized() const { return bInitialized; }

	// ---- XP (authority) ----------------------------------------------------------------------------------------

	/**
	 * Authority: adds Amount of XP to a skill, levelling (possibly several stars) while the curve is paid.
	 * Returns true when XP was added (not at 7 stars). The Award* wrappers below are the gameplay events.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Skills|XP")
	bool AddXP(EMASurvivorSkill Skill, float Amount);

	/** Cardio XP for Seconds spent sprinting (the survivor's stamina drain calls this alongside its spend). */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Skills|XP")
	bool AwardCardioSprint(float Seconds);

	/** Cardio XP for Seconds spent climbing (a fire-escape route, a ladder). */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Skills|XP")
	bool AwardCardioClimb(float Seconds);

	/** Cardio XP for Seconds spent swimming. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Skills|XP")
	bool AwardCardioSwim(float Seconds);

	/** Wits XP for one completed container search (a fast search pays a little more). */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Skills|XP")
	bool AwardSearchCompleted(bool bFastSearch = false);

	/** Wits XP for one stealth kill. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Skills|XP")
	bool AwardStealthKill();

	/** Fighting XP for one landed melee hit (a severed limb or a kill pays a bonus on top). */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Skills|XP")
	bool AwardMeleeHit(bool bSevered = false, bool bKilled = false);

	/** Fighting XP for a crowd shove, per zombie actually pushed. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Skills|XP")
	bool AwardShove(int32 TargetsPushed);

	/** Shooting XP for one landed firearm hit (a headshot pays the headshot amount instead). */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Skills|XP")
	bool AwardShootingHit(bool bHeadshot = false);

	// ---- Stars and XP (every machine) --------------------------------------------------------------------------

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills")
	int32 GetStars(EMASurvivorSkill Skill) const;

	/** XP banked toward the next star (0 at 7 stars). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills")
	float GetXP(EMASurvivorSkill Skill) const;

	/** XP still needed for the next star (0 at 7 stars). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills")
	float GetXPToNext(EMASurvivorSkill Skill) const;

	/** Progress toward the next star, 0 to 1 (1 at 7 stars). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills")
	float GetProgressToNext(EMASurvivorSkill Skill) const;

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills")
	int32 GetCardioStars() const { return CardioStars; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills")
	int32 GetWitsStars() const { return WitsStars; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills")
	int32 GetFightingStars() const { return FightingStars; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills")
	int32 GetShootingStars() const { return ShootingStars; }

	/** One line with every skill's stars and XP, for logs and the test. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills")
	FString DescribeSkills() const;

	/** Fired on every machine when a skill gains a star: the HUD's improvement toast binds here. */
	FMASurvivorSkillImproved OnSkillImproved;

	// ---- Cardio effects ------------------------------------------------------------------------------------------

	/** MaxStamina the Cardio stars add over the preset base (+6 per star). Already on the GAS attribute. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Cardio")
	float GetMaxStaminaBonus() const { return CardioStaminaPerStar * static_cast<float>(CardioStars); }

	/** Sprint and swim stamina cost as a share of the base (-4% per star). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Cardio")
	float GetSprintSwimCostMultiplier() const { return ClampEffectMultiplier(1.f - CardioSprintSwimCostReductionPerStar * static_cast<float>(CardioStars)); }

	/** The same share, named for the swim call site. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Cardio")
	float GetCardioCostMultiplier() const { return GetSprintSwimCostMultiplier(); }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Cardio")
	float ScaleSprintStaminaCost(float BaseCostPerSecond) const { return BaseCostPerSecond * GetSprintSwimCostMultiplier(); }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Cardio")
	float ScaleSwimStaminaCost(float BaseCostPerSecond) const { return BaseCostPerSecond * GetSprintSwimCostMultiplier(); }

	// ---- Wits effects --------------------------------------------------------------------------------------------

	/** Container search speed as a multiple (+12% per star). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Wits")
	float GetSearchSpeedMultiplier() const { return 1.f + WitsSearchSpeedPerStar * static_cast<float>(WitsStars); }

	/** Search duration as a share of the base (the reciprocal: apply to a base duration instead of dividing). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Wits")
	float GetSearchDurationMultiplier() const { return 1.f / FMath::Max(GetSearchSpeedMultiplier(), 0.05f); }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Wits")
	float ScaleSearchDuration(float BaseSeconds) const { return BaseSeconds * GetSearchDurationMultiplier(); }

	/** Fast-search crash chance as a share of the base (-6% per star, relative: 32% at 7 stars is ~19%). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Wits")
	float GetFastSearchCrashRiskMultiplier() const { return ClampEffectMultiplier(1.f - WitsFastSearchCrashRiskReductionPerStar * static_cast<float>(WitsStars)); }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Wits")
	float GetFastSearchCrashChance(float BaseChance) const { return FMath::Clamp(BaseChance * GetFastSearchCrashRiskMultiplier(), 0.f, 1.f); }

	/** Crouched noise radius as a share of the base (-5% per star). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Wits")
	float GetCrouchNoiseMultiplier() const { return ClampEffectMultiplier(1.f - WitsCrouchNoiseReductionPerStar * static_cast<float>(WitsStars)); }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Wits")
	float ScaleCrouchNoiseRadius(float BaseRadiusMeters) const { return BaseRadiusMeters * GetCrouchNoiseMultiplier(); }

	// ---- Fighting effects ------------------------------------------------------------------------------------------

	/** MaxHealth the Fighting stars add over the preset base (+6 per star). Already on the GAS attribute. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Fighting")
	float GetMaxHealthBonus() const { return FightingHealthPerStar * static_cast<float>(FightingStars); }

	/** Melee stamina cost as a share of the base (-5% per star): apply to swing and shove costs. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Fighting")
	float GetMeleeStaminaMultiplier() const { return ClampEffectMultiplier(1.f - FightingMeleeStaminaReductionPerStar * static_cast<float>(FightingStars)); }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Fighting")
	float ScaleMeleeStaminaCost(float BaseCost) const { return BaseCost * GetMeleeStaminaMultiplier(); }

	/** Dismember damage and stagger (poise) power as a multiple (+6% per star). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Fighting")
	float GetMeleePowerMultiplier() const { return 1.f + FightingPowerPerStar * static_cast<float>(FightingStars); }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Fighting")
	float ScaleDismemberDamage(float BaseDamage) const { return BaseDamage * GetMeleePowerMultiplier(); }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Fighting")
	float ScaleStaggerPoise(float BasePoiseDamage) const { return BasePoiseDamage * GetMeleePowerMultiplier(); }

	// ---- Shooting effects ------------------------------------------------------------------------------------------

	/** Recoil kick as a share of the base (-7% per star). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Shooting")
	float GetRecoilMultiplier() const { return ClampEffectMultiplier(1.f - ShootingRecoilReductionPerStar * static_cast<float>(ShootingStars)); }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Shooting")
	float ScaleRecoil(float BaseKick) const { return BaseKick * GetRecoilMultiplier(); }

	/** Reload time as a share of the base (-6% per star). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Shooting")
	float GetReloadTimeMultiplier() const { return ClampEffectMultiplier(1.f - ShootingReloadTimeReductionPerStar * static_cast<float>(ShootingStars)); }

	/** Reload speed as a multiple (the reciprocal of the time share). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Shooting")
	float GetReloadSpeedMultiplier() const { return 1.f / FMath::Max(GetReloadTimeMultiplier(), 0.05f); }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Shooting")
	float ScaleReloadTime(float BaseSeconds) const { return BaseSeconds * GetReloadTimeMultiplier(); }

	/** Scope sway as a share of the base (-8% per star). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Shooting")
	float GetScopeSwayMultiplier() const { return ClampEffectMultiplier(1.f - ShootingScopeSwayReductionPerStar * static_cast<float>(ShootingStars)); }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Skills|Shooting")
	float ScaleScopeSway(float BaseSway) const { return BaseSway * GetScopeSwayMultiplier(); }

	// ---- Tuning: per-star effects ----------------------------------------------------------------------------------

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|Cardio", meta = (ClampMin = "0"))
	float CardioStaminaPerStar = 6.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|Cardio", meta = (ClampMin = "0", ClampMax = "0.5"))
	float CardioSprintSwimCostReductionPerStar = 0.04f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|Wits", meta = (ClampMin = "0"))
	float WitsSearchSpeedPerStar = 0.12f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|Wits", meta = (ClampMin = "0", ClampMax = "0.5"))
	float WitsFastSearchCrashRiskReductionPerStar = 0.06f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|Wits", meta = (ClampMin = "0", ClampMax = "0.5"))
	float WitsCrouchNoiseReductionPerStar = 0.05f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|Fighting", meta = (ClampMin = "0"))
	float FightingHealthPerStar = 6.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|Fighting", meta = (ClampMin = "0", ClampMax = "0.5"))
	float FightingMeleeStaminaReductionPerStar = 0.05f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|Fighting", meta = (ClampMin = "0"))
	float FightingPowerPerStar = 0.06f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|Shooting", meta = (ClampMin = "0", ClampMax = "0.5"))
	float ShootingRecoilReductionPerStar = 0.07f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|Shooting", meta = (ClampMin = "0", ClampMax = "0.5"))
	float ShootingReloadTimeReductionPerStar = 0.06f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|Shooting", meta = (ClampMin = "0", ClampMax = "0.5"))
	float ShootingScopeSwayReductionPerStar = 0.08f;

	// ---- Tuning: XP awards (one amount per gameplay event; the cost curve is GetXPRequiredToNextStar) ---------------

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|XP", meta = (ClampMin = "0"))
	float SprintXPPerSecond = 2.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|XP", meta = (ClampMin = "0"))
	float ClimbXPPerSecond = 3.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|XP", meta = (ClampMin = "0"))
	float SwimXPPerSecond = 2.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|XP", meta = (ClampMin = "0"))
	float SearchXP = 10.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|XP", meta = (ClampMin = "0"))
	float FastSearchXP = 12.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|XP", meta = (ClampMin = "0"))
	float StealthKillXP = 25.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|XP", meta = (ClampMin = "0"))
	float MeleeHitXP = 6.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|XP", meta = (ClampMin = "0"))
	float MeleeSeverXP = 4.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|XP", meta = (ClampMin = "0"))
	float MeleeKillXP = 6.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|XP", meta = (ClampMin = "0"))
	float ShoveXPPerTarget = 4.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|XP", meta = (ClampMin = "0"))
	float ShootingHitXP = 6.f;

	/** A headshot's whole award (not a bonus on top of ShootingHitXP). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Skills|XP", meta = (ClampMin = "0"))
	float HeadshotXP = 12.f;

protected:
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_SkillImproved(EMASurvivorSkill Skill, int32 NewStars);

	UFUNCTION()
	void OnRep_Skills();

private:
	/** A reduction multiplier never reaches 0 (7 stars of the strongest, scope sway, is 0.44; this only guards tuning). */
	static float ClampEffectMultiplier(float Value) { return FMath::Max(Value, 0.05f); }

	int32& StarsOf(EMASurvivorSkill Skill);
	const int32& StarsOf(EMASurvivorSkill Skill) const;
	float& XPOf(EMASurvivorSkill Skill);
	const float& XPOf(EMASurvivorSkill Skill) const;

	/** The owner's survivor attributes (the survivor pawn first, else any spawned set), or null. */
	UMASurvivorAttributeSet* FindAttributes() const;
	UAbilitySystemComponent* FindAbilities() const;
	/** Adds Delta to an attribute through the owner's ability system (nothing without one). */
	bool AddToAttribute(const FGameplayAttribute& Attribute, float Delta);

	/**
	 * Authority: applies StarDelta stars of the cap bonus for Cardio (MaxStamina and Stamina) or Fighting
	 * (MaxHealth and Health), 1 at a level-up and the full star count at InitFromProfile. Other skills: no-op.
	 */
	void ApplyMaxBonusForStars(EMASurvivorSkill Skill, int32 StarDelta);

	/** Authority: mirrors the live stars into the GAS skill attributes (the delta is read back, so it self-corrects). */
	void SyncAttributeStars();

	/** Authority fallback for the spawn hookup: initialises from the owner's replicated profile when it is there. */
	bool TryInitFromReadyProfile();

	// ---- Replicated state (set on the authority by InitFromProfile / AddXP) ---------------------------------------

	UPROPERTY(ReplicatedUsing = OnRep_Skills)
	int32 CardioStars = 1;

	UPROPERTY(ReplicatedUsing = OnRep_Skills)
	int32 WitsStars = 1;

	UPROPERTY(ReplicatedUsing = OnRep_Skills)
	int32 FightingStars = 1;

	UPROPERTY(ReplicatedUsing = OnRep_Skills)
	int32 ShootingStars = 1;

	/** XP toward the next star of each skill (0 at 7 stars). */
	UPROPERTY(ReplicatedUsing = OnRep_Skills)
	float CardioXP = 0.f;

	UPROPERTY(ReplicatedUsing = OnRep_Skills)
	float WitsXP = 0.f;

	UPROPERTY(ReplicatedUsing = OnRep_Skills)
	float FightingXP = 0.f;

	UPROPERTY(ReplicatedUsing = OnRep_Skills)
	float ShootingXP = 0.f;

	/** Authority only: InitFromProfile has run (see IsInitialized). */
	bool bInitialized = false;
	/** Cap bonus currently applied to the GAS attributes by this component (authority bookkeeping for re-init). */
	float AppliedCardioBonus = 0.f;
	float AppliedFightingBonus = 0.f;
};
