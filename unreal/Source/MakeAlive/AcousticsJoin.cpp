#include "AcousticsJoin.h"

#include "Engine/World.h"
#include "HAL/IConsoleManager.h"

// P012 adds "StreetAcoustics" to MakeAlive.Build.cs. Until then its header is not on the include path and this file
// compiles to a shell whose subsystem is never created, so the module builds either way.
#if __has_include("StreetAcousticsSubsystem.h")
#define MA_WITH_ACOUSTICS 1
#include "Components/AudioComponent.h"
#include "GunSoundSubsystem.h"
#include "StreetAcousticsSubsystem.h"
#else
#define MA_WITH_ACOUSTICS 0
#endif

DEFINE_LOG_CATEGORY_STATIC(LogAcousticsJoin, Log, All);

namespace
{
	/** MA.Acoustics 0|1: the street's reverb and wall muffling (1 = on). */
	int32 GAcoustics = 1;
	FAutoConsoleVariableRef CVarAcoustics(TEXT("MA.Acoustics"), GAcoustics,
		TEXT("Street acoustics (S090): 1 = reverb by place and muffling through walls on every sound, 0 = dry."), ECVF_Default);
}

bool UAcousticsJoinSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
#if MA_WITH_ACOUSTICS
	const UWorld* World = Cast<UWorld>(Outer);
	// Never the menu: StreetAcoustics itself skips it, so there is nothing to join there.
	return Super::ShouldCreateSubsystem(Outer) && World && World->IsGameWorld() && World->GetName().Contains(TEXT("Street"));
#else
	return false;
#endif
}

TStatId UAcousticsJoinSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UAcousticsJoinSubsystem, STATGROUP_Tickables);
}

void UAcousticsJoinSubsystem::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
#if MA_WITH_ACOUSTICS
	if (UGunSoundSubsystem* Gun = World.GetSubsystem<UGunSoundSubsystem>())
	{
		Sounds = Gun;
		// A shot, a handling click, a casing: take the component in at once, so its first moments are not dry.
		SoundHandle = Gun->OnGunSound.AddWeakLambda(this, [this](UAudioComponent* Component, FName, const FVector&)
		{
			if (UStreetAcousticsSubsystem* Acoustics = GetWorld() ? GetWorld()->GetSubsystem<UStreetAcousticsSubsystem>() : nullptr; Acoustics && Component)
			{
				Acoustics->Adopt(Component);
				++Adopted;
			}
		});
	}
	Push(GAcoustics != 0);
	UE_LOG(LogAcousticsJoin, Display, TEXT("ACOUSTICS join: gun sounds %s, StreetAcoustics %s"),
		Sounds.IsValid() ? TEXT("joined") : TEXT("missing"), World.GetSubsystem<UStreetAcousticsSubsystem>() ? TEXT("running") : TEXT("missing"));
#endif
}

void UAcousticsJoinSubsystem::Push(bool bOn)
{
#if MA_WITH_ACOUSTICS
	if (UStreetAcousticsSubsystem* Acoustics = GetWorld() ? GetWorld()->GetSubsystem<UStreetAcousticsSubsystem>() : nullptr)
	{
		Acoustics->bReverb = bOn;
		Acoustics->bMuffle = bOn;
	}
	Applied = bOn ? 1 : 0;
#endif
}

void UAcousticsJoinSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (GAcoustics != Applied)
	{
		Push(GAcoustics != 0);
	}
}

void UAcousticsJoinSubsystem::Deinitialize()
{
#if MA_WITH_ACOUSTICS
	if (UGunSoundSubsystem* Gun = Sounds.Get(); Gun && SoundHandle.IsValid())
	{
		Gun->OnGunSound.Remove(SoundHandle);
	}
	UE_LOG(LogAcousticsJoin, Display, TEXT("ACOUSTICS join: %d gun sounds taken in"), Adopted);
#endif
	SoundHandle.Reset();
	Sounds.Reset();
	Super::Deinitialize();
}
