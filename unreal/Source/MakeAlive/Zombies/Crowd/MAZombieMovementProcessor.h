// P054 (ZOM-20 / S128): how the world zombies walk. Navmesh corridors, wander, and the ring a hunting crowd makes round its prey.
//
// One processor for every LOD of P052. It decides a velocity for each living zombie entity:
//
//   Dormant      wanders: a random reachable point within WanderRadiusCm, walks there at WanderSpeedScale x WalkSpeed, rests a few
//                seconds, picks the next.
//   Suspicious   walks to LastStimulusLocation at WalkSpeed and stops within StopRadiusCm of it (P056 makes it look around there).
//   Hunting /    chases the target actor (else LastStimulusLocation) at ChaseSpeed (Frenzied: x FrenziedSpeedScale). Hunters that come
//   Frenzied     within EngageRadiusCm of the same target are a crowd: each is given a SLOT on one of several rings round the target
//                (radius RingInnerCm..RingOuterCm, 95..220 cm by default, rings RingStepCm apart, slots SlotSpacingCm apart along a
//                ring, evenly spread over the full 360 degrees), and walks to its slot instead of to the target itself. The nearest
//                zombies take the inner ring (rank by distance, stickily), a slot that is behind a wall (not on the navmesh, or not
//                reachable in a straight navmesh line from the target) is dropped and its zombie goes to the next free one.
//   Far          a path is found with the navmesh (UNavigationSystemV1::FindPathAsync, one agent, P053) and stored as a short corridor
//                of waypoints in the entity's own fragment; it is replanned when the goal moves, now and then, when the corridor
//                ends short of the goal and when the zombie is stuck. A clear straight navmesh line to the goal needs no path.
//
// On top of that a radial separation keeps entities (and High actors) from stacking: each neighbour closer than SeparationCm pushes
// away in proportion to the overlap. Separation is gated by a navmesh raycast so it can never push a zombie through a wall.
//
// What it writes: FMassVelocityFragment of Low and Medium entities (P052's AdvanceEntity integrates it afterwards, so this runs
// BEFORE it), the entity's rotation when a zombie stands facing its prey, and its own FMAZombieSteerFragment. For a High entity
// (an AMAZombieCharacter) the velocity is applied as AddMovementInput on the actor, and the actor's own movement component moves it.
// It never writes anger, state or LastStimulusLocation (P056 owns them).
//
// Order (PostPhysics): this -> UMAZombieRepresentationProcessor (P052) -> UMAZombieAngerProcessor (P056).
//
// The steer fragment is added to an entity by this processor itself on its first pass (a deferred AddFragment), so the P051 trait
// needs no change. UMAZombieMassTrait::BuildTemplate may add it (BuildContext.AddFragment<FMAZombieSteerFragment>()) to skip that frame.
#pragma once

#include "CoreMinimal.h"
#include "MassEntityQuery.h"
#include "MassEntityTypes.h"
#include "MassProcessor.h"
#include "NavigationData.h"
#include "Mass/EntityFragments.h"
#include "MassMovementFragments.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Zombies/Crowd/MAZombieMassFragments.h"
#include "Zombies/Crowd/MAZombieRepresentationProcessor.h"
#include "MAZombieMovementProcessor.generated.h"

class AMAZombieCharacter;
class UNavigationSystemV1;
class ANavigationData;
class UWorld;

/** What a zombie is doing with its feet. */
UENUM()
enum class EMAZombieSteerMode : uint8
{
	Idle,   // standing: arrived, resting, or no way to go
	Wander, // walking to a wander point
	Seek,   // walking to a goal (the target, or the last stimulus)
	Ring    // walking to, or standing on, its slot of a crowd's ring
};

/** The corridor and the slot of one zombie, and the little state its steering needs. Plain data (no heap): about 250 bytes. */
USTRUCT()
struct MAKEALIVE_API FMAZombieSteerFragment : public FMassFragment
{
	GENERATED_BODY()

	static constexpr int32 MaxWaypoints = 10;

	/** Navmesh corner points to walk through, world cm, in order. The last one is the goal when bPartial is false. */
	FVector3f Waypoints[MaxWaypoints];

	/** The goal the corridor was planned for. */
	FVector3f GoalCm;

	/** The wander point being walked to. */
	FVector3f WanderCm;

	/** The navmesh point of the ring slot this zombie was given (valid while bHasSlot). */
	FVector3f SlotCm;

	/** Where the zombie was one stuck-check ago. */
	FVector3f StuckRefCm;

	/** Angle of the slot round the target (radians), to keep a slot when the crowd is re-solved. */
	float SlotAngle;

	/** Seconds until the corridor is replanned whatever else is true. */
	float RepathIn;

	/** Seconds of resting left (wander pause). */
	float PauseLeft;

	/** Seconds since the last stuck check. */
	float StuckTimer;

	uint8 NumWaypoints;
	uint8 NextWaypoint;

	/** Ring index of the slot (0 = innermost), -1 = none. */
	int8 RingIndex;

	EMAZombieSteerMode Mode;

	/** The corridor stops short of the goal (path partial, or longer than MaxWaypoints): replan at its end. */
	bool bPartial;
	bool bHasWander;
	bool bHasSlot;
	/** Counts in a crowd round its target (has hysteresis). */
	bool bEngaged;
	/** Within the arrive radius of its goal. */
	bool bArrived;
	/** P360: a path search is out; its answer fills the corridor. The zombie walks its old one meanwhile. */
	bool bPathPending;

	FMAZombieSteerFragment()
	{
		for (int32 I = 0; I < MaxWaypoints; ++I)
		{
			Waypoints[I] = FVector3f::ZeroVector;
		}
		GoalCm = WanderCm = SlotCm = StuckRefCm = FVector3f::ZeroVector;
		SlotAngle = 0.f;
		RepathIn = 0.f;
		PauseLeft = 0.f;
		StuckTimer = 0.f;
		NumWaypoints = 0;
		NextWaypoint = 0;
		RingIndex = -1;
		Mode = EMAZombieSteerMode::Idle;
		bPartial = bHasWander = bHasSlot = bEngaged = bArrived = bPathPending = false;
	}
};

static_assert(std::is_trivially_copyable_v<FMAZombieSteerFragment>, "FMAZombieSteerFragment must stay trivially copyable");
static_assert(UE::Mass::CFragment<FMAZombieSteerFragment>, "FMAZombieSteerFragment is not a Mass fragment");

UCLASS(meta = (DisplayName = "MA Zombie Movement"))
class MAKEALIVE_API UMAZombieMovementProcessor : public UMassProcessor
{
	GENERATED_BODY()

public:
	UMAZombieMovementProcessor();

	// ---- Tuning: the ring (cm) -------------------------------------------------------------------------------------------------

	/** Hunters this close (XY) to the same target form a crowd and take ring slots. */
	UPROPERTY(EditAnywhere, Category = "Ring", meta = (ClampMin = "200", Units = "cm"))
	float EngageRadiusCm = 1500.f;

	/** A crowd member leaves the crowd only past this (hysteresis against the engage radius). */
	UPROPERTY(EditAnywhere, Category = "Ring", meta = (ClampMin = "200", Units = "cm"))
	float DisengageRadiusCm = 1800.f;

	/** The innermost ring: a zombie here is in reach of the prey. */
	UPROPERTY(EditAnywhere, Category = "Ring", meta = (ClampMin = "40", Units = "cm"))
	float RingInnerCm = 95.f;

	/** The outermost of the three standard rings; rings are RingStepCm apart from RingInnerCm and a crowd too big for them gets more, further out. */
	UPROPERTY(EditAnywhere, Category = "Ring", meta = (ClampMin = "60", Units = "cm"))
	float RingOuterCm = 220.f;

	/** Along a ring, slot to slot (a capsule is 72 cm wide). */
	UPROPERTY(EditAnywhere, Category = "Ring", meta = (ClampMin = "40", Units = "cm"))
	float SlotSpacingCm = 78.f;

	/** The most rings a crowd gets. */
	UPROPERTY(EditAnywhere, Category = "Ring", meta = (ClampMin = "1", ClampMax = "12"))
	int32 MaxRings = 8;

	/** How often the slots are re-solved (a new member or a lost slot solves at once). */
	UPROPERTY(EditAnywhere, Category = "Ring", meta = (ClampMin = "0.5", ClampMax = "30", Units = "Hz"))
	float SlotSolveHz = 3.f;

	/** Hunters whose targets are this close are one crowd. */
	UPROPERTY(EditAnywhere, Category = "Ring", meta = (ClampMin = "50", Units = "cm"))
	float ClusterRadiusCm = 250.f;

	// ---- Tuning: separation (cm, cm/s) -----------------------------------------------------------------------------------------

	/** Centres closer than this (XY) push each other apart. Below the slot spacing so a settled ring does not push at all. */
	UPROPERTY(EditAnywhere, Category = "Separation", meta = (ClampMin = "10", Units = "cm"))
	float SeparationCm = 66.f;

	/** Speed of the push at full overlap. */
	UPROPERTY(EditAnywhere, Category = "Separation", meta = (ClampMin = "0", Units = "cm/s"))
	float SeparationSpeedCmPerSec = 110.f;

	/** A push weaker than this is dropped (no shimmer at rest). */
	UPROPERTY(EditAnywhere, Category = "Separation", meta = (ClampMin = "0", Units = "cm/s"))
	float SeparationDeadZoneCmPerSec = 6.f;

	/** The separation push is cut where it would leave the navmesh (a navmesh raycast, once per pushed zombie). */
	UPROPERTY(EditAnywhere, Category = "Separation")
	bool bKeepSeparationOnNavmesh = true;

	// ---- Tuning: corridors ----------------------------------------------------------------------------------------------------

	/** Path searches per pass: the rest wait for the next one. A clear straight line costs a raycast, not a search. */
	UPROPERTY(EditAnywhere, Category = "Path", meta = (ClampMin = "0"))
	int32 MaxPathsPerPass = 4;

	/** Seconds between periodic replans of a zombie that is walking (jittered by half). */
	UPROPERTY(EditAnywhere, Category = "Path", meta = (ClampMin = "0.5", Units = "s"))
	float RepathIntervalSeconds = 3.f;

	/** A corridor is replanned when its goal has moved this far (a slot is replanned at half of it). */
	UPROPERTY(EditAnywhere, Category = "Path", meta = (ClampMin = "10", Units = "cm"))
	float RepathGoalMoveCm = 150.f;

	/** A goal nearer than this is tried by a straight navmesh line first (no path search if the line is clear). */
	UPROPERTY(EditAnywhere, Category = "Path", meta = (ClampMin = "0", Units = "cm"))
	float DirectLineRangeCm = 2500.f;

	UPROPERTY(EditAnywhere, Category = "Path", meta = (ClampMin = "10", Units = "cm"))
	float WaypointReachCm = 12.f;

	/** A zombie this close to a slot (or to a goal it stops at) has arrived. */
	UPROPERTY(EditAnywhere, Category = "Path", meta = (ClampMin = "5", Units = "cm"))
	float ArriveRadiusCm = 6.f;

	/** A Suspicious zombie stops this close to the place it heard. */
	UPROPERTY(EditAnywhere, Category = "Path", meta = (ClampMin = "5", Units = "cm"))
	float StopRadiusCm = 150.f;

	/** The speed falls linearly to MinArriveSpeedFraction over the last this many cm to a slot. */
	UPROPERTY(EditAnywhere, Category = "Path", meta = (ClampMin = "10", Units = "cm"))
	float SlowDownRadiusCm = 160.f;

	UPROPERTY(EditAnywhere, Category = "Path", meta = (ClampMin = "0.05", ClampMax = "1"))
	float MinArriveSpeedFraction = 0.25f;

	// ---- Tuning: pace -----------------------------------------------------------------------------------------------------------

	UPROPERTY(EditAnywhere, Category = "Speed", meta = (ClampMin = "0.1", ClampMax = "1"))
	float WanderSpeedScale = 0.5f;

	UPROPERTY(EditAnywhere, Category = "Speed", meta = (ClampMin = "1", ClampMax = "2"))
	float FrenziedSpeedScale = 1.1f;

	UPROPERTY(EditAnywhere, Category = "Wander", meta = (ClampMin = "100", Units = "cm"))
	float WanderRadiusCm = 1500.f;

	UPROPERTY(EditAnywhere, Category = "Wander", meta = (ClampMin = "0", Units = "s"))
	float WanderPauseMinSeconds = 2.f;

	UPROPERTY(EditAnywhere, Category = "Wander", meta = (ClampMin = "0", Units = "s"))
	float WanderPauseMaxSeconds = 7.f;

	/** A zombie standing on its slot or stopped at a goal turns to face the target at this rate. */
	UPROPERTY(EditAnywhere, Category = "Speed", meta = (ClampMin = "0", Units = "deg/s"))
	float FaceTargetDegPerSec = 240.f;

	// ---- Test and tool hooks ---------------------------------------------------------------------------------------------------

	/** The processor that owns the actors (P052). Found by itself when not set; the self-test sets it to none. */
	void SetRepresentationProcessor(UMAZombieRepresentationProcessor* Processor) { Representation = Processor; bRepresentationSearched = true; }

	/** Seeds the wander dice (the self-test fixes it). */
	void SetRandomSeed(int32 Seed) { Dice.Initialize(Seed); }

	/** The self-test steps in one go, with no tick for an answer to arrive on: it searches in place. */
	void SetAsyncPaths(bool bAsync) { bAsyncPaths = bAsync; }

	int32 GetPassCount() const { return PassCount; }
	int32 GetPathSearchCount() const { return PathSearches; }
	int32 GetDirectLineCount() const { return DirectLines; }
	/** Slots found valid / dropped (off the navmesh or behind a border) and engaged zombies left without one, in the last solve of all crowds. */
	void GetLastSolveCounts(int32& OutValid, int32& OutDropped, int32& OutUnslotted) const { OutValid = LastValid; OutDropped = LastDropped; OutUnslotted = LastUnslotted; }

	/** The ring slot count the last solve found for a crowd round Anchor (-1: no crowd within ClusterRadiusCm of it). For tests. */
	int32 GetCrowdSizeAt(const FVector& Anchor) const;

protected:
	virtual void ConfigureQueries(const TSharedRef<FMassEntityManager>& EntityManager) override;
	virtual void Execute(FMassEntityManager& EntityManager, FMassExecutionContext& Context) override;

private:
	struct FEntry
	{
		FMassEntityHandle Entity;
		FTransformFragment* Transform = nullptr;
		FMassVelocityFragment* Velocity = nullptr;
		FMAZombieSteerFragment* Steer = nullptr;
		const FMAZombieAngerFragment* Anger = nullptr;
		const FMAZombieCombatFragment* Combat = nullptr;
		const FMAZombieMassParameters* Params = nullptr;
		AMAZombieCharacter* Actor = nullptr;
		FVector Pos = FVector::ZeroVector;
		FVector Target = FVector::ZeroVector; // what it hunts / walks to (the prey's feet, or the last stimulus)
		FVector Goal = FVector::ZeroVector;   // where it walks this pass (slot, target, wander point)
		FVector Desired = FVector::ZeroVector;
		float Speed = 0.f;
		float DistToTarget = 0.f;
		bool bHasTarget = false;
		bool bHunting = false;
		bool bHasGoal = false;
		bool bFaceTarget = false;
		int32 Cluster = -1;
	};

	struct FCluster
	{
		FVector Anchor = FVector::ZeroVector;
		FVector Center = FVector::ZeroVector; // the anchor on the navmesh
		bool bCenterValid = false;
		TArray<int32> Members;
	};

	/** What a crowd keeps from one solve to the next, so slots stay where they are while the crowd does not change. */
	struct FCrowdState
	{
		FVector Anchor = FVector::ZeroVector;
		TArray<float> RingOffset;
		TArray<int32> RingCount;
	};

	UMAZombieRepresentationProcessor* FindRepresentation(UWorld* World);
	void BuildCrowds(bool bSolve);
	void SolveCrowd(FCluster& Cluster, FCrowdState& State);
	bool PlanCorridor(FEntry& Entry);
	static void FillCorridor(FMAZombieSteerFragment& Steer, bool bFound, const FNavPathSharedPtr& Path);
	void PathFound(uint32 QueryId, ENavigationQueryResult::Type Result, FNavPathSharedPtr Path, FMassEntityHandle Entity, FVector3f Goal);
	void Steer(FEntry& Entry, int32 Index, float DeltaSeconds);
	FVector Separation(const FEntry& Entry, int32 Index) const;
	void Apply(FEntry& Entry, const FVector& Velocity, float DeltaSeconds) const;

	FMassEntityQuery EntityQuery;
	FMassEntityQuery PendingQuery;
	TWeakObjectPtr<UMAZombieRepresentationProcessor> Representation;
	bool bRepresentationSearched = false;
	double NextRepresentationSearch = 0.0;

	// valid inside one Execute only
	UNavigationSystemV1* PassNavSys = nullptr;
	ANavigationData* PassNavData = nullptr;

	TWeakPtr<FMassEntityManager> Manager; // the entities' home, for the answers that arrive between passes
	bool bAsyncPaths = true;

	TArray<FEntry> Entries;
	TArray<FCluster> Clusters;
	TArray<FCrowdState> CrowdStates;
	TMap<FIntPoint, TArray<int32>> Grid;
	FRandomStream Dice{ 54 };
	float SlotAccumulator = 1e6f;
	double SimTime = 0.0;
	int32 PathsLeft = 0;
	int32 PathCursor = 0;
	int32 PassCount = 0;
	int32 PathSearches = 0;
	int32 DirectLines = 0;
	int32 LastValid = 0;
	int32 LastDropped = 0;
	int32 LastUnslotted = 0;
};

/**
 * The no-PIE check of the crowd steering (the master's gate for P054). In the world you pass (the editor's Street map, navmesh
 * baked by P053's setup_navmesh.py) it spawns Count Hunting entities on random reachable navmesh points SpawnMinCm..SpawnMaxCm from
 * TargetCm, runs UMAZombieMovementProcessor and P052's UMAZombieRepresentationProcessor (which integrates the velocities, no actors,
 * no physics) at 30 Hz until all stand still or MaxSeconds, and prints: ring radii and spacing, the largest gap between zombies
 * round the target, the smallest separation (at the end and over the run), entities off the navmesh, and the frame they settled at.
 * Call it from the editor's Python:
 *     w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
 *     print(unreal.MAZombieMovementTools.run_steering_self_test(w, 20, unreal.Vector(0, -200, 5), 54, 1500, 3500, 90))
 * Returns the log (also in the editor's log as LogMAZombieSteer); the first line is PASS or FAIL, the line starting "JSON " holds the trails.
 */
UCLASS()
class MAKEALIVE_API UMAZombieMovementTools : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Zombie|Mass")
	static FString RunSteeringSelfTest(UWorld* World, int32 Count, FVector TargetCm, int32 Seed, float SpawnMinCm, float SpawnMaxCm, float MaxSeconds);
};
