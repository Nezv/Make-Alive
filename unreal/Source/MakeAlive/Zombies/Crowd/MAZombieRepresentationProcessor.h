// P052 (ZOM-18 / S128): the zombies' level of detail. One Mass entity per world zombie; near the player it is an
// AMAZombieCharacter from P043's pool, a little further a throttled copy of one, and far away nothing but fragments.
//
//   High    < HighRadiusCm   up to MaxHigh entities (the closest and the angriest): a full pooled AMAZombieCharacter. The actor
//                            is the authority on position, health, anger and wounds; the entity copies them every frame.
//   Medium  < MediumRadiusCm up to MaxMedium entities: a pooled actor too, but 15 Hz, a coarse mesh LOD, no movement component.
//                            The entity drives it (position, with a ground trace); health, wounds and armour are the actor's own.
//   Low     further          no actor. UMAZombieRepresentationProcessor integrates the position from the velocity and lets the
//                            anger fade, in the fragments only.
//
// Promotion (PromoteEntity) acquires an actor from UMAZombiePoolSubsystem, puts on the entity's pool variant (the exact body
// mesh, whatever the actor held before), calls ActivateFromPool with the entity's severed-limb and armour masks and then writes
// the health and the anger into the actor's attributes. Demotion (DemoteEntity) reads all of that back (SyncEntityFromActor)
// and ReturnToPool + ReleaseZombie. What a zombie has lost therefore survives any number of round trips: severed limbs and the
// crawling that follows from a leg, health, helmet and vest, anger, the pool variant (its body). Not carried: the partial limb
// damage under a threshold and the helmet's wear (UMAZombieDamageComponent keeps them per actor and resets them in the pool).
//
// Entity position is the zombie's FEET (the ground point), not the capsule's centre: a crawler's capsule is shorter than a standing
// one's, and the centre would sink by the difference at every round trip.
//
// A dead zombie stays an actor (its corpse) until it is MediumExitRadiusCm away or CorpseLifetimeSeconds old; then the actor
// goes back to the pool and the entity is destroyed (bDestroyDeadEntities). Dead entities without an actor are never promoted.
//
// Runs on the game thread, on the server and in standalone only (it spawns nothing, it only moves pooled actors, but they are
// authority-only calls). The viewers are the player controllers' pawns (the survivors), else their camera.
#pragma once

#include "CoreMinimal.h"
#include "MassEntityQuery.h"
#include "MassEntityTypes.h"
#include "MassProcessor.h"
#include "Mass/EntityFragments.h"
#include "MassMovementFragments.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Zombies/Crowd/MAZombieMassFragments.h"
#include "MAZombieRepresentationProcessor.generated.h"

struct FMassExecutionContext;
class AMAZombieCharacter;
class UMAZombiePoolSubsystem;
class UWorld;

/** What stands in for an entity right now. */
UENUM(BlueprintType)
enum class EMAZombieLod : uint8
{
	Low,
	Medium,
	High
};

UCLASS(meta = (DisplayName = "MA Zombie Representation"))
class MAKEALIVE_API UMAZombieRepresentationProcessor : public UMassProcessor
{
	GENERATED_BODY()

public:
	UMAZombieRepresentationProcessor();

	// ---- Tuning (cm, Hz, seconds) -----------------------------------------------------------------------------------------

	/** Inside this distance (and among the MaxHigh best) an entity is a full actor. */
	UPROPERTY(EditAnywhere, Category = "LOD", meta = (ClampMin = "100", Units = "cm"))
	float HighRadiusCm = 4000.f;

	/** A High actor falls back to Medium only past this: the gap keeps one on the border from swapping every pass. */
	UPROPERTY(EditAnywhere, Category = "LOD", meta = (ClampMin = "100", Units = "cm"))
	float HighExitRadiusCm = 4500.f;

	UPROPERTY(EditAnywhere, Category = "LOD", meta = (ClampMin = "100", Units = "cm"))
	float MediumRadiusCm = 8500.f;

	/** A Medium or High actor goes back to the pool only past this. */
	UPROPERTY(EditAnywhere, Category = "LOD", meta = (ClampMin = "100", Units = "cm"))
	float MediumExitRadiusCm = 9000.f;

	UPROPERTY(EditAnywhere, Category = "LOD", meta = (ClampMin = "0"))
	int32 MaxHigh = 24;

	UPROPERTY(EditAnywhere, Category = "LOD", meta = (ClampMin = "0"))
	int32 MaxMedium = 24;

	/** Entities taken from the pool per pass: the spawn hitch is spread over passes. Demotions are never limited. */
	UPROPERTY(EditAnywhere, Category = "LOD", meta = (ClampMin = "1"))
	int32 MaxPromotionsPerPass = 4;

	/** An entity's rank for High is its distance minus this much per anger point, so an angry one beats a calm one slightly nearer. */
	UPROPERTY(EditAnywhere, Category = "LOD", meta = (ClampMin = "0", Units = "cm"))
	float AngerBiasCmPerPoint = 20.f;

	/** How often the LOD pass (distances, ranking, promotions) runs. The per-frame work is only the sync of the entities that have an actor, and the Low entities' advance. */
	UPROPERTY(EditAnywhere, Category = "LOD", meta = (ClampMin = "0.5", ClampMax = "60", Units = "Hz"))
	float ClassifyHz = 5.f;

	// ---- Tuning: Medium actors --------------------------------------------------------------------------------------------

	UPROPERTY(EditAnywhere, Category = "Medium", meta = (ClampMin = "1", ClampMax = "60", Units = "Hz"))
	float MediumTickHz = 15.f;

	/** The body mesh's forced LOD while Medium (1-based: 4 = LOD3, the slow walker's coarsest; 0 = automatic). */
	UPROPERTY(EditAnywhere, Category = "Medium", meta = (ClampMin = "0", ClampMax = "8"))
	int32 MediumForcedLod = 4;

	/** Medium actors are put on the ground by a short line trace (15 Hz, at most MaxMedium of them). */
	UPROPERTY(EditAnywhere, Category = "Medium")
	bool bSnapMediumToGround = true;

	UPROPERTY(EditAnywhere, Category = "Medium", meta = (ClampMin = "0", Units = "cm"))
	float GroundTraceUpCm = 150.f;

	UPROPERTY(EditAnywhere, Category = "Medium", meta = (ClampMin = "0", Units = "cm"))
	float GroundTraceDownCm = 400.f;

	// ---- Tuning: the entities ---------------------------------------------------------------------------------------------

	/** Entities without an actor, or with a Medium one, move by their velocity and lose anger by the archetype's half-life. Off when another processor does that. */
	UPROPERTY(EditAnywhere, Category = "Entity")
	bool bAdvanceEntities = true;

	UPROPERTY(EditAnywhere, Category = "Entity", meta = (ClampMin = "1", Units = "s"))
	float CorpseLifetimeSeconds = 180.f;

	/** A dead zombie's entity is destroyed when its corpse goes back to the pool. Off: it stays as a dead entity (never promoted). */
	UPROPERTY(EditAnywhere, Category = "Entity")
	bool bDestroyDeadEntities = true;

	// ---- Promotion and demotion (also what the LOD pass calls) ------------------------------------------------------------

	/**
	 * Gives the entity an actor of the given LOD (Medium or High). False when it has none to give: no pool, the pool is
	 * empty, the entity is dead or already has one (then only the LOD is switched). Authority only.
	 */
	bool PromoteEntity(FMassEntityManager& EntityManager, FMassEntityHandle Entity, EMAZombieLod Lod);

	/** Reads the actor back into the entity and returns it to the pool. False when the entity has no actor. */
	bool DemoteEntity(FMassEntityManager& EntityManager, FMassEntityHandle Entity);

	/**
	 * Demotes every linked actor (DemoteEntity each: the live actor state is read back into the entity first, then the
	 * actor goes back to the pool) and returns how many. The DEV zombies-off cheat uses it so no link is left pointing at
	 * a parked actor (FLASH-05). Authority only.
	 */
	int32 DemoteAllActors(FMassEntityManager& EntityManager);

	/** Actor -> entity: feet position, rotation, velocity, health, wounds (limbs, crawler), armour, anger, death. */
	static void SyncEntityFromActor(const AMAZombieCharacter& Zombie, FTransformFragment& Transform, FMassVelocityFragment& Velocity, FMAZombieCombatFragment& Combat, FMAZombieAngerFragment& Anger);

	/** The actor of an entity (null when it is Low). */
	AMAZombieCharacter* GetActorOf(FMassEntityHandle Entity) const;
	EMAZombieLod GetLodOf(FMassEntityHandle Entity) const;
	int32 CountWithLod(EMAZombieLod Lod) const;

	/** Replaces the players' positions as the viewers (for the self-test and for cutscenes); an empty array gives the players back. */
	void SetViewerOverride(const TArray<FVector>& Locations) { ViewerOverride = Locations; }

	/** The next Execute runs the LOD pass whatever the clock says. */
	void RequestImmediatePass() { ClassifyAccumulator = 1e6f; }

protected:
	virtual void ConfigureQueries(const TSharedRef<FMassEntityManager>& EntityManager) override;
	virtual void Execute(FMassEntityManager& EntityManager, FMassExecutionContext& Context) override;

private:
	struct FLink
	{
		TWeakObjectPtr<AMAZombieCharacter> Actor;
		EMAZombieLod Lod = EMAZombieLod::Low;
		double PromotedAt = 0.0;
		double DiedAt = -1.0;
	};

	struct FRank
	{
		FMassEntityHandle Entity;
		float DistCm = 0.f;
		float Score = 0.f;
	};

	void GatherViewers(UWorld* World, TArray<FVector>& OutViewers) const;
	static float NearestDistanceCm(const FVector& Location, const TArray<FVector>& Viewers);
	void RunLodPass(FMassEntityManager& EntityManager, FMassExecutionContext& Context, UWorld* World, const TArray<FVector>& Viewers, TArray<FRank>& Ranks);
	void ApplyLodMode(AMAZombieCharacter& Zombie, EMAZombieLod Lod) const;
	void RestoreFullMode(AMAZombieCharacter& Zombie) const;
	void PushMediumActor(AMAZombieCharacter& Zombie, const FVector& FeetLocation, const FRotator& Rotation, UWorld* World) const;
	void AdvanceEntity(const FMAZombieMassParameters& Params, FTransformFragment& Transform, const FMassVelocityFragment& Velocity, FMAZombieAngerFragment& Anger, float DeltaSeconds, bool bMoveOnly) const;
	UMAZombiePoolSubsystem* GetPool(UWorld* World) const;
	UWorld* ResolveWorld(const FMassEntityManager& EntityManager) const;

	FMassEntityQuery EntityQuery;
	TMap<FMassEntityHandle, FLink> Links;
	TArray<FVector> ViewerOverride;
	TArray<FRank> RankScratch;
	TArray<FVector> ViewerScratch;
	float ClassifyAccumulator = 0.f;
	float MediumAccumulator = 0.f;
	TWeakObjectPtr<UWorld> CachedWorld;
};

/**
 * The no-PIE check of the promotion cycle (the master's gate for P052): builds a transient game world, a pool with a few
 * actors, one zombie entity and a viewer, then: promote, shoot a leg off, demote, re-promote, walk away and come back, and
 * writes the limb state of every step. Call it from the editor's Python:
 *     print(unreal.MAZombieRepresentationTools.run_promotion_self_test("", 0))
 * Returns the log (also in the editor's log as LogMAZombieLod); the first line is PASS or FAIL.
 */
UCLASS()
class MAKEALIVE_API UMAZombieRepresentationTools : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** PlaceholderMeshPath: a USkeletalMesh object path to give every pool variant ("" = no mesh: the check is of the state, not the look). Seed: the world seed of the pool. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Mass")
	static FString RunPromotionSelfTest(const FString& PlaceholderMeshPath, int32 Seed);
};
