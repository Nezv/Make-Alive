#pragma once

#include "CoreMinimal.h"

class UWorld;

/** The player's options, on a page like library/reference/ref_menu_in-game.jpg, and the FPS counter in the top left.
 *  What the player changed is kept in %LOCALAPPDATA%\MakeAlive\options.txt, so an update of the game keeps it; what
 *  was never changed stays as the game has it. The check, picture and measuring runs do not read that file. */
namespace MAOptions
{
	/** Applies what is saved and puts the counter up. For each game mode's BeginPlay. */
	void Begin(UWorld* World);
	/** The page over everything. In the street the game pauses and the page has a way to the main menu. */
	void Open(UWorld* World, bool bInStreet);
	/** Takes the page down, if it is up. */
	void Close();
}
