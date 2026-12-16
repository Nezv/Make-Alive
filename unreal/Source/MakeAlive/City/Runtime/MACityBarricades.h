// P290: runtime barricade spawner. Places FMACityLayout barricade items (tools/P242_City_WaveFour/buildings/barricades.py
// -> city.json barricades.items, or MABarricadeGen) into a world, mirroring tools/unreal/place_barricades.py:
// vehicles from /Game/Vehicles/<model> turned to face their dir (long-axis + front-sign off the mesh
// bounds), jersey blocks and sandbag walls from /Game/CityKit/Cover, everything else a blockout from the
// engine Cube/Cylinder sized from size_m (fallen tree and razor wire as horizontal cylinders, the
// checkpoint gate arm at 1 m). Missing meshes fall back to the blockout cube, as the Python placer does.
//
// MACityRuntime integration is one line in UMACityRuntimeSubsystem::SpawnBarricades() (that file is not
// part of P290): replace its blockout loop with
//   if (AActor* BarricadeActor = MACityBarricades::Spawn(GetWorld(), Layout.Barricades,
//       Stats.Barricades, Stats.BarricadeRealMeshes, Stats.BarricadeBlockouts)) TrackActor(BarricadeActor);
// (Stats.BarricadeRealMeshes/Blockouts are optional extra counters.)
//
// Commandlet: -run=MACityBarricadeSpawnCheck [-seed=N [-rules=] [-library=]] [-in=<city.json>]
// spawns the barricades into a transient world and logs the counts.
#pragma once

#include "CoreMinimal.h"
#include "Commandlets/Commandlet.h"
#include "City/Generate/MACityLayout.h"
#include "MACityBarricades.generated.h"

class AActor;

namespace MACityBarricades
{
	/**
	 * Spawns every barricade item into World on one tagged stage actor (one HISM per mesh/blockout group).
	 * Returns the actor to track (nullptr when there is nothing to place), and counts items placed with a
	 * real mesh vs a blockout fallback.
	 */
	MAKEALIVE_API AActor* Spawn(UWorld* World, const TArray<FMACityBarricade>& Items,
		int32& OutPlaced, int32& OutRealMeshItems, int32& OutBlockoutItems);
}

/** -run=MACityBarricadeSpawnCheck [-in=<city.json>] | [-seed=N]: spawns barricades into a transient world. */
UCLASS()
class MAKEALIVE_API UMACityBarricadeSpawnCheckCommandlet : public UCommandlet
{
	GENERATED_BODY()

public:
	UMACityBarricadeSpawnCheckCommandlet(const FObjectInitializer& ObjectInitializer);

	virtual int32 Main(const FString& Params) override;
};
