// P352: which world this is, asked in one place. Nothing else reads a map's name.
#pragma once

#include "CoreMinimal.h"

class UWorld;

enum class EMAWorldKind : uint8
{
	Menu,      // /Game/Maps/Menu: the home screen
	City,      // /Game/Maps/RuntimeCity: the seeded city New Game opens
	OldStreet, // the old fixed street (to be deleted)
	Test,      // everything under /Game/Maps/Test and any other map
};

namespace MAWorld
{
	/** The kind of World's map, whatever the world's type (game, PIE, editor). Null is Test. */
	MAKEALIVE_API EMAWorldKind KindOf(const UWorld* World);

	/** A game world (running or PIE) that is not the menu: where guns, weather, scopes and cars work. */
	MAKEALIVE_API bool IsPlayable(const UWorld* World);
}
