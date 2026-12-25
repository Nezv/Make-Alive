#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"
#include "GameFramework/GameModeBase.h"
#include "HairLabMode.generated.h"

class ACameraActor;

/** Plays a plan file (-LabPlan=<json>): puts heads in the light, takes the pictures, times the card, quits.
 *  The plan's format is in tools/P374_Hair_WaveOne/lab/README.md. */
UCLASS()
class AHairLabMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AHairLabMode();
	virtual void BeginPlay() override;
	virtual void Tick(float Seconds) override;

private:
	void BuildStage();
	void AddHead(const FJsonObject& Head);
	void Dress(const FString& Set, int32 Count);
	void BeginShot();
	void Finish();

	TSharedPtr<FJsonObject> Plan;
	UPROPERTY() TArray<TObjectPtr<AActor>> Heads;
	UPROPERTY() TObjectPtr<ACameraActor> Camera;
	UPROPERTY() TObjectPtr<AActor> Stage;
	FString OutDir;
	FString Dressed;
	int32 Shot = -1;
	int32 Frame = 0;
	int32 Settle = 0;
	int32 Measure = 0;
	bool bPicture = false;
	float Turn = 0.f;
	TArray<double> GpuMs;
	TMap<FString, FString> Before;
	TArray<TSharedPtr<FJsonValue>> Results;
};
