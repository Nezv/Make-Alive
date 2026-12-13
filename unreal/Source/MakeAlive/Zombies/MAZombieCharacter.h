// P045 (ZOM-11 / S045): the zombie pawn.
//
// AMAZombieCharacter is one replicated, poolable zombie: an ACharacter (capsule + Character Movement) with a Minimal-mode
// ability system and UMAZombieAttributeSet, the P018 hit-reaction and ragdoll components, P016's footstep component, a
// hitbox mesh (MA_HitboxMesh: Bullet and Melee traces hit the mesh's physics bodies, the capsule ignores them) and a
// detachable security helmet.
//
// What the network carries (compact, see FMAZombieSpawnSpec): the variant seed (7 bytes in all), the archetype, the
// occupation, the severed-limbs mask and the armour mask. Everything else (the archetype's numbers, the body's look, the
// hunch, the helmet's socket) is derived from those on every machine, so a zombie that spawns costs one small bunch.
//
// Posture: the capsule is MAZombieStandHalfHeightCm (hunch lowers it a little) tall, and 38 cm when the zombie is a
// crawler: a leg is gone (either bit of the severed mask) or its archetype is Crawler. The speed drops with it.
//
// Pool (P043's UMAZombiePoolSubsystem, which holds its actors as AActor): the pool calls, on the authority,
//     Zombie->ActivateFromPool(Spec)   after AcquireZombie (the actor is already un-parked and has the variant's mesh)
//     Zombie->ReturnToPool()           before ReleaseZombie (the actor is still live and can be reset)
// ReturnToPool puts the pawn back to a clean state (attributes, capsule, ragdoll, helmet, hidden bones, hit reaction, ability
// system) so the next ActivateFromPool starts from nothing; clients follow through the replicated spec and the ragdoll's own state.
#pragma once

#include "CoreMinimal.h"
#include "AbilitySystemInterface.h"
#include "GameFramework/Character.h"
#include "../Data/MAZombieData.h"
#include "MAZombieCharacter.generated.h"

class AMAZombieCharacter;
class UAbilitySystemComponent;
class UMAFootstepComponent;
class UMAPhysicalHitReactionComponent;
class UMARagdollComponent;
class UMAZombieAttributeSet;
class UMAZombieDamageComponent;
class UPhysicsAsset;
class USkeletalMesh;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * Everything that makes one zombie itself, as the network sees it. 7 bytes of payload.
 * Occupation is an EMAZombieOccupation, SeveredLimbsMask has bit (1 << EMAZombieLimb) per gone limb, ArmorMask has the
 * bits of EMAZombieArmorSlot (Helmet = 1, Vest = 2).
 */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAZombieSpawnSpec
{
	GENERATED_BODY()

	/** The pool's variant index (mesh, sex, wounds): UMAZombiePoolSubsystem::VariantIndexForZombie(ZombieIndex), the one AcquireZombie gave the mesh of. Clients choose their mesh from it. A uint16 is not a Blueprint type, so no Blueprint access. */
	UPROPERTY(EditAnywhere, Category = "MakeAlive|Zombie")
	uint16 VariantSeed = 0;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie")
	EMAZombieClass Archetype = EMAZombieClass::Shambler;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie")
	uint8 Occupation = 0;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie")
	uint8 SeveredLimbsMask = 0;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MakeAlive|Zombie")
	uint8 ArmorMask = 0;

	static uint8 LimbBit(EMAZombieLimb Limb) { return static_cast<uint8>(1u << static_cast<uint32>(Limb)); }
};

/** A limb has just come off (every machine, once per limb): hook the gib, the blood and the sound here. Bone is the limb's root bone. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FMAZombieLimbSeveredSignature, EMAZombieLimb, Limb, FName, Bone);
/** The zombie has died (authority only): its AI stops here. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FMAZombieDiedSignature, AMAZombieCharacter*, Zombie);

UCLASS()
class MAKEALIVE_API AMAZombieCharacter : public ACharacter, public IAbilitySystemInterface
{
	GENERATED_BODY()

public:
	AMAZombieCharacter();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	virtual UAbilitySystemComponent* GetAbilitySystemComponent() const override;

	// ---- Pool ----------------------------------------------------------------------------------------------------

	/**
	 * Authority only. Makes this pawn the zombie described by Spec, from a clean state: attributes, speed, capsule and posture,
	 * the body's look, the limbs already gone, the armour. Call it after the pool's AcquireZombie.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Pool")
	void ActivateFromPool(const FMAZombieSpawnSpec& Spec);

	/** Authority only. Back to a clean standing, alive, unarmoured pawn, ready to be parked. Call it before the pool's ReleaseZombie. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Pool")
	void ReturnToPool();

	/** Authority: true between ActivateFromPool and ReturnToPool. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie")
	bool IsActivated() const { return bActivated; }

	// ---- State ---------------------------------------------------------------------------------------------------

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie")
	FMAZombieSpawnSpec GetSpawnSpec() const;

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie")
	EMAZombieClass GetArchetypeClass() const { return Archetype; }

	/** The archetype's DataAsset, nullptr when it is not seeded (the pawn then runs on built-in numbers). */
	const UMAZombieArchetypeData* GetArchetypeData() const;

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie")
	bool IsCrawler() const { return bIsCrawler; }

	/** Dead: the health is gone or the ragdoll has begun. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie")
	bool IsDead() const;

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie")
	bool IsLimbSevered(EMAZombieLimb Limb) const { return (SeveredLimbsMask & FMAZombieSpawnSpec::LimbBit(Limb)) != 0; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie")
	bool HasHelmetOn() const { return (ArmorMask & static_cast<uint8>(EMAZombieArmorSlot::Helmet)) != 0; }

	/** Forward lean of the spine for the animation blueprint (the archetype's HunchPitchDegrees). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie")
	float GetHunchPitchDegrees() const;

	/** The gaunt morph's weight (0 to 1): applied to the mesh's ZombieGaunt morph target when the mesh has one. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie")
	float GetGauntMorphWeight() const;

	UMAZombieAttributeSet* GetAttributes() const { return Attributes; }
	UMARagdollComponent* GetRagdoll() const { return Ragdoll; }
	UMAPhysicalHitReactionComponent* GetHitReaction() const { return HitReaction; }
	UMAFootstepComponent* GetFootsteps() const { return Footsteps; }

	/** The AI's two gears (authority): the walk speed or the archetype's chase speed, times the crawl scale. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie")
	void SetChasing(bool bChase);

	// ---- Damage (authority) --------------------------------------------------------------------------------------

	/**
	 * One bullet-kind hit: a thin wrapper over UMAZombieDamageComponent::ApplyZombieDamage (the one damage path: zones, headshots,
	 * helmet, vest, limbs, poise). ImpulseVector gives the direction of travel. Returns the damage that reached the health
	 * (0 when dead, not on the authority, or without the component).
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Damage")
	float ApplyZombieHit(float Damage, FName HitBone, FVector ImpulseVector);

	/** Cuts a limb off now (replicated). Taking the head off kills the zombie. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Damage")
	void SeverLimb(EMAZombieLimb Limb, FVector ImpulseVector = FVector::ZeroVector);

	/** Knocks the helmet off (replicated): it falls loose for a few seconds and then goes. No-op without one. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Damage")
	void DetachHelmet(FVector ImpulseVector = FVector::ZeroVector);

	/** The damage component calls this just before DetachHelmet when a clutter actor flies in the helmet's place: the next ApplyArmor parks the pawn's helmet instead of dropping it. */
	void MarkHelmetHandledByDamage() { bHelmetHandledByDamage = true; }

	UMAZombieDamageComponent* GetDamageComponent() const { return DamageComponent; }

	/** Kills it: health 0, footsteps off, the death ragdoll with the killing impulse. Fires OnDied. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Damage")
	void Die(FName HitBone = NAME_None, FVector ImpulseVector = FVector::ZeroVector);

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie")
	FMAZombieLimbSeveredSignature OnLimbSevered;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie")
	FMAZombieDiedSignature OnDied;

	// ---- Tuning --------------------------------------------------------------------------------------------------

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Capsule", meta = (ClampMin = "1", Units = "cm"))
	float CapsuleRadiusCm = 36.f;

	/** Standing half-height before the hunch. The survivor's is 90. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Capsule", meta = (ClampMin = "1", Units = "cm"))
	float StandHalfHeightCm = 88.f;

	/** Half-height lost per degree of the archetype's hunch (the ref_body_zombie crouch is ~35 degrees: 10 cm). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Capsule", meta = (ClampMin = "0", Units = "cm"))
	float HunchHalfHeightCmPerDegree = 0.3f;

	/** The crawler's half-height (SPECS: 38 cm). Never below the radius. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Capsule", meta = (ClampMin = "1", Units = "cm"))
	float CrawlerHalfHeightCm = 38.f;

	/** Share of its speed a standing-class zombie keeps with a leg gone (the Crawler class already moves at crawl speed). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Movement", meta = (ClampMin = "0.05", ClampMax = "1"))
	float LegLossSpeedScale = 0.3f;

	/** The same with both legs gone. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Movement", meta = (ClampMin = "0.05", ClampMax = "1"))
	float BothLegsLossSpeedScale = 0.2f;

	/** The step a crawler can climb (a standing zombie uses the movement component's). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Movement", meta = (ClampMin = "0", Units = "cm"))
	float CrawlerMaxStepHeightCm = 20.f;

	/** The ZombieGaunt morph target of the body (P037). Ignored when the mesh has none. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Look")
	FName GauntMorphName = TEXT("ZombieGaunt");

	/** Physics assets when the variant's mesh brings none: PA_MetaHuman_Human (P017) and its male twin. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Physics")
	TSoftObjectPtr<UPhysicsAsset> PhysicsAssetFemale;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Physics")
	TSoftObjectPtr<UPhysicsAsset> PhysicsAssetMale;

	/** P040's SM_ZombieHelmet_Security. Not built yet: null-safe, the armoured zombie is simply bare-headed until it exists. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor")
	TSoftObjectPtr<UStaticMesh> HelmetMesh;

	/** The bone the helmet is socketed on. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor")
	FName HelmetSocket = TEXT("head");

	/** Offset of the helmet from that socket. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor")
	FTransform HelmetRelativeTransform = FTransform::Identity;

	/** A loose helmet is hidden again after this long (s). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor", meta = (ClampMin = "0.5", Units = "s"))
	float LooseHelmetSeconds = 6.f;

private:
	// ---- Replication callbacks
	UFUNCTION() void OnRep_Identity();
	UFUNCTION() void OnRep_SeveredLimbs();
	UFUNCTION() void OnRep_Armor();

	// ---- Applying state (identical on every machine, driven by the replicated members)
	void ApplyIdentity();
	void ApplySeveredLimbs(bool bQuiet);
	void ApplyArmor();
	void ApplyPosture(bool bMoveActor);
	void RefreshMoveSpeed();
	void ApplyBodyLook();
	void ChooseVariantMesh();
	void SeedAttributes();
	void ResetToClean();

	float ComputeMoveSpeed() const;
	/** The limb a bone belongs to, false when it is the torso or a bone outside the five limbs. */
	bool LimbFromBone(FName Bone, EMAZombieLimb& OutLimb) const;
	static FName LimbRootBone(EMAZombieLimb Limb);

	void AttachHelmet();
	void LooseHelmetNow(const FVector& ImpulseVector);
	void ParkHelmet();
	void ClearHelmetTimer();

	// ---- Components
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Abilities", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UAbilitySystemComponent> AbilitySystem;

	UPROPERTY()
	TObjectPtr<UMAZombieAttributeSet> Attributes;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Physics", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UMARagdollComponent> Ragdoll;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Physics", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UMAPhysicalHitReactionComponent> HitReaction;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Physics", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UMAFootstepComponent> Footsteps;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Armor", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UStaticMeshComponent> Helmet;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Damage", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UMAZombieDamageComponent> DamageComponent;

	// ---- Replicated: the spec of the zombie
	UPROPERTY(ReplicatedUsing = OnRep_Identity)
	uint16 VariantSeed = 0;

	UPROPERTY(ReplicatedUsing = OnRep_Identity)
	EMAZombieClass Archetype = EMAZombieClass::Shambler;

	UPROPERTY(ReplicatedUsing = OnRep_Identity)
	uint8 Occupation = 0;

	UPROPERTY(ReplicatedUsing = OnRep_SeveredLimbs)
	uint8 SeveredLimbsMask = 0;

	UPROPERTY(ReplicatedUsing = OnRep_Armor)
	uint8 ArmorMask = 0;

	/** True from ReturnToPool until the next ActivateFromPool: clients then change the armour and the limbs silently (no helmet falling off a parked zombie). */
	UPROPERTY(Replicated)
	bool bInPool = false;

	// ---- Local state
	bool bActivated = false;
	bool bIsCrawler = false;
	bool bChasing = false;
	bool bHelmetLoose = false;
	bool bHelmetLoadTried = false;
	/** The helmet's physics push on this machine (set by DetachHelmet on the authority; zero on clients). */
	FVector PendingHelmetPush = FVector::ZeroVector;
	/** What the hidden bones and the OnLimbSevered events have caught up with. */
	uint8 AppliedSeveredMask = 0;
	uint8 AppliedArmorMask = 0;
	/** The skeletal mesh the severed bones were hidden on: a new mesh resets their visibility. */
	TWeakObjectPtr<USkeletalMesh> HiddenOnMesh;
	/** Server: damage each limb has taken, in EMAZombieLimb order. */
	/** Set by the damage component when its own flying helmet stands in for the pawn's loose one: ApplyArmor parks instead (authority). */
	bool bHelmetHandledByDamage = false;
	FTimerHandle HelmetTimer;
};
