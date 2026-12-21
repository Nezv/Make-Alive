// Debris and overgrowth on the seeded city's streets (visual only, no collision): fallen leaves, twigs, paper and litter
// scraps, sodden sheets, flattened carton scraps and shallow wet patches lying in drifts over the asphalt lanes and the
// pavements; wild grass, brambles, dead shrubs and hedges along the verges, the kerbs and the building bases; and (P341)
// trash bag heaps and abandoned cartons along kerbs and wall feet. Everything is a hierarchical instanced mesh that is
// culled at about 50-65 m (shrubs further), so it costs next to nothing beyond the street the camera is in.
// MA.City.StreetClutter 0 turns it all off; MA.City.StreetClutterDensity scales the counts (default 1);
// MA.City.StreetClutterMax is the most debris instances over the whole city (default 350000).
#pragma once

#include "CoreMinimal.h"
#include "UObject/ObjectPtr.h"

class AActor;
class UWorld;
class FMACityGroundMap;
struct FMACityLayout;

namespace MACityStreetClutter
{
	/** Spawns the debris and the overgrowth after the roads, the pavements, the buildings and the ground map exist.
	 *  The actors it makes are added to Out, so the runtime's Clear() takes them away with the rest of the city. */
	void Spawn(UWorld* World, const FMACityLayout& Layout, const FMACityGroundMap& Ground, TArray<TObjectPtr<AActor>>& Out);
}
