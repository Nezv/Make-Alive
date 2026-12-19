// P057 (ZOM-23 / S052, SPECS 4.1): the acoustic horde director -- who is out there, and how shooting calls them in.
//
//   Seeding     160 dormant Mass entities, placed by district density (city_layout.py's districts and anchors, in
//               metres there, cm here): downtown and Main Street dense, the hospital and the military outpost
//               densest of all, the farm belt and the forest sparse. Ten of them stand near Main Street (the
//               Central Spine by the spawn) at the start. Entities are built exactly as the P051 trait builds
//               them (transform, velocity, combat and anger fragments, one shared FMAZombieMassParameters whose
//               numbers come from UMAZombieMassTrait::MakeParameters, pool variant from the pool subsystem when
//               it is there) and the builder pattern of the P052/P054/P056 tests -- there is no Mass config
//               asset in the repo to spawn from yet.
//   Heat        a sparse grid of ~50 m cells (5000 cm), fed by the acoustic bus (P055, subscribed in OnBatch):
//               every event adds heat by kind (MAHordeDirector::HeatForKind: a rifle shot 1.0, a suppressed shot
//               0.15, a melee hit 0.06, a sprinted step 0.025; the origin cell full, edge neighbours 0.35, corners
//               0.18) and each cell cools with a half-life (MA.Zombie.HeatHalfLife, 20 s by default). At a director
//               step (2 Hz): past MA.Zombie.HeatPull (3) the nearest dormant entities near the hottest cell are
//               given that cell's last loud origin as their LastStimulusLocation -- the goal UMAZombieMovementProcessor
//               (P054) already walks Suspicious zombies to, along navmesh corridors, i.e. along the streets; past
//               MA.Zombie.HeatReinforce (6) angry reinforcements trickle in, one per 1.5 s, from points 35..90 m
//               from the shooting, at least 35 m from every player camera and outside its view cone (a dormant
//               entity standing there woken angry, or a fresh entity spawned there when none stands there).
//   The cap     MA.Zombie.ActiveCap (20 by default, scalable past 40) bounds the entities this director has
//               activated (pulled in or trickled). Every activation goes through TryActivate (or the single
//               spawn path, which checks first): it refuses past the cap, so the count cannot pass it by any
//               route this director owns. Past ActiveCap, dormant zombies near a hot cell simply stay dormant
//               (under the director; P056 hearing can still make a Low zombie Suspicious on its own -- it has no
//               actor, and the High-LOD actors are capped a second way: when the representation processor (P052)
//               is found, its MaxHigh is set to the same cap, so at most ActiveCap zombies ever stand as High
//               actors, whoever woke them).
//
// What it writes: FMAZombieAngerFragment (AngerLevel floored, State raised, LastStimulusLocation = the hot
// origin) of its own tracked entities, and -- for one that P052 has promoted to a High actor, whose anger the
// representation pass copies from the actor back into the fragment every frame -- the actor's Anger attribute
// and SetChasing, exactly as P056's PushToActors does. It never writes a zombie that is Hunting somebody
// (a valid target actor): that chase is sight's, not the director's.
//
// Authority and world: game worlds that are not clients (the server's/standalone's bus feeds its zombies, as
// P055 says). Seeding waits for the world's Mass entity manager (UE::Mass::Utils::GetEntityManager) and its
// navmesh; both are the setup the Mass processors already assume, so until that setup exists in the level this
// subsystem idles (heat still accrues). Dormant entities that die stay tracked until their handle goes invalid
// (P052 destroys the entity), then the slot is freed. Fresh reinforcements are bounded by a total-entities cap
// (220 alive tracked) on top of the active cap.
//
// Numbers to play with (console): MA.Zombie.ActiveCap, MA.Zombie.HeatHalfLife, MA.Zombie.HeatPull,
// MA.Zombie.HeatReinforce, MA.Zombie.HordeDebug 1 (draws the heat cells, the last loud origins, the seeded
// district rings and spawn/dormant/active points; debug only, zero cost while off beyond the grid itself).
// P062 added the other noise sources (doors, glass, clutter, footsteps, explosions) onto this same grid: they
// arrive as acoustic events and feed the same Kind weights; the population mix is district-themed (P062).
#pragma once

#include "CoreMinimal.h"
#include "Mass/EntityHandle.h"
#include "Subsystems/WorldSubsystem.h"
#include "Math/RandomStream.h"
#include "Zombies/Crowd/MAZombieMassFragments.h"
#include "Zombies/AI/MAAcousticSubsystem.h"
#include "MAHordeDirectorSubsystem.generated.h"

struct FMassEntityManager;
class UMAZombiePoolSubsystem;
class UMAZombieRepresentationProcessor;
class UNavigationSystemV1;

namespace MAHordeDirector
{
	/** Heat one acoustic event adds (before the neighbour spread), times by PeakEnergy. 0 when PeakEnergy <= 0. */
	MAKEALIVE_API float HeatForKind(EMAAcousticKind Kind, float PeakEnergy);

	/** A heat value after DeltaSeconds of cooling with the given half-life (exact exponential). */
	MAKEALIVE_API float HeatAfterDecay(float Heat, float DeltaSeconds, float HalfLifeSeconds);

	/** The grid cell containing a world point (cells are CellSizeCm squares, anchored at the world origin). */
	MAKEALIVE_API FIntPoint HeatCellOf(const FVector& LocationCm, float CellSizeCm);
}

/**
 * The horde director (P057): seeds the 160 dormant zombies and turns sustained noise into a crowd, capped.
 * A ticking world subsystem (a UWorldSubsystem) so it can cool the grid every frame and step at 2 Hz; it
 * subscribes to the acoustic bus itself, like the anger processor (P056) does.
 */
UCLASS()
class MAKEALIVE_API UMAHordeDirectorSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMAHordeDirectorSubsystem* Get(const UWorld* World) { return World ? World->GetSubsystem<UMAHordeDirectorSubsystem>() : nullptr; }

	/** Tuning (cm, seconds). CellSizeCm is the heat grid's square; the ring bounds are the reinforcement distances. */
	static constexpr float CellSizeCm = 5000.f;          // 50 m
	static constexpr float PullRadiusCm = 15000.f;       // dormant zombies this far from the hot origin can be pulled
	static constexpr float RingMinCm = 3500.f;           // reinforcements: at least 35 m from the shooting and the cameras
	static constexpr float RingMaxCm = 9000.f;           // ...and at most 90 m, so they arrive while the heat lasts
	static constexpr int32 SeedPopulationCount = 160;    // the ambient population (the district table sums to this)
	static constexpr int32 MaxTotalEntities = 220;       // alive tracked, seeded + spawned reinforcements

	/** Has the ambient population been seeded (the Mass manager and the navmesh were there)? */
	bool IsSeeded() const { return bSeeded; }
	/** Dormant + active zombies this director tracks (seeded and spawned reinforcements still valid). */
	int32 GetTrackedCount() const { return Tracked.Num(); }
	/** Director-activated zombies right now (pulled + trickled, alive, not cooled back to Dormant). Never past the cap. */
	int32 GetActiveCount() const { return ActiveCount; }
	/** The cap as the CVars read it now (MA.Zombie.ActiveCap, clamped 0..128). */
	int32 GetActiveCap() const;
	/** Heat of the cell containing LocationCm (0 when cold). */
	float GetHeatAt(const FVector& LocationCm) const;
	/** P283: adds an externally risen zombie entity (a turned survivor) to the tracked population. Idempotent. */
	void RegisterTurnedZombie(FMassEntityHandle Entity);
	/** The hottest cell's heat and its last loud origin. False when every cell is cold/removed. */
	bool GetHottestHeat(float& OutHeat, FVector& OutOriginCm) const;

	// UTickableWorldSubsystem
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

private:
	struct FTracked
	{
		FMassEntityHandle Entity;
		int32 DistrictIndex = INDEX_NONE; // row of the seeding table, -1 for a spawned reinforcement
		bool bDirectorActive = false;     // holds one of the ActiveCap tokens (see the file head)
		EMAZombieAngerState ActiveMinState = EMAZombieAngerState::Dormant; // why the token was taken: pulled vs reinforced
		float ActiveAngerFloor = 0.f;     // anger the director keeps at least while the token is held
	};

	struct FHeatCell
	{
		float Heat = 0.f;
		FVector LastOriginCm = FVector::ZeroVector; // the last loud event's origin in (or spilling into) this cell
	};

	struct FRecentSpawn
	{
		FVector LocationCm = FVector::ZeroVector;
		double TimeSeconds = 0.0;
	};

	struct FCameraView
	{
		FVector LocationCm = FVector::ZeroVector;
		FVector Forward = FVector::ForwardVector;
		float HalfAngleDegrees = 45.f; // half the camera FOV, before the safety margin is added at the test
	};

	/** One zombie as a director step saw it: copies, so a spawn mid-step cannot leave pointers into moved chunks. */
	struct FSnapshot
	{
		int32 TrackedIndex = INDEX_NONE;
		FVector PosCm = FVector::ZeroVector;
		float AngerLevel = 0.f;
		EMAZombieAngerState State = EMAZombieAngerState::Dormant;
		bool bDead = true;
		bool bHasTarget = false;
	};

	void BindToBusIfNeeded(UWorld* World);
	void OnAcousticBatch(const FMAAcousticEvent* Events, int32 Num);
	void AddHeat(const FVector& OriginCm, float Weight);
	void CoolHeat(float DeltaTime);

	/** Seeds the 160 (once the manager and the navmesh are there). True when seeding ran (or was already done). */
	bool SeedPopulation(UWorld* World, FMassEntityManager& Manager, UNavigationSystemV1& NavSys);
	/** The P051/P052 entity, dormant or angry: builder pattern of the Mass tests, validated. INDEX_NONE handle when refused. */
	FMassEntityHandle SpawnZombieEntity(FMassEntityManager& Manager, const FVector& FeetCm, EMAZombieClass ZombieClass,
		EMAZombieOccupation Occupation, int32 ZombieIndex, bool bAngry, const FVector& AngerGoalCm);
	/** Shared parameters of a class, from a transient UMAZombieMassTrait (its MakeParameters reads the archetype asset). */
	const FMAZombieMassParameters& ParamsForClass(EMAZombieClass ZombieClass);

	void DirectorStep(UWorld* World, FMassEntityManager& Manager);
	int32 PruneAndRecount(FMassEntityManager& Manager); // frees tokens of dead/gone/cooled zombies; returns the active count
	/** The one dormant-to-active door for sightings: refuses past ActiveCap. True when the token was taken (or held). */
	bool TryActivate(FMassEntityManager& Manager, int32 TrackedIndex, const FVector& GoalCm, float AngerFloor, EMAZombieAngerState MinState);
	/** Raises (never lowers) an already-active zombie's stimulus while its region is hot. */
	void RefreshStimulus(FMassEntityManager& Manager, int32 TrackedIndex, const FVector& GoalCm);
	void PushAngerToHighActor(FMassEntityHandle Entity, float AngerLevel, bool bChasing);
	/** Trickle one angry reinforcement (woken dormant in the ring, else a fresh spawn there). Caller checked the cap. */
	bool TrickleReinforcement(UWorld* World, FMassEntityManager& Manager, UNavigationSystemV1* NavSys, const TArray<FSnapshot>& Snapshot, const FVector& HeatOriginCm);
	void ApplyCapToRepresentation(UWorld* World, int32 Cap);
	UMAZombieRepresentationProcessor* FindRepresentation(UWorld* World);

	TArray<FCameraView> GatherCameraViews(UWorld* World) const;
	bool IsOutsideCameraViews(const FVector& PointCm, const TArray<FCameraView>& Views) const;
	bool IsInSpawnRing(const FVector& PointCm, const FVector& HeatOriginCm, const TArray<FCameraView>& Views) const;
	void DrawDebug() const;

	TArray<FTracked> Tracked;
	TArray<FRecentSpawn> RecentSpawns;
	TMap<FIntPoint, FHeatCell> HeatCells;
	TMap<EMAZombieClass, FMAZombieMassParameters> ParamsCache;

	TWeakObjectPtr<UMAAcousticSubsystem> BoundBus;
	FDelegateHandle BatchHandle;
	TWeakObjectPtr<UMAZombieRepresentationProcessor> Representation;
	bool bRepresentationSearched = false;
	double NextRepresentationSearch = 0.0;
	int32 LastAppliedCap = INDEX_NONE;

	FRandomStream Dice{ 5711 };
	bool bSeeded = false;
	TArray<FVector> PopulatedAreas;
	void PopulateRuntimeCity(UWorld* World, FMassEntityManager& Manager, UNavigationSystemV1& NavSys);
	bool bSeedWaitLogged = false;
	double NextSeedAttempt = 0.0;
	double NextDirectorStep = 0.0;
	double NextTrickleTime = 0.0;
	int32 ActiveCount = 0;
	int32 NextZombieIndex = 0; // the pool-variant roll index, one per spawned entity
};
