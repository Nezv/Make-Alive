// Not part of the game's rain: puts a rain actor in a level for -NightRain, and with -NightRainPlan=<file>
// runs the checks, takes the pictures and quits (tools/P246_RainAndGlass_WaveOne/S094/run.py writes the plan).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "NightRainDirector.generated.h"

class ACameraActor;
class ANightRain;

UCLASS()
class UNightRainSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void OnWorldBeginPlay(UWorld& World) override;
};

UCLASS()
class ANightRainDirector : public AActor
{
	GENERATED_BODY()

public:
	ANightRainDirector();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	struct FStep
	{
		TArray<FString> Words;
		FString Kind() const { return Words[0]; }
		float Number(int32 At) const { return FCString::Atof(*Words[At]); }
	};
	bool Do(const FStep& Step, int32 Frame);   // true when the step is over
	void Aim(const FStep& Step, int32 First);
	void Light(const FString& Mode);
	void Picture(const FString& Name);
	void Report(bool bOk, const FString& What);
	void Dump();

	TArray<FStep> Steps;
	FString Out;
	int32 Index = 0;
	int32 Frame = 0;
	int32 Age = 0;
	int32 Failed = 0;
	int32 Checks = 0;
	double GpuTotal = 0.0;
	UPROPERTY() TObjectPtr<ACameraActor> Camera;
	UPROPERTY() TObjectPtr<ANightRain> Rain;
	UPROPERTY() TArray<TObjectPtr<AActor>> NightOnly;
	UFUNCTION() void Heard(FVector Direction, float DistanceMeters, float ThunderDelay);
	int32 Strikes = 0;
	float LastDelay = 0.f;
};
