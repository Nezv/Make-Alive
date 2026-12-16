#include "Data/MAZombieData.h"

FRandomStream UMAZombieArchetypeData::MakeSeedStream(int32 WorldSeed, int32 ZombieIndex)
{
	// Mixes both numbers so that neighbouring indices do not give neighbouring streams.
	uint32 H = HashCombineFast(GetTypeHash(WorldSeed), GetTypeHash(ZombieIndex));
	H = HashCombineFast(H, 0x9E3779B9u);
	return FRandomStream(static_cast<int32>(H));
}

EMAZombieOccupation UMAZombieArchetypeData::RollOccupation(FRandomStream& Random) const
{
	const float Total = OccupationPool.Total();
	const float Pick = Random.FRand() * Total; // always drawn, so a stream stays in step whatever the pool
	if (Total <= 0.f)
	{
		return EMAZombieOccupation::Civilian;
	}
	const float Weights[] = { OccupationPool.Civilian, OccupationPool.Office, OccupationPool.Work, OccupationPool.Security, OccupationPool.Medical };
	float Left = Pick;
	int32 Last = 0;
	for (int32 I = 0; I < 5; ++I)
	{
		const float W = FMath::Max(Weights[I], 0.f);
		if (W <= 0.f)
		{
			continue;
		}
		Last = I;
		if (Left < W)
		{
			return static_cast<EMAZombieOccupation>(I);
		}
		Left -= W;
	}
	return static_cast<EMAZombieOccupation>(Last);
}

bool UMAZombieArchetypeData::RollPreSevered(FRandomStream& Random) const
{
	return Random.FRand() < PreSeveredSpawnChance;
}

EMAZombieLimb UMAZombieArchetypeData::RollSeveredLimb(FRandomStream& Random) const
{
	return static_cast<EMAZombieLimb>(Random.RandRange(0, 4));
}

float UMAZombieArchetypeData::GetLimbThreshold(EMAZombieLimb Limb) const
{
	const int32 Index = static_cast<int32>(Limb);
	if (LimbSeverDamageThresholds.IsValidIndex(Index))
	{
		return LimbSeverDamageThresholds[Index];
	}
	return LimbSeverDamageThresholds.IsEmpty() ? 50.f : LimbSeverDamageThresholds.Last();
}

FPrimaryAssetId UMAZombieArchetypeData::GetPrimaryAssetId() const
{
	return FPrimaryAssetId(TEXT("MAZombie"), GetFName());
}
