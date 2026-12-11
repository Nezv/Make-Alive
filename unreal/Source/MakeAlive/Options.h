#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Options.generated.h"

class APlayerController;
class SWidget;
class UGameViewportClient;
class UWorld;

/** The player's options, on a page like library/reference/ref_menu_in-game.jpg, and the FPS counter in the top left.
 *  What the player changed is kept in %LOCALAPPDATA%\MakeAlive\options.txt, so an update of the game keeps it; what
 *  was never changed stays as the game has it. The check, picture and measuring runs do not read that file.
 *  One for each game instance, so two players in one editor (S122) each have their own page and counter. */
UCLASS()
class MAKEALIVE_API UMAOptionsSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Deinitialize() override;

	/** Applies what is saved and puts the counter up. */
	void Begin(UWorld* World);
	/** The page over everything. In the street the game pauses and the page has a way to the main menu. */
	void Open(UWorld* World, bool bInStreet);
	/** Takes the page down, if it is up. */
	void Close();

	// What the page and the counter ask and tell.

	/** What the player chose for Name; null if never changed. */
	const int32* SavedValue(const TCHAR* Name) const { return Saved.Find(Name); }
	/** Remembers a choice, and writes it to the file. */
	void Keep(const TCHAR* Name, int32 Value);
	/** Sets the game to what is saved. */
	void Apply(UWorld* World);
	bool ShowFps() const;
	/** DLSS is chosen and this card has it. */
	bool DlssOn() const;
	/** The world the page was opened over. */
	UWorld* GetPageWorld() const { return PageWorld.Get(); }
	bool IsPageInStreet() const { return bPageInStreet; }

private:
	/** Reads the file, the first time. */
	void Read();
	/** This game instance's own player in World. */
	APlayerController* LocalController(UWorld* World) const;

	TMap<FString, int32> Saved; // only what the player changed
	bool bRead = false;
	TSharedPtr<SWidget> Page, Counter;
	TWeakObjectPtr<UGameViewportClient> Viewport; // where Page and Counter are up
	TWeakObjectPtr<UWorld> PageWorld;
	bool bPageInStreet = false;
	float ScaleAtStart = -1.f; // r.ScreenPercentage before the player chose one: what Auto goes back to
};

/** The same, for whoever has a world at hand. */
namespace MAOptions
{
	/** Applies what is saved and puts the counter up. For each game mode's BeginPlay. */
	void Begin(UWorld* World);
	/** The page over everything. In the street the game pauses and the page has a way to the main menu. */
	void Open(UWorld* World, bool bInStreet);
	/** Takes the page down, if it is up. */
	void Close();
	/** Takes down the page of World's game instance only. */
	void Close(UWorld* World);
}
