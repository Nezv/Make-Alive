#include "MASurvivorData.h"

FPrimaryAssetId UMASurvivorPresetData::GetPrimaryAssetId() const
{
	return FPrimaryAssetId(TEXT("MASurvivorPreset"), PresetId.IsNone() ? GetFName() : PresetId);
}

int32 UMASurvivorPresetData::RollSkillStars(FRandomStream& Random, int32 MinStars, int32 MaxStars) const
{
	MinStars = FMath::Clamp(MinStars, 0, 5);
	MaxStars = FMath::Clamp(FMath::Max(MinStars, MaxStars), 0, 5);

	int32 Total = 0;
	for (int32 Stars = MinStars; Stars <= MaxStars; ++Stars)
	{
		if (SkillStarWeights.IsValidIndex(Stars))
		{
			Total += FMath::Max(SkillStarWeights[Stars], 0);
		}
	}
	if (Total <= 0)
	{
		return Random.RandRange(MinStars, MaxStars);
	}

	int32 Left = Random.RandRange(0, Total - 1);
	for (int32 Stars = MinStars; Stars <= MaxStars; ++Stars)
	{
		if (!SkillStarWeights.IsValidIndex(Stars))
		{
			continue;
		}
		Left -= FMath::Max(SkillStarWeights[Stars], 0);
		if (Left < 0)
		{
			return Stars;
		}
	}
	return MaxStars;
}

int32 UMASurvivorPresetData::RollHairToneIndex(FRandomStream& Random) const
{
	int32 Total = 0;
	for (const FMASurvivorHairTone& Tone : HairTones)
	{
		Total += FMath::Max(Tone.Weight, 0);
	}
	if (Total <= 0)
	{
		return 0;
	}

	int32 Left = Random.RandRange(0, Total - 1);
	for (int32 Index = 0; Index < HairTones.Num(); ++Index)
	{
		Left -= FMath::Max(HairTones[Index].Weight, 0);
		if (Left < 0)
		{
			return Index;
		}
	}
	return 0;
}
