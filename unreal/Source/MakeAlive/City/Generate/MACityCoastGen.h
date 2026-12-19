// Labeled Coast / Riverfront Dictionary generator for FMACityLayout (plain C++, no UObject).
// Resamples each river polyline into left/right banks and classifies contiguous runs into:
//   promenade, park_bank, quay, bridge_abutment, wild_bank.
#pragma once

#include "CoreMinimal.h"

struct FMACityLayout;

namespace MACityCoastGen
{
	MAKEALIVE_API void Build(FMACityLayout& Layout);
}
