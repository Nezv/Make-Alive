#include "Data/MAFabricData.h"

bool UMAFabricData::RollDye(FRandomStream& Random, FMAFabricDyeEntry& OutDye) const
{
	OutDye = FMAFabricDyeEntry();

	float Total = 0.f;
	for (const FMAFabricDyeEntry& Entry : Palette)
	{
		Total += FMath::Max(Entry.Weight, 0.f);
	}
	if (Total <= 0.f)
	{
		return false;
	}

	float Left = Random.FRand() * Total;
	const FMAFabricDyeEntry* Picked = nullptr;
	for (const FMAFabricDyeEntry& Entry : Palette)
	{
		if (Entry.Weight <= 0.f)
		{
			continue;
		}
		Picked = &Entry; // if rounding leaves a remainder at the end, the last one with a weight stands
		Left -= Entry.Weight;
		if (Left < 0.f)
		{
			break;
		}
	}
	if (!Picked)
	{
		return false;
	}

	OutDye = *Picked;
	return true;
}

FPrimaryAssetId UMAFabricData::GetPrimaryAssetId() const
{
	return FPrimaryAssetId(TEXT("MAFabric"), FabricId.IsNone() ? GetFName() : FabricId);
}
