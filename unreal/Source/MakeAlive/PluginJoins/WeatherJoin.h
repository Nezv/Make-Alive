#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "WeatherJoin.generated.h"

class AGroundWater;
class AMALightingRig;
class ANightRain;

/** The rain's actor (S094), the water on the ground (S093) and the lighting's rig (S089) told each other in every
 *  playable world (F006, P352): when it rains the ground fills, the sky closes and the fog thickens, and lightning
 *  strikes trigger the rig's double-pulse directional flash and brief volumetric fog spike.
 *
 *  It holds the three actors, taken when the world begins or when one is spawned later; nothing is scanned per tick.
 *  The seeded city's map has no rain actor: this spawns a dry one once the city is built (its cover map needs the
 *  buildings). -MARain=0..1 sets how hard it starts. The city has no ground water. */
UCLASS()
class UWeatherJoin : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UWeatherJoin, STATGROUP_Tickables); }

private:
	UFUNCTION()
	void HandleLightning(FVector Direction, float DistanceMeters, float ThunderDelay);

	void Hold(AActor* Actor);
	void SpawnCityRain(UWorld& World);

	TWeakObjectPtr<ANightRain> Rain;
	TWeakObjectPtr<AGroundWater> Water;
	TWeakObjectPtr<AMALightingRig> Rig;
	FDelegateHandle SpawnedHandle;
	bool bCityWantsRain = false;
};
