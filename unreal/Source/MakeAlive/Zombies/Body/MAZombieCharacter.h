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
#include "Animation/PoseSnapshot.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/Character.h"
#include "Data/MAZombieData.h"
#include "Physics/MARagdollComponent.h"
#include "MAZombieCharacter.generated.h"

class AMAZombieCharacter;
class AMASeveredLimbActor;
class UAbilitySystemComponent;
class UMAFootstepComponent;
class UMAPhysicalHitReactionComponent;
class UMARagdollComponent;
class UMAZombieAttributeSet;
class UMAZombieCombatComponent;
class UMAZombieDamageComponent;
class UMAZombieSpecialAbilities;
class UPhysicsAsset;
class USkeletalMesh;
class UStaticMesh;
class UStaticMeshComponent;
enum class EMAZombieHitZone : uint8;
enum class EMAZombieHitKind : uint8;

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
/** A leg has just come off and the zombie is a crawler now (every machine, once): the animation blueprint's cue to drop to the floor. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FMAZombieBecameCrawlerSignature);
/** A blast or a heavy volley has put the zombie in its temporary ragdoll (authority): the animation blueprint can stop its locomotion here. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FMAZombieKnockedDownSignature);
/** The knockdown is over and the zombie rises (authority, once): GetGetUpSnapshot() holds the ragdoll's last pose for the get-up blend. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FMAZombieGotUpSignature);
/** The zombie has died (authority only): its AI stops here. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FMAZombieDiedSignature, AMAZombieCharacter*, Zombie);

UCLASS()
class MAKEALIVE_API AMAZombieCharacter : public ACharacter, public IAbilitySystemInterface
{
	GENERATED_BODY()

public:
	AMAZombieCharacter();
	void BeginWalkerRise(bool bSeated);

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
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

	/** Dead: the health is gone or the death ragdoll has begun (the temporary knockdown ragdoll does not count). */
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

	/**
	 * Cuts a limb off now (replicated; ImpulseVector, kg*cm/s, throws the flying piece). The head kills the zombie (an instant
	 * ragdoll); an arm takes that claw away (both: the zombie can only lunge and bite); a leg knocks it to the floor, and it
	 * crawls from then on (OnBecameCrawler).
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Damage")
	void SeverLimb(EMAZombieLimb Limb, FVector ImpulseVector = FVector::ZeroVector);

	/** Knocks the helmet off (replicated): it falls loose for a few seconds and then goes. No-op without one. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Damage")
	void DetachHelmet(FVector ImpulseVector = FVector::ZeroVector);

	/** The damage component calls this just before DetachHelmet when a clutter actor flies in the helmet's place: the next ApplyArmor parks the pawn's helmet instead of dropping it. */
	void MarkHelmetHandledByDamage() { bHelmetHandledByDamage = true; }

	UMAZombieDamageComponent* GetDamageComponent() const { return DamageComponent; }
	UMAZombieCombatComponent* GetCombat() const { return Combat; }
	/** W004 (P061): the Screamer/Bloated special behaviours; inert on every other archetype (the component gates itself). */
	UMAZombieSpecialAbilities* GetSpecialAbilities() const { return SpecialAbilities; }

	/**
	 * P321 HR (Zombie.md, "Hit Reactions & Crawler"): the zone's reaction to a hit that left the zombie alive. Called by the damage
	 * component at the end of ApplyZombieDamage (authority). Leg: a knockdown and a get-up (a crawler only flinches). Arm or torso: a
	 * root-motion stagger along the round's travel, scaled by the damage, then a movement slow. Head: an unarmoured bullet kills
	 * (bBulletHeadshotKills), a helmet only flinches. Blasts are left to the poise meter.
	 */
	void ReactToZoneHit(EMAZombieHitZone Zone, FName Bone, const FVector& Impulse, float RawDamage, float Taken, bool bDeflected, EMAZombieHitKind Kind);

	/** Authority: the stagger push is moving it (StaggerSeconds after an arm or torso hit). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|HitReaction")
	bool IsStaggered() const;

	/** Authority: the share of its speed it keeps right now (1, or 1 - HitSlowPercent / 100 for HitSlowSeconds after a hit). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|HitReaction")
	float GetHitSlowScale() const { return HitSlowScale; }

	/** The single-node clip the body plays now (none: ragdoll, or a mesh without the walker's clips). For tests and debugging. */
	FName GetCurrentClipName() const;

	/** Kills it: health 0, footsteps off, the death ragdoll with the killing impulse. Fires OnDied. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Damage")
	void Die(FName HitBone = NAME_None, FVector ImpulseVector = FVector::ZeroVector);

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie")
	FMAZombieLimbSeveredSignature OnLimbSevered;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie")
	FMAZombieDiedSignature OnDied;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie")
	FMAZombieBecameCrawlerSignature OnBecameCrawler;

	// ---- Attacks (what the arms still allow) ---------------------------------------------------------------------

	/** True while that arm is on: its claw swipe is available. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Attack")
	bool CanClaw(bool bLeftArm) const { return !IsLimbSevered(bLeftArm ? EMAZombieLimb::LeftArm : EMAZombieLimb::RightArm); }

	/** Arms left, 0 to 2. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Attack")
	int32 GetClawArmCount() const { return (CanClaw(true) ? 1 : 0) + (CanClaw(false) ? 1 : 0); }

	/** Both arms gone: the only attack left is the lunge and the bite. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Attack")
	bool CanOnlyLungeBite() const { return GetClawArmCount() == 0; }

	/** On the floor and unable to move: a leg has just come off (until it crawls), or the knockdown ragdoll is running. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie")
	bool IsKnockedDown() const { return bFallStun || bKnockdownRagdoll; }

	/** The temporary knockdown ragdoll is running (alive: it rises again unless it is killed first). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie")
	bool IsKnockdownRagdoll() const { return bKnockdownRagdoll; }

	/** Rising from a knockdown: the zombie is upright again but cannot move until GetUpSeconds are over. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie")
	bool IsGettingUp() const { return bGettingUp; }

	/**
	 * Authority only. Knocks the zombie into a temporary ragdoll: KnockdownSeconds on the floor, then the capsule is moved to where the
	 * pelvis ended up, the pose at that moment is kept (GetGetUpSnapshot) and the zombie gets up, unless something kills it first
	 * (a headshot, the health). Ignored when dead, a crawler, already down, or inside KnockdownCooldownSeconds of the last get-up.
	 * ImpulseVector, kg*cm/s, throws the body (the way the blow went). Returns true when the zombie went down.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Damage")
	bool KnockDown(FName HitBone, FVector ImpulseVector);

	/** The ragdoll's pose at the moment of the last get-up (machines that simulate the mesh: not a dedicated server). For a Pose Snapshot node blending into the get-up animation. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie")
	const FPoseSnapshot& GetGetUpSnapshot() const { return GetUpSnapshot; }

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie")
	FMAZombieKnockedDownSignature OnKnockedDown;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie")
	FMAZombieGotUpSignature OnGotUp;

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

	/** Seconds on the floor after a leg comes off, before the crawl. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limbs", meta = (ClampMin = "0", Units = "s"))
	float LegSeverFallSeconds = 1.1f;

	/** Seconds in the knockdown ragdoll (a shotgun or explosion blast) before the zombie rises. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Knockdown", meta = (ClampMin = "0", Units = "s"))
	float KnockdownSeconds = 2.f;

	/** After the ragdoll ends: seconds upright but unable to move, for the get-up animation. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Knockdown", meta = (ClampMin = "0", Units = "s"))
	float GetUpSeconds = 6.5f;

	/** After a get-up: seconds before another knockdown can happen (a shotgun cannot keep it on the floor for ever). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Knockdown", meta = (ClampMin = "0", Units = "s"))
	float KnockdownCooldownSeconds = 2.5f;

	/** The pelvis bone the get-up places the capsule on. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Knockdown")
	FName PelvisBone = TEXT("pelvis");

	/** The shove of the leg's fall, as a multiple of the cutting hit's impulse. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limbs", meta = (ClampMin = "0"))
	float LegSeverKnockdownScale = 1.5f;

	// ---- Hit reactions by zone (P321 HR, Zombie.md "Hit Reactions & Crawler") -------------------------------------

	/** A leg hit puts a standing zombie on the floor when its raw damage is at least this, per 100 points of max health. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|HitReaction", meta = (ClampMin = "0"))
	float LegKnockdownMinDamage = 10.f;

	/** Seconds on the floor after a leg shot (the blast knockdown keeps KnockdownSeconds); then the normal get-up. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|HitReaction", meta = (ClampMin = "0.1", Units = "s"))
	float LegKnockdownSeconds = 1.4f;

	/** The leg shot's shove, as a multiple of the round's impulse: it takes the leg out from under the body. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|HitReaction", meta = (ClampMin = "0"))
	float LegKnockdownImpulseScale = 1.5f;

	/** Stagger push speed per point of raw damage (cm/s); an arm hit pushes ArmStaggerScale of that. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|HitReaction", meta = (ClampMin = "0"))
	float StaggerSpeedPerDamage = 7.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|HitReaction", meta = (ClampMin = "0", Units = "cm/s"))
	float StaggerMinSpeed = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|HitReaction", meta = (ClampMin = "0", Units = "cm/s"))
	float StaggerMaxSpeed = 420.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|HitReaction", meta = (ClampMin = "0", ClampMax = "1"))
	float ArmStaggerScale = 0.6f;

	/** How long the push drives the capsule; it then keeps StaggerCarryShare of its speed and the movement's braking stops it. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|HitReaction", meta = (ClampMin = "0.05", Units = "s"))
	float StaggerSeconds = 0.22f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|HitReaction", meta = (ClampMin = "0", ClampMax = "1"))
	float StaggerCarryShare = 0.4f;

	/** The movement slow after an arm, torso or (non-knockdown) leg hit: percent of the speed lost ... */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|HitReaction", meta = (ClampMin = "0", ClampMax = "95"))
	float HitSlowPercent = 40.f;

	/** ... for this long after the last such hit. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|HitReaction", meta = (ClampMin = "0", Units = "s"))
	float HitSlowSeconds = 1.2f;

	/** An unarmoured bullet to the head always kills (death ragdoll), even under the head's limb threshold. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|HitReaction")
	bool bBulletHeadshotKills = true;

	/** Marks the current wound spheres onto the zombie's material (up to MaxWoundSpheres). Purely cosmetic (no-op on dedicated server). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Gore")
	void AddWoundSphere(const FVector& WorldLocation, float RadiusCm = 8.f);

	/** Clears all shader wound spheres (called on pool reset). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Gore")
	void ClearWoundSpheres();

	/** Async-preloads StumpMeshesFemale / StumpMeshesMale so severing never calls LoadSynchronous(). Safe to call repeatedly. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Limbs")
	void PreloadStumpMeshes();

	static constexpr int32 MaxWoundSpheres = 4;

	/** The class of the flying limb. Null: AMASeveredLimbActor itself; a Blueprint child brings authored pieces and caps. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limbs")
	TSubclassOf<AMASeveredLimbActor> SeveredLimbClass;

	/** Off: no flying limbs (the cut is only the mesh). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limbs")
	bool bSpawnSeveredLimbActors = true;

	/**
	 * Stump caps on the body for a cut the mesh pool did not bake (placeholder bodies, a cut mesh still being built): P038's
	 * SM_Stump_<Limb>_<Sex>, on the limb's root bone. Empty: nothing is added. A Mutable cut mesh brings its own stump.
	 */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limbs")
	TMap<EMAZombieLimb, TSoftObjectPtr<UStaticMesh>> StumpMeshesFemale;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limbs")
	TMap<EMAZombieLimb, TSoftObjectPtr<UStaticMesh>> StumpMeshesMale;

	/** Where the stump sits on its bone: the cap's +Z points out of the body, along the bone's X (down the limb). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limbs")
	FTransform StumpRelativeTransform = FTransform(FRotator(-90.f, 0.f, 0.f));

	/**
	 * Optional modular skeletal body material sections (RE2R / L4D2 style): when non-empty, severing toggles these sections
	 * directly on the skeletal mesh (zero mesh rebuilds, unlimited multi-limb combos, works mid-ragdoll).
	 */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limbs|Modular")
	TMap<EMAZombieLimb, int32> ModularLimbMaterialSections;

	/** Matching flesh/bone stump cap material sections shown when the corresponding limb is severed. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limbs|Modular")
	TMap<EMAZombieLimb, int32> ModularStumpMaterialSections;

	/** Limb radii, cm, of the flying pieces (Head, L arm, R arm, L leg, R leg): the zombie body is thinner than the survivor's. 0 means the actor's default. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Limbs")
	TArray<float> FlyingLimbRadiiCm = { 0.f, 0.f, 0.f, 0.f, 0.f };

	/** The ZombieGaunt morph target of the body (P037). Ignored when the mesh has none. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Look")
	FName GauntMorphName = TEXT("ZombieGaunt");

	/** Physics assets when the variant's mesh brings none: PA_MetaHuman_Human (P017) and its male twin. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Physics")
	TSoftObjectPtr<UPhysicsAsset> PhysicsAssetFemale;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Physics")
	TSoftObjectPtr<UPhysicsAsset> PhysicsAssetMale;

	/** Physical material override applied to armored head/torso bodies (defaults to /Game/Authored/Physics/PM_Metal). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Physics")
	TSoftObjectPtr<class UPhysicalMaterial> ArmorPhysicalMaterial;

	/** Distance (cm) within which a zombie keeps AlwaysTickPoseAndRefreshBones with URO disabled for exact hitbox sync. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Physics", meta = (ClampMin = "100", Units = "cm"))
	float CloseAnimTierDistanceCm = 1500.f;

	/** Distance (cm) beyond which URO is enabled on top of OnlyTickPoseWhenRendered. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Physics", meta = (ClampMin = "500", Units = "cm"))
	float MediumAnimTierDistanceCm = 3500.f;

	/**
	 * Broad-phase-triggered bone refresh: called by ballistics when a ray actually intersects this zombie's outer
	 * bounding capsule so off-screen zombies don't burn CPU refreshing bones every frame.
	 */
	void EnsureFreshBonesForTrace();

	/** Updates skeletal mesh VisibilityBasedAnimTickOption and URO based on nearest viewer distance. */
	void UpdateAnimTickTier(float NearestViewerDistanceCm);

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
	/** Picks the body mesh the severed mask asks for (the pool's cut mesh) and swaps to it. True when the mesh changed. */
	bool UpdateCutMesh();
	/** Limbs the current mesh has cut away itself (a Mutable cut mesh): their bones must not be hidden, or the stump cap collapses with them. */
	uint8 ComputeBakedMask(const USkeletalMesh* Asset) const;
	void ApplyStumps(uint8 HiddenBits);
	void ApplyModularLimbSections(uint8 SeveredMask);
	void UpdateWoundMaterialParameters();
	void SpawnFlyingLimb(EMAZombieLimb Limb, FName Bone);
	void OnSeverMeshReady(int32 VariantIndex, EMAZombieLimb Limb);
	void UnbindSeverReady();
	void RefreshAttackState();
	/** Authority: a leg has come off. Stops it, puts it on the floor and starts the crawl after LegSeverFallSeconds. */
	void BeginLegFall(FName Bone, const FVector& Impulse);
	void EndLegFall();
	/** KnockDown with its own floor time (a leg shot's is shorter than a blast's). */
	bool KnockDownFor(FName HitBone, FVector ImpulseVector, float Seconds);
	/** Authority: the root-motion push of an arm or torso hit, Speed cm/s along Direction (flat). */
	void StartStagger(const FVector& Direction, float Speed);
	void StopStagger();
	/** Authority: HitSlowPercent off the speed for HitSlowSeconds (restarted by every hit). */
	void ApplyHitSlow();
	void EndHitSlow();
	/** Every machine: a leg came off and the zombie is a crawler now (OnBecameCrawler): it drops onto its hands. */
	UFUNCTION() void HandleBecameCrawler();
	/** The dismember component's events (P047 W2): logged here, the hook for limb-specific reactions. */
	UFUNCTION() void HandleDismemberLimb(EMAZombieLimb Limb, FName CutBone, FVector Impulse);
	UFUNCTION() void HandleHeadDestroyed(FVector Impulse);
	/** Authority: the knockdown timer ran out. Snapshots the pose, puts the capsule where the pelvis lies and stands the zombie up. */
	void GetUpFromKnockdown();
	void FinishGetUp();
	/** Authority: forgets a knockdown or get-up in progress (death, pool reset). */
	void ClearKnockdownState();
	void ApplyArmor();
	void ApplyArmorPhysicalMaterials();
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

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Combat", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UMAZombieCombatComponent> Combat;

	/** W004 (P061): Screamer shriek (10-14 m band, inhale, acoustic + anger) and HeavyBloated rupture; self-gates on the archetype. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MakeAlive|Special", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UMAZombieSpecialAbilities> SpecialAbilities;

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

	/** The hit that took the last limb off, for the flying limb's throw on every machine. Set just before the mask. */
	UPROPERTY(Replicated)
	FMAQuantizedImpulse SeverImpulse;

	/** True from ReturnToPool until the next ActivateFromPool: clients then change the armour and the limbs silently (no helmet falling off a parked zombie). */
	UPROPERTY(Replicated)
	bool bInPool = false;

	// ---- Local state
	bool bActivated = false;
	bool bIsCrawler = false;
	UPROPERTY(Replicated)
	bool bChasing = false;

	UPROPERTY(Transient)
	TArray<TObjectPtr<class UAnimSequence>> WalkerClips;

	UPROPERTY(Replicated)
	bool bSeatedRise = false;

	int32 WalkerClip = INDEX_NONE;
	FVector PreviousWalkerLocation = FVector::ZeroVector;
	float WalkerSpeed = 0.f;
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

	// ---- Limbs, local
	/** The limb whose cut mesh is on the body (EMAZombieLimb as int), -1: the variant's own mesh. */
	int32 CutMeshLimb = -1;
	/** The cut mesh that was swapped on: the body is ours to change while it carries this or the variant's own mesh. */
	TWeakObjectPtr<USkeletalMesh> SwappedCutMesh;
	/** Waiting for the pool to finish building a cut mesh. */
	FDelegateHandle SeverReadyHandle;
	/** Stump caps on the body, by limb. */
	UPROPERTY(Transient)
	TMap<EMAZombieLimb, TObjectPtr<UStaticMeshComponent>> StumpComponents;
	/** Async-preloaded stump meshes so severing never stalls on LoadSynchronous(). */
	UPROPERTY(Transient)
	TMap<EMAZombieLimb, TObjectPtr<UStaticMesh>> LoadedStumpsFemale;
	UPROPERTY(Transient)
	TMap<EMAZombieLimb, TObjectPtr<UStaticMesh>> LoadedStumpsMale;
	TSharedPtr<struct FStreamableHandle> StumpLoadHandle;
	/** Ring of up to MaxWoundSpheres object-space wound spheres (XYZ = local position, W = radius cm). */
	TArray<FLinearColor> WoundSpheres;
	int32 NextWoundSlot = 0;
	/** Lazy MIDs created only when a zombie actually receives a wound sphere. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<class UMaterialInstanceDynamic>> WoundMaterials;
	/** Authority: knocked to the floor by a leg cut, not yet crawling. */
	bool bFallStun = false;
	FTimerHandle LegFallTimer;

	// ---- Knockdown, authority
	/** In the temporary ragdoll (the replicated ragdoll state is on, the zombie is alive). */
	bool bKnockdownRagdoll = false;
	UPROPERTY(Replicated)
	bool bGettingUp = false;
	/** The way the knocking blow went: the zombie rises facing back along it. */
	FVector KnockdownDirection = FVector::ZeroVector;
	double LastGetUpTime = -1000.0;
	double NextAnimTierCheckTime = 0.0;
	uint64 LastBoneRefreshFrame = 0;
	bool bArmorPhysMatLoadTried = false;
	UPROPERTY(Transient)
	TObjectPtr<class UPhysicalMaterial> CachedArmorPhysMat;
	FTimerHandle KnockdownTimer;
	FTimerHandle GetUpTimer;
	FPoseSnapshot GetUpSnapshot;

	// ---- Hit reactions (P321 HR)
	/** OnBecameCrawler fired: the next crawler tick plays the drop, whatever was playing. */
	bool bPendingCrawlerDrop = false;
	float HitSlowScale = 1.f;
	FTimerHandle HitSlowTimer;
	uint16 StaggerRootMotionId = 0;
	double StaggerEndTime = -1.0;
	float StaggerSpeed = 0.f;
};
