#pragma once

#include "CoreMinimal.h"
#include "Survivor/Creation/Dice.h"
#include "GameFramework/GameModeBase.h"
#include "Modes.generated.h"

class AWalkingSurvivor;
class UTexture2D;
class SBorder;
class SBox;
class SWidget;

/** The launch menu: black, New Game in the middle; Esc closes the game. P330: New Game is the world picker (the
 *  parchment map of the rolled city; R or its die rolls a new seed, Enter or Confirm keeps it), then the group picker
 *  (the three survivors; R or the die rolls them, Enter or Start goes to the city, Esc back to the world picker). */
UCLASS()
class MAKEALIVE_API AMenuMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AMenuMode();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;

	/** The map dice: previews the generated city (parchment) before the survivors are chosen. */
	void ShowMapDice();
	void ShowDice();
	void Roll(int32 WithSeed);
	/** P307: a new city for the same group (the verification routine's "roll map"; the screen's die rolls both). */
	void RollMap(int32 NewCitySeed);
	void Start();
	/** P119: the Load Game screen, and the saved game picked on it. */
	void ShowLoad();
	void LoadSlot(FName Slot);
	bool IsShowingDice() const { return bDice; }
	ADiceStage* GetStage() const { return Stage.Get(); }
	const TArray<FRolledSurvivor>& GetGroup() const { return Group; }
	void SetMenuVisible(bool bVisible);
	/** P349: the Debug button on the title screen: the three rolled survivors on a bare sunlit island. */
	void OpenDebug();

private:
	void Put(const TSharedRef<SWidget>& Screen);
	void ShowTitle();
	/** The city New Game and Load Game go to. */
	void OpenCity();
	/** Generates PreviewLayout for CitySeed and rebuilds MapPreviewTexture; false if generation failed. */
	bool RegeneratePreview();
	void RefreshMapDice();
	/** P330: the world picker's die (a new city seed) and its Confirm (the group picker with that city). */
	void RerollMap();
	void ConfirmMap();
#if !UE_BUILD_SHIPPING
	/** P330: -MANewGameFlow=<dir> walks New Game -> world -> reroll -> group -> reroll -> Start, a picture each step. */
	void TickFlowProbe(float DeltaSeconds);
	FString FlowDir;
	int32 FlowStep = 0;
	float FlowAge = 0.f;
#endif

	TSharedPtr<SWidget> Menu;
	TSharedPtr<SBox> MapTitle, MapStats, MapImage, MapDie;
	UPROPERTY() TObjectPtr<UTexture2D> MapPreviewTexture;
	FSlateBrush MapPreviewBrush;
	FMACityLayout PreviewLayout;
	bool bHasPreview = false;
	int32 PreviewSeed = 0;
	bool bMapScreen = false;
	bool bMapChosen = false;
	TSharedPtr<SBox> Cards[3];
	TSharedPtr<SBox> Die;
	TSharedPtr<SBox> CityLine; // P292: the rolled city seed, under the die
	UPROPERTY() TObjectPtr<ADiceStage> Stage;
	TArray<FRolledSurvivor> Group;
	int32 Seed = 0;
	int32 CitySeed = 0; // P292: this roll's city seed (the Dev page may have typed it)
	bool bDice = false;
	bool bLoadScreen = false;
};

/** The street (S029, F006): ambient pavement walkers and the shader-compile cover fade. */
UCLASS()
class MAKEALIVE_API AStreetMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AStreetMode();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void PostLogin(APlayerController* NewPlayer) override;

	bool IsGateOpen() const { return bGateOpen; }
	bool HasGate() const { return Gate.IsValid(); }
	void DropGate();
	void SetAllowGateBypass(bool bAllow) { bAllowGateBypass = bAllow; }
	const TArray<TObjectPtr<AWalkingSurvivor>>& GetWalking() const { return Walking; }

private:
	/** W005: configure + warm the zombie actor pool once, on the authority, at the start of a game world (before the horde director seeds). */
	void WarmZombiePool();
	void SpawnCommunity();
	void AssignSurvivorToPlayer(APlayerController* NewPlayer);
	void TickGate(float DeltaSeconds);
	void SendSurvivorsWalking();

	// The cover over the first seconds (F006): black until nothing is compiling, so the first frame has the street.
	TSharedPtr<SBorder> Gate;
	float GateAge = 0.f, GateFade = 0.f;
	int32 GateFrames = 0, GateQuiet = 0;
	bool bGateOpen = false;
	bool bAllowGateBypass = false;
	bool bCommunitySpawned = false;
	bool bZombiePoolWarmed = false;

	UPROPERTY() TArray<TObjectPtr<AWalkingSurvivor>> Walking;
};
