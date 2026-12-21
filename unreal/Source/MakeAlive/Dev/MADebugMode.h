#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "MADebugMode.generated.h"

/**
 * P349: the home screen's Debug button. A bare island: the three rolled survivors on a ~25 m2 disc of
 * ground material under one directional sun. No city, no sky, no fog, no reflections, no GI.
 * Reached as /Game/Maps/Menu?game=/Script/MakeAlive.MADebugMode?MASeed=<roll seed> (any light, sky, fog or
 * post actors on the base map are removed on start).
 */
UCLASS()
class MAKEALIVE_API AMADebugMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AMADebugMode();
	virtual void InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	int32 Seed = 7;
	bool bCameraSet = false;
	TWeakObjectPtr<class ACameraActor> View;
};
