#include "PluginJoins/WeatherJoin.h"

#include "City/Runtime/MACityLoader.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Game/MAWorldKind.h"
#include "GroundWaterActor.h"
#include "MALightingRig.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "NightRain.h"

DEFINE_LOG_CATEGORY_STATIC(LogWeatherJoin, Log, All);

bool UWeatherJoin::ShouldCreateSubsystem(UObject* Outer) const
{
	return MAWorld::IsPlayable(Cast<UWorld>(Outer));
}

void UWeatherJoin::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	SpawnedHandle = World.AddOnActorSpawnedHandler(FOnActorSpawned::FDelegate::CreateUObject(this, &UWeatherJoin::Hold));
	// Once: what the map already holds.
	for (FActorIterator Each(&World); Each; ++Each)
	{
		Hold(*Each);
	}
	bCityWantsRain = !Rain.IsValid() && MAWorld::KindOf(&World) == EMAWorldKind::City;
}

void UWeatherJoin::Deinitialize()
{
	if (UWorld* World = GetWorld())
	{
		World->RemoveOnActorSpawnedHandler(SpawnedHandle);
	}
	Super::Deinitialize();
}

void UWeatherJoin::Hold(AActor* Actor)
{
	if (ANightRain* NewRain = Cast<ANightRain>(Actor))
	{
		if (!Rain.IsValid())
		{
			Rain = NewRain;
			NewRain->OnLightning.AddDynamic(this, &UWeatherJoin::HandleLightning);
			UE_LOG(LogWeatherJoin, Display, TEXT("WEATHER holds the rain %s"), *NewRain->GetName());
		}
	}
	else if (AGroundWater* NewWater = Cast<AGroundWater>(Actor))
	{
		Water = NewWater;
	}
	else if (AMALightingRig* NewRig = Cast<AMALightingRig>(Actor))
	{
		Rig = NewRig;
	}
}

void UWeatherJoin::SpawnCityRain(UWorld& World)
{
	bCityWantsRain = false;
	ANightRain* Spawned = World.SpawnActor<ANightRain>();
	if (!Spawned)
	{
		UE_LOG(LogWeatherJoin, Error, TEXT("WEATHER could not spawn the city's rain actor (NightRain)"));
		return;
	}
	// The plugin's actor starts raining; the city starts as dry as it looked without one. A saved Dev-page rain is
	// applied on top by the dev space, as on any map.
	float Amount = 0.f;
	FParse::Value(FCommandLine::Get(), TEXT("MARain="), Amount);
	Spawned->SetRain(Amount);
	UE_LOG(LogWeatherJoin, Display, TEXT("WEATHER city rain spawned at %.0f%%, lighting rig %s, ground water %s"),
		Amount * 100.f, Rig.IsValid() ? TEXT("held") : TEXT("none"), Water.IsValid() ? TEXT("held") : TEXT("none"));
}

void UWeatherJoin::HandleLightning(FVector Direction, float DistanceMeters, float ThunderDelay)
{
	(void)Direction;
	if (AMALightingRig* Held = Rig.Get())
	{
		Held->TriggerLightning(DistanceMeters, ThunderDelay);
	}
}

void UWeatherJoin::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UWorld* World = GetWorld();
	if (bCityWantsRain && World)
	{
		const UMACityLoaderSubsystem* Loader = UMACityLoaderSubsystem::Get(World);
		if (Loader && Loader->IsDone() && !Loader->HasFailed())
		{
			SpawnCityRain(*World);
		}
	}
	const ANightRain* HeldRain = Rain.Get();
	if (!HeldRain)
	{
		return;
	}
	const float Amount = HeldRain->GetRain();
	if (AGroundWater* HeldWater = Water.Get())
	{
		HeldWater->SetRain(Amount);
	}
	if (AMALightingRig* HeldRig = Rig.Get())
	{
		HeldRig->SetRainAmount(Amount);
	}
}
