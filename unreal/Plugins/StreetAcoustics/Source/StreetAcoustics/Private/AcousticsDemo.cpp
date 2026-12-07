#include "AcousticsDemo.h"

#include "AudioDevice.h"
#include "Components/AudioComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMisc.h"
#include "Interfaces/IPluginManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundSubmix.h"
#include "Sound/SoundWave.h"
#include "Sound/SoundWaveProcedural.h"
#include "StreetAcousticsSubsystem.h"

DEFINE_LOG_CATEGORY_STATIC(LogAcousticsDemo, Log, All);

void FAcousticsTape::OnNewSubmixBuffer(const USoundSubmix*, float* AudioData, int32 NumSamples, int32 NumChannels, const int32 SampleRate, double)
{
	FScopeLock Scope(&Lock);
	Rate = SampleRate;
	Frames += NumSamples / NumChannels;
	if (!bArmed)
	{
		return;
	}
	for (int32 i = 0; i + NumChannels <= NumSamples; i += NumChannels)
	{
		const float L = AudioData[i], R = AudioData[i + (NumChannels > 1 ? 1 : 0)];
		if (Onset < 0 && (FMath::Abs(L) > 1e-4f || FMath::Abs(R) > 1e-4f))
		{
			Onset = Stereo.Num(); // a sound needs a few game ticks to start, and each tick renders a block of audio
		}
		Peak = FMath::Max(Peak, FMath::Max(FMath::Abs(L), FMath::Abs(R)));
		Stereo.Add(L);
		Stereo.Add(R);
	}
}

bool UAcousticsDemo::ShouldCreateSubsystem(UObject* Outer) const
{
	FString Unused;
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && FParse::Value(FCommandLine::Get(), TEXT("AcousticsDemo="), Unused);
}

TStatId UAcousticsDemo::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UAcousticsDemo, STATGROUP_Tickables);
}

void UAcousticsDemo::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	FParse::Value(FCommandLine::Get(), TEXT("AcousticsDemo="), Out);
}

bool UAcousticsDemo::Plan()
{
	const FString Base = IPluginManager::Get().FindPlugin(TEXT("StreetAcoustics"))->GetBaseDir();
	FString Text;
	TSharedPtr<FJsonObject> Spots;
	if (!FFileHelper::LoadFileToString(Text, *(Base / TEXT("Resources/spots.json")))
		|| !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Spots))
	{
		return false;
	}
	auto Point = [](const TSharedPtr<FJsonObject>& Spot, const TCHAR* Key)
	{
		const TArray<TSharedPtr<FJsonValue>>& V = Spot->GetArrayField(Key);
		return FVector(V[0]->AsNumber(), V[1]->AsNumber(), V[2]->AsNumber());
	};
	UStreetAcousticsSubsystem* Acoustics = GetWorld()->GetSubsystem<UStreetAcousticsSubsystem>();
	for (int32 i = 0; i < 5; ++i)
	{
		const FString Name = UStreetAcousticsSubsystem::SpaceName(static_cast<EAcousticSpace>(i));
		const TSharedPtr<FJsonObject> Spot = Spots->GetObjectField(Name);
		const FVector Source = Point(Spot, TEXT("source")), Ear = Point(Spot, TEXT("ear"));
		for (const TCHAR* Dry : { TEXT("click"), TEXT("shot"), TEXT("steps"), TEXT("voice") })
		{
			const float Seconds = FCString::Strcmp(Dry, TEXT("steps")) == 0 || FCString::Strcmp(Dry, TEXT("voice")) == 0 ? 4.f : 3.2f;
			Takes.Add({ FString::Printf(TEXT("%s_%s"), Dry, *Name), Dry, Source, Ear, true, true, Seconds });
			Takes.Add({ FString::Printf(TEXT("%s_%s_dry"), Dry, *Name), Dry, Source, Ear, false, true, Seconds });
		}
	}

	// Muffling: from places near a source, find an ear with a clear line, one behind one wall, one behind two.
	for (const TCHAR* Where : { TEXT("room"), TEXT("open_street") })
	{
		const FVector Source = Point(Spots->GetObjectField(Where), TEXT("source"));
		bool Found[3] = { false, false, false };
		for (float Radius = 300.f; Radius <= 2200.f; Radius += 50.f)
		{
			for (int32 k = 0; k < 72; ++k)
			{
				const float A = k * UE_PI / 36.f;
				const FVector Ear = Source + FVector(FMath::Cos(A) * Radius, FMath::Sin(A) * Radius, 0.f);
				const FAcousticOcclusion O = Acoustics->Occlusion(Ear, Source);
				const int32 Kind = FMath::Min(O.Walls, 2);
				// as shut off as it gets, with a floor under the ear
				if (Found[Kind] || (Kind > 0 && O.Around > 0.05f) || Radius < 350.f + 150.f * Kind)
				{
					continue;
				}
				FHitResult Floor;
				if (!GetWorld()->LineTraceSingleByObjectType(Floor, Ear, Ear - FVector(0, 0, 250.f), FCollisionObjectQueryParams(ECC_WorldStatic)))
				{
					continue;
				}
				Found[Kind] = true;
				const FString Name = FString::Printf(TEXT("wall%d_from_%s"), Kind, Where);
				for (const TCHAR* Dry : { TEXT("shot"), TEXT("voice") })
				{
					Takes.Add({ FString::Printf(TEXT("%s_%s"), Dry, *Name), Dry, Source, Ear, true, true, Dry[0] == TEXT('v') ? 4.f : 3.2f });
				}
				Report += FString::Printf(TEXT("muffle %s: walls %d around %.2f gain %.1f dB cutoff %.0f Hz distance %.1f m\n"),
					*Name, O.Walls, O.Around, 20.f * FMath::LogX(10.f, O.Gain), O.Cutoff, Radius / 100.f);
			}
		}
	}
	return true;
}

void UAcousticsDemo::Check()
{
	const UStreetAcousticsSubsystem* Acoustics = GetWorld()->GetSubsystem<UStreetAcousticsSubsystem>();
	FString Text;
	TSharedPtr<FJsonObject> Spots;
	FFileHelper::LoadFileToString(Text, *(IPluginManager::Get().FindPlugin(TEXT("StreetAcoustics"))->GetBaseDir() / TEXT("Resources/spots.json")));
	FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Spots);
	int32 Failed = 0;
	for (int32 i = 0; i < 5; ++i)
	{
		const FString Name = UStreetAcousticsSubsystem::SpaceName(static_cast<EAcousticSpace>(i));
		for (const TCHAR* Key : { TEXT("source"), TEXT("ear") })
		{
			const TArray<TSharedPtr<FJsonValue>>& V = Spots->GetObjectField(Name)->GetArrayField(Key);
			const FAcousticProbe P = Acoustics->Probe(FVector(V[0]->AsNumber(), V[1]->AsNumber(), V[2]->AsNumber()));
			const bool bRight = int32(P.Strongest()) == i;
			Failed += !bRight && Key[0] == TEXT('s');
			Report += FString::Printf(TEXT("probe %s %s: %s weight %.2f %s (roofed %.2f sky %.2f near %.1f slanted %.3f floor %.1f)\n"),
				*Name, Key, UStreetAcousticsSubsystem::SpaceName(P.Strongest()), P.Weights[int32(P.Strongest())],
				bRight ? TEXT("OK") : TEXT("WRONG"), P.Roofed, P.Sky, P.NearMedian, P.Slanted, P.FloorZ);
		}
	}
	double T = FPlatformTime::Seconds();
	for (int32 i = 0; i < 1000; ++i)
	{
		Acoustics->Probe(FVector(0, -2000.f - i, 170.f));
	}
	const double ProbeUs = (FPlatformTime::Seconds() - T) * 1000.0;
	T = FPlatformTime::Seconds();
	for (int32 i = 0; i < 1000; ++i)
	{
		Acoustics->Occlusion(FVector(0, -2000.f - i, 170.f), FVector(1500, -2400, 170)); // behind a facade
	}
	const double OcclusionUs = (FPlatformTime::Seconds() - T) * 1000.0;
	Report += FString::Printf(TEXT("cost: one probe %.1f us, one blocked occlusion %.1f us (game thread)\nCHECK %d spots failed\n"), ProbeUs, OcclusionUs, Failed);
}

void UAcousticsDemo::Map() const
{
	const UStreetAcousticsSubsystem* Acoustics = GetWorld()->GetSubsystem<UStreetAcousticsSubsystem>();
	FString Csv = TEXT("x,y,z,open,between,room,stairwell,roof\n");
	for (float Y = -8600.f; Y <= 600.f; Y += 70.f)
	{
		for (float X = -2800.f; X <= 2800.f; X += 70.f)
		{
			const FAcousticProbe P = Acoustics->Probe(FVector(X, Y, 190.f));
			Csv += FString::Printf(TEXT("%.0f,%.0f,190,%.2f,%.2f,%.2f,%.2f,%.2f\n"), X, Y,
				P.Weights[0], P.Weights[1], P.Weights[2], P.Weights[3], P.Weights[4]);
		}
	}
	FFileHelper::SaveStringToFile(Csv, *(Out / TEXT("map.csv")));
}

void UAcousticsDemo::Play(const FTake& Take)
{
	UStreetAcousticsSubsystem* Acoustics = GetWorld()->GetSubsystem<UStreetAcousticsSubsystem>();
	const FString Path = IPluginManager::Get().FindPlugin(TEXT("StreetAcoustics"))->GetBaseDir() / TEXT("Resources/Dry") / Take.Dry + TEXT(".wav");
	TArray<uint8> Bytes;
	if (!FFileHelper::LoadFileToArray(Bytes, *Path))
	{
		UE_LOG(LogAcousticsDemo, Error, TEXT("No dry sound %s"), *Path);
		return;
	}
	// dry.py writes plain 48 kHz mono 16-bit: a 44 byte header, then the samples
	Wave = NewObject<USoundWaveProcedural>(this);
	Wave->SetSampleRate(48000);
	Wave->NumChannels = 1;
	Wave->Duration = INDEFINITELY_LOOPING_DURATION;
	Wave->QueueAudio(Bytes.GetData() + 44, (Bytes.Num() - 44) & ~1);

	if (APlayerController* Player = GetWorld()->GetFirstPlayerController())
	{
		Player->SetAudioListenerOverride(nullptr, Take.Ear, (Take.Source - Take.Ear).Rotation());
	}
	Acoustics->EarOverride = Take.Ear;
	Acoustics->bReverb = Take.bReverb;
	Acoustics->bMuffle = Take.bMuffle;
	Acoustics->Forget();
	Acoustics->Snap();
	{
		FScopeLock Scope(&Tape->Lock);
		Tape->Stereo.Reset();
		Tape->Onset = -1;
		Tape->Peak = 0.f;
		Tape->bArmed = true;
		Until = int64(Take.Seconds * Tape->Rate);
	}
	// -AcousticsAsset: play an imported wave instead of the procedural one, to tell the recorder from the source.
	USoundBase* Source = Wave;
	if (FParse::Param(FCommandLine::Get(), TEXT("AcousticsAsset")))
	{
		Source = LoadObject<USoundWave>(nullptr, TEXT("/GunSounds/Audio/ak47/SW_ak47_shot_1.SW_ak47_shot_1"));
	}
	Playing = UGameplayStatics::SpawnSoundAtLocation(this, Source, Take.Source, FRotator::ZeroRotator, 1.f, 1.f, 0.f, Falloff, nullptr, false);
	UE_LOG(LogAcousticsDemo, Display, TEXT("play %s: component %s, playing %d"), *Take.Name, Playing ? *Playing->GetName() : TEXT("NONE"), Playing ? Playing->IsPlaying() : 0);
	if (Playing)
	{
		Acoustics->Adopt(Playing);
	}
}

void UAcousticsDemo::Save(const FTake& Take)
{
	FScopeLock Scope(&Tape->Lock);
	Tape->bArmed = false;
	// start a hair before the first sound heard, so every take begins with its dry sound
	const int64 From = Tape->Onset < 0 ? 0 : FMath::Max<int64>(0, (Tape->Onset / 2 - Tape->Rate / 50) * 2);
	UE_LOG(LogAcousticsDemo, Display, TEXT("take %s: onset %.2f s, peak %.3f, %.1f s rendered%s"), *Take.Name,
		Tape->Onset < 0 ? -1.0 : double(Tape->Onset / 2) / Tape->Rate, Tape->Peak, double(Tape->Stereo.Num() / 2) / Tape->Rate,
		Tape->Onset < 0 ? TEXT(" SILENT") : TEXT(""));
	if (From > 0)
	{
		Tape->Stereo.RemoveAt(0, int32(From), EAllowShrinking::No);
	}
	const int32 DataBytes = Tape->Stereo.Num() * sizeof(float);
	TArray<uint8> Bytes;
	auto Text = [&Bytes](const char* S) { Bytes.Append(reinterpret_cast<const uint8*>(S), 4); };
	auto U32 = [&Bytes](uint32 V) { Bytes.Append(reinterpret_cast<const uint8*>(&V), 4); };
	auto U16 = [&Bytes](uint16 V) { Bytes.Append(reinterpret_cast<const uint8*>(&V), 2); };
	Text("RIFF"); U32(36 + DataBytes); Text("WAVE");
	Text("fmt "); U32(16); U16(3); U16(2); U32(Tape->Rate); U32(Tape->Rate * 8); U16(8); U16(32);
	Text("data"); U32(DataBytes);
	Bytes.Append(reinterpret_cast<const uint8*>(Tape->Stereo.GetData()), DataBytes);
	FFileHelper::SaveArrayToFile(Bytes, *(Out / Take.Name + TEXT(".wav")));
}

void UAcousticsDemo::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (Out.IsEmpty())
	{
		return;
	}
	if (Wait > 0)
	{
		--Wait;
		FPlatformProcess::Sleep(0.005f); // the reverbs are built on worker threads
		return;
	}
	if (!bBegun)
	{
		bBegun = true;
		FAudioDeviceHandle Device = GetWorld()->GetAudioDevice();
		if (!Device.IsValid() || !FParse::Param(FCommandLine::Get(), TEXT("DeterministicAudio")))
		{
			// never record through the real sound card: the PC is shared
			UE_LOG(LogAcousticsDemo, Error, TEXT("DEMO needs -deterministicaudio"));
			FPlatformMisc::RequestExit(false);
			Out.Reset();
			return;
		}
		FApp::SetUnfocusedVolumeMultiplier(1.f); // no window, so never focused: the engine would mute the mix
		Tape = MakeShared<FAcousticsTape, ESPMode::ThreadSafe>();
		Device->RegisterSubmixBufferListener(Tape.ToSharedRef(), Device->GetMainSubmixObject());
		Falloff = NewObject<USoundAttenuation>(this);
		Falloff->Attenuation.bAttenuate = true;
		Falloff->Attenuation.bSpatialize = true;
		Falloff->Attenuation.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
		Falloff->Attenuation.AttenuationShapeExtents = FVector(100.f, 0.f, 0.f);
		Falloff->Attenuation.FalloffDistance = 6000.f;
		Falloff->Attenuation.dBAttenuationAtMax = -48.f;
		Check();
		Map();
		if (!Plan())
		{
			UE_LOG(LogAcousticsDemo, Error, TEXT("DEMO no spots.json"));
			FPlatformMisc::RequestExit(false);
			Out.Reset();
			return;
		}
		Started = FPlatformTime::Seconds();
		Wait = 60;
		return;
	}
	if (!bRecording)
	{
		if (!Takes.IsValidIndex(Index))
		{
			int64 Frames;
			{
				FScopeLock Scope(&Tape->Lock);
				Frames = Tape->Frames;
			}
			const double Audio = double(Frames) / Tape->Rate, Clock = FPlatformTime::Seconds() - Started;
			Report += FString::Printf(TEXT("rendered %.0f s of audio in %.0f s of clock\n"), Audio, Clock);
			FFileHelper::SaveStringToFile(Report, *(Out / TEXT("report.txt")));
			UE_LOG(LogAcousticsDemo, Display, TEXT("DEMO done: %d takes"), Takes.Num());
			FPlatformMisc::RequestExit(false);
			Out.Reset();
			return;
		}
		Play(Takes[Index]);
		bRecording = true;
		return;
	}
	bool bFull;
	{
		FScopeLock Scope(&Tape->Lock);
		const int64 Heard = Tape->Onset < 0 ? 0 : Tape->Stereo.Num() / 2 - Tape->Onset / 2;
		bFull = Heard >= Until || Tape->Stereo.Num() / 2 > int64(20 * Tape->Rate); // 20 s and nothing: silent
	}
	if (bFull)
	{
		Save(Takes[Index]);
		if (Playing)
		{
			Playing->Stop();
		}
		++Index;
		bRecording = false;
		Wait = 200; // let the last tail die away
	}
}
