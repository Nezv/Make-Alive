#pragma once

#include "CoreMinimal.h"

class AMASurvivorPlayerController;
class APawn;
class ASurvivorCharacter;
class SMASurvivorHud;
class UGameViewportClient;
class UMAInventoryComponent;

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

	TSharedPtr<SMASurvivorHud> Widget;
	TWeakObjectPtr<UGameViewportClient> WidgetViewport;
	TWeakObjectPtr<const ASurvivorCharacter> Shown;
	TWeakObjectPtr<UMAInventoryComponent> Watched;
	FDelegateHandle WatchedHandle;
	float UntilLook = 0.f;
	bool bNoPlayer = false;
};
