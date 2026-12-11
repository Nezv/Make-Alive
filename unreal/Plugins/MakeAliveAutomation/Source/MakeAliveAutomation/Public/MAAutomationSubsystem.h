#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Templates/PimplPtr.h"
#include "MAAutomationSubsystem.generated.h"

class ACameraActor;
class AMenuMode;
class AStreetMode;
class ASurvivorCharacter;
class FRouteCheck;
class FWalkRun;

/**
 * Decoupled automated check, screenshot, dice-sheet, group-shot, and walk-benchmark harness (S124).
 * Created only in game worlds when an automation CLI flag is active; never instantiated during normal play.
 */
UCLASS()
class MAKEALIVEAUTOMATION_API UMAAutomationSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type Type) const override { return Type == EWorldType::Game || Type == EWorldType::PIE; }
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UMAAutomationSubsystem, STATGROUP_Tickables); }

private:
	struct FTry
	{
		FString Name;
		FVector From;
		FVector Into;     // the way to walk
		bool bShouldPass; // a doorway lets you through, a wall does not
	};
	struct FSheetData;

	void Leave(int32 Code);
	void TickMenu(AMenuMode& Menu, float DeltaSeconds);
	void CheckDice(AMenuMode& Menu);
	void TickSheet(AMenuMode& Menu, float DeltaSeconds);

	void ReadTries(const FString& StreetJson);
	void TickCheck(AStreetMode& Street, float DeltaSeconds);
	void TickShots(AStreetMode& Street, float DeltaSeconds);
	void CheckSurvivors(const AStreetMode& Street);
	bool TickGroupCheck(ASurvivorCharacter* Walker, float DeltaSeconds);
	void TickGroupShots(float DeltaSeconds);
	void TickWalk(float DeltaSeconds);
	bool TickViews(ASurvivorCharacter* Walker, float DeltaSeconds);
	void TickPlayerShots(float Since);

	TPimplPtr<FRouteCheck> Routes;
	TPimplPtr<FWalkRun> Walk;
	TPimplPtr<FSheetData> Sheet;

	UPROPERTY() TObjectPtr<ACameraActor> Portrait;

	TArray<FTry> Tries;
	TArray<FVector> WalkedFrom, FootWas;

	FVector GroupWas = FVector::ZeroVector, GroupThere = FVector::ZeroVector;
	FVector PlayerFoot = FVector::ZeroVector, ViewFrom = FVector::ZeroVector;
	double FootSwing = 0.0;
	double Timed = 0.0;
	int32 Frames = 0;

	FString ShotsDir, SheetDir, GroupDir, WalkDir;
	bool bChecking = false;
	bool bStarted = false;
	bool bFinished = false;
	bool bRoutes = false;
	bool bShot = false, bDiceShot = false;
	bool bViewed = false;

	int32 Shot = 0, Index = -1, Failed = 0;
	int32 SheetStep = -1;
	int32 GroupStep = 0, GroupChecks = 0;
	int32 ViewStep = 0, MineStep = 0;

	float Age = 0.f, SheetAge = 0.f;
	float GroupAge = 0.f, ViewAge = 0.f;
};
