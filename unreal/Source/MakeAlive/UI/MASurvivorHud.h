#pragma once

#include "CoreMinimal.h"

class AMAGameState;
class AMASurvivorPlayerController;
class APawn;
class ASurvivorCharacter;
class SMASurvivorHud;
class UGameViewportClient;
class UMAInventoryComponent;
class UMASurvivorSkillsComponent;
enum class EMASurvivorSkill : uint8; // W004: the improvement toast's skill (full enum in the .cpp)

/**
 * The survival HUD of one local player (S126): health and stamina bottom left with the pack above them, and
 * "[E] Search" bottom centre when there is something to search in front. It only reads what is replicated, so it is the
 * same on the server and on a client. AMASurvivorPlayerController owns it; destroying it takes it off the screen.
 * A run without a player (the checks and the pictures) gets none.
 */
class FMASurvivorHud
{
public:
	FMASurvivorHud();
	~FMASurvivorHud();

	/** Its inventory delegate is bound to this object, so it is not copied. */
	FMASurvivorHud(const FMASurvivorHud&) = delete;
	FMASurvivorHud& operator=(const FMASurvivorHud&) = delete;

	/** Each frame of the owner: puts it into the owner's viewport once there is one, follows the owner's pawn, and
	 *  looks for something to search a few times a second. */
	void Update(const AMASurvivorPlayerController& Owner, float DeltaSeconds);
	/** Shows this pawn's survivor from now on. Null, or a pawn that is no survivor, hides the HUD. */
	void Show(APawn* Pawn);

private:
	static bool ByItself();

	void Attach(const AMASurvivorPlayerController& Owner);
	void Detach();
	void WatchInventory(UMAInventoryComponent* Pack);
	void ListInventory();
	/** W004: binds the shown pawn's skills component for the improvement toast (dropped in Show/Detach). */
	void WatchSkills(UMASurvivorSkillsComponent* Skills);
	void SkillImproved(EMASurvivorSkill Skill, int32 NewStars);
	/** P110: the wipe summary lines (time survived, counters, one cause per fallen), built once per wipe. */
	FString BuildWipeSummary(const AMAGameState* GS) const;
	/** P110: the death cinematic's line: who fell (by card, no names: SPECS 2.10) and of what. */
	FString LostLineFor(const AMASurvivorPlayerController& Owner, const AMAGameState* GS) const;

	TSharedPtr<SMASurvivorHud> Widget;
	TWeakObjectPtr<UGameViewportClient> WidgetViewport;
	TWeakObjectPtr<const ASurvivorCharacter> Shown;
	TWeakObjectPtr<UMAInventoryComponent> Watched;
	FDelegateHandle WatchedHandle;
	TWeakObjectPtr<UMASurvivorSkillsComponent> WatchedSkills; // W004
	FDelegateHandle WatchedSkillHandle; // W004
	float UntilLook = 0.f;
	bool bNoPlayer = false;
	/** P110: the wipe summary text, built on the first wiped frame and dropped with the widget. */
	FString WipeSummaryText;
	bool bWipeTextBuilt = false;
};
