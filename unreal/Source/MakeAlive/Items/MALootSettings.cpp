#include "Items/MALootSettings.h"

FString UMALootSettings::Family(const FString& PropModel)
{
	FString Out = PropModel;
	Out.RemoveFromEnd(TEXT("_closed"));
	Out.RemoveFromEnd(TEXT("_open"));
	return Out;
}

const FMAPropLootProfile* UMALootSettings::FindProfile(const FString& PropModel) const
{
	const FString Want = Family(PropModel);
	return Props.FindByPredicate([&Want](const FMAPropLootProfile& P) { return P.Model.Equals(Want, ESearchCase::IgnoreCase); });
}

const FMAItemModel* UMALootSettings::FindItemModel(FName ItemId) const
{
	return ItemModels.FindByPredicate([ItemId](const FMAItemModel& M) { return M.ItemId == ItemId; });
}
