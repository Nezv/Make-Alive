// P286: the runtime city spawner v0. Given an FMACityLayout (MACityLayout.h, loaded from city.json or filled
// by the C++ generator later) it puts the city on the ground at runtime, in stages, and logs the count and
// time of each:
//
//   Ground      the city's base (surfaces.base), cut along the shores when it has water (MACityWater.h)
//   Water       the sea, lakes and rivers, decks and parapets where roads cross them, an unseen wall along the banks
//   Roads       one HISM strip per road segment (asphalt and dirt), joints lengthened like build_street.roads
//   Pavements   curb strips along the asphalt roads (build_street.roads' free-run rule) and one pad per lot
//   Plazas      flat slabs for surfaces.plazas
//   Farms       flat slabs for the farm fields and their crop rows along row_angle_deg
//   Buildings   one HISM per library/archetype, drawn mesh /Game/CityLib/<id>/<id> plus collision
//               /Game/CityLib/<id>/<id>_col; while the library is not imported yet (P287) a grey box
//               per lot from its footprint and height. P344: the drawn HISM (and grey boxes) carry a
//               per-instance cull distance of MA.City.BuildingCullM metres (default 140, 0 = off),
//               so only buildings near the camera draw, cast shadows or cost material sections;
//               collision/nav is untouched (collision is never distance-culled)
//   Forest      one HISM per species from /Game/CityKit/Trees/<species>/<species> (cylinder fallback)
//   Lamps       HISM posts built from the engine's Cylinder/Cube exactly like AMALightingRig::BuildLamps
//               (the baked map has no lamp mesh asset); collision on the foot and pole, lights deferred
//   Barricades  box/cylinder blockouts from barricades.items' size_m and dir (real models: P290/P291)
//   Navmesh     behind MA.City.RuntimeNav: a Dynamic RecastNavMesh and merged 40 m nav bounds volumes over
//               lots, roads and plazas, then a bounded rebuild (SetBuildBounds + Build)
//
// Doors are loaded and counted (FMACityBuilding::Doors); placing AMADoorActor is P291.
//
// Console: MA.City.SpawnFromJson <path>, MA.City.Clear.
// Commandlet: -run=MACitySpawnCheck [-in=<city.json>] [-nav=0|1] spawns into a transient world and logs the
// same stage lines; -nav defaults to 0 there so the check does not start a full navmesh build.
#pragma once

#include "CoreMinimal.h"
#include "Commandlets/Commandlet.h"
#include "Containers/Ticker.h"
#include "Subsystems/WorldSubsystem.h"
#include "City/Generate/MACityGroundMap.h"
#include "City/Generate/MACityLayout.h"
#include "City/Generate/MACityTerrain.h"
#include "City/Generate/MACityWater.h"
#include "MACityRuntime.generated.h"

class AActor;

/** Counts and stage timings of one spawn, for logs and checks. */
struct MAKEALIVE_API FMACitySpawnStats
{
	int32 GroundChunks = 0;
	int32 Buildings = 0;
	int32 BuildLibraryMeshes = 0;
	int32 BuildCollisionMeshes = 0;
	int32 BuildGreyBoxes = 0;
	int32 Doors = 0;
	int32 Roads = 0;
	int32 Pavements = 0;
	int32 LotPads = 0;
	int32 Plazas = 0;
	int32 Farms = 0;
	int32 FarmRows = 0;
	int32 Trees = 0;
	int32 TreeFallbacks = 0;
	int32 Lamps = 0;
	int32 Barricades = 0;
	int32 Props = 0;
	int32 NavBounds = 0;
	/** Water: fine cells cut along a shore, pieces of the unseen wall on the banks, spans carried over water and their
	 *  metres, and what stands in the water (which should be nothing). */
	int32 ShoreCells = 0;
	int32 ShoreWalls = 0;
	int32 Bridges = 0;
	double BridgeM = 0.0;
	int32 WetBuildings = 0;
	int32 WetTrees = 0;
	int32 WetLamps = 0;

	double WaterMs = 0.0;
	double GroundMs = 0.0;
	double RoadsMs = 0.0;
	double PavementsMs = 0.0;
	double PlazasMs = 0.0;
	double FarmsMs = 0.0;
	double BuildingsMs = 0.0;
	double ForestMs = 0.0;
	double LampsMs = 0.0;
	double BarricadesMs = 0.0;
	double PropsMs = 0.0;
	double NavmeshMs = 0.0;
	double TotalMs = 0.0;
	bool bNavMeshConfigured = false;
};

UCLASS()
class MAKEALIVE_API UMACityRuntimeSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMACityRuntimeSubsystem* Get(const UWorld* World)
	{
		return World ? World->GetSubsystem<UMACityRuntimeSubsystem>() : nullptr;
	}

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Deinitialize() override;

	/** Loads a city.json and spawns it (clears the previous runtime city first). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|CityRuntime")
	bool SpawnFromJson(const FString& Path);

	/** Spawns a layout (clears the previous runtime city first). Plain C++: FMACityLayout is not a UStruct. */
	bool SpawnFromLayout(const FMACityLayout& InLayout);

	/** Destroys every actor and component the spawner made. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|CityRuntime")
	void Clear();

	UFUNCTION(BlueprintPure, Category = "MakeAlive|CityRuntime")
	bool IsSpawned() const { return bSpawned; }

	/** Tries the spawned city's water with a survivor-sized capsule: the floor along every road over water, nothing
	 *  in the way on it, and the banks closed everywhere else. False if any of that fails (logged). */
	bool CheckWater() const;

	/** P348: loading-screen nav boost: true turns fully-async nav data gathering off so tile tasks build on all
	 *  workers (game-thread gather), false restores the saved setting (async gather on). Returns true once the nav
	 *  data exists and the boost is on. */
	bool SetNavLoadBoost(bool bOn);
	const FMACityLayout& GetLayout() const { return Layout; }
	const FMACityTerrain& GetTerrain() const { return Terrain; }
	const FMACitySpawnStats& GetStats() const { return Stats; }

	/** Player start position in Unreal cm: city at (x east, y up, z south) -> (x, z, y) * 100. */
	FVector GetSpawnLocationCm() const;
	double GetSpawnYawDegrees() const;

	void LogSummary() const;

private:
	void TrackActor(AActor* Actor);
	void SpawnGround();
	/** The water, its bed, the decks over it and the walls that keep people out of it (MACityRuntimeWater.cpp). */
	void SpawnWater();
	void SpawnRoads();
	void SpawnPavements();
	void SpawnPlazas();
	void SpawnFarms();
	void SpawnBuildings();
	void SpawnForest();
	void SpawnLamps();
	void SpawnBarricades();
	void SpawnGrass();
	void ConfigureRuntimeNavmesh();

	/** P298: navigation generated only around invokers (the survivors and the active zombies), see MACityRuntime.cpp. */
	void EnterNavInvokerMode();
	void LeaveNavInvokerMode();
	bool TickNavInvokers(float DeltaTime);

	FMACityLayout Layout;
	FMACitySpawnStats Stats;
	bool bSpawned = false;

	FMACityWater Water;
	FMACityTerrain Terrain;
	/** What lies where on the ground: the textures' blend and the grass (P320). */
	FMACityGroundMap GroundMap;
	/** The unseen wall along the banks, piece by piece (city metres), found when the ground is cut. */
	TArray<TPair<FVector2D, FVector2D>> ShoreEdges;

	UPROPERTY()
	TArray<TObjectPtr<AActor>> SpawnedActors;

	// P298
	bool bNavInvokerMode = false;
	bool bSavedInvokerFlag = false;
	float SavedActiveTilesInterval = 1.f;
	uint8 SavedGatheringMode = 0;
	// P348
	bool bNavLoadBoost = false;
	bool bSavedAsyncGather = true;
	FTSTicker::FDelegateHandle NavInvokerTicker;
	TSet<TWeakObjectPtr<AActor>> NavInvokerActors;
};

/** -run=MACitySpawnCheck [-in=models/city/city.json] [-nav=0|1]: spawns a city.json into a transient world. */
UCLASS()
class MAKEALIVE_API UMACitySpawnCheckCommandlet : public UCommandlet
{
	GENERATED_BODY()

public:
	UMACitySpawnCheckCommandlet(const FObjectInitializer& ObjectInitializer);

	virtual int32 Main(const FString& Params) override;
};
