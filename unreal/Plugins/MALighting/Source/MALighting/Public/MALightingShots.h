#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MALightingShots.generated.h"

class ACameraActor;
class AMALightingRig;

/** True when nothing is still compiling shaders or pipelines, building distance fields or streaming in:
 *  the state where a picture (or the first frame the player sees) has the whole street in it (F006).
 *  Why, when given, says what is still busy. */
MALIGHTING_API bool MALightingWorldReady(FString* Why = nullptr);

/**
 * Pictures without a player, for the reports only: spawned when the environment has MA_SHOTS=<folder> and
 * MA_VIEWS=<file>. Lines of the file, in the street's own metres (x across, y up, z along):
 *   shot   <name> <time> ex ey ez lx ly lz fov
 *   switch <name> <from> <to> ex ey ez lx ly lz fov      (frames of the switch, <name>_000.png ...)
 *   litwin <name> <time> <n> <distance cm> <fov> [in]      (the n-th lit, steady window of the street's left side, seen from the street;
 *                                                          with "in": from inside its room, <distance> behind the glass, looking into the room)
 *   cmd    <console command ...>                           (run when the next shot or switch starts)
 * Every picture waits until MALightingWorldReady and then for the light to settle: no "Preparing shaders" text.
 * The player's body is sent far away first: the camera stands where the player spawns.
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
		bool bLitWindow = false;
		bool bInside = false;
		int32 WindowNumber = 0;
		float Distance = 0.f;
		FString Name, From, To;
		FVector Eye = FVector::ZeroVector, Look = FVector::ZeroVector;
		float Fov = 80.f;
		TArray<FString> Commands;   // run when the view starts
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
	int32 QuietRun = 0;   // frames in a row with nothing still compiling
	int32 AskedAt = 0;
	bool bAsked = false;  // the picture of this view is asked for
};
