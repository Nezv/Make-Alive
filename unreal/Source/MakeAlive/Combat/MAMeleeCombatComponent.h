// P099 (MECH-03 / S080): melee combat for a survivor. One component, server validated, GAS-backed (the survivor's Stamina attribute).
//
// UMAMeleeCombatComponent sits on the survivor pawn. The pawn's input (LMB with a melee weapon equipped, V, middle mouse for a quick melee;
// Alt or middle mouse for the shove) calls RequestLightAttack() / RequestShove(); a client's call goes to the server (Server_ RPC) and
// everything is decided there: stamina, cooldown, the sweep, the damage. Clients only get the cosmetic multicasts (OnAttackStarted, the
// montage).
//
// Light attack (UMAWeaponData::bIsMelee): a three-hit combo (ComboIndex 0, 1, 2; the next press inside ComboWindowSeconds after a swing
// continues it). A swing has a hit window: the blade (BladeBase to BladeTip) is swept as a capsule on ECC_Melee, in substeps small
// enough that a katana at full speed cannot step over a thin neck or arm between two frames, and each first contact on an actor is one
// hit (once per swing per actor, up to the weapon's MaxCleaveTargets).
//   Where the blade is   the weapon mesh's BladeBase/BladeTip sockets when SetWeaponMeshComponent was given one (the animation
//                        drives it: P082's montages); otherwise a procedural arc round the pawn (a horizontal slash each way, then an
//                        overhead chop), built from the weapon's BladeBaseCm/BladeTipCm.
//   When the window runs  BeginHitWindow()/EndHitWindow(), called by UANS_MAMeleeHitWindow (P092, not written yet) when
//                        bNotifiesDriveHitWindow is set; until then timers open and close it at the weapon's HitWindowStart/End
//                        fractions of SwingSeconds. The montage (UMAWeaponData::LightAttackMontages) plays when there is one.
//   What a hit does      a zombie goes through UMAZombieDamageComponent::ApplyZombieDamage (the one damage path: zones, helmet, vest, limb
//                        thresholds, poise, gore), Kind = Melee. A bladed weapon multiplies the damage on arms and legs by
//                        (1 + DismemberBonus), so the limb's sever threshold comes sooner. PoiseStaggerDamage goes to AddPoiseDamage
//                        (a blunt weapon staggers and knocks down). Anything else takes UGameplayStatics::ApplyPointDamage with
//                        UMAMeleeDamageType; a loose physics body gets a push. A wall (WorldStatic) stops the blade.
//   Durability           each hit wears the weapon (1; a wall 2). At 0 it is broken: BrokenDamageScale (0.35x) damage until RepairWeapon.
//                        The wear is kept per weapon id, so putting a weapon away and taking it again keeps it.
//   Noise                every hit is a quiet thud on the acoustic bus (UMAAcousticSubsystem, Custom kind, ThudRadiusMeters = 14 m).
//
// Crowd shove: 0.45 s; at ShoveImpactSeconds the up-to-3 zombies nearest in a ShoveReachCm (140) cone in front are staggered
// (AddPoiseDamage) and slid back ShoveDistanceCm (180) over ShoveSlideSeconds. It needs no weapon, only a little stamina.
//
// Test hook (no PIE, no timers): RunSwingImmediate() plays one swing's hit window in fixed steps and returns what it hit.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "GameFramework/DamageType.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "TimerManager.h"
#include "Data/MAWeaponData.h"
#include "Zombies/Body/MAZombieDamageComponent.h"
#include "MAMeleeCombatComponent.generated.h"

class AActor;
class UAbilitySystemComponent;
class UAnimMontage;
class UMeshComponent;
class UMAZombieDamageComponent;

/** The damage type of every melee blow that is not on a zombie. */
UCLASS()
class MAKEALIVE_API UMAMeleeDamageType : public UDamageType
{
	GENERATED_BODY()
};

UENUM(BlueprintType)
enum class EMAMeleePhase : uint8
{
	Idle,
	Windup,    // the swing has begun, the hit window is not open yet
	HitWindow, // the blade is live
	Recover,   // the window has closed: the swing finishes, the next press can still chain
};

/** One thing a swing hit. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAMeleeHitRecord
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Melee")
	TObjectPtr<AActor> Actor = nullptr;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Melee")
	FName Bone = NAME_None;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Melee")
	FVector Point = FVector::ZeroVector;

	/** Damage handed to the damage path (after combo, durability and the dismember bonus). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Melee")
	float Damage = 0.f;

	/** Damage that reached the zombie's health (0 for a wall or armour that took it). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Melee")
	float HealthTaken = 0.f;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Melee")
	bool bZombie = false;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Melee")
	EMAZombieHitZone Zone = EMAZombieHitZone::Torso;

	/** A limb came off with this hit. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Melee")
	bool bSevered = false;

	/** The zombie died of it. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Melee")
	bool bKilled = false;

	/** 0 nothing, 1 staggered, 2 knocked down (AddPoiseDamage). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Melee")
	int32 PoiseResult = 0;

	/** The wall the blade stopped on. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Melee")
	bool bWall = false;

	/** The combo hit (0 to 2) it was part of. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Melee")
	int32 ComboIndex = 0;
};

/** A swing starts (every machine): the combo hit, the weapon, and the swing's length: the cue for the montage, the whoosh. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FMAMeleeAttackStartedSignature, int32, ComboIndex, const UMAWeaponData*, Weapon, float, SwingSeconds);
/** A hit landed (authority). */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FMAMeleeHitSignature, const FMAMeleeHitRecord&, Hit);
/** The weapon's durability reached 0 (authority). */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FMAMeleeWeaponBrokeSignature, const UMAWeaponData*, Weapon);
/** The shove happened (authority): how many zombies it reached. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FMAMeleeShoveSignature, int32, ZombiesPushed);
/** The shove starts (every machine). */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FMAMeleeShoveStartedSignature, float, ShoveSeconds);

UCLASS(ClassGroup = (MakeAlive), meta = (BlueprintSpawnableComponent))
class MAKEALIVE_API UMAMeleeCombatComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UMAMeleeCombatComponent();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	static UMAMeleeCombatComponent* FindOn(const AActor* Actor) { return Actor ? Actor->FindComponentByClass<UMAMeleeCombatComponent>() : nullptr; }

	// ---- Weapon --------------------------------------------------------------------------------------------------

	/** Authority: the melee weapon in hand (nullptr: bare hands, the shove only). A weapon that is not bIsMelee is ignored. Keeps each weapon's wear. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Melee")
	void SetEquippedWeapon(const UMAWeaponData* Weapon);

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Melee")
	const UMAWeaponData* GetEquippedWeapon() const { return EquippedWeapon; }

	/** The held weapon's mesh: its BladeBaseSocket and BladeTipSocket then place the blade (animation-driven swings). Null: the procedural arc. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Melee")
	void SetWeaponMeshComponent(UMeshComponent* Mesh) { WeaponMesh = Mesh; }

	/** Durability left of the equipped weapon (its MaxDurability when untouched). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Melee")
	float GetDurability() const { return EquippedWeapon ? Durability : 0.f; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Melee")
	bool IsWeaponBroken() const { return EquippedWeapon && Durability <= 0.f; }

	/** Authority: adds Amount of durability to the equipped weapon (a negative one wears it). Returns the durability now. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Melee")
	float RepairWeapon(float Amount);

	// ---- Input (any machine) -------------------------------------------------------------------------------------

	/** The light attack key: starts the combo's next swing. Returns false when it cannot start (on a client it only says the request went out). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Melee")
	bool RequestLightAttack();

	/** The shove key (Alt, middle mouse). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Melee")
	bool RequestShove();

	// ---- Hit window (UANS_MAMeleeHitWindow of P092 calls these) --------------------------------------------------

	/** The blade goes live: the sweep starts from where it is now. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Melee")
	void BeginHitWindow();

	/** The blade goes quiet: one last sweep up to now. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Melee")
	void EndHitWindow();

	/** True when a notify state opens and closes the window (the timers stay off). Set by the animation layer when the notify exists. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee")
	bool bNotifiesDriveHitWindow = false;

	// ---- State ---------------------------------------------------------------------------------------------------

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Melee")
	EMAMeleePhase GetPhase() const { return Phase; }

	/** The combo hit the next light attack will be (0 to 2). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Melee")
	int32 GetNextComboIndex() const { return NextCombo; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Melee")
	bool IsBusy() const { return Phase != EMAMeleePhase::Idle || bShoving; }

	/** The most substeps one frame's sweep took in the swing in progress (or the last one): the tunnelling guard at work. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Melee")
	int32 GetPeakSubsteps() const { return PeakSubsteps; }

	/** What the swing in progress (or the last one) has hit. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Melee")
	const TArray<FMAMeleeHitRecord>& GetSwingHits() const { return SwingHits; }

	// ---- Test hook -----------------------------------------------------------------------------------------------

	/**
	 * Authority. One swing's whole hit window at once, in steps of StepSeconds (1/60: the frame time the gate cares about), no timers and no
	 * stamina: begins a swing of ComboIndex, steps the procedural arc (or the sockets) through the window, ends it. Returns the hits.
	 * HeightOffsetCm lifts the arc (a slash at the arms, at the head). The weapon's wear and the noise are real.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Melee|Test")
	TArray<FMAMeleeHitRecord> RunSwingImmediate(int32 ComboIndex, float StepSeconds = 0.016667f, float HeightOffsetCm = 0.f);

	/** The procedural blade at a moment of a swing: Alpha 0 to 1 over the hit window. Base and Tip in world space. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Melee|Test")
	void GetProceduralBlade(int32 ComboIndex, float Alpha, float HeightOffsetCm, FVector& OutBase, FVector& OutTip) const;

	/** The crowd shove at once (no stamina, no timers): the zombies pushed. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Melee|Test")
	int32 ShoveImmediate();

	// ---- Events --------------------------------------------------------------------------------------------------

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Melee")
	FMAMeleeAttackStartedSignature OnAttackStarted;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Melee")
	FMAMeleeHitSignature OnMeleeHit;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Melee")
	FMAMeleeWeaponBrokeSignature OnWeaponBroke;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Melee")
	FMAMeleeShoveSignature OnShove;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Melee")
	FMAMeleeShoveStartedSignature OnShoveStarted;

	// ---- Tuning: the swing ---------------------------------------------------------------------------------------

	/** The blade's sockets on the weapon mesh. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Swing")
	FName BladeBaseSocket = TEXT("BladeBase");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Swing")
	FName BladeTipSocket = TEXT("BladeTip");

	/** Seconds after a swing ends in which the next press continues the combo. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Swing", meta = (ClampMin = "0", Units = "s"))
	float ComboWindowSeconds = 0.5f;

	/** The third hit's extra rest before a new combo can begin. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Swing", meta = (ClampMin = "0", Units = "s"))
	float ComboEndRestSeconds = 0.35f;

	/** Damage scale of combo hits 1, 2 and 3. */
	UPROPERTY(EditAnywhere, Category = "MakeAlive|Melee|Swing")
	float ComboDamageScale[3] = { 1.f, 1.f, 1.4f };

	/** Extra poise points of combo hits 1, 2 and 3, as multiples of the weapon's PoiseStaggerDamage. */
	UPROPERTY(EditAnywhere, Category = "MakeAlive|Melee|Swing")
	float ComboPoiseScale[3] = { 1.f, 1.f, 1.5f };

	/** Procedural arc: the shoulder above the pawn's centre, and the reach of the arm before the weapon's own BladeBase/BladeTip. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Swing", meta = (Units = "cm"))
	float ShoulderHeightCm = 40.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Swing", meta = (ClampMin = "0", Units = "cm"))
	float ArmReachCm = 40.f;

	/** The sweep takes a substep whenever the blade has moved this many capsule radii or turned this many degrees, whichever comes first. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Swing", meta = (ClampMin = "0.1"))
	float SubstepRadii = 1.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Swing", meta = (ClampMin = "0.5", Units = "deg"))
	float SubstepDegrees = 3.f;

	/** The most substeps one frame can take. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Swing", meta = (ClampMin = "1"))
	int32 MaxSubsteps = 96;

	// ---- Tuning: stamina (P105) ------------------------------------------------------------------------------------

	/**
	 * P105: one light swing costs between SwingStaminaCostMin and SwingStaminaCostMax, by the weapon's weight. The
	 * weapon's own StaminaCost (the P099 data, seeded 4 to 16 in seed_melee_data.py) is mapped across that band, so
	 * the ordering survives until the data itself is reseeded into the band. GetSwingStaminaCost is what is charged
	 * (through the survivor's SpendStamina, which also pauses the regen and starts Exhausted at 0).
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Stamina", meta = (ClampMin = "0"))
	float SwingStaminaCostMin = 12.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Stamina", meta = (ClampMin = "0"))
	float SwingStaminaCostMax = 20.f;

	/** The seeded P099 StaminaCost range the band above maps from (knife 4 to fire axe 16 today). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Stamina", meta = (ClampMin = "0"))
	float SwingStaminaSourceMin = 4.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Stamina", meta = (ClampMin = "0"))
	float SwingStaminaSourceMax = 16.f;

	/** What the next light swing costs (the equipped weapon's weight mapped into the P105 band; 0 with no weapon). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Melee|Stamina")
	float GetSwingStaminaCost() const;

	// ---- Tuning: wear and noise ----------------------------------------------------------------------------------

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Wear", meta = (ClampMin = "0", ClampMax = "1"))
	float BrokenDamageScale = 0.35f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Wear", meta = (ClampMin = "0"))
	float WearPerHit = 1.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Wear", meta = (ClampMin = "0"))
	float WearPerWallHit = 2.f;

	/** How far the thud of a hit carries (the acoustic bus, Custom kind). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Noise", meta = (ClampMin = "0", Units = "m"))
	float ThudRadiusMeters = 14.f;

	/** The thud's energy (0 to 1, the loudness at the origin). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Noise", meta = (ClampMin = "0"))
	float ThudEnergy = 0.5f;

	// ---- Tuning: the crowd shove ---------------------------------------------------------------------------------

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Shove", meta = (ClampMin = "0.1", Units = "s"))
	float ShoveSeconds = 0.45f;

	/** Seconds into the shove when the hands land. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Shove", meta = (ClampMin = "0", Units = "s"))
	float ShoveImpactSeconds = 0.12f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Shove", meta = (ClampMin = "0", Units = "cm"))
	float ShoveReachCm = 140.f;

	/** Half the cone's opening. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Shove", meta = (ClampMin = "1", ClampMax = "90", Units = "deg"))
	float ShoveHalfAngleDegrees = 55.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Shove", meta = (ClampMin = "1", ClampMax = "8"))
	int32 ShoveMaxTargets = 3;

	/** How far each is pushed back, and how long the slide takes. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Shove", meta = (ClampMin = "0", Units = "cm"))
	float ShoveDistanceCm = 180.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Shove", meta = (ClampMin = "0.05", Units = "s"))
	float ShoveSlideSeconds = 0.3f;

	/** Poise points a shove adds: a stagger (the archetype's threshold is about 30), not yet a knockdown on its own. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Shove", meta = (ClampMin = "0"))
	float ShovePoiseDamage = 45.f;

	/** P105: what one crowd shove costs. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Shove", meta = (ClampMin = "0"))
	float ShoveStaminaCost = 14.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Shove", meta = (ClampMin = "0", Units = "s"))
	float ShoveCooldownSeconds = 0.8f;

	/** Played on a shove (P082 fills it). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Melee|Shove")
	TSoftObjectPtr<UAnimMontage> ShoveMontage;

protected:
	UFUNCTION(Server, Reliable)
	void Server_RequestLightAttack();

	UFUNCTION(Server, Reliable)
	void Server_RequestShove();

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_AttackStarted(int32 ComboIndex, float SwingSeconds);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_ShoveStarted();

	/** A blow landed (every machine): its sound slot, at the point. */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_HitSound(FName Slot, FVector_NetQuantize Point);

	UFUNCTION()
	void OnRep_EquippedWeapon();

private:
	bool StartLightAttack();
	bool StartShove();
	void FinishSwing();
	void ShoveImpact();
	/** The shove's reach: bInstant moves the zombies the whole distance now (the test), else they slide over ShoveSlideSeconds. */
	int32 DoShove(bool bInstant);
	void FinishShove();

	/** The blade now: the sockets when there is a mesh with them, else the procedural arc at the swing's clock. */
	bool ComputeBladeNow(FVector& OutBase, FVector& OutTip) const;
	float WindowAlphaNow() const;

	/** The sweep itself: the blade moved from (B0, T0) to (B1, T1) since the last call. Fills the swing's hits. */
	void SweepBlade(const FVector& B0, const FVector& T0, const FVector& B1, const FVector& T1);
	/** One capsule sweep from Start to End (blade axis Axis, length Length) with the actors already hit ignored. Returns true when the swing must stop (cleave limit, wall). */
	bool SweepOnce(const FVector& CentreA, const FVector& CentreB, const FVector& Axis, float Length, const FVector& Travel);
	/** Applies one blade contact; returns true when the swing must stop. */
	bool ResolveContact(const FHitResult& Hit, const FVector& Travel, const FVector& Centre);
	void ApplyToZombie(AActor* Zombie, UMAZombieDamageComponent* Damage, const FHitResult& Hit, const FVector& Direction, const FVector& Point);
	void ApplyToOther(AActor* Actor, const FHitResult& Hit, const FVector& Direction, const FVector& Point);
	float SwingDamage() const;
	/** P105: the swing's length now: the weapon's SwingSeconds, stretched while the owner is Exhausted (speed x0.6). */
	float EffectiveSwingSeconds() const;
	/** P105: 1, or the survivor's ExhaustedSwingSpeedScale while Exhausted (a pawn that is not a survivor: 1). */
	float SwingSpeedScale() const;
	void WearWeapon(float Amount);
	void EmitThud(const FVector& Where) const;
	/** Spends through the survivor when the owner is one (regen pause and Exhausted included); else GAS directly. */
	bool TakeStamina(float Cost);
	UAbilitySystemComponent* GetOwnerAbilities() const;
	void PlayMontage(UAnimMontage* Montage, float PlayRate = 1.f) const;
	FVector OwnerForward() const;
	void BeginSwingState(int32 ComboIndex);
	void ResetSwingState();

	UPROPERTY(ReplicatedUsing = OnRep_EquippedWeapon)
	TObjectPtr<const UMAWeaponData> EquippedWeapon = nullptr;

	/** Replicated for the HUD: the equipped weapon's wear. */
	UPROPERTY(Replicated)
	float Durability = 0.f;

	/** Each weapon's durability, by id (authority; a weapon not in it is new). */
	TMap<FName, float> DurabilityById;

	TWeakObjectPtr<UMeshComponent> WeaponMesh;

	EMAMeleePhase Phase = EMAMeleePhase::Idle;
	int32 NextCombo = 0;
	int32 SwingCombo = 0;
	double SwingStartTime = 0.0;
	double LastSwingEndTime = -1000.0;
	double ShoveReadyTime = 0.0;
	bool bShoving = false;
	/** The swing is running by RunSwingImmediate (its own clock). */
	bool bImmediate = false;
	float ImmediateAlpha = 0.f;
	float SwingHeightOffset = 0.f;
	double NextAllowedTime = 0.0;

	bool bHavePrevBlade = false;
	FVector PrevBase = FVector::ZeroVector;
	FVector PrevTip = FVector::ZeroVector;
	bool bSwingStopped = false;
	int32 TargetsHit = 0;
	int32 PeakSubsteps = 0;
	TArray<TWeakObjectPtr<AActor>> HitActors;
	TArray<FMAMeleeHitRecord> SwingHits;

	/** Zombies sliding back from a shove. */
	struct FSlide
	{
		TWeakObjectPtr<AActor> Actor;
		FVector Direction = FVector::ZeroVector;
		float Remaining = 0.f; // cm
		float Elapsed = 0.f;
	};
	TArray<FSlide> Slides;

	FTimerHandle WindowOpenTimer;
	FTimerHandle WindowCloseTimer;
	FTimerHandle FinishTimer;
	FTimerHandle ShoveImpactTimer;
	FTimerHandle ShoveFinishTimer;
};

/** The no-PIE check (python tools/P253_Weapons_WaveFour/combat/test_melee.py): a transient world, a stand-in pawn, real zombie actors. */
UCLASS()
class MAKEALIVE_API UMAMeleeCombatTools : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/**
	 * For each weapon id (DA_Weapon_<id> under /Game/Authored/Data/Weapons): swings its three combo arcs at a standing zombie (what it hit, which bone, the
	 * damage, severed or not), swings at the arms until a limb comes off, compares a whole and a broken weapon, checks the tunnelling control
	 * with a thin pole, and runs the crowd shove. ZombieMesh and PhysicsAsset are object paths. Returns the log; "PASS" or "FAIL" is its last line.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Melee|Test")
	static FString RunMeleeSelfTest(const TArray<FString>& WeaponIds, const FString& ZombieMeshPath, const FString& PhysicsAssetPath);
};
