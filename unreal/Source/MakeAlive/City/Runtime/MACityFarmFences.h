// Runtime wooden post-and-rail farm fences around FMACityLayout::Farms polygons,
// grounded on FMACityTerrain with shared-border deduplication, wet-point skips,
// and 4.5 m gate openings wherever roads or farm tracks cross a fence line.
#pragma once

#include "CoreMinimal.h"

struct FMACityLayout;
class FMACityWater;
class FMACityTerrain;
class AActor;
class UWorld;

namespace MACityFarmFences
{
	/** Spawns terrain-grounded wooden post-and-rail fences for Layout.Farms. Returns total spawned pieces (posts + rails). */
	MAKEALIVE_API int32 Spawn(UWorld* World, const FMACityLayout& Layout, const FMACityWater& Water,
		const FMACityTerrain& Terrain, TArray<TObjectPtr<AActor>>& Tracked);
}
