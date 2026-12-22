// P367: the rooms' own look. The facade code (MACityStreetFurniture.cpp) asks here which mesh slots belong to
// rooms and leaves them alone.
#pragma once

#include "CoreMinimal.h"
#include "Engine/StaticMesh.h"

namespace MACityInteriorLook
{
	/** A building mesh's slot that only rooms show (the generator's interior_wall and floor). */
	bool IsInteriorSlot(const FStaticMaterial& Slot);
}
