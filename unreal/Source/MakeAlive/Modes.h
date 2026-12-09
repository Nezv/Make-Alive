#pragma once

#include "CoreMinimal.h"
#include "Dice.h"
#include "GameFramework/GameModeBase.h"
#include "RouteCheck.h"
#include "Walk.h"
#include "Modes.generated.h"

class ACameraActor;
class AWalkingSurvivor;
class SBorder;
class SBox;
class SWidget;

/** The launch menu: black, New Game in the middle; Esc closes the game. New Game is the three survivors and the die
 *  (S030, S104): R or the die rolls them, Enter or Start goes to the street, Esc goes back. */
UCLASS()
class AMenuMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AMenuMode();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;

private:
	void Start();
	void Put(const TSharedRef<SWidget>& Screen);
	void ShowTitle();
	void ShowDice();
	void Roll(int32 WithSeed);
	void CheckDice();
	void TickSheet(float DeltaSeconds);

	TSharedPtr<SWidget> Menu;
	TSharedPtr<SBox> Cards[3];
	TSharedPtr<SBox> Die;
	UPROPERTY() TObjectPtr<ADiceStage> Stage;
	TArray<FRolledSurvivor> Group;
	int32 Seed = 0;
	bool bDice = false;
	float Age = 0.f, SheetAge = 0.f, Timed = 0.f;
	int32 SheetStep = -1, Frames = 0;
	bool bShot = false, bDiceShot = false;
};

/** The street. With -MakeAliveCheck=<street.json> it walks every front door by itself and quits with the result;
 *  with -MakeAliveShots=<folder> it writes the menu and the first view and quits. Neither is used in play. */
UCLASS()
class AStreetMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AStreetMode();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;

private:
	void TickGate(float DeltaSeconds);
	void DropGate();
	struct FTry
	{
		FString Name;
		FVector From;
		FVector Into;   // the way to walk
		bool bShouldPass; // a doorway lets you through, a wall does not
	};
	void ReadTries(const FString& StreetJson);
	void TickCheck(float DeltaSeconds);
	void TickShots(float DeltaSeconds);
	void SendSurvivorsWalking();
	void CheckSurvivors();
	bool TickGroupCheck(class AWalker* Walker, float DeltaSeconds);
	void TickGroupShots(float DeltaSeconds);
	void TickWalk(float DeltaSeconds);
	FWalkRun Walk;
	FVector GroupWas, GroupThere;
	float GroupAge = 0.f;
	int32 GroupStep = 0, GroupChecks = 0;
	bool bViewed = false;
	void CheckPlayer(class AWalker* Walker);
	bool TickViews(class AWalker* Walker, float DeltaSeconds);
	void TickPlayerShots(float Since);
	int32 ViewStep = 0, MineStep = 0;
	float ViewAge = 0.f;
	FVector PlayerFoot, ViewFrom;
	double FootSwing = 0.0;

	// The cover over the first seconds (F006): black until nothing is compiling, so the first frame has the street.
	TSharedPtr<SBorder> Gate;
	float GateAge = 0.f, GateFade = 0.f;
	int32 GateFrames = 0, GateQuiet = 0;
	bool bGateOpen = false;

	TArray<FTry> Tries;
	FRouteCheck Routes;
	bool bRoutes = false; // the doors are done, the stairs and fire escapes are being walked
	UPROPERTY() TArray<TObjectPtr<AWalkingSurvivor>> Walking;
	UPROPERTY() TObjectPtr<ACameraActor> Portrait;
	TArray<FVector> WalkedFrom, FootWas;
	int32 Shot = 0;
	FString ShotsDir;
	int32 Index = -1;
	int32 Failed = 0;
	float Age = 0.f;
	float Frames = 0.f, Timed = 0.f;
	bool bShot = false;
};
