#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MALightingShots.generated.h"

class ACameraActor;
class AMALightingRig;

/**
 * Pictures without a player, for the reports only: spawned when the environment has MA_SHOTS=<folder> and
 * MA_VIEWS=<file>. Lines of the file, in the street's own metres (x across, y up, z along):
 *   shot   <name> <time> ex ey ez lx ly lz fov
 *   switch <name> <from> <to> ex ey ez lx ly lz fov      (frames of the switch, <name>_000.png ...)
 */
UCLASS()
class AMALightingShots : public AActor
{
	GENERATED_BODY()

public:
	AMALightingShots();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	UPROPERTY() TObjectPtr<AMALightingRig> Rig;
	FString Folder;

private:
	struct FView
	{
		bool bSwitch = false;
		FString Name, From, To;
		FVector Eye, Look;
		float Fov = 80.f;
	};
	void Start();

	TArray<FView> Views;
	UPROPERTY() TObjectPtr<ACameraActor> Camera;
	int32 Index = -1;
	int32 Frame = 0;
	int32 Saved = 0;
	double Clock = 0.0;
	double Spent = 0.0, SpentGpu = 0.0;
	int32 Timed = 0;
};
