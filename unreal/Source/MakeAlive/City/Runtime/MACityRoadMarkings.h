// Paint on the seeded city's urban asphalt (P326): double yellow centre lines, white lane, centre and edge lines,
// all trimmed back from every junction, and white zebra crosswalks with stop bars where streets meet. Thin slabs a
// couple of centimetres proud of the road, no collision, no navigation.
#pragma once

#include "CoreMinimal.h"

struct FMACityLayout;
class AActor;
class UWorld;

namespace MACityRoadMarkings
{
	/** Spawns the markings for Layout.Roads (urban asphalt, tiers 1-3, no bridges or farm tracks) on one stage actor,
	 *  added to Tracked. */
	MAKEALIVE_API void Spawn(UWorld* World, const FMACityLayout& Layout, TArray<TObjectPtr<AActor>>& Tracked);
}
