#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "RouteCheck.h"
#include "Modes.generated.h"

class ACameraActor;
class AWalkingSurvivor;
class SBorder;
class SWidget;

/** The launch menu: black, one Start button in the middle. Esc closes the game. */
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

	TSharedPtr<SWidget> Menu;
	float Age = 0.f;
	bool bShot = false;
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
	void CheckPlayer(class AWalker* Walker);
	bool TickViews(class AWalker* Walker, float DeltaSeconds);
	void TickPlayerShots(float Since);
	int32 ViewStep = 0, MineStep = 0;
	float ViewAge = 0.f;
	FVector PlayerFoot;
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
