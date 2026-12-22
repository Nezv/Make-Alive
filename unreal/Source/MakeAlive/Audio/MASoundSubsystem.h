// P353: what MASound (MASoundSettings.h) runs on. Loads each slot's sounds asynchronously when the world begins and
// keeps them; a play asked for while they load starts when they are in.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MASoundSubsystem.generated.h"

class UAudioComponent;
class USceneComponent;
struct FStreamableHandle;

UCLASS()
class UMASoundSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMASoundSubsystem* Get(const UObject* WorldContext);

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Tick(float DeltaTime) override;
	virtual bool IsTickable() const override { return Super::IsTickable() && (Waiting.Num() > 0 || Loops.Num() > 0); }
	virtual TStatId GetStatId() const override;

	void Play(FName Slot, const FVector& At, USceneComponent* AttachTo);
	void StartLoop(USceneComponent* AttachTo, FName Slot);
	void StopLoop(const USceneComponent* AttachTo, FName Slot);

private:
	struct FSlotState
	{
		TSharedPtr<FStreamableHandle> Load; // keeps the sounds in memory
		int32 Last = INDEX_NONE;
	};
	struct FWaiting
	{
		FName Slot;
		FVector At;
		TWeakObjectPtr<USceneComponent> AttachTo;
		bool bAttached = false;
		double Asked = 0.0;
	};
	struct FLoop
	{
		FName Slot;
		TWeakObjectPtr<USceneComponent> AttachTo;
		TWeakObjectPtr<UAudioComponent> Playing;
		double NextTry = 0.0;
	};

	/** The slot's state, its load begun. Null (and said once) for a slot that is not in the settings. */
	FSlotState* Load(FName Slot);
	static bool IsLoading(const FSlotState& State);
	/** Starts one of the loaded sounds now. Null when nothing started. */
	UAudioComponent* Start(FName Slot, FSlotState& State, const FVector& At, USceneComponent* AttachTo);
	bool FirstComplaint(FName Slot);

	TMap<FName, FSlotState> States;
	TArray<FWaiting> Waiting;
	TArray<FLoop> Loops;
	TSet<FName> Complained;
};
