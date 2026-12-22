#include "Audio/MASoundSettings.h"

const FMASoundSlot* UMASoundSettings::FindSlot(FName Name) const
{
	return Slots.FindByPredicate([Name](const FMASoundSlot& Slot) { return Slot.Name == Name; });
}
