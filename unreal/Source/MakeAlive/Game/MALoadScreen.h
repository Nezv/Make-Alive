#pragma once

#include "CoreMinimal.h"

class SWidget;

/** P119: the Load Game screen: every saved game, newest first, with who is in it, the city, the time played and the
 *  date. One that cannot be loaded says why and has no button. */
namespace MALoadScreen
{
	/** OnPick gets the slot of the game chosen; OnBack goes back to the title. */
	TSharedRef<SWidget> Make(TFunction<void(FName)> OnPick, TFunction<void()> OnBack);
}
