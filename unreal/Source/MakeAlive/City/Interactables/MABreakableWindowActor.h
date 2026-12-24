// P025 (PHYS-11): breakable window panes.
//
// AMABreakableWindowActor is one glass pane (ground floor and reachable windows). Intact: a thin box on the Breakable
// object channel that blocks bullets, melee, sight and pawns, with PM_Glass as its physical material. Shattered: the
// pane's collision is gone (a bullet trace goes straight on), a jagged rim of glass teeth stays in the frame, a burst
// of shards falls, glass crashes, and the frame becomes VAULTABLE (a shard-strewn frame can cut whoever vaults it).
//
// What breaks it (all on the server): bullets (the NightGuns Impact event, or TraceBullet below which also lets the
// round go on through with a loss of speed), melee and anything else that deals damage (TakeDamage), thrown objects
// (rigid hit above ThrowBreakImpulse), explosions (BreakAllInRadius or radial damage), and a player vaulting an intact
// window (QueryVault / CompleteVault).
//
// No Chaos body is ever made for a shard: the burst is a pooled instanced-mesh particle pool (UMAGlassSubsystem) that
// costs nothing once the shards have landed, the rim and the floor debris are static instances, and an optional Niagara
// system (ShardBurstSystem, spawned with the engine's pooling) can be set on top. The Niagara module is not linked: the
// system is spawned through reflection, so an unset or missing plugin is just skipped.
//
// Multiplayer: bShattered (with ShatterSeed, ShatterPoint, ShatterDir) is replicated with a RepNotify. The notify applies
// the state SILENTLY (collision off, rim built from the seed, same on every machine), so a late joiner sees a broken
// window with no crash and no burst; the sound and the burst come from an unreliable multicast cue only to those who
// were there. The actor sleeps (dormant) until it is broken, so hundreds of windows cost the net no per-frame time.
//
// Pane space: the actor's X is the pane's normal (outward), Y its width, Z its height, the origin the pane's centre.
#pragma once

#include "CoreMinimal.h"
#include "Engine/EngineTypes.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "Interaction/MAInteractable.h"
#include "NightGunsEvents.h"
#include "MABreakableWindowActor.generated.h"

class UBoxComponent;
class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UStaticMesh;
class UStaticMeshComponent;
class AMABreakableWindowActor;

/** What broke a pane. */
UENUM(BlueprintType)
enum class EMAGlassBreakCause : uint8
{
	Bullet,
	Melee,
	Thrown,
	Explosion,
	Vault,
	Script,
};

/** What a vault through this window will be like. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAWindowVaultInfo
{
	GENERATED_BODY()

	/** False when the frame is not (yet) usable and the caller did not ask to break the pane. */
	UPROPERTY(BlueprintReadOnly, Category = "Window") bool bAllowed = false;
	/** True when asking made the intact pane break (the vault goes through freshly broken glass). */
	UPROPERTY(BlueprintReadOnly, Category = "Window") bool bBrokeIt = false;
	/** Chance (0..1) the vaulter is cut by shards left in the frame. */
	UPROPERTY(BlueprintReadOnly, Category = "Window") float CutChance = 0.f;
	UPROPERTY(BlueprintReadOnly, Category = "Window") FVector Entry = FVector::ZeroVector;
	UPROPERTY(BlueprintReadOnly, Category = "Window") FVector Exit = FVector::ZeroVector;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FMAWindowVaultCutSignature, AMABreakableWindowActor*, Window, AActor*, Vaulter, float, Severity);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FMAWindowBrokenSignature, AMABreakableWindowActor*, Window, EMAGlassBreakCause, Cause, AActor*, Culprit);

UCLASS(Blueprintable)
class MAKEALIVE_API AMABreakableWindowActor : public AActor, public IMAInteractable
{
	GENERATED_BODY()

public:
	AMABreakableWindowActor();

	// ---- Placing ----------------------------------------------------------------------------------------------------

	/** Spawn one pane. At: the pane's centre, X out of the wall. SizeCm: width (Y) and height (Z). Call on the server. */
	static AMABreakableWindowActor* SpawnPane(UWorld* World, const FTransform& At, const FVector2D& SizeCm);

	// ---- Breaking (server only; a call on a client does nothing) ----------------------------------------------------

	/** Shatter the pane. Point: the hit, in the world. Dir: the way the blow went (into the glass). False if it was
	 *  already broken or this is not the server. */
	UFUNCTION(BlueprintCallable, Category = "Window")
	bool Break(FVector Point, FVector Dir, EMAGlassBreakCause Cause, AActor* Culprit = nullptr);

	/** Break every intact pane within a sphere (an explosion). Returns how many broke. */
	UFUNCTION(BlueprintCallable, Category = "Window", meta = (WorldContext = "WorldContextObject"))
	static int32 BreakAllInRadius(UObject* WorldContextObject, FVector Center, float RadiusCm, AActor* Culprit = nullptr);

	/**
	 * A bullet through the world. Traces the Bullet channel from Start to End; every intact pane on the way breaks
	 * (server only) and the round goes on with its speed scaled by BulletSpeedRetention, until it hits something that is
	 * not glass or its speed is under MinPenetrationSpeedScale. InOutSpeedScale: 1 at the muzzle, comes back reduced
	 * (damage and range scale with it). OutHit: the last thing hit. Returns true if something stopped the round.
	 */
	UFUNCTION(BlueprintCallable, Category = "Window", meta = (WorldContext = "WorldContextObject"))
	static bool TraceBullet(UObject* WorldContextObject, FVector Start, FVector End, AActor* IgnoredActor, AActor* Culprit,
		UPARAM(ref) float& InOutSpeedScale, FHitResult& OutHit, int32& OutPanesBroken);

	/** P119, server only: broken as a saved game left it (the same shards, from its seed), without a sound or noise. */
	void Restore(int32 Seed, const FVector& Point, const FVector& Dir, bool bCleared);

	// ---- State ----------------------------------------------------------------------------------------------------

	UFUNCTION(BlueprintPure, Category = "Window") bool IsShattered() const { return bShattered; }
	UFUNCTION(BlueprintPure, Category = "Window") bool IsVaultable() const { return bShattered; }
	UFUNCTION(BlueprintPure, Category = "Window") bool AreShardsCleared() const { return bShardsCleared; }
	UFUNCTION(BlueprintPure, Category = "Window") FVector2D GetPaneSize() const { return PaneSizeCm; }

	// ---- Vaulting ---------------------------------------------------------------------------------------------------

	/** Can this vaulter go through? On an intact pane with bBreakIfIntact the vault breaks it first (server). */
	UFUNCTION(BlueprintCallable, Category = "Window")
	FMAWindowVaultInfo QueryVault(AActor* Vaulter, bool bBreakIfIntact = true);

	/** The vault ended (server): rolls the cut. True if the vaulter was cut (OnVaultCut has been sent). */
	UFUNCTION(BlueprintCallable, Category = "Window")
	bool CompleteVault(AActor* Vaulter, bool bBrokeIt);

	/** Knock the teeth out of the frame and sweep the floor (server). Safe to vault afterwards. */
	UFUNCTION(BlueprintCallable, Category = "Window")
	bool ClearShards();

	/** P355: "Climb through", from where the sill can be got over; an intact pane breaks first. */
	virtual void GetInteractions(const APawn& User, TArray<FMAInteractionOption>& Out) const override;
	virtual bool ExecuteInteraction(APawn& User, FName Verb, int32 Index) override;

	// ---- Tuning (set on the Blueprint, or leave) -------------------------------------------------------------------------

	/** An optional Niagara system for the burst (spawned pooled, on top of the instanced shards). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Window|Cue", meta = (AllowedClasses = "/Script/Niagara.NiagaraSystem"))
	TSoftObjectPtr<UObject> ShardBurstSystem;

	/** Empty: /NightGlass/Materials/MI_NG_Window. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Window|Cue")
	TSoftObjectPtr<UMaterialInterface> GlassMaterial;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Window|Cue", meta = (ClampMin = "0", ClampMax = "200"))
	int32 ShardBurstCount = 44;

	/** How far a breaking window is heard by zombies and survivors (the hearing sense), cm. 55 m. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Window|Noise", meta = (ClampMin = "0", Units = "cm"))
	float NoiseRangeCm = 5500.f;

	/** What is left of a round's speed after one pane. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Window|Bullet", meta = (ClampMin = "0", ClampMax = "1"))
	float BulletSpeedRetention = 0.85f;

	/** A round slower than this (1 = muzzle speed) is stopped by the pane it breaks. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Window|Bullet", meta = (ClampMin = "0", ClampMax = "1"))
	float MinPenetrationSpeedScale = 0.15f;

	/** Rigid hit impulse (kg*cm/s) from which a thrown thing breaks the pane: a 1 kg bottle thrown at 8 m/s. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Window|Break", meta = (ClampMin = "0"))
	float ThrowBreakImpulse = 800.f;

	/** Damage (any kind) from which the pane breaks. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Window|Break", meta = (ClampMin = "0"))
	float MinBreakDamage = 1.f;

	/** Cut chance of a vault through a broken window whose shards are still there / were cleared / that the vault broke. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Window|Vault", meta = (ClampMin = "0", ClampMax = "1"))
	float CutChanceShards = 0.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Window|Vault", meta = (ClampMin = "0", ClampMax = "1"))
	float CutChanceCleared = 0.03f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Window|Vault", meta = (ClampMin = "0", ClampMax = "1"))
	float CutChanceFreshBreak = 0.6f;

	/** Server: somebody vaulted a frame with shards in it and was cut. Severity 0..1; the bleeding is the listener's. */
	UPROPERTY(BlueprintAssignable, Category = "Window")
	FMAWindowVaultCutSignature OnVaultCut;

	/** Server: the pane broke. */
	UPROPERTY(BlueprintAssignable, Category = "Window")
	FMAWindowBrokenSignature OnBroken;

	// ---- Replicated state -------------------------------------------------------------------------------------------

	/** Width (X) and height (Y) of the pane. Editable so the world builder (place_world_physics.py) can size it. */
	UPROPERTY(EditAnywhere, ReplicatedUsing = OnRep_PaneSize, Category = "Window")
	FVector2D PaneSizeCm = FVector2D(110.0, 130.0);

	UPROPERTY(ReplicatedUsing = OnRep_Shattered, BlueprintReadOnly, Category = "Window")
	bool bShattered = false;

	UPROPERTY(Replicated) int32 ShatterSeed = 0;
	UPROPERTY(Replicated) FVector_NetQuantize10 ShatterPoint;
	UPROPERTY(Replicated) FVector_NetQuantizeNormal ShatterDir;

	UPROPERTY(ReplicatedUsing = OnRep_ShardsCleared)
	bool bShardsCleared = false;

	/** Changes the pane's size (server, before it breaks). */
	void SetPaneSize(const FVector2D& SizeCm);

	// ---- Engine -------------------------------------------------------------------------------------------------------

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual float TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Window") TObjectPtr<UStaticMeshComponent> Pane;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Window") TObjectPtr<UInstancedStaticMeshComponent> Rim;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Window") TObjectPtr<UInstancedStaticMeshComponent> Debris;
	/** The frame once broken: blocks the Interact channel (so it can be aimed at) and overlaps pawns. Not a wall to sweeps. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Window") TObjectPtr<UBoxComponent> VaultVolume;

protected:
	UFUNCTION() void OnRep_PaneSize();
	UFUNCTION() void OnRep_Shattered();
	UFUNCTION() void OnRep_ShardsCleared();

	/** The sound and the burst; only to those who were there (unreliable). */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_ShatterCue(FVector_NetQuantize10 Point, FVector_NetQuantizeNormal Dir, int32 Seed, EMAGlassBreakCause Cause);

	UFUNCTION() void OnPaneHit(UPrimitiveComponent* HitComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit);

private:
	void ApplyPaneSize();
	/** The way over this sill from where User stands: the capsule's highest and last middle. False: none. */
	bool FindWayThrough(const APawn& User, FVector& OutApex, FVector& OutLanding) const;
	/** The silent state: no collision, no pane, a rim and debris from the seed. Idempotent. */
	void ApplyShatteredState();
	void ApplyShardsCleared();
	void BuildRim();
	void BuildDebris();
	void PlayCue(const FVector& Point, const FVector& Dir, int32 Seed);
	UMaterialInterface* Glass();
	float RollCutChance(bool bBrokeIt) const;
	/** Pane-local (Y, Z) of a world point, clamped inside the pane. */
	FVector2D LocalPaneSpot(const FVector& WorldPoint) const;

	bool bAppliedShatter = false;
	bool bAppliedCleared = false;
	bool bRimBuilt = false;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> GlassLoaded;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> ToothMesh;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> ChipMesh;
	FTimerHandle SleepTimer;
};

/**
 * One per world. (1) Routes NightGuns' Impact events that hit a pane to Break. (2) Owns the shard burst pool: one hidden
 * actor with one instanced mesh of a few hundred cubes, moved by a plain ballistic step while any shard is in the air,
 * and not ticked at all when none is. (3) Announces glass noises (OnGlassNoise) for listeners besides the AI hearing sense.
 */
UCLASS()
class MAKEALIVE_API UMAGlassSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool DoesSupportWorldType(const EWorldType::Type Type) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual bool IsTickable() const override;
	virtual TStatId GetStatId() const override;

	/** Throw shards from a pane. Center/Normal/SizeCm: the pane (Normal points out); Point: the hit; Dir: the blow's way. */
	void SpawnShardBurst(const FVector& Center, const FVector& Normal, const FVector2D& SizeCm, const FVector& Point,
		const FVector& Dir, int32 Seed, int32 Count, UMaterialInterface* Glass);

	/** Shards in the air now (the checks read it). */
	int32 ActiveShards() const { return Shards.Num(); }

	/** Server: a pane broke at Location; Range cm. */
	DECLARE_MULTICAST_DELEGATE_ThreeParams(FOnGlassNoise, const FVector& /*Location*/, float /*RangeCm*/, AActor* /*Instigator*/);
	FOnGlassNoise OnGlassNoise;

	static constexpr int32 Capacity = 384;

private:
	struct FShard
	{
		FVector At = FVector::ZeroVector;
		FVector Velocity = FVector::ZeroVector;
		FQuat Rotation = FQuat::Identity;
		FVector SpinAxis = FVector::UpVector;
		float SpinRate = 0.f;
		FVector Size = FVector(1.f);
		float FloorZ = 0.f;
		float Age = 0.f;
		float Life = 2.f;
		float RestedFor = -1.f; // < 0: still in the air
	};

	UFUNCTION() void OnGunEvent(const FNightGunEvent& Event);
	void EnsurePool(UMaterialInterface* Glass);

	UPROPERTY(Transient) TObjectPtr<AActor> Host;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Pool;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> Cube;
	TArray<FShard> Shards;
	int32 LastDrawn = 0;
	FVector Park = FVector::ZeroVector;
	bool bBound = false;
};
