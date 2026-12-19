// Seed-wired category props for the generated city: alley dressing and wires, sidewalk furniture, traffic lights,
// road clusters and abandoned vehicles, farm kit, plaza benches, industrial yards, forest stumps/logs/boulders.
//
// Generate(Layout) fills Layout.Props. 100% deterministic from FMAPyRandom("cityprops:<Seed>"); it reads the
// finished layout (buildings, roads, plazas, farms, water, forest, lamps) and never edits anything but Props.
// FMACityProp.YawDeg uses the layout's rot_y convention: the prop's local +X points along (cos, -sin) in (x, z).
// Wire and fence props (alley_wire, wood_fence) run from AtM to EndM; every other prop sits at AtM.
#pragma once

#include "CoreMinimal.h"
#include "MACityLayout.h"

namespace MACityPropGen
{
	/** Hard cap on Layout.Props; the urban categories are filled first, forest last. */
	constexpr int32 MaxProps = 14000;

	MAKEALIVE_API void Generate(FMACityLayout& Layout);
}
