// P314: the streets and typed building slots of a rolled world, in world metres (x east, y south). The world's
// highways and main roads are smoothed; town streets grow from them along the roads and shores, each district with its
// own block size; rivers get a few bridges; the frontage is cut into building slots, the world's places first.
#pragma once

#include "CoreMinimal.h"

struct FMAWorldRollResult;

namespace MACityStreets
{
	struct FStreet
	{
		TArray<FVector2D> Points;
		double WidthM = 6.0;
		FString Kind; // highway, main, or the district the street grew in
		TArray<TPair<FVector2D, FVector2D>> Bridges; // the stretches of Points that cross a river
	};

	struct FSlot
	{
		FVector2D Corners[4]; // two on the street side, then the two at the back
		FVector2D Along;      // unit, along the street
		FVector2D Inward;     // unit, from the street into the slot
		double FrontM = 0.0;
		double DepthM = 0.0;
		FString District;
		int32 Street = -1;
		int32 Poi = -1; // index into the world's Pois when a place owns the slot
	};

	struct FTown
	{
		TArray<FStreet> Streets;
		TArray<FSlot> Slots;
	};

	MAKEALIVE_API FTown Grow(const FMAWorldRollResult& World);

	/** {"streets": [{width, kind, points, bridges}], "slots": [{corners, district, poi}]} */
	MAKEALIVE_API FString ToJson(const FTown& Town);
}
