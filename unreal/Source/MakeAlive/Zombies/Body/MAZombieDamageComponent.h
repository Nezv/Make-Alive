// P046 (ZOM-12 / S055): per-bone hitbox routing, headshots and armour for one zombie.
//
// UMAZombieDamageComponent sits on an AMAZombieCharacter (P045) and turns "this bone was hit by this much" into what happens
// to that zombie. It listens on the authority to the owner's OnTakePointDamage (UGameplayStatics::ApplyPointDamage: the
// ballistics subsystem's bullets, melee traces) and OnTakeRadialDamage (explosions), and does the whole job itself through the
// pawn's public API (health attribute, SeverLimb, DetachHelmet, Die, hit reaction). AMAZombieCharacter::
// ApplyZombieHit (a thin wrapper that forwards here: one damage path).
//
// Zones (EMAZombieHitZone): every bone name of the MetaHuman skeleton maps to one of six zones, by name first (the fingers,
// the twist and corrective bones, the face rig, the toes) and by the skeleton's hierarchy for anything the names do not
// cover, so the mapping is the same on every machine and never depends on a physics asset. Neck bones are Torso unless
// bNeckCountsAsHead.
//
//   Head, unarmoured   the archetype's HeadshotMultiplier on the health (3.5x to 5x: one clean shot kills). On bullets the
//                      raw damage also builds the head-pop meter: one round at or above HeadPopSingleHitDamage (a slug, a
//                      high-calibre rifle) or HeadPopAccumulatedDamage over a life (shotgun pellets add up) takes the head
//                      off, which kills.
//   Head, helmeted     a metallic clang (sound, spark, OnArmorPing), HelmetHealthScale (0.15x) of the damage on the health,
//                      and the helmet's durability goes down by the raw damage. At 0 the helmet pops off: a real
//                      AMAPhysicsClutterActor flies from the head (and the pawn's own helmet is cleared by DetachHelmet).
//   Torso, vest        bullets do (1 - VestBulletReduction) = 35%, melee (1 - VestMeleeReduction); a ping plays.
//   Limbs              every zone's damage adds up against the archetype's LimbSeverDamageThresholds; at the threshold the limb
//                      comes off (SeverLimb; the head's kills).
//   Poise              every hit adds damage * the zone's poise factor to one meter that recovers over time. At the
//                      archetype's PoiseStaggerThreshold the zombie staggers (P018's directional hit reaction, the way the
//                      bullet was travelling); at KnockdownPoiseMultiplier times that (or one blast of BlastKnockdownDamage) it is
//                      knocked down: AMAZombieCharacter::KnockDown, a ragdoll for KnockdownSeconds (2 s) that gets up again by
//                      itself from where the pelvis lies, unless the zombie is killed on the floor (a headshot, the health).
//                      OnKnockdown fires too. A zombie on the floor is not staggered again and can still be shot, severed, killed.
//
// Wounds: an unarmoured bullet hit that hurt tells UMAGoreSubsystem::NotifyBulletWound the real impact point and travel direction
// (P048); WoundWasReported() lets Gore's own zone-hit listener skip its stand-in for that same hit.
//
// Blast damage (radial) is always Torso, ignores the armour and the head multiplier, and adds limb damage and poise.
//
// State (limb damage, head-pop meter, helmet durability, poise) is server side and resets itself the first time a zombie
// that is back at full health is hit, or when ResetForPool() is called (P045's ActivateFromPool/ReturnToPool should call it).
//
// Multiplayer: everything is decided on the authority. The armour ping is an unreliable multicast (sound, Niagara spark);
// nothing is spawned on a dedicated server but the helmet's clutter actor, which replicates itself.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/EngineTypes.h"
#include "Engine/NetSerialization.h"
#include "Data/MAZombieData.h"
#include "MAZombieDamageComponent.generated.h"

class AActor;
class AController;
class AMAPhysicsClutterActor;
class AMAZombieCharacter;
class UDamageType;
class UPrimitiveComponent;
class USoundBase;
class UStaticMesh;

/** The six anatomical zones a bone belongs to. */
UENUM(BlueprintType)
enum class EMAZombieHitZone : uint8
{
	Head,
	Torso,
	ArmL,
	ArmR,
	LegL,
	LegR
};

/** What hit it: decides which armour and which head rule apply. */
UENUM(BlueprintType)
enum class EMAZombieHitKind : uint8
{
	Bullet,
	Melee,
	Blast
};

/** Every hit that did something (authority): the zone, the damage that reached the health, and whether armour took the hit. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FMAZombieZoneHitSignature, EMAZombieHitZone, Zone, float, HealthDamage, bool, bArmorDeflected);
/** Armour was hit (every machine except a dedicated server's cosmetics): where, the surface normal, and helmet (true) or vest. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FMAZombieArmorPingSignature, FVector, Location, FVector, Normal, bool, bHelmet);
/** The helmet came off by damage (authority). */
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FMAZombieHelmetPoppedSignature);
/** Poise broke far enough to knock it down (authority): the bone hit and the shove. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FMAZombieKnockdownSignature, FName, Bone, FVector, Impulse);

UCLASS(ClassGroup = (MakeAlive), meta = (BlueprintSpawnableComponent))
class MAKEALIVE_API UMAZombieDamageComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UMAZombieDamageComponent();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** The damage component of an actor, nullptr when it has none. */
	static UMAZombieDamageComponent* FindOn(const AActor* Actor) { return Actor ? Actor->FindComponentByClass<UMAZombieDamageComponent>() : nullptr; }

	// ---- Zones ---------------------------------------------------------------------------------------------------

	/** The zone of a bone by its name alone (the MetaHuman skeleton, any LOD): fingers, twist, corrective and face bones included. Unknown names are Torso. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Damage")
	static EMAZombieHitZone ZoneFromBoneName(FName Bone);

	/** The zone of a bone on this zombie: the name rules, then the skeleton's hierarchy for a bone they do not know (a custom bone under a hand is an arm), then bNeckCountsAsHead. NAME_None is the torso. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Damage")
	EMAZombieHitZone ClassifyBone(FName Bone) const;

	/** The limb a zone severs (false for the torso). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Damage")
	static bool LimbOfZone(EMAZombieHitZone Zone, EMAZombieLimb& OutLimb);

	// ---- Damage (authority) --------------------------------------------------------------------------------------

	/**
	 * One hit, all of the rules above. Damage is the raw damage before any multiplier, TravelDirection the way the round or the
	 * blow was going (the shove's direction), ImpactPoint where it landed (the ping, the helmet's spin). Returns the damage that
	 * reached the health (0 when dead or not on the authority).
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Damage")
	float ApplyZombieDamage(float Damage, FName Bone, FVector TravelDirection, FVector ImpactPoint, EMAZombieHitKind Kind, AActor* Causer = nullptr);

	/** Clean slate for a pooled zombie: limb damage, head-pop meter, helmet durability and poise. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Damage")
	void ResetForPool();

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Damage")
	float GetZoneDamage(EMAZombieHitZone Zone) const { return ZoneDamage[static_cast<int32>(Zone)]; }

	/** The helmet's durability left (HelmetMaxDurability when untouched). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Damage")
	float GetHelmetDurability() const { return HelmetDurability < 0.f ? HelmetMaxDurability : HelmetDurability; }

	/** The hit being broadcast (OnZoneHit) has already told the gore subsystem its exact wound. */
	bool WoundWasReported() const { return bWoundReported; }

	/**
	 * P099 hook: Points of poise on top of what a hit's own damage added (a blunt weapon's PoiseStaggerDamage, a shove), by the same
	 * thresholds: a stagger at the archetype's PoiseStaggerThreshold, a knockdown at KnockdownPoiseMultiplier times that. Authority only.
	 * Returns 0 nothing, 1 staggered, 2 knocked down.
	 */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "MakeAlive|Zombie|Damage")
	int32 AddPoiseDamage(float Points, FName Bone, FVector Direction);

	/** The poise meter now, with its recovery counted up to this moment. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Damage")
	float GetPoise() const;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie|Damage")
	FMAZombieZoneHitSignature OnZoneHit;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie|Damage")
	FMAZombieArmorPingSignature OnArmorPing;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie|Damage")
	FMAZombieHelmetPoppedSignature OnHelmetPopped;

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Zombie|Damage")
	FMAZombieKnockdownSignature OnKnockdown;

	// ---- Tuning: zones -------------------------------------------------------------------------------------------

	/** The neck counts as the head (a neck shot gets the headshot rule). Off: the neck is torso. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Zones")
	bool bNeckCountsAsHead = false;

	/** Damage scale on the health for a hit to an arm or a leg (the limb still takes the scaled damage). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Zones", meta = (ClampMin = "0"))
	float LimbHealthScale = 1.f;

	/** A hit with this damage type (or a child of it) is a melee blow: no head-pop, the vest's melee reduction. Empty: every point damage is a bullet. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Zones")
	TSubclassOf<UDamageType> MeleeDamageType;

	// ---- Tuning: head --------------------------------------------------------------------------------------------

	/** One unarmoured bullet with at least this much raw damage takes the head off. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Head", meta = (ClampMin = "0"))
	float HeadPopSingleHitDamage = 70.f;

	/** Raw damage that unarmoured bullet hits to the head add up to over a life before the head comes off (a shotgun's pellets). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Head", meta = (ClampMin = "0"))
	float HeadPopAccumulatedDamage = 90.f;

	/** P047 W2: a bullet that takes the head's meter past its threshold without popping it (a pistol, a rifle round under
	 *  HeadPopSingleHitDamage) kills and leaves the head on. Off: the head comes off whole at the threshold (the old rule).
	 *  A melee blow at the threshold always cuts it off at the neck. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Head")
	bool bHeadshotKillsAtThreshold = true;

	/** P047 W2: the head can still pop this long after a headshot killed the zombie (the rest of a shotgun's pellets, the next
	 *  round of a burst): their raw damage keeps adding to the head-pop meter. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Head", meta = (ClampMin = "0"))
	float HeadPopAfterDeathSeconds = 0.15f;

	/** P047 W2: damage to the neck bones adds up on its own meter; at the head's limb threshold times this the head is cut off
	 *  at the neck (it flies as a piece and the zombie dies). 0: no neck cuts. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Head", meta = (ClampMin = "0"))
	float NeckSeverThresholdScale = 1.f;

	// ---- Tuning: armour ------------------------------------------------------------------------------------------

	/** Share of the damage that gets through a helmet to the health. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor", meta = (ClampMin = "0", ClampMax = "1"))
	float HelmetHealthScale = 0.15f;

	/** Raw damage the helmet takes before it comes off. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor", meta = (ClampMin = "1"))
	float HelmetMaxDurability = 120.f;

	/** Share of a bullet's damage a vest stops (0.65: the tactical Kevlar). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor", meta = (ClampMin = "0", ClampMax = "1"))
	float VestBulletReduction = 0.65f;

	/** The same for a melee blow (a vest is poor against a pipe). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor", meta = (ClampMin = "0", ClampMax = "1"))
	float VestMeleeReduction = 0.35f;

	/** A pop spawns an AMAPhysicsClutterActor of the helmet's mesh. Off: only the pawn's own loose helmet falls. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor")
	bool bPopHelmetAsClutterActor = true;

	/**
	 * The class of the flying helmet. Empty: AMAPhysicsClutterActor itself, whose mesh is set on the server only (MeshVariants does not
	 * replicate): for clients to see the mesh too, make a Blueprint child with MeshVariants = SM_ZombieHelmet_Security and put it here.
	 */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor")
	TSubclassOf<AMAPhysicsClutterActor> HelmetClutterClass;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor", meta = (ClampMin = "0.05", Units = "kg"))
	float HelmetMassKg = 1.1f;

	/** Speed the helmet leaves the head at, along the bullet and upwards. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor", meta = (ClampMin = "0", Units = "cm/s"))
	float HelmetPopSpeedCmS = 380.f;

	/** The flying helmet is removed after this long. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor", meta = (ClampMin = "1", Units = "s"))
	float HelmetClutterLifeSeconds = 25.f;

	/** Metallic clang of a helmet hit. Empty: silent. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor")
	TSoftObjectPtr<USoundBase> HelmetClangSound;

	/** Dull slap of a vest hit. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor")
	TSoftObjectPtr<USoundBase> VestHitSound;

	/** The spark: a Niagara system (Niagara is not linked into the module: it is called by name, skipped if the plugin or the asset is not there). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Armor", meta = (AllowedClasses = "/Script/Niagara.NiagaraSystem"))
	TSoftObjectPtr<UObject> ArmorSparkSystem;

	// ---- Tuning: poise -------------------------------------------------------------------------------------------

	/** Poise points one point of damage adds, by zone. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Poise", meta = (ClampMin = "0"))
	float PoiseFactorHead = 1.2f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Poise", meta = (ClampMin = "0"))
	float PoiseFactorTorso = 1.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Poise", meta = (ClampMin = "0"))
	float PoiseFactorArm = 0.6f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Poise", meta = (ClampMin = "0"))
	float PoiseFactorLeg = 1.5f;

	/** A hit that armour took still pushes: this share of its poise damage counts. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Poise", meta = (ClampMin = "0", ClampMax = "1"))
	float ArmorPoiseScale = 0.5f;

	/** Poise points the meter recovers per second. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Poise", meta = (ClampMin = "0"))
	float PoiseRecoveryPerSecond = 25.f;

	/** The meter at this many times the archetype's PoiseStaggerThreshold knocks the zombie down (a standing one: a crawler only staggers). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Poise", meta = (ClampMin = "1"))
	float KnockdownPoiseMultiplier = 2.5f;

	/** One blast (radial damage) with at least this much damage knocks a standing zombie down, whatever its poise. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Poise", meta = (ClampMin = "0"))
	float BlastKnockdownDamage = 30.f;

	/** The knockdown's shove, as a multiple of a stagger's. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Poise", meta = (ClampMin = "1"))
	float KnockdownImpulseScale = 2.5f;

	/** The stagger's shove: kg*cm/s per point of damage, between the two clamps (the ballistics subsystem's 3000 is a firm shove). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Poise", meta = (ClampMin = "0"))
	float ImpulsePerDamage = 90.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Poise", meta = (ClampMin = "0"))
	float MinImpulse = 600.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Zombie|Poise", meta = (ClampMin = "0"))
	float MaxImpulse = 5000.f;

protected:
	UFUNCTION()
	void HandlePointDamage(AActor* DamagedActor, float Damage, AController* InstigatedBy, FVector HitLocation, UPrimitiveComponent* HitComponent, FName BoneName, FVector ShotFromDirection, const UDamageType* DamageType, AActor* DamageCauser);

	UFUNCTION()
	void HandleRadialDamage(AActor* DamagedActor, float Damage, const UDamageType* DamageType, FVector Origin, const FHitResult& HitInfo, AController* InstigatedBy, AActor* DamageCauser);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_ArmorPing(FVector_NetQuantize10 Location, FVector_NetQuantizeNormal Normal, bool bHelmet);

private:
	AMAZombieCharacter* GetZombie() const;
	void PlayArmorPing(const FVector& Location, const FVector& Normal, bool bHelmet);
	/** The helmet comes off by damage: the clutter actor, then the pawn's own DetachHelmet. */
	void PopHelmet(const FVector& TravelDirection, const FVector& ImpactPoint, const FVector& Impulse);
	bool SpawnHelmetClutter(const FVector& TravelDirection, const FVector& ImpactPoint);
	float PoiseFactor(EMAZombieHitZone Zone) const;
	float RecoveredPoise(double Now) const;

	/** Damage each zone has taken (after its multipliers), server only. */
	float ZoneDamage[6] = { 0.f, 0.f, 0.f, 0.f, 0.f, 0.f };
	/** Raw damage of unarmoured bullet hits to the head. */
	float HeadRawDamage = 0.f;
	/** P047 W2: damage taken by the neck bones (after the zone's rules). */
	float NeckDamage = 0.f;
	/** P047 W2: when a headshot killed it (negative: none), for HeadPopAfterDeathSeconds. */
	double HeadKillTime = -1.0;
	/** Negative: not started (the first helmeted hit starts it at HelmetMaxDurability). */
	float HelmetDurability = -1.f;
	float Poise = 0.f;
	double PoiseTime = 0.0;
	/** The last hit told the gore subsystem its wound. */
	bool bWoundReported = false;
	/** Something has been recorded since the last reset. */
	bool bDirty = false;
	bool bBound = false;
	/** Async preload handle for armor ping audio/VFX (avoids LoadSynchronous hitches on hit). */
	TSharedPtr<struct FStreamableHandle> ArmorAssetLoadHandle;
};
