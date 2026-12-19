#include "PluginJoins/WeatherJoin.h"

#include "Engine/World.h"
#include "EngineUtils.h"
#include "GroundWaterActor.h"
#include "MALightingRig.h"
#include "NightRain.h"

bool UWeatherJoin::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && World->GetName().Contains(TEXT("Street"));
}

void UWeatherJoin::HandleLightning(FVector Direction, float DistanceMeters, float ThunderDelay)
{
	(void)Direction;
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	for (TActorIterator<AMALightingRig> Rig(World); Rig; ++Rig)
	{
		Rig->TriggerLightning(DistanceMeters, ThunderDelay);
	}
}

void UWeatherJoin::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UWorld* World = GetWorld();
	ANightRain* Rain = World ? ANightRain::Find(World) : nullptr;
	if (!Rain)
	{
		return;
	}
	if (BoundRain.Get() != Rain)
	{
		if (BoundRain.IsValid())
		{
			BoundRain->OnLightning.RemoveDynamic(this, &UWeatherJoin::HandleLightning);
		}
		BoundRain = Rain;
		Rain->OnLightning.AddDynamic(this, &UWeatherJoin::HandleLightning);
	}
	const float Amount = Rain->GetRain();
	if (AGroundWater* Water = AGroundWater::Find(World))
	{
		Water->SetRain(Amount);
	}
	for (TActorIterator<AMALightingRig> Rig(World); Rig; ++Rig)
	{
		Rig->SetRainAmount(Amount);
	}
}
