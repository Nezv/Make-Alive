#pragma once

#include "CoreMinimal.h"
#include "NightGunsComponent.h"
#include "Subsystems/WorldSubsystem.h"
#include "NightGunsSubsystem.generated.h"

class ANightGunFx;

/** Gives the local player's pawn its guns, so the game needs no change. It also plays the two runs without a
 *  player: -NightGunsCheck (numbers, quits with the result) and -NightGunsShots=<folder> (pictures, quits). */
UCLASS()
class UNightGunsSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool DoesSupportWorldType(const EWorldType::Type Type) const override { return Type == EWorldType::Game || Type == EWorldType::PIE; }
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UNightGunsSubsystem, STATGROUP_Tickables); }

	bool bLootSpawned = false;
	TArray<FNightGunsLootPiece> SharedLoot;
	UPROPERTY() TObjectPtr<ANightGunFx> SharedFx;

private:
	/** A step of a run without a player: called every frame with its own age, true when it is done. */
	using FStep = TFunction<bool(float)>;
	void PlanCheck();
	void PlanShots(const FString& Folder);
	void Settle();
	void PlanBody(const FString& Folder);
	void PlanReload(const FString& Folder);
	void PlanPictures(const FString& Folder);
	void PlanKeys();
	void PlanCamera();
	void Key(const FKey& Which, bool bDown);
	void Mouse(float X, float Y);
	void Then(FStep Next) { Steps.Add(MoveTemp(Next)); }
	void Wait(float Seconds) { Then([Seconds](float Time) { return Time >= Seconds; }); }
	void Do(TFunction<void()> What) { Then([What](float) { What(); return true; }); }
	void Check(bool bOk, const FString& What);
	void Stand(const FVector& At, float Yaw, float Pitch);
	void Night();

	UPROPERTY() TObjectPtr<UNightGunsComponent> Guns;
	TArray<FStep> Steps;
	int32 Step = 0, Passed = 0, Failed = 0, Frame = 0;
	float Age = 0.f;
	bool bPlanned = false;
};
