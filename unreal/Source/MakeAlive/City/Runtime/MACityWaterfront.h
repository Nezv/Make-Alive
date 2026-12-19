// Runtime 3D riverfront/waterfront spawner driven by Layout.CoastSegments (Coast Dictionary).
// Spawns modern concrete embankments, terracotta bike walk lanes, steel safety rails, column lamps,
// wooden benches, stone planters with saplings, gravel park paths, quay wharfs, and bridge abutments.
// wild_bank spawns nothing.
#pragma once

#include "CoreMinimal.h"

struct FMACityLayout;
class FMACityWater;
class FMACityTerrain;
class AActor;
class UWorld;

namespace MACityWaterfront
{
	MAKEALIVE_API int32 Spawn(UWorld* World, const FMACityLayout& Layout, const FMACityWater& Water,
		const FMACityTerrain& Terrain, TArray<TObjectPtr<AActor>>& Tracked);
}
