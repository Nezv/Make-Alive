// P367: the rooms' own look (MACityInteriorLook.h).
#include "City/Runtime/MACityInteriorLook.h"

bool MACityInteriorLook::IsInteriorSlot(const FStaticMaterial& Slot)
{
	static const FName Wall(TEXT("interior_wall")), Floor(TEXT("floor"));
	return Slot.MaterialSlotName == Wall || Slot.MaterialSlotName == Floor;
}
