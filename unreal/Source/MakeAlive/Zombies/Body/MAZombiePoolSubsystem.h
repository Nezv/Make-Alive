// P043 (ZOM-09 / S128): the zombies' pre-baked mesh pool and warm actor pool.
//
// Mesh pool: at map warm-up it builds PoolSize (24) zombie variants once, from (WorldSeed, VariantIndex) alone: sex, what the
// zombie did in life, how wounded and how dirty, which limb is already gone. Spawning during a wave then only reads a
// USkeletalMesh pointer out of an array (no Mutable compile, no NewObject) and the zombies of one variant share one mesh, so
// their vertex buffers are shared. A limb-sever cache holds the cut meshes (variant x limb), built after the pool on Mutable's
// threads, one update at a time.
//
// Actor pool: ActorPoolSize (28) actors of ActorClass are spawned during warm-up, parked (hidden, no collision, no tick),
// and AcquireZombie / ReleaseZombie only move them in and out of the world's play.
//
// Variant source (stubbed until P042 / P045 exist): a CustomizableObject per sex (CO_Zombie_F / CO_Zombie_M) when set,
// otherwise PlaceholderMeshes per sex (any USkeletalMesh, e.g. the survivors'). With placeholders every variant still has its
// own (sex, occupation, wound, severed limb) description, but the mesh is only picked from the list, and the sever cache hands
// back the uncut mesh (the caller hides the limb's bones).
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Engine/StreamableManager.h"
#include "Data/MAZombieData.h"
#include "Survivor/Creation/MutableWardrobe.h"
#include "MAZombiePoolSubsystem.generated.h"

class AActor;
class UCustomizableObject;
class UCustomizableObjectInstance;
class USkeletalMesh;

/** What the pool builds its variants from. Set it before WarmUp (UMAZombiePoolSubsystem::Configure). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAZombiePoolConfig
{
	GENERATED_BODY()

	/** The world's seed: with the variant index, the only input of a variant. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pool") int32 WorldSeed = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pool", meta = (ClampMin = "1", ClampMax = "64")) int32 PoolSize = 24;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pool", meta = (ClampMin = "0", ClampMax = "128")) int32 ActorPoolSize = 28;

	/** CO_Zombie_F / CO_Zombie_M (P042). Both empty = placeholder meshes. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pool|Source") TSoftObjectPtr<UCustomizableObject> ObjectFemale;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pool|Source") TSoftObjectPtr<UCustomizableObject> ObjectMale;
	/** The Component Name of the CO's skeletal mesh component. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pool|Source") FName MeshComponentName = TEXT("Body");
	/** What each occupation wears (option names of the CO's slots); a missing occupation wears "None" everywhere. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pool|Source") TMap<EMAZombieOccupation, FMutableWardrobeLook> OccupationLooks;

	/** Used when no Customizable Object is set. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pool|Source") TArray<TSoftObjectPtr<USkeletalMesh>> PlaceholderMeshesFemale;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pool|Source") TArray<TSoftObjectPtr<USkeletalMesh>> PlaceholderMeshesMale;

	/** The archetype whose occupation weights and pre-severed chance the pool rolls with (the common class). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pool") EMAZombieClass ArchetypeClass = EMAZombieClass::Shambler;
	/** Used when that archetype's DataAsset is not seeded. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pool") float FallbackPreSeveredChance = 0.25f;

	/** Limbs whose cut mesh is built for every variant after the pool (bits of 1 << EMAZombieLimb). 0 = on demand only. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pool|Sever", meta = (ClampMin = "0", ClampMax = "31")) int32 SeverPrewarmLimbMask = 0b11111;

	/** The class of the pooled actors (P045's AMAZombieCharacter, once it exists). Null = no actor pool. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pool|Actors") TSubclassOf<AActor> ActorClass;
	/** Actors spawned per frame during warm-up. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pool|Actors", meta = (ClampMin = "1")) int32 ActorsPerFrame = 2;
	/** Where parked actors wait. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pool|Actors") FVector ParkLocation = FVector(0.0, 0.0, -50000.0);
};

/** One variant: described by (WorldSeed, Index) alone. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAZombieVariant
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Variant") int32 Index = INDEX_NONE;
	UPROPERTY(BlueprintReadOnly, Category = "Variant") bool bMale = false;
	UPROPERTY(BlueprintReadOnly, Category = "Variant") EMAZombieOccupation Occupation = EMAZombieOccupation::Civilian;
	UPROPERTY(BlueprintReadOnly, Category = "Variant") bool bPreSevered = false;
	/** Its own mesh build failed (or its placeholder is missing): Mesh is another variant's body (null when none built at all). FLASH-06. */
	UPROPERTY(BlueprintReadOnly, Category = "Variant") bool bMeshFallback = false;
	/** Valid when bPreSevered. */
	UPROPERTY(BlueprintReadOnly, Category = "Variant") EMAZombieLimb SeveredLimb = EMAZombieLimb::Head;
	/** What the Customizable Object is asked for (the cut flag of a pre-severed one is already in it). */
	UPROPERTY(BlueprintReadOnly, Category = "Variant") FMutableWardrobeLook Look;
	/** 0..1, the gaunt morph of its archetype. */
	UPROPERTY(BlueprintReadOnly, Category = "Variant") float Gaunt = 0.7f;
	/** The finished mesh; null until the pool is ready. */
	UPROPERTY(BlueprintReadOnly, Category = "Variant") TObjectPtr<USkeletalMesh> Mesh;
};

DECLARE_MULTICAST_DELEGATE(FMAZombiePoolNativeEvent);
DECLARE_MULTICAST_DELEGATE_OneParam(FMAZombieActorNativeEvent, AActor*);

UCLASS()
class MAKEALIVE_API UMAZombiePoolSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMAZombiePoolSubsystem* Get(const UWorld* World) { return World ? World->GetSubsystem<UMAZombiePoolSubsystem>() : nullptr; }

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Deinitialize() override;

	/** Sets what the pool is built from. Call before WarmUp; ignored (with a warning) once warm-up has started. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Pool") void Configure(const FMAZombiePoolConfig& InConfig);

	/** The map's warm-up: builds the variants, then the sever cache, and spawns the parked actors. Asynchronous, safe to call once. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Pool") void WarmUp();

	// ---- Mesh pool (the hot path: array reads) ----

	/** True once the base mesh build has settled: every variant has a mesh, its own or (its build failed) another variant's. A failed variant never leaves the pool stuck not-ready. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Pool") bool IsMeshPoolReady() const { return bMeshPoolReady; }
	/** True when the sever cache of SeverPrewarmLimbMask is built (what is on demand is built whenever asked). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Pool") bool IsSeverCacheReady() const { return bSeverCacheReady; }
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Pool") bool IsActorPoolReady() const { return bActorPoolReady; }
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Pool") int32 GetVariantCount() const { return Variants.Num(); }
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Pool") const FMAZombieVariant& GetVariant(int32 VariantIndex) const;

	/** The variant a zombie index is given: the same (WorldSeed, ZombieIndex) always gives the same one. Needs no warm-up. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Pool") int32 VariantIndexForZombie(int32 ZombieIndex) const;
	/** The pooled mesh of a variant (index taken modulo the pool). Null before IsMeshPoolReady. No allocation, no Mutable. */
	USkeletalMesh* GetVariantMesh(int32 VariantIndex) const;

	/**
	 * The mesh of the variant with this limb already cut. From the cache when built; otherwise null and the build is queued
	 * (OnSeverMeshReady fires when it is done). With placeholder meshes (no Customizable Object) it returns the uncut mesh.
	 */
	USkeletalMesh* GetSeveredVariantMesh(int32 VariantIndex, EMAZombieLimb Limb);

	/** Variant index, limb. */
	DECLARE_MULTICAST_DELEGATE_TwoParams(FMAZombieSeverReady, int32, EMAZombieLimb);
	FMAZombieSeverReady OnSeverMeshReady;
	FMAZombiePoolNativeEvent OnMeshPoolReady;
	FMAZombiePoolNativeEvent OnActorPoolReady;

	// ---- Actor pool ----

	/**
	 * Takes a parked actor, puts it at Where, gives it the mesh of its variant and un-parks it. Null when the pool is empty
	 * (the pool never spawns during play: the miss is counted in GetActorPoolMisses). ZombieIndex only chooses the variant.
	 */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Pool") AActor* AcquireZombie(const FTransform& Where, int32 ZombieIndex);
	/** Parks the actor again (hidden, no collision, no tick) and returns it to the ring. False when it is not one of the pool's. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Pool") bool ReleaseZombie(AActor* Zombie);

	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Pool") int32 GetActorPoolFree() const;
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Pool") int32 GetActorPoolSize() const { return PoolActors.Num(); }
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Pool") int32 GetActorPoolMisses() const { return ActorPoolMisses; }

	/** After the actor is un-parked (the AI brain starts here) and just before it is parked (it stops). */
	FMAZombieActorNativeEvent OnZombieAcquired;
	FMAZombieActorNativeEvent OnZombieReleased;

	/** Seconds the warm-up took, once the mesh pool is ready (for the report). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Pool") float GetMeshPoolBuildSeconds() const { return MeshPoolBuildSec; }

	/** True once Configure has been accepted (the deterministic variant map and actor class are set). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Pool") bool IsConfigured() const { return bConfigured; }
	/** True once WarmUp has been called (Configure is ignored from then on). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|Zombie|Pool") bool IsWarmUpStarted() const { return bWarmUpStarted; }

private:
	/** Pure function of (Config, Index): the description of a variant. */
	FMAZombieVariant RollVariant(int32 Index) const;
	/** Instance parameters from a variant. */
	void ApplyToInstance(UCustomizableObjectInstance* Instance, const FMAZombieVariant& Variant, const FMutableWardrobeLook& Look) const;

	// Mesh jobs: one Mutable update at a time, base variants first, then the sever cache.
	struct FMeshJob
	{
		int32 VariantIndex = INDEX_NONE;
		int32 LimbIndex = INDEX_NONE; // INDEX_NONE = the variant's own mesh
		bool bPrewarm = false;        // part of the warm-up's sever cache (low priority), not asked for in play
	};
	void BuildPlaceholderPool();
	void StartMutablePool();
	void EnqueueJob(const FMeshJob& Job, bool bFront);
	void PumpJobs();
	void FinishJob(const FMeshJob& Job, USkeletalMesh* Mesh, bool bOk);
	void CheckMeshPoolDone();
	void QueueSeverPrewarm();
	UCustomizableObject* ObjectFor(bool bMale) const;
	static int64 SeverKey(int32 VariantIndex, int32 LimbIndex) { return (int64(VariantIndex) << 8) | int64(LimbIndex); }

	// Actor pool
	void SpawnActorBatch();
	void ParkActor(AActor* Actor) const;
	void UnparkActor(AActor* Actor, const FTransform& Where) const;
	void ApplyVariantMesh(AActor* Actor, int32 VariantIndex) const;
	/** After the base build settles: every variant with no mesh of its own borrows one (same sex first). Returns how many still have none. */
	int32 FillFallbackMeshes();
	/** Re-applies the right body mesh to zombies acquired before the mesh pool finished (e.g. startup or late placeholder load). */
	void RefreshActiveActorMeshes();

	FMAZombiePoolConfig Config;
	bool bConfigured = false;
	bool bWarmUpStarted = false;
	bool bDeinitialized = false;
	bool bMeshPoolReady = false;
	bool bSeverCacheReady = false;
	bool bActorPoolReady = false;
	double WarmUpStartedAt = 0.0;
	float MeshPoolBuildSec = 0.f;

	UPROPERTY(Transient) TArray<FMAZombieVariant> Variants;
	UPROPERTY(Transient) TObjectPtr<UCustomizableObject> LoadedObjectFemale;
	UPROPERTY(Transient) TObjectPtr<UCustomizableObject> LoadedObjectMale;
	/** Keep the Mutable instances alive: the pooled meshes belong to them. */
	UPROPERTY(Transient) TArray<TObjectPtr<UCustomizableObjectInstance>> Instances;
	UPROPERTY(Transient) TMap<int64, TObjectPtr<USkeletalMesh>> SeverCache;
	UPROPERTY(Transient) TArray<TObjectPtr<USkeletalMesh>> LoadedPlaceholders;

	TArray<FMeshJob> JobQueue;
	bool bJobRunning = false;
	int32 BaseJobsLeft = 0;
	int32 BaseFailures = 0;
	int32 SeverPrewarmLeft = 0;
	TSet<int64> SeverQueued;
	TSharedPtr<FStreamableHandle> PlaceholderHandle;

	UPROPERTY(Transient) TArray<TObjectPtr<AActor>> PoolActors;
	/** The pool's actors in play (PoolActors keeps them alive). */
	TSet<AActor*> ActiveActors;
	/** Variant each active actor was acquired for, so a late mesh-pool completion can still dress it. */
	TMap<TWeakObjectPtr<AActor>, int32> ActiveVariantIndices;
	int32 RingNext = 0;
	int32 ActorPoolMisses = 0;
};
