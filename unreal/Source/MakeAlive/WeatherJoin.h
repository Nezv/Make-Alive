#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "WeatherJoin.generated.h"

/** The rain's actor (S094), the water on the ground (S093) and the lighting's rig (S089) told each other in the street
 *  (F006): when it rains the ground fills, and the sky closes and the fog thickens. The rain is dry unless -MARain=<0..1>
 *  or the console's NightRain.Rain <0..1> says otherwise. */
UCLASS()
class UWeatherJoin : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Tick(float DeltaSeconds) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UWeatherJoin, STATGROUP_Tickables); }
};
