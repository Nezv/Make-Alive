#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "NightGlassShots.generated.h"

class ACameraActor;
class ADirectionalLight;
class ASkyLight;
class APostProcessVolume;
class FJsonObject;
class FJsonValue;

/** The test pictures, drawn by the game itself with no window (-RenderOffScreen -NightGlassShots=<shots.json>).
 *  Not created without that switch. */
UCLASS()
class UNightGlassShots : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type Type) const override;
	virtual TStatId GetStatId() const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Tick(float DeltaTime) override;

private:
	void Place(const TSharedPtr<FJsonObject>& Shot, double T);
	void Next();

	UPROPERTY() TObjectPtr<ACameraActor> Camera;
	UPROPERTY() TObjectPtr<ADirectionalLight> Sun;
	UPROPERTY() TObjectPtr<ASkyLight> Sky;
	UPROPERTY() TObjectPtr<APostProcessVolume> Exposure;
	UPROPERTY() TArray<TObjectPtr<AActor>> Props;
	UPROPERTY() TObjectPtr<AActor> Spin;
	TArray<TSharedPtr<FJsonValue>> Shots;
	FRotator SpinFrom;
	FString Out;
	FLinearColor SunColorWas = FLinearColor::White;
	float SunWas = 6.f, SkyWas = 4.f;
	double Gpu = 0;
	int32 Index = -1, Frame = 0, Timed = 0;
	bool bUndressNext = false;
};
