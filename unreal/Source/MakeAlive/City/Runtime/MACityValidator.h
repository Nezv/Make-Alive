// Post-spawn deterministic spatial invariant validator for FMACityLayout (plain C++, no UObject).
// Coordinates are city metres: (x east, y up, z south).
#pragma once

#include "CoreMinimal.h"

struct FMACityLayout;
class FMACityWater;
class FMACityTerrain;

namespace MACityValidator
{
	struct FReport
	{
		int32 Errors = 0;
		int32 Warnings = 0;
		int32 DoorTree = 0;
		int32 DoorProp = 0;
		int32 DoorLamp = 0;
		int32 FootprintGap = 0;
		int32 LimitOverlap = 0;
		int32 TrafficLightBend = 0;
		int32 MilitaryOrigin = 0;
		int32 FloatingTree = 0;
		int32 WetFarm = 0;
		int32 PropsRoad = 0;
		int32 PropsAlley = 0;
		int32 PropsPlaza = 0;
		int32 PropsForest = 0;
		/** P367: buildings per looted level (0, 25, 50, 75, 100 %). */
		int32 Looted[5] = {};
	};

	MAKEALIVE_API FReport Run(const FMACityLayout& Layout, const FMACityWater& Water, const FMACityTerrain& Terrain);
}
