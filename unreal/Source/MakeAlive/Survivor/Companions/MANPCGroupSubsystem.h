// P269 (NPC-01, SPECS 1.12): stray survivor groups, AI only. Single player first with AI: beyond the player's
// own community, 3-6 groups of 2-4 rolled survivors (MA.NPC.Groups, default 4) live in the city on their own.
// They are never registered in the community (AMAGameState::RegisterSurvivor is never called for them), so TAB
// never selects them and they never join the player's group; talking to them is P187.
//
// Each group: a leader (a persona pick: a Ruler archetype first, then the highest Wits) whose brain takes the
// Roam order (AMASurvivorAIController::SetRoamGoal) between points of interest in its district -- loot
// containers (vehicle spots included: they are ALootContainers), vehicle-door spots and building doors --
// searching loot containers through the same path the player uses (ALootContainer::TrySearch, so vehicle
// spots make their search noise on the acoustic bus), resting a while, then moving on. The other members use
// the P185/P186 brain in FollowLeader on the leader. Groups keep 20 m from the player's group and from each
// other (no faction fights yet): inside 20 m the leader holds and faces whoever approached. The P185/P186
// combat overlays run unchanged in both roles (a stray leader who must fight, fights; its group backs it up).
//
// Placement (once, after the horde director has seeded or 15 s have passed, navmesh ready): groups go to
// districts picked on a deterministic stream from the street seed (MASeed= as Modes reads it), at a POI more
// than 60 m from the player spawn and separated from the other groups' homes, each member rolled exactly like
// a dice survivor (Dice::RollGroup per member seed, persona re-rolled district-weighted per Dice::ApplyPersonaRoll's
// stray hookup note, without applying nudges twice). The district anchors/radii mirror the horde director's
// table (MAHordeDirectorSubsystem.cpp: file-private there, and that file is outside this item's claim, so the
// numbers are mirrored in the .cpp until it exposes them -- keep in sync).
//
// Performance (SPECS 1.8): brains tick at the companion rate only within 80 m of the player. Farther groups
// are suspended (AMASurvivorAIController::SetBrainSuspended) and this subsystem moves them on a 1 Hz timer
// (leader steps toward its goal projected on the navmesh, followers step with it; search/rest/POI advance runs
// on the same timer), resuming the brains inside 80 m. Console: MA.NPC.Groups <n> (0 = none, read at
// placement), MA.NPC.Debug 1 (each group's leader, goal and state over its leader).
//
// P360: placement only rolls the group and picks its spots. Its people are spawned, one a frame, when a player
// first comes within SpawnRadiusCm of its home; until then it is data and costs nothing. Once there, they stay.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Survivor/Creation/Dice.h"
#include "MANPCGroupSubsystem.generated.h"

class ALootContainer;
class AMASurvivorAIController;
class ASurvivorCharacter;

/** P269: what a group's current goal is: a plain point (a POI-exhausted fallback), a loot container, or a door. */
enum class EMANPCPoiKind : uint8
{
	Point,
	Loot,
	Door,
};

/** P269: where a group is in its POI cycle. The search itself is instant on arrival (like the player's). */
enum class EMANPCGroupPhase : uint8
{
	Traveling, // the leader is walking (or, far away, being stepped) to the goal
	Resting,   // arrived, searched if there was loot, resting until the phase end
};

UCLASS()
class MAKEALIVE_API UMANPCGroupSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMANPCGroupSubsystem* Get(const UWorld* World) { return World ? World->GetSubsystem<UMANPCGroupSubsystem>() : nullptr; }

	/** Brains run only this close to the player (cm); farther groups move on the 1 Hz timer (see the file head). */
	static constexpr float NearRadiusCm = 8000.f;
	/** A group's people appear when a player is this close to its home (cm): outside the brains' radius, so they are up first. */
	static constexpr float SpawnRadiusCm = 10000.f;

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	/** Placement ran (groups placed, or MA.NPC.Groups 0, or no POI/navmesh to place at). */
	bool IsPlaced() const { return bPlaced; }
	/** Groups placed at the start (live, dead-after-promotion-exhausted ones included). */
	int32 GetPlacedGroupCount() const { return Groups.Num(); }
	/** Survivors rolled for the groups at placement (spawned as the player comes near). */
	int32 GetPlacedSurvivorCount() const { return PlacedSurvivorCount; }

private:
	/** One point of interest found in the world at placement: a loot container/vehicle spot or a door, nav-projected. */
	struct FPoi
	{
		FVector PointCm = FVector::ZeroVector;
		TWeakObjectPtr<AActor> Actor;
		EMANPCPoiKind Kind = EMANPCPoiKind::Point;
		int32 DistrictIndex = INDEX_NONE; // row of the mirrored district table (nearest anchor)
	};

	/** A rolled member who has no pawn yet. */
	struct FPending
	{
		FRolledSurvivor Profile;
		FVector PointCm = FVector::ZeroVector;
		float Yaw = 0.f;
	};

	struct FGroup
	{
		int32 Index = INDEX_NONE; // placement order (stable: the group-avoid tie-break reads it)
		FName District;
		int32 DistrictIndex = INDEX_NONE;
		TArray<FPending> Pending; // not spawned yet, leader first; empty once the group is in the world
		TWeakObjectPtr<ASurvivorCharacter> Leader;
		TArray<TWeakObjectPtr<ASurvivorCharacter>> Followers; // spawn order, leader excluded
		FVector GoalCm = FVector::ZeroVector;                // current POI point (the leader's roam goal)
		TWeakObjectPtr<AActor> PoiActor;
		EMANPCPoiKind PoiKind = EMANPCPoiKind::Point;
		EMANPCGroupPhase Phase = EMANPCGroupPhase::Traveling;
		double PhaseEndSeconds = 0.0;    // Resting: when the rest ends and the next POI is picked
		double TravelStartSeconds = 0.0; // Traveling: arrival timeout (an unreachable POI is skipped)
		double NextStepSeconds = 0.0;    // the 0.25 s near / 1 s far step cadence
		bool bSuspended = false;         // far from the player: brains suspended, 1 Hz steps
		bool bPausedForPlayer = false;   // the player's group came inside 20 m: hold and face them
		bool bPausedForGroup = false;    // a lower-indexed group leader came inside 20 m: hold and face it
		bool bDead = false;              // no living member left
	};

	/** Spawns the next pending member; the last one gives the group its goal and follow targets. */
	void SpawnNext(FGroup& Group, UWorld* World, double NowSeconds);
	/** Finds the navmesh and places the groups (false: not yet, retry; true: placement ran either way). */
	bool TryPlaceGroups(UWorld* World, double NowSeconds);
	/** Collects the world's POIs (loot containers and doors), nav-projected and deterministically sorted. */
	void CollectPois(UWorld* World);
	/** Picks the group's next POI in its district (unlooted loot first-class; a point in the district as fallback) and sets its goal. */
	void PickNextPoi(FGroup& Group, UWorld* World, double NowSeconds);
	/** One group step: far (1 Hz teleport-steps) or near (poll the leader brain, pauses, search/rest FSM). */
	void StepGroup(FGroup& Group, UWorld* World, double NowSeconds);
	/** The far step: leader steps toward the goal on the navmesh, followers step with it, arrival searches/rests. */
	void FarStepGroup(FGroup& Group, UWorld* World, double NowSeconds);
	/** Arrival at the group's POI: search loot (same path as the player), open a closed door, then rest. */
	void ArriveAtPoi(FGroup& Group, ASurvivorCharacter* Leader, double NowSeconds);
	/** Searches Container for the leader through the player's path (TrySearch + loot roll + Wits XP). */
	bool TryLeaderSearch(ASurvivorCharacter* Leader, ALootContainer* Container) const;
	/** Leader dead/gone: promotes the first living follower (follow targets re-pointed). True when the group lives on. */
	bool EnsureLivingLeader(FGroup& Group);
	/** The nearest player-held pawn's location to FromCm (the player's group), false when no player pawn exists. */
	bool NearestPlayerLocation(const UWorld* World, const FVector& FromCm, FVector& OutCm) const;
	/** Projects a point onto the navmesh (false with no navmesh, or beyond the extent). */
	bool ProjectToNavigation(UWorld* World, const FVector& PointCm, FVector& OutCm) const;
	/** MA.NPC.Debug 1: state text over each living leader, a marker at its goal. */
	void DrawGroupDebug(UWorld* World) const;
	/** The controller of a group's pawn (null when unpossessed/gone). */
	static AMASurvivorAIController* ControllerOf(const ASurvivorCharacter* Pawn);

	TArray<FGroup> Groups;
	TArray<FPoi> Pois;
	FRandomStream Dice{ 1 }; // deterministic per street seed (see Initialize): same seed, same strangers
	bool bPlaced = false;
	double NextPlaceAttemptSeconds = 0.0;
	double StartedAtSeconds = 0.0;
	int32 PlacedSurvivorCount = 0;
};
