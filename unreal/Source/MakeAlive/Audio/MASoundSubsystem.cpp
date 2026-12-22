#include "Audio/MASoundSubsystem.h"

#include "Audio/MASoundSettings.h"
#include "Components/AudioComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Sound/SoundBase.h"
#include "StreetAcousticsSubsystem.h"

DEFINE_LOG_CATEGORY_STATIC(LogMASound, Log, All);

namespace
{
	constexpr double LateSeconds = 0.5;     // a sound that could not start this soon after its event is left out
	constexpr double LoopRetrySeconds = 0.5; // a loop that could not start (too far to be heard) tries again
	constexpr float LoopFadeSeconds = 0.15f;
}

UMASoundSubsystem* UMASoundSubsystem::Get(const UObject* WorldContext)
{
	const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	return World ? World->GetSubsystem<UMASoundSubsystem>() : nullptr;
}

bool UMASoundSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return Super::ShouldCreateSubsystem(Outer) && World && World->IsGameWorld() && !IsRunningDedicatedServer();
}

TStatId UMASoundSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMASoundSubsystem, STATGROUP_Tickables);
}

void UMASoundSubsystem::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	for (const FMASoundSlot& Slot : GetDefault<UMASoundSettings>()->Slots)
	{
		Load(Slot.Name);
	}
}

bool UMASoundSubsystem::FirstComplaint(FName Slot)
{
	bool bSaid = false;
	Complained.Add(Slot, &bSaid);
	return !bSaid;
}

UMASoundSubsystem::FSlotState* UMASoundSubsystem::Load(FName Slot)
{
	if (FSlotState* Found = States.Find(Slot))
	{
		return Found;
	}
	const FMASoundSlot* Settings = GetDefault<UMASoundSettings>()->FindSlot(Slot);
	if (!Settings)
	{
		if (FirstComplaint(Slot))
		{
			UE_LOG(LogMASound, Error, TEXT("MASOUND slot %s: no such slot in [/Script/MakeAlive.MASoundSettings]"), *Slot.ToString());
		}
		return nullptr;
	}
	TArray<FSoftObjectPath> Paths;
	for (const TSoftObjectPtr<USoundBase>& Sound : Settings->Sounds)
	{
		if (!Sound.IsNull())
		{
			Paths.Add(Sound.ToSoftObjectPath());
		}
	}
	FSlotState& State = States.Add(Slot);
	if (Paths.Num() > 0)
	{
		State.Load = UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Paths));
	}
	return &State;
}

bool UMASoundSubsystem::IsLoading(const FSlotState& State)
{
	return State.Load.IsValid() && State.Load->IsLoadingInProgress();
}

UAudioComponent* UMASoundSubsystem::Start(FName Slot, FSlotState& State, const FVector& At, USceneComponent* AttachTo)
{
	const FMASoundSlot* Settings = GetDefault<UMASoundSettings>()->FindSlot(Slot);
	if (!Settings)
	{
		return nullptr;
	}
	TArray<int32, TInlineAllocator<8>> Ready;
	for (int32 I = 0; I < Settings->Sounds.Num(); ++I)
	{
		if (Settings->Sounds[I].Get())
		{
			Ready.Add(I);
		}
		else if (FirstComplaint(Slot))
		{
			// /Game/Audio is not in git: a fresh checkout has no sounds until they are imported
			UE_LOG(LogMASound, Warning, TEXT("MASOUND slot %s: missing sound '%s' (tools/P353_SoundSlots_WaveOne/import_sounds.py imports it)"),
				*Slot.ToString(), *Settings->Sounds[I].ToString());
		}
	}
	if (Ready.Num() == 0)
	{
		if (FirstComplaint(Slot))
		{
			UE_LOG(LogMASound, Warning, TEXT("MASOUND slot %s: it names no sound"), *Slot.ToString());
		}
		return nullptr;
	}
	if (Ready.Num() > 1)
	{
		Ready.Remove(State.Last);
	}
	State.Last = Ready[FMath::RandHelper(Ready.Num())];
	USoundBase* Sound = Settings->Sounds[State.Last].Get();

	UStreetAcousticsSubsystem* Acoustics = GetWorld()->GetSubsystem<UStreetAcousticsSubsystem>();
	if (!Acoustics)
	{
		if (FirstComplaint(TEXT("Acoustics")))
		{
			UE_LOG(LogMASound, Error, TEXT("MASOUND this world has no StreetAcoustics, its sounds are not played"));
		}
		return nullptr;
	}
	const float Pitch = FMath::FRandRange(Settings->PitchMin, FMath::Max(Settings->PitchMin, Settings->PitchMax));
	const float InnerCm = Settings->InnerMeters * 100.f;
	const float FalloffCm = Settings->FalloffMeters * 100.f;
	UAudioComponent* Played = AttachTo
		? Acoustics->PlaySpatialSoundAttached(Sound, AttachTo, Settings->Volume, Pitch, InnerCm, FalloffCm)
		: Acoustics->PlaySpatialSound(Sound, At, Settings->Volume, Pitch, InnerCm, FalloffCm);
	// none when it is too far off to be heard, or there is no audio device (-NoSound)
	if (Played && Played->IsPlaying())
	{
		UE_LOG(LogMASound, Display, TEXT("MASOUND %s %s"), *Slot.ToString(), *Sound->GetName());
	}
	return Played;
}

void UMASoundSubsystem::Play(FName Slot, const FVector& At, USceneComponent* AttachTo)
{
	FSlotState* State = Load(Slot);
	if (!State)
	{
		return;
	}
	if (IsLoading(*State))
	{
		Waiting.Add({ Slot, At, AttachTo, AttachTo != nullptr, GetWorld()->GetTimeSeconds() });
		return;
	}
	Start(Slot, *State, At, AttachTo);
}

void UMASoundSubsystem::StartLoop(USceneComponent* AttachTo, FName Slot)
{
	if (!AttachTo || !Load(Slot)
		|| Loops.ContainsByPredicate([&](const FLoop& Loop) { return Loop.Slot == Slot && Loop.AttachTo == AttachTo; }))
	{
		return;
	}
	Loops.Add({ Slot, AttachTo, nullptr, 0.0 });
}

void UMASoundSubsystem::StopLoop(const USceneComponent* AttachTo, FName Slot)
{
	for (int32 I = Loops.Num() - 1; I >= 0; --I)
	{
		if (Loops[I].Slot == Slot && Loops[I].AttachTo.Get() == AttachTo)
		{
			if (UAudioComponent* Playing = Loops[I].Playing.Get())
			{
				Playing->FadeOut(LoopFadeSeconds, 0.f);
			}
			Loops.RemoveAt(I);
		}
	}
}

void UMASoundSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	const double Now = GetWorld()->GetTimeSeconds();
	for (int32 I = 0; I < Waiting.Num();)
	{
		FSlotState* State = States.Find(Waiting[I].Slot);
		if (State && IsLoading(*State))
		{
			++I;
			continue;
		}
		const FWaiting Next = Waiting[I];
		Waiting.RemoveAt(I);
		if (State && Now - Next.Asked <= LateSeconds && (!Next.bAttached || Next.AttachTo.IsValid()))
		{
			Start(Next.Slot, *State, Next.At, Next.AttachTo.Get());
		}
	}
	for (int32 I = Loops.Num() - 1; I >= 0; --I)
	{
		FLoop& Loop = Loops[I];
		USceneComponent* On = Loop.AttachTo.Get();
		FSlotState* State = States.Find(Loop.Slot);
		if (!On || !State)
		{
			Loops.RemoveAt(I);
			continue;
		}
		const UAudioComponent* Playing = Loop.Playing.Get();
		if ((Playing && Playing->IsPlaying()) || IsLoading(*State) || Now < Loop.NextTry)
		{
			continue;
		}
		Loop.Playing = Start(Loop.Slot, *State, On->GetComponentLocation(), On);
		Loop.NextTry = Loop.Playing.IsValid() ? 0.0 : Now + LoopRetrySeconds;
	}
}

void MASound::Play(const UObject* World, FName Slot, const FVector& At)
{
	if (UMASoundSubsystem* Sounds = UMASoundSubsystem::Get(World))
	{
		Sounds->Play(Slot, At, nullptr);
	}
}

void MASound::PlayAttached(USceneComponent* AttachTo, FName Slot)
{
	if (UMASoundSubsystem* Sounds = UMASoundSubsystem::Get(AttachTo))
	{
		Sounds->Play(Slot, AttachTo->GetComponentLocation(), AttachTo);
	}
}

void MASound::StartLoop(USceneComponent* AttachTo, FName Slot)
{
	if (UMASoundSubsystem* Sounds = UMASoundSubsystem::Get(AttachTo))
	{
		Sounds->StartLoop(AttachTo, Slot);
	}
}

void MASound::StopLoop(USceneComponent* AttachTo, FName Slot)
{
	if (UMASoundSubsystem* Sounds = UMASoundSubsystem::Get(AttachTo))
	{
		Sounds->StopLoop(AttachTo, Slot);
	}
}
