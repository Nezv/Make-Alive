#pragma once

#include "CoreMinimal.h"

struct FRandomStream;

/**
 * P270 (SPECS 2.17): survivor names, rolled from assets/names/names.json (its staged copy is
 * unreal/Content/Authored/Data/Names/names.json, packed by DefaultGame.ini's
 * DirectoriesToAlwaysStageAsUFS line and read back through FPaths::ProjectContentDir()).
 * French, English, Japanese and Chinese, all romanized: one culture per person, the given
 * name by sex and the family name from that same culture, the full name in the culture's
 * order ("family given" for Japanese and Chinese, "given family" for the other two).
 * Loaded once, on the first roll, game thread only (MADataRegistry's rule); a missing or
 * unreadable file logs once and falls back to a short built-in list, so a roll always names.
 */
namespace MANames
{
	/** One rolled name: the parts FRolledSurvivor carries. */
	struct FRolled
	{
		FString GivenName;
		FString FamilyName;
		FName Culture;

		/** The full name in the culture's order (Compose). */
		FString FullName() const;
	};

	/** Loads the dictionary if nobody has yet (the file, else the built-in list). */
	MAKEALIVE_API void EnsureLoaded();

	/**
	 * P270: one name from Stream: the culture by its weight, then the given name (by sex) and
	 * the family name from that culture. The caller owns the stream (Dice rolls it from the
	 * survivor's own seeded stream, right after sex is decided, and re-rolls a family-name
	 * clash inside one group from the same stream), so the same stream rolls the same name.
	 */
	MAKEALIVE_API FRolled Roll(FRandomStream& Stream, bool bFemale);

	/** The full name in the culture's order; an unknown culture reads as given-family, except Japanese/Chinese family-first. */
	MAKEALIVE_API FString Compose(FName Culture, const FString& GivenName, const FString& FamilyName);
}
