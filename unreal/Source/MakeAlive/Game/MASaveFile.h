#pragma once

#include "CoreMinimal.h"

class FJsonObject;

/** P119: the save file on disk, nothing about the world. Folder()/<slot>.sav is one header line
 *  "MAKEALIVE-SAVE <version> <crc32> <bytes>" and then the game as UTF-8 JSON. A write goes to <slot>.tmp and is
 *  swapped in, the save before it kept as <slot>.bak, so a crash never ruins the last good one. */
namespace MASaveFile
{
	/** Raise when a save of the build before can no longer be read right. */
	constexpr int32 Version = 1;

	enum class EState : uint8 { Good, Missing, Damaged, Older, Newer };

	struct FRead
	{
		EState State = EState::Missing;
		TSharedPtr<FJsonObject> Data; // only when Good
	};

	/** One saved game as the Load screen lists it. */
	struct FListed
	{
		FName Slot;
		EState State = EState::Missing;
		bool bFromBackup = false; // the last save is damaged: this is the one before it
		FDateTime Saved;          // UTC
		FString City, Names;
		double PlayedSeconds = 0.0;
	};

	/** The installed game: %LOCALAPPDATA%\MakeAlive\SaveGames, beside the options, because a new package replaces the
	 *  whole install folder. The editor's builds, and any run with -UserDir: that project's Saved/SaveGames. */
	MAKEALIVE_API FString Folder();
	/** Atomic: the slot holds the old game or the new one, never half of one. Safe off the game thread. */
	MAKEALIVE_API bool Write(FName Slot, const FString& Json);
	/** <slot>.sav, else <slot>.bak. bOutBackup: the .bak was taken. */
	MAKEALIVE_API FRead Read(FName Slot, bool* bOutBackup = nullptr);
	/** Every slot there is, newest first. */
	MAKEALIVE_API TArray<FListed> List();
	/** The slot and its backup are gone. True when there was anything. */
	MAKEALIVE_API bool Delete(FName Slot);
}
