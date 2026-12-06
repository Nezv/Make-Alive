#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "ScopeDemo.generated.h"

class UScopeComponent;

/** The scope's own test run, only with -ScopeShots=<folder> or -ScopeBench: it takes a rifle in hand on
 *  whatever map is loaded, writes pictures or times frames, logs "SCOPE ..." lines and quits.
 *  Without those flags it is never created. */
UCLASS()
class UScopeDemo : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UScopeDemo, STATGROUP_Tickables); }

private:
	struct FStep
	{
		TFunction<void()> Begin;           // once, as the step starts
		TFunction<void(int32)> Each;       // every frame, with the frame's number in the step
		int32 Frames = 1;
	};

	bool Prepare();
	void BuildShots(const FString& Folder);
	void BuildBench();
	void Step(int32 Frames, TFunction<void()> Begin = nullptr, TFunction<void(int32)> Each = nullptr);
	void Still(const FString& Folder, const FString& Name, TFunction<void()> Setup, int32 Settle = 90);
	void Take(FName Gun);
	void Pose(float Alpha);
	void Look(const FVector& At);
	void Night();
	void Board(bool bShow);
	void Quality(int32 Value);

	TArray<FStep> Steps;
	int32 Index = 0, Frame = 0, Waited = 0;
	bool bReady = false;
	float Alpha = 0.f;

	UPROPERTY() TObjectPtr<UScopeComponent> Scope;
	UPROPERTY() TObjectPtr<USceneComponent> Camera;
	UPROPERTY() TObjectPtr<USceneComponent> GunRoot;
	UPROPERTY() TArray<TObjectPtr<USceneComponent>> GunParts;
	UPROPERTY() TObjectPtr<AActor> Target;
	TWeakObjectPtr<class APlayerController> Player;

	// bench
	double Last = 0.0;
	TArray<float> Gpu, Whole, Game, Render;
};
