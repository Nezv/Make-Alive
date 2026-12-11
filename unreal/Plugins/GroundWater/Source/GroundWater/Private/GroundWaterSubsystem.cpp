#include "GroundWaterSubsystem.h"

#include "Engine/World.h"
#include "GroundWaterActor.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

DEFINE_LOG_CATEGORY_STATIC(LogGroundWaterJoin, Log, All);

bool UGroundWaterSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && World->GetName().Contains(TEXT("Street"))
		&& !FParse::Param(FCommandLine::Get(), TEXT("GWOff")) && !FParse::Param(FCommandLine::Get(), TEXT("GWShots"));
}

namespace
{
	/** The storm before the start, then a damp night: the hollows hold their water for a good while. */
	void StartAfterStorm(AGroundWater& Water)
	{
		float Rain = 0.f, Minutes = 4.f;
		FParse::Value(FCommandLine::Get(), TEXT("GWRain="), Rain);
		FParse::Value(FCommandLine::Get(), TEXT("GWStormMinutes="), Minutes);
		Water.SetRain(1.f);
		Water.Advance(Minutes * 60.f);
		Water.SetRain(Rain);
		Water.SetDrying(0.3f);
		UE_LOG(LogGroundWaterJoin, Display, TEXT("GW start: %d hollows, %d surfaces dressed"), Water.GetField().Basins.Num(), Water.DressedCount());
	}
}

void UGroundWaterSubsystem::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	Water = AGroundWater::Find(&World);
	if (Water)
	{
		// The map's own water (the city's, over a bounded area) surveys its ground at its BeginPlay, which comes
		// after this: the storm waits until every actor has begun.
		World.OnWorldBeginPlay.AddWeakLambda(this, [this]()
		{
			if (Water)
			{
				StartAfterStorm(*Water);
			}
		});
		return;
	}
	Water = World.SpawnActor<AGroundWater>();
	if (Water)
	{
		StartAfterStorm(*Water);
	}
}
