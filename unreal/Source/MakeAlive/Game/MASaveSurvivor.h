#pragma once

#include "CoreMinimal.h"

class ASurvivorCharacter;
class FJsonObject;
class UNightGunsComponent;

/** P119: one survivor as a saved game keeps them: who they are and everything that happened to them. Where they stand,
 *  orders, the car and the dead are the save subsystem's. */
namespace MASaveSurvivor
{
	/** Profile, vitals, plague fever, skills, stress, pack, melee weapon. */
	void Gather(ASurvivorCharacter& Survivor, FJsonObject& Out);
	/** The same onto a survivor spawned a moment ago. False when the profile cannot be read. */
	bool Apply(ASurvivorCharacter& Survivor, const FJsonObject& In);

	/** The guns in their hands (NightGuns puts them on a survivor the first time a player has them). */
	UNightGunsComponent* Guns(const ASurvivorCharacter& Survivor);
	/** Null while the guns are not set up yet. */
	TSharedPtr<FJsonObject> GatherGuns(UNightGunsComponent& Guns);
	bool ApplyGuns(UNightGunsComponent& Guns, const FJsonObject& In);
}
