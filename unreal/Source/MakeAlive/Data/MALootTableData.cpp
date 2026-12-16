#include "Data/MALootTableData.h"

void UMALootTableData::RollLoot(FRandomStream& Random, TArray<FMALootStack>& OutStacks) const
{
	OutStacks.Reset();

	TArray<const FMALootEntry*> Pool;
	float Total = 0.f;
	for (const FMALootEntry& Entry : Entries)
	{
		if (Entry.Weight > 0.f && !Entry.ItemId.IsNone())
		{
			Pool.Add(&Entry);
			Total += Entry.Weight;
		}
	}
	if (Pool.IsEmpty())
	{
		return;
	}

	// A negative count is none; a maximum under its minimum counts as the minimum.
	const int32 FewestRolls = FMath::Max(MinRolls, 0);
	const int32 Rolls = Random.RandRange(FewestRolls, FMath::Max(MaxRolls, FewestRolls));

	for (int32 Roll = 0; Roll < Rolls; ++Roll)
	{
		float Left = Random.FRand() * Total;
		const FMALootEntry* Picked = Pool.Last(); // stands if rounding leaves a remainder at the end
		for (const FMALootEntry* Entry : Pool)
		{
			Left -= Entry->Weight;
			if (Left < 0.f)
			{
				Picked = Entry;
				break;
			}
		}

		const int32 Fewest = FMath::Max(Picked->MinQty, 0);
		const int32 Quantity = Random.RandRange(Fewest, FMath::Max(Picked->MaxQty, Fewest));
		if (Quantity <= 0)
		{
			continue;
		}

		FMALootStack* Stack = OutStacks.FindByPredicate([Picked](const FMALootStack& Other) { return Other.ItemId == Picked->ItemId; });
		if (!Stack)
		{
			Stack = &OutStacks.AddDefaulted_GetRef();
			Stack->ItemId = Picked->ItemId;
			Stack->DisplayName = Picked->DisplayName;
		}
		Stack->Quantity += Quantity;
	}
}

FPrimaryAssetId UMALootTableData::GetPrimaryAssetId() const
{
	return FPrimaryAssetId(TEXT("MALootTable"), TableId.IsNone() ? GetFName() : TableId);
}
