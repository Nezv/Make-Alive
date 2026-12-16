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

void UWeatherJoin::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UWorld* World = GetWorld();
	const ANightRain* Rain = World ? ANightRain::Find(World) : nullptr;
	if (!Rain)
	{
		return;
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
