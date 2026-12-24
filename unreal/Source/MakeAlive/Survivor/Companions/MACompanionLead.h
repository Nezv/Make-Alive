// P372: a companion copies the survivor the player holds: how they move, and whether their weapon is drawn. A moment
// later, and not all in the same moment.
#pragma once

#include "CoreMinimal.h"
#include "Survivor/Character/MASurvivorGait.h"

class ASurvivorCharacter;

/** What somebody's legs are doing. */
enum class EMACompanionPace : uint8 { Stand, Crouch, Sneak, Walk, Run, Sprint };

struct FMACompanionLead
{
	EMACompanionPace Pace = EMACompanionPace::Stand;
	/** The last pace that went anywhere: somebody left behind goes on at it when the leader stops. */
	EMACompanionPace LastMove = EMACompanionPace::Run;
	bool bDrawn = false;

	bool IsMoving() const { return Pace >= EMACompanionPace::Sneak; }
	bool IsLow() const { return Pace == EMACompanionPace::Crouch || Pace == EMACompanionPace::Sneak; }

	/** As they are now, nothing pending. */
	void Start(EMACompanionPace NewPace, bool bNewDrawn);
	/**
	 * Looks at the leader. A change is taken over after 0.10 to 0.46 s, in one of three spells: Place (the companion's rank)
	 * and the number of changes so far say which, so two never react at once and it is not always the same one first.
	 */
	void See(const ASurvivorCharacter& Leader, double Now, int32 Place, const FString& Who, bool bLog);

	static EMACompanionPace PaceOf(const ASurvivorCharacter& Survivor);
	static const TCHAR* Word(EMACompanionPace Pace);
	/** The gait's speed, or that of the next faster one; crouched there is no faster one, and over a sprint a tenth (the legs cannot follow more). */
	static float SpeedOf(EMACompanionPace Pace, bool bFaster);

private:
	struct FWait { double Seen = -1.0, Due = -1.0; };
	bool Ripe(FWait& Wait, bool bDiffers, double Now, int32 Place);

	FWait PaceWait, DrawnWait;
	int32 Changes = 0;
};
