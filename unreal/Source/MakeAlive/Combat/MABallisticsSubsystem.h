// P026 (PHYS-12): ballistics for the street. One world subsystem that follows a bullet through the world on the Bullet
// trace channel (MAPhysics::ECC_Bullet, physical material returned) instead of NightGuns' single Visibility hit:
//
//   - the hit's UPhysicalMaterial is looked up in DA_SurfaceImpacts (P016): penetration thickness, ricochet angle, decal,
//     Niagara bursts, how loud the impact is;
//   - thin Glass and thin Wood (a door, a pane) are crossed: the exit side is found by tracing back through the same
//     component, the round carries on with 0.65x of its damage (ResidualAfterPenetration), at most MaxPenetrations times;
//   - a shallow angle on Metal, Concrete or Asphalt (the entry's RicochetAngleDeg) bounces the round off, 0.5x damage;
//   - a zombie (UMAZombieDamageComponent, P046) gets the point damage with the hit's own bone and impact point (zones, headshot,
//     armour, limbs, exact wound, stagger, knockdown are the component's); it only gets the body push once it is a ragdoll;
//   - what is hit is pushed: AMAPhysicsClutterActor::Kick, a simulating body's impulse, UMARagdollComponent (a corpse that
//     is moving) or UMAPhysicalHitReactionComponent (a living flinch) on pawns;
//   - decals are a ring buffer of MaxDecals (96) UDecalComponents made once and reused for ever: automatic fire costs the
//     same memory and the same number of decals on screen at the first shot and the thousandth;
//   - the Niagara bursts (spark, splinter, blood; Niagara is not linked into the module, called by name, skipped if the
//     plugin or the system asset is not there) use the engine's own component pool and are throttled to
//     MaxBurstsPerSecond.
//
// Hooks: UNightJoin::Heard passes NightGuns' Impact events to HandleGunImpact (NightGuns' own trace and its first push,
// first hole and damage stay: the subsystem continues from that hit and adds what the Bullet channel and the surface
// data say). AI and other shooters call FireBullet, which traces from the start and applies everything itself.
// Console: MA.Ballistics 0 turns the whole thing off (the older NightGuns look alone); MA.Ballistics.Log 1 logs each hit.
//
// Multiplayer: damage, pushes and hit reactions only run where the world is not a client; decals and Niagara bursts only
// where the world is not a dedicated server.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Data/MASurfaceImpactData.h"
#include "MABallisticsSubsystem.generated.h"

struct FNightGunEvent;
class AActor;
class UDecalComponent;
class UMaterialInterface;
class USceneComponent;

/** One shot, for FireBullet. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMABulletParams
{
	GENERATED_BODY()

	/** Ignored by the trace, credited with the damage. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bullet")
	TObjectPtr<AActor> Shooter = nullptr;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bullet")
	FVector Origin = FVector::ZeroVector;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bullet")
	FVector Direction = FVector::ForwardVector;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bullet", meta = (ClampMin = "0", Units = "cm"))
	float RangeCm = 10000.f;

	/** Damage of the first hit; later hits get what is left after each penetration or ricochet. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bullet", meta = (ClampMin = "0"))
	float Damage = 35.f;

	/** The weapon's ImpulsePush (MAWeaponData): 1 is a firm shove. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bullet", meta = (ClampMin = "0"))
	float Push = 0.7f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bullet")
	FName GunId;

	/** Optional client timestamp (world seconds) for server-side hitbox rewind. Negative = live Chaos trace only. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bullet")
	double ClientShotTime = -1.0;

	/** If true, this round can penetrate flesh and head bone (e.g. rifles and snipers). Derived from GunId when unset via UMAWeaponData. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Bullet")
	bool bCanPenetrateFlesh = false;
};

/** What a bullet did, for FireBullet's caller (and the checks). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMABulletResult
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Bullet") int32 Hits = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Bullet") int32 Penetrations = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Bullet") int32 Ricochets = 0;
	/** Where the round ended: its last hit, or the end of its range. */
	UPROPERTY(BlueprintReadOnly, Category = "Bullet") FVector EndPoint = FVector::ZeroVector;
	/** The first thing it hit. */
	UPROPERTY(BlueprintReadOnly, Category = "Bullet") TObjectPtr<AActor> FirstActor = nullptr;
	UPROPERTY(BlueprintReadOnly, Category = "Bullet") EMASurfaceType FirstSurface = EMASurfaceType::Default;
	/** Damage left when it stopped. */
	UPROPERTY(BlueprintReadOnly, Category = "Bullet") float DamageLeft = 0.f;
};

/** A bullet landed: for the street's reverb and what zombies hear. Authority (and standalone) only. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FMABulletImpactNoiseSignature, FVector, Location, EMASurfaceType, Surface, float, LoudnessDb);
DECLARE_MULTICAST_DELEGATE_ThreeParams(FMAAnyBulletImpactNoise, const FVector& /*Location*/, EMASurfaceType /*Surface*/, float /*LoudnessDb*/);

UCLASS()
class MAKEALIVE_API UMABallisticsSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMABallisticsSubsystem* Get(const UWorld* World) { return World ? World->GetSubsystem<UMABallisticsSubsystem>() : nullptr; }

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Deinitialize() override;

	/** Follows one round from its origin: hits, damage, pushes, penetration, ricochets, decals and bursts. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Ballistics")
	FMABulletResult FireBullet(const FMABulletParams& Params);

	/**
	 * The NightGuns hook (UNightJoin::Heard): one Impact event is one pellet that hit. NightGuns has already pushed,
	 * damaged and made its hole at that hit, so the round is re-followed from the shooter on the Bullet channel and only
	 * what comes after (or differs) is added: the surface cue, the pushes of clutter and pawns, what lies behind.
	 */
	void HandleGunImpact(const FNightGunEvent& Event);

	/** The surface of a trace hit's physical material (Default when there is none). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Ballistics")
	EMASurfaceType SurfaceOf(const UPhysicalMaterial* Material) const;

	/** Decals in use right now (never above MaxDecals), and how many bursts and rounds the subsystem has handled. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Ballistics") int32 GetDecalsInUse() const { return DecalsInUse; }
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Ballistics") int32 GetDecalsPlaced() const { return DecalsPlaced; }
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Ballistics") int32 GetBurstsSpawned() const { return BurstsSpawned; }

	UPROPERTY(BlueprintAssignable, Category = "MakeAlive|Ballistics")
	FMABulletImpactNoiseSignature OnBulletImpactNoise;
	static FMAAnyBulletImpactNoise OnAnyBulletImpactNoise;

	// ---- Tuning -------------------------------------------------------------------------------------------------

	/** The decal ring buffer's size: the most bullet holes alive at once. */
	static constexpr int32 MaxDecals = 96;

	/** Damage kept after crossing glass or a thin wooden door. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics|Penetration", meta = (ClampMin = "0", ClampMax = "1"))
	float ResidualAfterPenetration = 0.65f;

	/** Damage kept after a rifle/sniper passes through flesh (soft tissue). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics|Penetration", meta = (ClampMin = "0", ClampMax = "1"))
	float ResidualAfterFleshPenetration = 0.72f;

	/** Damage kept after a rifle/sniper passes through head bone. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics|Penetration", meta = (ClampMin = "0", ClampMax = "1"))
	float ResidualAfterHeadBonePenetration = 0.55f;

	/** Glass, wood, or flesh crossed by one round. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics|Penetration", meta = (ClampMin = "0", ClampMax = "6"))
	int32 MaxPenetrations = 2;

	/** DA_SurfaceImpacts' glass is 0.6 cm: a real pane is thicker, so this is the least thickness of glass a round crosses. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics|Penetration", meta = (ClampMin = "0", Units = "cm"))
	float MinGlassPenetrationCm = 4.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics|Ricochet", meta = (ClampMin = "0", ClampMax = "1"))
	float ResidualAfterRicochet = 0.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics|Ricochet", meta = (ClampMin = "0", ClampMax = "4"))
	int32 MaxRicochets = 2;

	/** Cone of the bounce, degrees: a ricochet never leaves quite where the mirror says. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics|Ricochet", meta = (ClampMin = "0", Units = "deg"))
	float RicochetScatterDeg = 3.f;

	/** kg*cm/s of a Push of 1 on a simulating body (a 9 mm round is ~300 for real; the game wants it seen). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics|Push", meta = (ClampMin = "0"))
	float ImpulsePerPush = 3000.f;

	/** cm/s of velocity change a Push of 1 gives a clutter actor (AMAPhysicsClutterActor::Kick). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics|Push", meta = (ClampMin = "0"))
	float ClutterSpeedPerPush = 350.f;

	/** The most Niagara bursts started per second, all surfaces; the rest are skipped. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ballistics|Cue", meta = (ClampMin = "0"))
	int32 MaxBurstsPerSecond = 40;

private:
	/** A surface's entry with its soft assets loaded once, at the start of the world. */
	struct FResolved
	{
		FMASurfaceImpactEntry Entry;
		UMaterialInterface* Decal = nullptr;
		UObject* Spark = nullptr;
		UObject* Splinter = nullptr;
		UObject* Blood = nullptr;
	};

	FMABulletResult Follow(const FMABulletParams& Params, const AActor* SkipDamageOn, bool bFirstHitPushed);
	const FResolved& Resolved(EMASurfaceType Surface) const;
	void LoadSurfaces();

	bool CanPenetrate(EMASurfaceType Surface, const FResolved& Surface_, bool bAllowFlesh, float& OutMaxCm) const;
	bool CanWeaponPenetrateFlesh(const FMABulletParams& Params) const;
	/** Broad-phase outer-capsule sweep that calls EnsureFreshBonesForTrace() only on zombies actually intersected by the ray. */
	void RefreshZombieBonesAlongRay(const FVector& Start, const FVector& End, const AActor* IgnoredActor) const;
	/** The thickness of the component the hit entered along Dir, up to MaxCm: false if it is not crossed (too thick, or unknown). */
	bool MeasureThickness(const FHitResult& Hit, const FVector& Dir, float MaxCm, FHitResult& OutExit) const;

	void ApplyHit(const FHitResult& Hit, const FMABulletParams& Params, const FVector& Dir, float Damage, bool bSkipDamage, bool bSkipBodyImpulse) const;
	void PlaceDecal(const FResolved& Surf, const FVector& At, const FVector& Normal, UPrimitiveComponent* OnComponent);
	void Burst(const FResolved& Surf, EMASurfaceType Surface, const FVector& At, const FVector& Normal);
	bool BurstBudget();
	bool IsCosmeticWorld() const;
	bool IsAuthorityWorld() const;
	void EnsureHost();

	UPROPERTY(Transient)
	TObjectPtr<UMASurfaceImpactData> Data;

	/** Everything the resolved table points at, so the garbage collector keeps it. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UObject>> Keep;

	/** The decal ring buffer. Slots fill up to MaxDecals, then Next walks round for ever. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UDecalComponent>> DecalRing;

	UPROPERTY(Transient)
	TObjectPtr<AActor> Host;

	UPROPERTY(Transient)
	TObjectPtr<USceneComponent> HostRoot;

	TMap<uint8, FResolved> Table;
	FResolved Fallback;
	int32 DecalNext = 0;
	int32 DecalsInUse = 0;
	int32 DecalsPlaced = 0;
	int32 BurstsSpawned = 0;
	int32 BurstsSkipped = 0;
	int32 RoundsFollowed = 0;
	double BudgetWindowStart = 0.0;
	int32 BudgetUsed = 0;
};
