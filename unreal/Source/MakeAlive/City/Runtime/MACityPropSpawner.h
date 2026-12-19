// Runtime prop spawner: every FMACityProp of the layout (alley, sidewalk, road, farm, plaza, industrial, forest)
// as batched HISM components: the project's real meshes where they exist, weathered multi-part kits otherwise.
#pragma once

#include "CoreMinimal.h"
#include "City/Generate/MACityLayout.h"
#include "City/Generate/MACityTerrain.h"
#include "City/Generate/MACityWater.h"

class AActor;
class UWorld;

namespace MACityPropSpawner
{
	/** Spawns Layout.Props into one stage actor (tracked); returns how many props were placed. */
	MAKEALIVE_API int32 Spawn(UWorld* World, const FMACityLayout& Layout, const FMACityWater& Water,
		const FMACityTerrain& Terrain, TArray<TObjectPtr<AActor>>& Tracked);
}
