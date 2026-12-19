#include "StreetAcousticsSubsystem.h"

#include "Async/Async.h"
#include "AudioDevice.h"
#include "AudioThread.h"
#include "Components/AudioComponent.h"
#include "Components/SceneComponent.h"
#include "EffectConvolutionReverb.h"
#include "Engine/EngineTypes.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Interfaces/IPluginManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundSubmix.h"
#include "SubmixEffects/SubmixEffectConvolutionReverb.h"
#include "UObject/Package.h"
#include "UObject/UObjectIterator.h"

DEFINE_LOG_CATEGORY_STATIC(LogStreetAcoustics, Log, All);

namespace
{
	constexpr int32 Spaces = 5;
	constexpr float Metre = 100.f;
	constexpr int32 ProbeRays = 96;
	constexpr float MoveSkipCm = 25.f;
	constexpr float MoveSkipSq = MoveSkipCm * MoveSkipCm;
	constexpr int32 MaxSoundTracesPerTick = 4;
	/** The wet level of each kind of place over what the ray trace gave (1 = as traced). */
	const float WetTrim[Spaces] = { 1.f, 1.f, 1.f, 1.f, 1.f };

	bool Trace(const UWorld* World, const FVector& From, const FVector& To, FHitResult& Hit)
	{
		FCollisionQueryParams Params(SCENE_QUERY_STAT(StreetAcoustics), true);
		// ECC_GameTraceChannel8 = "Breakable" (DefaultEngine.ini): unbroken glass windows occlude sound too
		FCollisionObjectQueryParams Objects(ECC_WorldStatic);
		Objects.AddObjectTypesToQuery(ECC_GameTraceChannel8);
		return World->LineTraceSingleByObjectType(Hit, From, To, Objects, Params);
	}

	bool Clear(const UWorld* World, const FVector& From, const FVector& To)
	{
		FHitResult Hit;
		return !Trace(World, From, To, Hit);
	}

	/** 16-bit PCM wav, as simulate.py writes them. */
	bool ReadWav(const FString& Path, TArray<float>& Samples, int32& Channels, int32& Rate)
	{
		TArray<uint8> Bytes;
		if (!FFileHelper::LoadFileToArray(Bytes, *Path) || Bytes.Num() < 44)
		{
			return false;
		}
		int32 At = 12;
		Channels = 0;
		while (At + 8 <= Bytes.Num())
		{
			uint32 Size = 0;
			FMemory::Memcpy(&Size, &Bytes[At + 4], 4);
			if (FMemory::Memcmp(&Bytes[At], "fmt ", 4) == 0)
			{
				uint16 C = 0;
				uint32 R = 0;
				FMemory::Memcpy(&C, &Bytes[At + 10], 2);
				FMemory::Memcpy(&R, &Bytes[At + 12], 4);
				Channels = C;
				Rate = R;
			}
			else if (FMemory::Memcmp(&Bytes[At], "data", 4) == 0 && Channels > 0)
			{
				const int32 Count = FMath::Min<int32>(Size, Bytes.Num() - At - 8) / 2;
				Samples.SetNumUninitialized(Count);
				const int16* Data = reinterpret_cast<const int16*>(&Bytes[At + 8]);
				for (int32 i = 0; i < Count; ++i)
				{
					Samples[i] = Data[i] / 32768.f;
				}
				return true;
			}
			At += 8 + Size + (Size & 1);
		}
		return false;
	}

	/** The audio device roots the submixes it holds: let go of any it left that way. Game thread only. */
	void Unroot(const TArray<TWeakObjectPtr<USoundSubmix>>& Submixes)
	{
		for (const TWeakObjectPtr<USoundSubmix>& Weak : Submixes)
		{
			if (USoundSubmix* Submix = Weak.Get(); Submix && Submix->IsRooted())
			{
				Submix->RemoveFromRoot();
			}
		}
	}
}

EAcousticSpace FAcousticProbe::Strongest() const
{
	int32 Best = 0;
	for (int32 i = 1; i < Spaces; ++i)
	{
		if (Weights[i] > Weights[Best])
		{
			Best = i;
		}
	}
	return static_cast<EAcousticSpace>(Best);
}

const TCHAR* UStreetAcousticsSubsystem::SpaceName(EAcousticSpace Space)
{
	static const TCHAR* Names[Spaces] = { TEXT("open_street"), TEXT("between_buildings"), TEXT("room"), TEXT("stairwell"), TEXT("roof") };
	return Names[static_cast<int32>(Space)];
}

bool UStreetAcousticsSubsystem::DoesSupportWorldType(const EWorldType::Type Type) const
{
	return Type == EWorldType::Game || Type == EWorldType::PIE;
}

TStatId UStreetAcousticsSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UStreetAcousticsSubsystem, STATGROUP_Tickables);
}

bool UStreetAcousticsSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	if (!Super::ShouldCreateSubsystem(Outer) || !World || !World->IsGameWorld())
	{
		return false;
	}
	FString Unused;
	return !World->GetName().Contains(TEXT("Menu")) || FParse::Value(FCommandLine::Get(), TEXT("AcousticsDemo="), Unused);
}

void UStreetAcousticsSubsystem::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	bBuilt = Build();
}

void UStreetAcousticsSubsystem::Deinitialize()
{
	Heard.Empty();
	bBuilt = false;
	// Weak: once the device has let a submix go, the garbage collector may take it before we look again.
	TArray<TWeakObjectPtr<USoundSubmix>> Leaving;
	for (USoundSubmix* Submix : Submixes)
	{
		if (Submix)
		{
			Leaving.Add(Submix);
		}
	}
	Submixes.Empty();
	Presets.Empty();
	Responses.Empty();

	FAudioDeviceHandle Device = GetWorld() ? GetWorld()->GetAudioDevice() : FAudioDeviceHandle();
	if (Device.IsValid())
	{
		for (const TWeakObjectPtr<USoundSubmix>& Submix : Leaving)
		{
			Device->UnregisterSoundSubmix(Submix.Get(), true);
		}
	}
	if (Device.IsValid() && IsAudioThreadRunning())
	{
		// The audio thread takes its commands in order, so this one runs after the unregistering above.
		FAudioThread::RunCommandOnAudioThread([Leaving]()
		{
			AsyncTask(ENamedThreads::GameThread, [Leaving]() { Unroot(Leaving); });
		});
	}
	else
	{
		Unroot(Leaving);
	}
	Attenuations.Empty();
	AttenuationRanges.Empty();
	Super::Deinitialize();
}

bool UStreetAcousticsSubsystem::Build()
{
	FAudioDeviceHandle Device = GetWorld()->GetAudioDevice();
	const TSharedPtr<IPlugin> Plugin = IPluginManager::Get().FindPlugin(TEXT("StreetAcoustics"));
	if (!Device.IsValid() || !Plugin)
	{
		return false; // no sound (a server, -nosound): the probes still work
	}
	for (int32 i = 0; i < Spaces; ++i)
	{
		const FString Name = SpaceName(static_cast<EAcousticSpace>(i));
		const FString Path = Plugin->GetBaseDir() / TEXT("Resources/IR") / Name + TEXT(".wav");
		TArray<float> Samples;
		int32 Channels = 0, Rate = 0;
		if (!ReadWav(Path, Samples, Channels, Rate))
		{
			UE_LOG(LogStreetAcoustics, Error, TEXT("No impulse response at %s"), *Path);
			return false;
		}
		// Never under the world: the audio device roots a registered submix, and leaving a map with a rooted object
		// inside it asserts (!IsRooted()). The preset and the response go under the submix for the same reason.
		USoundSubmix* Submix = NewObject<USoundSubmix>(GetTransientPackage(),
			MakeUniqueObjectName(GetTransientPackage(), USoundSubmix::StaticClass(), *FString::Printf(TEXT("Acoustics_%s"), *Name)));

		UAudioImpulseResponse* Response = NewObject<UAudioImpulseResponse>(Submix);
		Response->ImpulseResponse = MoveTemp(Samples);
		Response->NumChannels = Channels;
		Response->SampleRate = Rate;
		Response->NormalizationVolumeDb = 0.f;
		Response->bTrueStereo = false;

		USubmixEffectConvolutionReverbPreset* Preset = NewObject<USubmixEffectConvolutionReverbPreset>(Submix);
		FSubmixEffectConvolutionReverbSettings Settings;
		Settings.NormalizationVolumeDb = 0.f;
		Settings.WetVolumeDb = 0.f;
		Settings.DryVolumeDb = -96.f; // the direct sound already goes to the main mix
		Settings.bBypass = false;
		Preset->SetImpulseResponse(Response);
		Preset->SetSettings(Settings);

		Submix->SubmixEffectChain.Add(Preset);
		Submix->bAutoDisable = true; // a place nobody sends to costs nothing once its tail is over
		Submix->AutoDisableTime = 0.5f;
		Device->RegisterSoundSubmix(Submix, true);

		Responses.Add(Response);
		Presets.Add(Preset);
		Submixes.Add(Submix);
	}
	UE_LOG(LogStreetAcoustics, Display, TEXT("Street acoustics ready: %d places"), Submixes.Num());
	return true;
}

FAcousticProbe UStreetAcousticsSubsystem::Probe(const FVector& At) const
{
	const UWorld* World = GetWorld();
	FAcousticProbe Out;
	TArray<float, TInlineAllocator<ProbeRays>> Level;
	int32 Up = 0, UpNear = 0, UpFree = 0, Hits = 0, Slopes = 0;
	for (int32 i = 0; i < ProbeRays; ++i)
	{
		// the same Fibonacci sphere as simulate.py
		const float Z = 1.f - 2.f * (i + 0.5f) / ProbeRays;
		const float R = FMath::Sqrt(1.f - Z * Z);
		const float A = i * 2.399963f;
		const FVector Dir(R * FMath::Cos(A), -R * FMath::Sin(A), Z);
		FHitResult Hit;
		const bool bHit = Trace(World, At, At + Dir * 40.f * Metre, Hit);
		const float Distance = bHit ? Hit.Distance / Metre : 40.f;
		if (Dir.Z > 0.75f) // ~41 deg cone: a 2-3 m alley is not a room
		{
			++Up;
			UpNear += bHit && Distance < 9.f;
			UpFree += !bHit;
		}
		if (FMath::Abs(Dir.Z) < 0.35f)
		{
			Level.Add(Distance);
		}
		if (bHit)
		{
			++Hits;
			const float Tilt = FMath::Abs(Hit.ImpactNormal.Z);
			Slopes += Tilt > 0.35f && Tilt < 0.93f;
		}
	}
	Level.Sort();
	Out.Roofed = Up ? float(UpNear) / Up : 0.f;
	Out.Sky = Up ? float(UpFree) / Up : 1.f;
	Out.NearMedian = Level.Num() ? Level[Level.Num() / 2] : 40.f;
	Out.Slanted = float(Slopes) / FMath::Max(Hits, 1);
	FHitResult Down;
	const bool bDown = Trace(World, At, At - FVector(0, 0, 60.f * Metre), Down);
	Out.FloorZ = bDown ? Down.ImpactPoint.Z / Metre : 0.f;
	// FloorZ is absolute: only a floor that is not the ground (a roof) counts, so an open hillside stays OpenStreet
	const UPrimitiveComponent* DownComp = bDown ? Down.GetComponent() : nullptr;
	const bool bRoofFloor = DownComp && !DownComp->GetName().Contains(TEXT("Ground")) && Out.FloorZ > 2.5f;

	const float Indoor = FMath::SmoothStep(0.35f, 0.75f, Out.Roofed);
	const float Stair = FMath::SmoothStep(0.035f, 0.09f, Out.Slanted) * (1.f - FMath::SmoothStep(3.f, 5.f, Out.NearMedian));
	const float OnRoof = (bRoofFloor ? FMath::SmoothStep(2.5f, 4.5f, Out.FloorZ) : 0.f) * FMath::SmoothStep(0.55f, 0.85f, Out.Sky);
	const float Narrow = 1.f - FMath::SmoothStep(3.5f, 6.5f, Out.NearMedian);
	const float Outdoor = 1.f - Indoor;
	Out.Weights[int32(EAcousticSpace::OpenStreet)] = Outdoor * (1.f - OnRoof) * (1.f - Narrow);
	Out.Weights[int32(EAcousticSpace::BetweenBuildings)] = Outdoor * (1.f - OnRoof) * Narrow;
	Out.Weights[int32(EAcousticSpace::Room)] = Indoor * (1.f - Stair);
	Out.Weights[int32(EAcousticSpace::Stairwell)] = Indoor * Stair;
	Out.Weights[int32(EAcousticSpace::Roof)] = Outdoor * OnRoof;
	return Out;
}

FAcousticOcclusion UStreetAcousticsSubsystem::Occlusion(const FVector& From, const FVector& Source) const
{
	const UWorld* World = GetWorld();
	FAcousticOcclusion Out;
	const FVector Line = Source - From;
	const float Length = Line.Size();
	if (Length < 30.f)
	{
		return Out;
	}
	const FVector Dir = Line / Length;
	FVector Start = From;
	float LastWall = -1000.f;
	for (int32 i = 0; i < 16 && Out.Walls < 4; ++i)
	{
		FHitResult Hit;
		if (!Trace(World, Start, Source, Hit))
		{
			break;
		}
		const float Along = FVector::Dist(From, Hit.ImpactPoint);
		if (Along > Length - 15.f)
		{
			break; // the sound sits on this surface (an impact on a wall)
		}
		if (Along - LastWall > 0.7f * Metre) // both faces of one wall count once
		{
			++Out.Walls;
		}
		LastWall = Along;
		Start = Hit.ImpactPoint + Dir * 3.f;
	}
	if (Out.Walls == 0)
	{
		return Out;
	}
	// Does it get round? Detours by points beside the source and beside the ear: doorways, corners, parapets.
	FVector Side, Upward;
	Dir.FindBestAxisVectors(Side, Upward);
	int32 Through = 0, Tried = 0;
	for (const FVector& Centre : { Source, From })
	{
		for (const float Radius : { 1.2f * Metre, 3.f * Metre })
		{
			for (int32 k = 0; k < 8; ++k)
			{
				const float A = k * UE_PI / 4.f;
				const FVector Point = Centre + (Side * FMath::Cos(A) + Upward * FMath::Sin(A)) * Radius;
				++Tried;
				Through += Clear(World, From, Point) && Clear(World, Point, Source);
			}
		}
	}
	Out.Around = float(Through) / Tried;
	const float Open = FMath::Clamp(Out.Around * 4.f, 0.f, 1.f);
	const float LossDb = FMath::Min(14.f + 8.f * (Out.Walls - 1), 32.f) * (1.f - 0.7f * Open);
	Out.Gain = FMath::Pow(10.f, -LossDb / 20.f);
	const float Behind = 900.f / FMath::Pow(float(Out.Walls), 0.9f);
	Out.Cutoff = Behind * FMath::Pow(7000.f / Behind, Open);
	return Out;
}

FVector UStreetAcousticsSubsystem::Ear() const
{
	if (EarOverride.IsSet())
	{
		return EarOverride.GetValue();
	}
	FVector Location = FVector::ZeroVector, Front, Right;
	const UWorld* World = GetWorld();
	if (const APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr)
	{
		Player->GetAudioListenerPosition(Location, Front, Right);
	}
	return Location;
}

USoundAttenuation* UStreetAcousticsSubsystem::AttenuationFor(float InnerRadiusCm, float FalloffCm)
{
	InnerRadiusCm = FMath::Max(0.f, InnerRadiusCm);
	FalloffCm = FMath::Max(100.f, FalloffCm);
	for (int32 i = 0; i < Attenuations.Num(); ++i)
	{
		if (Attenuations[i] && AttenuationRanges.IsValidIndex(i)
			&& FMath::IsNearlyEqual(AttenuationRanges[i].X, InnerRadiusCm) && FMath::IsNearlyEqual(AttenuationRanges[i].Y, FalloffCm))
		{
			return Attenuations[i];
		}
	}
	// Natural 3D sound: audible inside the inner sphere, falling to -60 dB at Inner + Falloff, highs drying with distance.
	USoundAttenuation* Attenuation = NewObject<USoundAttenuation>(this);
	FSoundAttenuationSettings& S = Attenuation->Attenuation;
	S.bAttenuate = true;
	S.bSpatialize = true;
	S.AttenuationShape = EAttenuationShape::Sphere;
	S.AttenuationShapeExtents = FVector(InnerRadiusCm, 0.f, 0.f);
	S.FalloffDistance = FalloffCm;
	S.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
	S.dBAttenuationAtMax = -60.f;
	S.bAttenuateWithLPF = true;
	S.LPFRadiusMin = InnerRadiusCm;
	S.LPFRadiusMax = InnerRadiusCm + FalloffCm;
	S.LPFFrequencyAtMin = 20000.f;
	S.LPFFrequencyAtMax = 1500.f;
	Attenuations.Add(Attenuation);
	AttenuationRanges.Add(FVector2D(InnerRadiusCm, FalloffCm));
	return Attenuation;
}

UAudioComponent* UStreetAcousticsSubsystem::PlaySpatialSound(USoundBase* Sound, const FVector& Location, float Volume,
	float Pitch, float InnerRadiusCm, float FalloffCm, bool bLooping)
{
	if (!Sound || !GetWorld())
	{
		return nullptr;
	}
	UAudioComponent* Component = UGameplayStatics::SpawnSoundAtLocation(this, Sound, Location, FRotator::ZeroRotator, Volume, Pitch,
		0.f, AttenuationFor(InnerRadiusCm, FalloffCm), nullptr, !bLooping);
	if (!Component)
	{
		return nullptr;
	}
	Component->bAllowSpatialization = true;
	Component->bIsUISound = false;
	Adopt(Component);
	return Component;
}

UAudioComponent* UStreetAcousticsSubsystem::PlaySpatialSoundAttached(USoundBase* Sound, USceneComponent* AttachTo, float Volume,
	float Pitch, float InnerRadiusCm, float FalloffCm, bool bLooping)
{
	if (!Sound || !AttachTo || !GetWorld())
	{
		return nullptr;
	}
	UAudioComponent* Component = UGameplayStatics::SpawnSoundAttached(Sound, AttachTo, NAME_None, FVector::ZeroVector, FRotator::ZeroRotator,
		EAttachLocation::KeepRelativeOffset, true, Volume, Pitch, 0.f, AttenuationFor(InnerRadiusCm, FalloffCm), nullptr, !bLooping);
	if (!Component)
	{
		return nullptr;
	}
	Component->bAllowSpatialization = true;
	Component->bIsUISound = false;
	Adopt(Component);
	return Component;
}

bool UStreetAcousticsSubsystem::IsSoundPlayingNear(const FVector& Location, float RadiusCm) const
{
	const float RadiusSq = FMath::Square(FMath::Max(0.f, RadiusCm));
	for (const FHeard& Sound : Heard)
	{
		const UAudioComponent* Component = Sound.Component.Get();
		if (Component && Component->IsPlaying() && FVector::DistSquared(Component->GetComponentLocation(), Location) <= RadiusSq)
		{
			return true;
		}
	}
	return false;
}

void UStreetAcousticsSubsystem::Adopt(UAudioComponent* Component)
{
	if (!Component || Component->bIsUISound || Heard.ContainsByPredicate([Component](const FHeard& H) { return H.Component == Component; }))
	{
		return;
	}
	FHeard& Sound = Heard.AddDefaulted_GetRef();
	Sound.Component = Component;
	if (bBuilt)
	{
		// Apply now rather than on the next tick: a shot or a voice should not start dry.
		Apply(Sound, Ear(), true);
	}
}

void UStreetAcousticsSubsystem::Apply(FHeard& Sound, const FVector& Listening, bool bAllowTraces, bool* OutDidTrace)
{
	UAudioComponent* Component = Sound.Component.Get();
	// A 2D sound (the player's own gun) is where the ear is.
	const bool bPlaced = Component->bAllowSpatialization;
	const FVector Where = bPlaced ? Component->GetComponentLocation() : Listening;
	bool bDidTrace = false;

	const bool bSourceMovedForProbe = !Sound.bHasProbed || FVector::DistSquared(Where, Sound.LastProbePos) >= MoveSkipSq;
	if (Sound.bNew || (bAllowTraces && bPlaced && Sound.Age > 0.2f && bSourceMovedForProbe))
	{
		if (bPlaced)
		{
			Sound.At = Probe(Where);
			Sound.LastProbePos = Where;
			Sound.bHasProbed = true;
			bDidTrace = true;
		}
		else
		{
			Sound.At = Listener;
		}
		Sound.Age = 0.f;
	}
	else if (!bPlaced)
	{
		Sound.At = Listener;
	}

	if (bPlaced)
	{
		if (bMuffle)
		{
			const bool bOccMoved = !Sound.bHasOccluded
				|| FVector::DistSquared(Where, Sound.LastOccSourcePos) >= MoveSkipSq
				|| FVector::DistSquared(Listening, Sound.LastOccEarPos) >= MoveSkipSq;
			FAcousticOcclusion Now = Sound.Blocked;
			if (Sound.bNew || (bAllowTraces && bOccMoved))
			{
				Now = Occlusion(Listening, Where);
				Sound.LastOccSourcePos = Where;
				Sound.LastOccEarPos = Listening;
				Sound.bHasOccluded = true;
				bDidTrace = true;
			}
			const bool bBlocked = Now.Walls > 0;
			const float Gain = bBlocked ? Now.Gain : 1.f;
			const bool bChanged = bBlocked != Sound.bMuffled
				|| (bBlocked && (Now.Walls != Sound.Blocked.Walls || !FMath::IsNearlyEqual(Gain, Sound.AppliedGain, 0.005f)
					|| !FMath::IsNearlyEqual(Now.Cutoff, Sound.AppliedCutoff, 10.f)));
			if (bChanged)
			{
				Component->AdjustVolume(Sound.bNew ? 0.f : 0.12f, Gain);
				Component->SetLowPassFilterEnabled(bBlocked);
				if (bBlocked)
				{
					Component->SetLowPassFilterFrequency(Now.Cutoff);
				}
				Sound.AppliedGain = Gain;
				Sound.AppliedCutoff = Now.Cutoff;
			}
			Sound.bMuffled = bBlocked;
			Sound.Blocked = Now;
		}
		else if (Sound.bMuffled)
		{
			// MA.Acoustics 0 (or bMuffle turned off): give a muffled sound back its full level and highs.
			Component->AdjustVolume(0.08f, 1.f);
			Component->SetLowPassFilterEnabled(false);
			Sound.bMuffled = false;
			Sound.Blocked = FAcousticOcclusion();
			Sound.AppliedGain = 1.f;
			Sound.AppliedCutoff = 20000.f;
			Sound.bHasOccluded = false;
		}
	}
	// Further off, more of what arrives is the place and less the sound itself.
	const float Away = bPlaced ? FVector::Dist(Listening, Where) / Metre : 1.f;
	const float Further = FMath::Clamp(FMath::Sqrt(Away / 3.f), 1.f, 3.f);
	for (int32 i = 0; i < Submixes.Num(); ++i)
	{
		const float Mix = 0.65f * Sound.At.Weights[i] + 0.35f * Listener.Weights[i];
		Component->SetSubmixSend(Submixes[i], bReverb ? Mix * Further * WetTrim[i] : 0.f);
	}
	Sound.bNew = false;
	if (OutDidTrace)
	{
		*OutDidTrace = bDidTrace;
	}
}

void UStreetAcousticsSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (!bBuilt)
	{
		return;
	}
	UWorld* World = GetWorld();
	const FVector Listening = Ear();
	ListenerAge += DeltaTime;
	if (bSnap || ListenerAge > 0.1f)
	{
		const bool bEarMoved = !bHasListenerPos || FVector::DistSquared(Listening, ListenerPos) >= MoveSkipSq;
		if (bSnap || bEarMoved)
		{
			ListenerTarget = Probe(Listening);
			ListenerPos = Listening;
			bHasListenerPos = true;
		}
		const float Ease = bSnap ? 1.f : FMath::Min(1.f, ListenerAge * 6.f);
		float Weights[Spaces];
		for (int32 i = 0; i < Spaces; ++i)
		{
			Weights[i] = FMath::Lerp(Listener.Weights[i], ListenerTarget.Weights[i], Ease);
		}
		Listener = ListenerTarget;
		FMemory::Memcpy(Listener.Weights, Weights, sizeof(Weights));
		ListenerAge = 0.f;
		bSnap = false;
	}
	for (TObjectIterator<UAudioComponent> It; It; ++It)
	{
		if (It->GetWorld() == World && It->IsPlaying())
		{
			Adopt(*It);
		}
	}
	for (int32 i = Heard.Num() - 1; i >= 0; --i)
	{
		FHeard& Sound = Heard[i];
		if (!Sound.Component.IsValid() || !Sound.Component->IsPlaying())
		{
			Heard.RemoveAtSwap(i);
		}
	}
	const int32 Count = Heard.Num();
	if (Count == 0)
	{
		TraceCursor = 0;
		return;
	}
	int32 Budget = MaxSoundTracesPerTick;
	const int32 Start = TraceCursor % Count;
	int32 NextCursor = Start;
	for (int32 Offset = 0; Offset < Count; ++Offset)
	{
		const int32 Index = (Start + Offset) % Count;
		FHeard& Sound = Heard[Index];
		Sound.Age += DeltaTime;
		const bool bAllowTraces = Budget > 0;
		bool bDidTrace = false;
		Apply(Sound, Listening, bAllowTraces, &bDidTrace);
		if (bDidTrace && bAllowTraces)
		{
			--Budget;
			NextCursor = (Index + 1) % Count;
		}
	}
	TraceCursor = NextCursor;
}
