// P119: the check of saving and loading (tools/P119_SaveLoad_WaveOne/check.py). Plays the game through its menu,
// changes one of each thing a save keeps, leaves the process, and in the next process loads and looks again.
// Only with -MASaveProbe=<folder> -MASaveStep=new|load|car|car2|wipe.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Tickable.h"
#include "MASaveProbe.generated.h"

class FJsonObject;

UCLASS()
class UMASaveProbe : public UGameInstanceSubsystem, public FTickableGameObject
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickableWhenPaused() const override { return true; }
	virtual ETickableTickType GetTickableTickType() const override { return IsTemplate() ? ETickableTickType::Never : ETickableTickType::Always; }

private:
	/** Called every frame with the seconds it has been the step; true when done. */
	using FStep = TFunction<bool(float)>;
	void Do(TFunction<void()> What) { Steps.Add([What](float) { What(); return true; }); }
	void Wait(float Seconds) { Steps.Add([Seconds](float Age) { return Age >= Seconds; }); }
	void Until(const TCHAR* What, TFunction<bool()> Ready, float Limit = 240.f);
	void Shot(const TCHAR* Name);
	void Quit();

	void PlanNew();
	void PlanLoad(const FString& Step);
	void PlanChanges();
	/** Looks at the world itself (not at what the save says) and writes what it sees. */
	void Observe(const TCHAR* Name);

	FString Folder;
	TArray<FStep> Steps;
	int32 At = 0;
	float Age = 0.f;
	TSharedPtr<FJsonObject> Spots; // where the changed things are
};
