// Visuals 3: tall conifer corridors and forests, wooden utility poles with sagging power lines, and a pine
// treeline round the city's edge (the misty forested horizon). Self-contained: the runtime city spawner calls
// MACityCorridorProps::Spawn once, after its own forest, and everything made is tracked for Clear().
//
//   Trees   /Game/CityKit/Trees/<spruce_tall|pine_tall|fir_dense|pine_sapling|pine_01_a|pine_01_b|pine_01_c>: 12-26 m, random yaw, slight lean,
//           scale jitter, on roadsides (behind the sidewalks), in free wave-3 lots, on park and farm edges, in open
//           ground, and in a dense belt along the ground's edge. Never on a road or its sidewalk, in a lot, in water.
//           Three HISM classes per species: near a road (trunk collision, 60 m cull, wind on), mid (none, 50 m cull,
//           LOD1/LOD2 only, wind off past 35 m) and far (none, no shadow, 400 m cull, LOD2 only, wind off past 25 m).
//           P347. Their materials are dark evergreen instances of MI_Tree_*; the same tint is put on the forest
//           SpawnForest made (whose HISMs also get a 60 m cull and the 35 m wind WPO cutoff).
//   Poles   asphalt roads of tier 1-3, one side per street, every 38-45 m: ~10-11 m dark wooden pole, T-crossarm,
//           two braces, four insulators; four thin wires per span drooping on a parabola (8 cylinder pieces each).
#pragma once

#include "CoreMinimal.h"

class AActor;
class UWorld;
class FMACityTerrain;
class FMACityWater;
struct FMACityLayout;

namespace MACityCorridorProps
{
	struct FStats
	{
		int32 TreesNear = 0;
		int32 TreesMid = 0;
		int32 TreesFar = 0;
		int32 Retinted = 0;
		int32 Poles = 0;
		int32 Spans = 0;
		int32 WireSegments = 0;
		double Ms = 0.0;
	};

	/** Adds the trees, poles and wires to the world and appends the actors it made to Tracked (the subsystem's list). */
	MAKEALIVE_API FStats Spawn(UWorld* World, const FMACityLayout& Layout, const FMACityWater& Water,
		const FMACityTerrain& Terrain, TArray<TObjectPtr<AActor>>& Tracked);
}
