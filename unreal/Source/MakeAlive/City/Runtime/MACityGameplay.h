// P291: the runtime gameplay pieces of a spawned city (P286's UMACityRuntimeSubsystem), placed from
// UMACityLibrary (P287) and the spawned FMACityLayout, the way the baked build places them
// (tools/P015_Physics_WaveOne/physics/place_world_physics.py, tools/unreal/rooms.py, tools/unreal/place_barricades.py,
// build_street.climbs):
//
//   Doors        AMADoorActor at every library door transformed to its lot (hinge at one jamb; a doorway
//                wider than 2.1 m gets two leaves, one hinged at each jamb, as place_world_physics). A
//                building with no library entry falls back to its layout physics doors, then its layout
//                doors (outer doors and shopfronts).
//   Windows      AMABreakableWindowActor panes from the layout's ground-floor window slots
//                (world_physics.windows, the slots the baked map breaks); a layout without them
//                (LoadFromJson does not fill them yet) gets none.
//   Climbs       AClimbRoute for every fire-escape climb of the sidecar routes, and one collision box
//                per fire-escape hull (the _col mesh has no fire-escape collision). Inner stair routes
//                are NOT actors: the baked map has none either (they are walk-test waypoints; the player
//                walks the stair geometry of the library meshes), so they are counted only.
//   Furniture    HISM per prop model (/Game/Props/<model>/<model>) for the static pieces, ALootContainer
//                actors for the lootable ones (the library furniture's Loot field), loot table from that
//                field and the looted model from its pair (_closed -> _open, _full -> _empty, the pairs
//                of assets/props/props.json), as rooms.py does from CityFurniture.json.
//   Vehicles     real /Game/Vehicles meshes for the barricade items of kind vehicle and for the
//                world_physics cover wrecks, tagged MAVehicle, with their glovebox/trunk/cargo loot spots
//                attached through UMAVehicleLootSubsystem (P267) right away (BeginPlay has already run).
//   Spawn        one APlayerStart at the layout spawn (1 m up, facing the layout facing), unless the
//                world already has one.
//
// UMACitySubsystem is fed from the runtime layout (SetFromRuntimeLayout) instead of city.json whenever
// this stage runs. Counts and the time of each stage are logged (CITYGAMEPLAY stage ...) and kept in
// FMACityGameplayStats.
//
// This subsystem does not spawn the city itself: call it after UMACityRuntimeSubsystem::SpawnFromLayout
// (SpawnGameplayForRuntimeCity does that lookup), or give it a layout directly. P292 wires the order.
//
// Console: MA.City.Gameplay (spawn the gameplay pieces of the runtime city in this world),
//          MA.City.GameplayClear.
// Commandlet: -run=MACityGameplayCheck [-in=<city.json>] spawns the layout through the runtime spawner
//             (navmesh off) into a transient world, then this stage, and logs the same stage lines.
#pragma once

#include "CoreMinimal.h"
#include "Commandlets/Commandlet.h"
#include "Subsystems/WorldSubsystem.h"
#include "City/Generate/MACityLayout.h"
#include "MACityGameplay.generated.h"

class AActor;
class UMACityLibrary;
class UStaticMesh;

/** Counts and stage timings of one gameplay spawn, for logs and checks. */
struct MAKEALIVE_API FMACityGameplayStats
{
	int32 Buildings = 0;
	int32 BuildingsWithLibrary = 0;
	int32 BuildingsWithoutLibrary = 0;
	int32 DoorSlots = 0;
	int32 DoorLeaves = 0;
	int32 DoorSlotsLibrary = 0;
	int32 DoorSlotsLayout = 0;
	int32 Windows = 0;
	int32 StairRoutes = 0;
	int32 FireEscapeClimbs = 0;
	int32 FireEscapeHullBoxes = 0;
	int32 FurnitureItems = 0;
	int32 FurniturePlaced = 0;
	int32 FurnitureSearchable = 0;
	int32 FurnitureSearchablePlaced = 0;
	int32 FurnitureMissingMeshItems = 0;
	int32 FurniturePairMissing = 0;
	int32 Vehicles = 0;
	int32 VehicleMeshesMissing = 0;
	int32 VehicleLootVehicles = 0;
	int32 VehicleLootSpots = 0;
	int32 CoverItems = 0;
	int32 CoverPlaced = 0;
	int32 CoverMeshesMissing = 0;
	int32 CoverLootVehicles = 0;
	int32 SpawnActors = 0;

	double DoorsMs = 0.0;
	double WindowsMs = 0.0;
	double ClimbsMs = 0.0;
	double FurnitureMs = 0.0;
	double VehiclesMs = 0.0;
	double SpawnMs = 0.0;
	double TotalMs = 0.0; // the stages that run before control (everything but the streamed doors/windows/containers)

	// P294: the per-building pieces (doors, windows, searchable containers) stream in nearest-first.
	int32 StreamedBuildings = 0;   // buildings fully streamed so far
	int32 StreamTicks = 0;         // ticks (or synchronous calls) that spent time streaming
	double NearMs = 0.0;           // spent before control, on the buildings around the spawn
	double StreamMs = 0.0;         // spent in later ticks
	double StreamWorstTickMs = 0.0;
};

UCLASS()
class MAKEALIVE_API UMACityGameplaySubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMACityGameplaySubsystem* Get(const UWorld* World)
	{
		return World ? World->GetSubsystem<UMACityGameplaySubsystem>() : nullptr;
	}

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickable() const override { return bStreaming; }

	/** Runs the streaming stage to the end now (the commandlet check; a game lets Tick do it over frames). */
	void StreamAllNow();
	/** True while a building within MA.City.GameplayRadiusM of the player still waits; farther ones wait for the player. */
	bool IsStreaming() const { return bStreaming && !bFarOnly; }
	int32 StreamPending() const { return StreamQueue.Num(); }

	/** Loads a city.json and places its gameplay pieces (no ground/buildings: use SpawnGameplayForRuntimeCity for a full city). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|CityGameplay")
	bool SpawnGameplayFromJson(const FString& Path);

	/** Places the gameplay pieces of the city UMACityRuntimeSubsystem has spawned in this world. False if none is spawned. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|CityGameplay")
	bool SpawnGameplayForRuntimeCity();

	/** Places the gameplay pieces of a layout (clears the previous gameplay pieces first). LibraryOverride replaces /Game/CityLib/CityLibrary when given. Plain C++: FMACityLayout is not a UStruct. */
	bool SpawnGameplayForLayout(const FMACityLayout& InLayout, const UMACityLibrary* LibraryOverride = nullptr);

	/** Destroys every actor this stage made (the runtime city's own actors stay). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|CityGameplay")
	void ClearGameplay();

	UFUNCTION(BlueprintPure, Category = "MakeAlive|CityGameplay")
	bool IsSpawned() const { return bSpawned; }

	const FMACityGameplayStats& GetStats() const { return Stats; }
	const FMACityLayout& GetLayout() const { return Layout; }
	const UMACityLibrary* GetLibrary() const { return LibraryAsset; }

	void LogSummary() const;

private:
	void TrackActor(AActor* Actor);
	void BeginStreaming(); // P294: queues the per-building work (doors, windows, containers)
	// P294: one slot at a time, so the streaming stage can stop on a time budget between any two spawns.
	int32 DoorSlotCount(const FMACityBuilding& B) const;
	void SpawnDoorSlot(const FMACityBuilding& B, int32 Slot);
	void SpawnWindow(const FMACityBuilding& B, int32 WindowIndex);
	bool SpawnContainer(const FMACityBuilding& B, int32 ItemIndex);
	UStaticMesh* LoadPropMeshCached(const FString& Model);
	/** Streams until BudgetSeconds is spent or the queue is empty. Returns the seconds used. */
	double StreamFor(double BudgetSeconds, bool bAll = false);
	FVector StreamFocus() const;
	void PlaceClimbs();
	void PlaceFurniture();
	void PlaceVehiclesAndCover();
	void PlaceSpawn();
	const UMACityLibrary* ResolveLibrary(const UMACityLibrary* Override);

	FMACityLayout Layout;
	FMACityGameplayStats Stats;
	bool bSpawned = false;

	// P294 streaming state: building indices still waiting, and the cursor of the one in progress.
	bool bStreaming = false;
	bool bFarOnly = false; // only buildings out of the radius are left
	FVector FarScanFocus = FVector::ZeroVector;
	double NearestFarCm = 0.0;
	bool bNearLogged = false;
	TArray<int32> StreamQueue;
	int32 CursorBuilding = -1;
	int32 CursorPhase = 0; // 0 doors, 1 windows, 2 containers
	int32 CursorIndex = 0;

	UPROPERTY()
	TMap<FString, TObjectPtr<UStaticMesh>> PropMeshes;

	UPROPERTY()
	TObjectPtr<UMACityLibrary> LibraryAsset;

	UPROPERTY()
	TArray<TObjectPtr<AActor>> SpawnedActors;
};

/** -run=MACityGameplayCheck [-in=models/city/city.json]: runtime city + gameplay pieces into a transient world. */
UCLASS()
class MAKEALIVE_API UMACityGameplayCheckCommandlet : public UCommandlet
{
	GENERATED_BODY()

public:
	UMACityGameplayCheckCommandlet(const FObjectInitializer& ObjectInitializer);

	virtual int32 Main(const FString& Params) override;
};
