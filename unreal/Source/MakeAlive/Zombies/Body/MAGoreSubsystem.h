// P048 (ZOM-14 / S055): pooled gore. Blood bursts, arterial fountains, wall and floor blood decals, corpse puddles, and the
// splatter that lands on survivors standing close.
//
// UMAGoreSubsystem listens to every AMAZombieCharacter that spawns in the world (P045 / P046 / P047: OnLimbSevered, OnDied and
// the damage component's OnZoneHit) through one small proxy object per zombie, and turns those events into:
//
//   * a bullet-wound puff on a hit to the torso or a limb, a cranial mist on a head hit (Niagara, soft pointers);
//   * a 1.2 s pulsing arterial fountain from a severed stump, attached to the limb's bone;
//   * an exit-wound ray (<= 3.5 m behind the wound): a directional blood decal on the wall or floor it reaches;
//   * a slowly widening dark glossy puddle under a corpse once its ragdoll has settled;
//   * close-quarters splatter: a dismemberment or a kill within 2.2 m of a survivor adds 0.12 to its BloodAmount (clamped
//     0..1) on its Mutable wardrobe (the 8B skin and clothes parameter).
//
// Budget (strict, counted, never timed): at most MaxLiveEmitters Niagara components alive at once (oldest fountain dropped
// first, new puffs refused when full), MaxDecals (128) wound decals in a ring buffer, MaxPuddles (24) puddles in their own
// ring. Decal components are made once and reused, never spawned per hit. A 40-zombie massacre therefore never holds more
// than 16 emitters and 152 decals, which is the whole GPU bill.
//
// Niagara is not linked into this module (as in MABallisticsSubsystem): systems are called by name through reflection and the
// FX are TSoftObjectPtr<UObject>; with a system left empty that burst is simply skipped. No blood systems or decal materials
// exist yet: set them with Configure (or the properties below) once they do.
//
// The subsystem works in a standalone game and on a listen server; a dedicated server makes no FX or decals.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Data/MAZombieData.h"
#include "Zombies/Body/MAZombieDamageComponent.h"
#include "MAGoreSubsystem.generated.h"

class AActor;
class AMAZombieCharacter;
class ASurvivorCharacter;
class UDecalComponent;
class UMaterialInterface;
class UMAGoreSubsystem;
class USceneComponent;

/** One zombie's event listener: dynamic delegates need a UObject that knows which zombie they came from. Made by the subsystem. */
UCLASS()
class MAKEALIVE_API UMAGoreZombieProxy : public UObject
{
	GENERATED_BODY()

public:
	void Bind(UMAGoreSubsystem* InOwner, AMAZombieCharacter* InZombie);
	void Unbind();

	UFUNCTION() void HandleLimbSevered(EMAZombieLimb Limb, FName Bone);
	UFUNCTION() void HandleDied(AMAZombieCharacter* Zombie);
	UFUNCTION() void HandleZoneHit(EMAZombieHitZone Zone, float HealthDamage, bool bArmorDeflected);

	TWeakObjectPtr<AMAZombieCharacter> Zombie;
	TWeakObjectPtr<UMAGoreSubsystem> Owner;
};

/** What one gore decal pool is: a ring of reusable decal components on one host actor. */
USTRUCT()
struct FMAGoreDecalRing
{
	GENERATED_BODY()

	UPROPERTY(Transient) TArray<TObjectPtr<UDecalComponent>> Decals;
	int32 Cap = 0;
	int32 Next = 0;
	int32 InUse = 0;
};

UCLASS()
class MAKEALIVE_API UMAGoreSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMAGoreSubsystem* Get(const UWorld* World) { return World ? World->GetSubsystem<UMAGoreSubsystem>() : nullptr; }

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual bool IsTickable() const override;
	virtual TStatId GetStatId() const override;

	// ---- Budget (hard caps) --------------------------------------------------------------------------------------

	static constexpr int32 MaxLiveEmitters = 16;
	static constexpr int32 MaxDecals = 128;
	static constexpr int32 MaxPuddles = 24;
	/** Furthest an exit wound can reach behind a hit. */
	static constexpr float ExitWoundRange = 350.f;
	/** A kill or a dismemberment closer than this splatters a survivor. */
	static constexpr float SplatterRange = 220.f;
	static constexpr float SplatterPerEvent = 0.12f;
	static constexpr float FountainSeconds = 1.2f;

	// ---- Content (soft: empty = that effect is skipped) ----------------------------------------------------------

	/** Niagara systems. A fountain system may read the float user parameters "Rate" (0..1, pulsed) and "Intensity". */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gore|FX") TSoftObjectPtr<UObject> BulletWoundPuff;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gore|FX") TSoftObjectPtr<UObject> HeadshotMist;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gore|FX") TSoftObjectPtr<UObject> ArterialFountain;
	/** Decal materials (deferred decal domain). Wound = wall or floor splat; Puddle = the glossy pool under a corpse. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gore|Decals") TSoftObjectPtr<UMaterialInterface> WoundDecalMaterial;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gore|Decals") TSoftObjectPtr<UMaterialInterface> PuddleDecalMaterial;

	/** Wound decal size in cm (depth, width, height), scaled 0.7..1.3 at random. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gore|Decals") FVector WoundDecalSize = FVector(12.f, 22.f, 22.f);
	/** Final puddle radius in cm, and the seconds it takes to get there. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gore|Decals", meta = (ClampMin = "10")) float PuddleRadius = 70.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gore|Decals", meta = (ClampMin = "1")) float PuddleGrowSeconds = 18.f;
	/** Seconds a corpse's ragdoll gets to come to rest before the puddle starts anyway. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gore|Decals", meta = (ClampMin = "0.5")) float SettleTimeoutSeconds = 6.f;

	/** Sets the content in one call (any argument may be empty). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Gore")
	void Configure(TSoftObjectPtr<UObject> InBulletWoundPuff, TSoftObjectPtr<UObject> InHeadshotMist, TSoftObjectPtr<UObject> InArterialFountain,
		TSoftObjectPtr<UMaterialInterface> InWoundDecal, TSoftObjectPtr<UMaterialInterface> InPuddleDecal);

	// ---- Events (the proxies call these; so can anything with better data) ---------------------------------------

	/** A bullet wound at Location; TravelDirection is the way the round was going (the exit-wound ray follows it). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Gore")
	void NotifyBulletWound(AMAZombieCharacter* Zombie, FVector Location, FVector TravelDirection, bool bHeadshot);

	/** A limb has come off at the stump: the fountain, a floor spatter, the splatter on survivors close by. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Gore")
	void NotifyLimbSevered(AMAZombieCharacter* Zombie, EMAZombieLimb Limb, FName Bone);

	/** The zombie died: splatter on survivors close by, and its puddle once the body settles. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Gore")
	void NotifyZombieDied(AMAZombieCharacter* Zombie);

	/** Adds Amount to the survivor's BloodAmount (clamped 0..1) on its wardrobe; returns the new value. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Gore")
	float AddSurvivorBlood(ASurvivorCharacter* Survivor, float Amount);

	/** Blood every survivor within SplatterRange of Location gets from one event (+0.12). Returns how many were splattered. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Gore")
	int32 SplatterSurvivorsNear(FVector Location);

	// ---- Counters (to check the budget without timing it) --------------------------------------------------------

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Gore") int32 GetLiveEmitters();
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Gore") int32 GetWoundDecalsInUse() const { return WoundRing.InUse; }
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Gore") int32 GetPuddlesInUse() const { return PuddleRing.InUse; }
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Gore") int32 GetEmittersSpawned() const { return EmittersSpawned; }
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Gore") int32 GetEmittersRefused() const { return EmittersRefused; }
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Gore") int32 GetDecalsStamped() const { return DecalsStamped; }
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Gore") int32 GetSurvivorsSplattered() const { return SurvivorsSplattered; }

private:
	friend class UMAGoreZombieProxy;

	struct FFountain
	{
		TWeakObjectPtr<UObject> Fx;
		double Start = 0.0;
	};
	struct FPuddle
	{
		TWeakObjectPtr<UDecalComponent> Decal;
		double Start = 0.0;
		float Radius = 0.f;
	};

	bool IsCosmeticWorld() const;
	void OnZombieSpawned(AActor* Actor);
	void BindZombie(AMAZombieCharacter* Zombie);
	void PruneProxies();

	/** Spawns one of the soft systems, refusing it when MaxLiveEmitters are alive (bEvictOldest: drops the oldest instead). */
	UObject* SpawnFx(const TSoftObjectPtr<UObject>& System, const FVector& At, const FRotator& Rotation, bool bEvictOldest);
	void StampWoundDecal(const FVector& At, const FVector& Normal, float Scale);
	UDecalComponent* TakeFromRing(FMAGoreDecalRing& Ring, int32 Cap);
	void EnsureHost();
	void BeginPuddle(AMAZombieCharacter* Zombie);
	void CheckSettled(TWeakObjectPtr<AMAZombieCharacter> Zombie, double DeathTime);
	bool TraceSurface(const FVector& From, const FVector& Direction, float Range, const AActor* Ignore, FHitResult& OutHit) const;

	UPROPERTY(Transient) TArray<TObjectPtr<UMAGoreZombieProxy>> Proxies;
	UPROPERTY(Transient) TObjectPtr<AActor> Host;
	UPROPERTY(Transient) FMAGoreDecalRing WoundRing;
	UPROPERTY(Transient) FMAGoreDecalRing PuddleRing;

	TArray<TWeakObjectPtr<UObject>> LiveFx;
	TArray<FFountain> Fountains;
	TArray<FPuddle> Puddles;
	FDelegateHandle SpawnHandle;
	int32 EmittersSpawned = 0;
	int32 EmittersRefused = 0;
	int32 DecalsStamped = 0;
	int32 SurvivorsSplattered = 0;
	bool bReady = false;
};
