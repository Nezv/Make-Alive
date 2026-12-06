#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "NightGunsEvents.h"
#include "ScopeJoin.generated.h"

class AMALightingRig;
class UNightGunsComponent;
class UScopeComponent;

/** The scopes (S091) joined to the guns (S095): the T-5000 and the Dragunov draw a real picture in picture while
 *  the sights are up. It puts a UScopeComponent on the player's pawn, turns the guns' flat stand-in off, and each
 *  frame (before the scope reads anything) tells it the gun in hand, where the eyepiece glass is and how far the
 *  sights are up. A shot kicks the eye; the mouse is slowed by the walker's own input mapping.
 *
 *  Its own test runs, without a player: -ScopeShots=<folder> (pictures, logs, quits) and -ScopeBench (frame times). */
UCLASS()
class UScopeJoin : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UScopeJoin, STATGROUP_Tickables); }

	/** Every gun event of the guns: a shot of a scoped gun kicks the eye. */
	UFUNCTION() void Heard(const FNightGunEvent& Event);

private:
	struct FStep
	{
		TFunction<void()> Begin;
		TFunction<void(int32)> Each;
		int32 Frames = 1;
	};

	void Join(class APawn* Pawn, UNightGunsComponent* Guns);
	void Feed(UScopeComponent& Scope);

	// the test runs
	void Plan(const FString& Folder, bool bBench);
	void Step(int32 Frames, TFunction<void()> Begin = nullptr, TFunction<void(int32)> Each = nullptr) { Steps.Add({ MoveTemp(Begin), MoveTemp(Each), Frames }); }
	void Still(const FString& Folder, const FString& Name, TFunction<void()> Setup, int32 Settle = 90);
	void Stand();
	void Look(const FVector& At);
	void Take(int32 GunIndex, float Aimed);
	void Time(bool bNight);

	UPROPERTY() TObjectPtr<UNightGunsComponent> Guns;
	UPROPERTY() TObjectPtr<UScopeComponent> Scope;
	UPROPERTY() TObjectPtr<AMALightingRig> Rig;
	FName GunNow;
	bool bBound = false;

	TArray<FStep> Steps;
	int32 Index = 0, Frame = 0, Waited = 0;
	bool bPlanned = false, bBehind = false;

	double Last = 0.0;
	TArray<float> Gpu, Whole, Game, Render;
};
