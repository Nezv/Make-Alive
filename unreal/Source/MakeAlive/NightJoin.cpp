#include "NightJoin.h"

#include "EngineUtils.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GunSoundSubsystem.h"
#include "MALightingRig.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

DEFINE_LOG_CATEGORY_STATIC(LogNightJoin, Log, All);

bool UNightJoin::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && World->GetName().Contains(TEXT("Street"));
}

void UNightJoin::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	if (UNightGunEvents* Events = World.GetSubsystem<UNightGunEvents>())
	{
		Events->OnGunEvent.AddDynamic(this, &UNightJoin::Heard);
	}
	if (UGunSoundSubsystem* Sounds = World.GetSubsystem<UGunSoundSubsystem>())
	{
		Sounds->OnGunSound.AddLambda([this](UAudioComponent*, FName, const FVector&) { if (++Played <= 6) { UE_LOG(LogNightJoin, Display, TEXT("NIGHT sound %d started"), Played); } });
	}
	// Night, at once, unless the command line names a time (-MATime=noon|sunrise|night).
	FString Wanted;
	for (TActorIterator<AMALightingRig> Rig(&World); Rig; ++Rig)
	{
		if (!FParse::Value(FCommandLine::Get(), TEXT("MATime="), Wanted))
		{
			Rig->SetTime(EMATime::Night, 0.f);
		}
		UE_LOG(LogNightJoin, Display, TEXT("NIGHT start: %d lamps, %d lit windows"), Rig->CountLamps(), Rig->CountLitWindows());
	}
}

void UNightJoin::Heard(const FNightGunEvent& Event)
{
	// In ENightGunEvent's order; the gun sounds' own names for them.
	static const TCHAR* Types[] = { TEXT("shot"), TEXT("dry"), TEXT("reload_start"), TEXT("reload_end"),
		TEXT("handling"), TEXT("impact"), TEXT("casing"), TEXT("casing_land"), TEXT("mag_land") };
	UGunSoundSubsystem* Sounds = GetWorld()->GetSubsystem<UGunSoundSubsystem>();
	const int32 Type = static_cast<int32>(Event.Type);
	if (!Sounds || Type < 0 || Type >= UE_ARRAY_COUNT(Types))
	{
		return;
	}
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	const FName Detail = Event.Type == ENightGunEvent::Shot && Event.bSuppressed ? FName(TEXT("suppressed")) : Event.Detail;
	if (++Told <= 6) { UE_LOG(LogNightJoin, Display, TEXT("NIGHT gun event %d: %s"), Told, Types[Type]); }
	Sounds->GunEvent(Types[Type], Event.GunId, Event.Transform, Detail, Player ? Player->GetPawn() : nullptr);
}

void UNightJoin::Deinitialize()
{
	UE_LOG(LogNightJoin, Display, TEXT("NIGHT sounds: %d gun events told to the sounds, %d sounds started"), Told, Played);
	Super::Deinitialize();
}
