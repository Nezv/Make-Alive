#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "GroundWaterSubsystem.generated.h"

class AGroundWater;

/**
 * Puts the ground water in the street by itself: when the Street map starts, one AGroundWater is spawned, the street
 * is run through "a storm that has just ended" and then left to dry slowly, so the first minutes show puddles in the
 * hollows, wet road and pavement, dry ground under cover. Nothing in the game's code needs to know about it.
 *
 * Command line: -GWOff leaves it out; -GWRain=<0..1> keeps that much rain falling; -GWStormMinutes=<n> how long the
 * storm before the start lasted (default 4). The console: gw.Rain <0..1>, gw.Skip <seconds>.
 */
UCLASS()
class GROUNDWATER_API UGroundWaterSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;

	UPROPERTY(Transient) TObjectPtr<AGroundWater> Water;
};
