#include "PluginJoins/AcousticsJoin.h"

#include "Engine/World.h"
#include "HAL/IConsoleManager.h"

// P012 adds "StreetAcoustics" to MakeAlive.Build.cs. Until then its header is not on the include path and this file
// compiles to a shell whose subsystem is never created, so the module builds either way.
#if __has_include("StreetAcousticsSubsystem.h")
#define MA_WITH_ACOUSTICS 1
#include "AssetRegistry/AssetRegistryModule.h"
#include "AssetRegistry/IAssetRegistry.h"
#include "Components/AudioComponent.h"
#include "Components/SceneComponent.h"
#include "Combat/MAExplosionHelper.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GunSoundSubsystem.h"
#include "Physics/MAFootstepComponent.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundGroups.h"
#include "Sound/SoundWave.h"
#include "Sound/SoundWaveProcedural.h"
#include "StreetAcousticsSubsystem.h"
#include "Survivor/Condition/MASurvivorStressComponent.h"
#include "UObject/UObjectIterator.h"
#include "City/Interactables/MABreakableWindowActor.h"
#include "City/Interactables/MADoorActor.h"
#include "Zombies/AI/MAAcousticSubsystem.h"
#else
#define MA_WITH_ACOUSTICS 0
#endif

DEFINE_LOG_CATEGORY_STATIC(LogAcousticsJoin, Log, All);

namespace
{
	/** MA.Acoustics 0|1: the street's reverb and wall muffling (1 = on). */
	int32 GAcoustics = 1;
	FAutoConsoleVariableRef CVarAcoustics(TEXT("MA.Acoustics"), GAcoustics,
		TEXT("Street acoustics (S090/Spatial): 1 = reverb by place and muffling through walls on every sound, 0 = dry."), ECVF_Default);
}

#if MA_WITH_ACOUSTICS
namespace
{
	/** MA.Acoustics.Foley 0|1: fallback spatial foley when the game's own sound banks are not imported (1 = on). */
	int32 GFallbackFoley = 1;
	FAutoConsoleVariableRef CVarFallbackFoley(TEXT("MA.Acoustics.Foley"), GFallbackFoley,
		TEXT("Spatial fallback foley (S090): 1 = synthesized footsteps, impacts and voice barks where no sound bank is imported, 0 = off."), ECVF_Default);

	constexpr int32 ProcSampleRate = 48000;
	constexpr float ProcPi = 3.14159265f;

	void FinishPcm(TArray<float>& Samples, float PeakTarget, TArray<int16>& Out)
	{
		float Peak = 0.f;
		for (const float S : Samples)
		{
			Peak = FMath::Max(Peak, FMath::Abs(S));
		}
		const float Scale = Peak > 1.e-5f ? PeakTarget / Peak : 0.f;
		Out.SetNumUninitialized(Samples.Num());
		for (int32 i = 0; i < Samples.Num(); ++i)
		{
			Out[i] = static_cast<int16>(FMath::Clamp(FMath::RoundToInt(Samples[i] * Scale * 32767.f), -32767, 32767));
		}
	}

	/** A short surface-shaped footstep: filtered noise + a body thump, plus metal ring, glass grains or a puddle wash. */
	TArray<int16> MakeFootstepPcm(EMAFootstepSet Set, int32 Seed, bool bLanding)
	{
		const float Duration = Set == EMAFootstepSet::Metal ? 0.24f : (Set == EMAFootstepSet::Puddle ? 0.20f : 0.15f);
		const int32 Num = FMath::Max(1, FMath::RoundToInt(Duration * ProcSampleRate));
		TArray<float> Buf;
		Buf.SetNumZeroed(Num);
		FRandomStream Rng(Seed != 0 ? Seed : 1);
		const float Pitch = Rng.FRandRange(0.88f, 1.12f) * (bLanding ? 0.82f : 1.f);
		float Cutoff = 700.f;
		float Decay = 0.032f;
		switch (Set)
		{
		case EMAFootstepSet::Asphalt: Cutoff = 900.f; Decay = 0.028f; break;
		case EMAFootstepSet::Concrete: Cutoff = 700.f; Decay = 0.032f; break;
		case EMAFootstepSet::Wood: Cutoff = 500.f; Decay = 0.050f; break;
		case EMAFootstepSet::Metal: Cutoff = 3000.f; Decay = 0.070f; break;
		case EMAFootstepSet::Dirt: Cutoff = 380.f; Decay = 0.045f; break;
		case EMAFootstepSet::Glass: Cutoff = 5000.f; Decay = 0.025f; break;
		case EMAFootstepSet::Puddle: Cutoff = 1600.f; Decay = 0.065f; break;
		default: break;
		}
		const float Alpha = 1.f - FMath::Exp(-2.f * ProcPi * Cutoff / ProcSampleRate);
		const float LowCut = FMath::Max(120.f, Cutoff * 0.45f);
		const float LowAlpha = 1.f - FMath::Exp(-2.f * ProcPi * LowCut / ProcSampleRate);
		float Lp = 0.f;
		float Low = 0.f;
		for (int32 i = 0; i < Num; ++i)
		{
			const float T = static_cast<float>(i) / ProcSampleRate;
			const float Noise = Rng.FRandRange(-1.f, 1.f);
			Lp += Alpha * (Noise - Lp);
			Low += LowAlpha * (Lp - Low);
			const float Attack = FMath::Min(1.f, T / 0.0025f);
			float Body = 0.f;
			switch (Set)
			{
			case EMAFootstepSet::Metal:
				Body = 0.25f * Noise * FMath::Exp(-T / 0.006f)
					+ 0.42f * FMath::Sin(2.f * ProcPi * 840.f * Pitch * T) * FMath::Exp(-T / (Decay * 0.7f))
					+ 0.26f * FMath::Sin(2.f * ProcPi * 1310.f * Pitch * T) * FMath::Exp(-T / (Decay * 0.45f))
					+ 0.20f * Lp * FMath::Exp(-T / Decay);
				break;
			case EMAFootstepSet::Wood:
				Body = 0.32f * Lp * FMath::Exp(-T / Decay)
					+ 0.52f * FMath::Sin(2.f * ProcPi * 175.f * Pitch * T) * FMath::Exp(-T / 0.042f)
					+ 0.20f * Noise * FMath::Exp(-T / 0.004f);
				break;
			case EMAFootstepSet::Glass:
			{
				float Crunch = 0.f;
				for (int32 Grain = 0; Grain < 4; ++Grain)
				{
					const float GrainT = T - (0.004f + static_cast<float>(Grain) * 0.012f) * (0.8f + 0.2f * Pitch);
					if (GrainT >= 0.f)
					{
						Crunch += Noise * FMath::Exp(-GrainT / 0.006f) * 0.30f;
					}
				}
				Body = 0.24f * Lp * FMath::Exp(-T / Decay) + Crunch
					+ 0.24f * FMath::Sin(2.f * ProcPi * 3300.f * Pitch * T) * FMath::Exp(-T / 0.018f);
				break;
			}
			case EMAFootstepSet::Puddle:
				Body = 0.55f * Lp * FMath::Exp(-T / Decay) + 0.25f * Low * FMath::Exp(-T / 0.09f)
					+ 0.18f * FMath::Sin(2.f * ProcPi * 420.f * Pitch * T) * FMath::Exp(-T / 0.03f);
				break;
			default:
				Body = 0.72f * Low * FMath::Exp(-T / Decay) + 0.20f * Lp * FMath::Exp(-T / (Decay * 2.f))
					+ 0.16f * Noise * FMath::Exp(-T / 0.004f);
				break;
			}
			Buf[i] = Body * Attack;
		}
		TArray<int16> Out;
		FinishPcm(Buf, bLanding ? 0.62f : 0.52f, Out);
		return Out;
	}

	/** A short formant-burst voice cue (placeholder for the P198 voice banks): a few syllables, whispered when crouched. */
	TArray<int16> MakeVoicePcm(FName VoiceBankId, FName LineId, bool bWhisper)
	{
		const uint32 H1 = GetTypeHash(VoiceBankId);
		const uint32 H2 = GetTypeHash(LineId);
		FRandomStream Rng(static_cast<int32>(H1 ^ (H2 << 1)) | 1);
		const int32 Syllables = 2 + static_cast<int32>(H2 % 3u);
		const float BaseF0 = 105.f + static_cast<float>(H1 % 70u);
		const float Duration = 0.16f * static_cast<float>(Syllables) + 0.12f;
		const int32 Num = FMath::Max(1, FMath::RoundToInt(Duration * ProcSampleRate));
		TArray<float> Buf;
		Buf.SetNumZeroed(Num);
		float SyllableStart = 0.03f;
		const float WhisperAlpha = 1.f - FMath::Exp(-2.f * ProcPi * 900.f / ProcSampleRate);
		float WhisperLp = 0.f;
		for (int32 Syllable = 0; Syllable < Syllables; ++Syllable)
		{
			const float SyllDuration = Rng.FRandRange(0.11f, 0.19f) + 0.06f;
			const float F0 = BaseF0 * Rng.FRandRange(0.9f, 1.15f);
			const float Formant1 = Rng.FRandRange(350.f, 800.f);
			const float Formant2 = Rng.FRandRange(1000.f, 2300.f);
			const int32 Start = FMath::RoundToInt(SyllableStart * ProcSampleRate);
			const int32 End = FMath::Min(Num, FMath::RoundToInt((SyllableStart + SyllDuration) * ProcSampleRate));
			for (int32 i = FMath::Max(0, Start); i < End; ++i)
			{
				const float T = static_cast<float>(i - Start) / ProcSampleRate;
				const float Env = FMath::Min(1.f, T / 0.012f) * FMath::Min(1.f, (SyllDuration - T) / 0.03f);
				float Sig;
				if (bWhisper)
				{
					const float Noise = Rng.FRandRange(-1.f, 1.f);
					WhisperLp += WhisperAlpha * (Noise - WhisperLp);
					Sig = 0.55f * WhisperLp * Env;
				}
				else
				{
					Sig = Env * (0.35f * FMath::Sin(2.f * ProcPi * F0 * T)
						+ 0.30f * FMath::Sin(2.f * ProcPi * Formant1 * T)
						+ 0.20f * FMath::Sin(2.f * ProcPi * Formant2 * T)
						+ 0.10f * FMath::Sin(4.f * ProcPi * F0 * T));
				}
				Buf[i] += Sig;
			}
			SyllableStart += SyllDuration + Rng.FRandRange(0.015f, 0.05f);
			if (SyllableStart >= Duration - 0.05f)
			{
				break;
			}
		}
		TArray<int16> Out;
		FinishPcm(Buf, bWhisper ? 0.24f : 0.38f, Out);
		return Out;
	}

	/** A deep blast with a downward pitch sweep and a low rumble tail. */
	TArray<int16> MakeBoomPcm(int32 Seed)
	{
		const int32 Num = FMath::RoundToInt(1.8f * ProcSampleRate);
		TArray<float> Buf;
		Buf.SetNumZeroed(Num);
		FRandomStream Rng(Seed != 0 ? Seed : 1);
		const float Alpha = 1.f - FMath::Exp(-2.f * ProcPi * 130.f / ProcSampleRate);
		const float SubAlpha = 1.f - FMath::Exp(-2.f * ProcPi * 55.f / ProcSampleRate);
		float Lp = 0.f;
		float Sub = 0.f;
		float Phase = 0.f;
		for (int32 i = 0; i < Num; ++i)
		{
			const float T = static_cast<float>(i) / ProcSampleRate;
			const float Noise = Rng.FRandRange(-1.f, 1.f);
			Lp += Alpha * (Noise - Lp);
			Sub += SubAlpha * (Lp - Sub);
			const float Freq = 38.f + 55.f * FMath::Exp(-T / 0.18f);
			Phase += 2.f * ProcPi * Freq / ProcSampleRate;
			const float Env = FMath::Exp(-T / 0.48f) * FMath::Min(1.f, T / 0.004f);
			Buf[i] = Env * (0.72f * Sub + 0.55f * FMath::Sin(Phase) * FMath::Exp(-T / 0.35f)
				+ 0.35f * Noise * FMath::Exp(-T / 0.012f));
		}
		TArray<int16> Out;
		FinishPcm(Buf, 0.80f, Out);
		return Out;
	}

	/** A door leaf slammed open: low thump, wood/leaf knock and a short creak wash. */
	TArray<int16> MakeDoorPcm(int32 Seed)
	{
		const int32 Num = FMath::RoundToInt(0.50f * ProcSampleRate);
		TArray<float> Buf;
		Buf.SetNumZeroed(Num);
		FRandomStream Rng(Seed != 0 ? Seed : 1);
		const float Alpha = 1.f - FMath::Exp(-2.f * ProcPi * 450.f / ProcSampleRate);
		float Lp = 0.f;
		for (int32 i = 0; i < Num; ++i)
		{
			const float T = static_cast<float>(i) / ProcSampleRate;
			const float Noise = Rng.FRandRange(-1.f, 1.f);
			Lp += Alpha * (Noise - Lp);
			const float Thump = 0.55f * FMath::Sin(2.f * ProcPi * 82.f * T) * FMath::Exp(-T / 0.09f);
			const float Knock = 0.35f * FMath::Sin(2.f * ProcPi * 310.f * T) * FMath::Exp(-T / 0.045f);
			const float Creak = 0.22f * FMath::Sin(2.f * ProcPi * (600.f + 220.f * FMath::Sin(2.f * ProcPi * 7.f * T)) * T) * FMath::Exp(-T / 0.16f);
			const float Hit = 0.25f * Lp * FMath::Exp(-T / 0.03f) + 0.22f * Noise * FMath::Exp(-T / 0.006f);
			Buf[i] = FMath::Min(1.f, T / 0.002f) * (Thump + Knock + Creak + Hit);
		}
		TArray<int16> Out;
		FinishPcm(Buf, 0.62f, Out);
		return Out;
	}

	/** A dull body or metal impact thud. */
	TArray<int16> MakeThudPcm(int32 Seed)
	{
		const int32 Num = FMath::RoundToInt(0.24f * ProcSampleRate);
		TArray<float> Buf;
		Buf.SetNumZeroed(Num);
		FRandomStream Rng(Seed != 0 ? Seed : 1);
		const float Alpha = 1.f - FMath::Exp(-2.f * ProcPi * 300.f / ProcSampleRate);
		float Lp = 0.f;
		for (int32 i = 0; i < Num; ++i)
		{
			const float T = static_cast<float>(i) / ProcSampleRate;
			const float Noise = Rng.FRandRange(-1.f, 1.f);
			Lp += Alpha * (Noise - Lp);
			const float Thump = 0.65f * FMath::Sin(2.f * ProcPi * 72.f * T) * FMath::Exp(-T / 0.06f);
			const float Body = 0.35f * Lp * FMath::Exp(-T / 0.03f) + 0.20f * Noise * FMath::Exp(-T / 0.005f);
			Buf[i] = FMath::Min(1.f, T / 0.002f) * (Thump + Body);
		}
		TArray<int16> Out;
		FinishPcm(Buf, 0.52f, Out);
		return Out;
	}

	/** A glass bottle hit: a handful of short high partials. */
	TArray<int16> MakeClinkPcm(int32 Seed)
	{
		const int32 Num = FMath::RoundToInt(0.42f * ProcSampleRate);
		TArray<float> Buf;
		Buf.SetNumZeroed(Num);
		FRandomStream Rng(Seed != 0 ? Seed : 1);
		const float P1 = Rng.FRandRange(1700.f, 2200.f);
		const float P2 = Rng.FRandRange(2500.f, 3300.f);
		const float P3 = Rng.FRandRange(3600.f, 4400.f);
		for (int32 i = 0; i < Num; ++i)
		{
			const float T = static_cast<float>(i) / ProcSampleRate;
			const float Hit = 0.25f * Rng.FRandRange(-1.f, 1.f) * FMath::Exp(-T / 0.004f);
			Buf[i] = Hit + 0.45f * FMath::Sin(2.f * ProcPi * P1 * T) * FMath::Exp(-T / 0.07f)
				+ 0.30f * FMath::Sin(2.f * ProcPi * P2 * T) * FMath::Exp(-T / 0.05f)
				+ 0.18f * FMath::Sin(2.f * ProcPi * P3 * T) * FMath::Exp(-T / 0.035f);
		}
		TArray<int16> Out;
		FinishPcm(Buf, 0.38f, Out);
		return Out;
	}
}
#endif

bool UAcousticsJoinSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
#if MA_WITH_ACOUSTICS
	const UWorld* World = Cast<UWorld>(Outer);
	// Every running game world except the menu (StreetAcoustics itself never builds on the menu).
	return Super::ShouldCreateSubsystem(Outer) && World && World->IsGameWorld() && !World->GetName().Contains(TEXT("Menu"));
#else
	return false;
#endif
}

TStatId UAcousticsJoinSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UAcousticsJoinSubsystem, STATGROUP_Tickables);
}

UAudioComponent* UAcousticsJoinSubsystem::PlaySpatialSound(USoundBase* Sound, const FVector& Location, float Volume,
	float Pitch, float InnerRadiusCm, float FalloffCm)
{
#if MA_WITH_ACOUSTICS
	if (UStreetAcousticsSubsystem* Acoustics = GetWorld() ? GetWorld()->GetSubsystem<UStreetAcousticsSubsystem>() : nullptr)
	{
		return Acoustics->PlaySpatialSound(Sound, Location, Volume, Pitch, InnerRadiusCm, FalloffCm);
	}
#endif
	return nullptr;
}

UAudioComponent* UAcousticsJoinSubsystem::PlaySpatialSoundAttached(USoundBase* Sound, USceneComponent* AttachTo, float Volume,
	float Pitch, float InnerRadiusCm, float FalloffCm)
{
#if MA_WITH_ACOUSTICS
	if (UStreetAcousticsSubsystem* Acoustics = GetWorld() ? GetWorld()->GetSubsystem<UStreetAcousticsSubsystem>() : nullptr)
	{
		return Acoustics->PlaySpatialSoundAttached(Sound, AttachTo, Volume, Pitch, InnerRadiusCm, FalloffCm);
	}
#endif
	return nullptr;
}

#if MA_WITH_ACOUSTICS
UAudioComponent* UAcousticsJoinSubsystem::PlayProcedural(const TArray<int16>& Pcm, const FVector& Location, float Volume,
	float Pitch, float InnerRadiusCm, float FalloffCm)
{
	if (Pcm.Num() <= 0 || !GetWorld())
	{
		return nullptr;
	}
	UStreetAcousticsSubsystem* Acoustics = GetWorld()->GetSubsystem<UStreetAcousticsSubsystem>();
	if (!Acoustics)
	{
		return nullptr;
	}
	USoundWaveProcedural* Wave = NewObject<USoundWaveProcedural>(this);
	Wave->SetSampleRate(ProcSampleRate);
	Wave->NumChannels = 1;
	Wave->Duration = static_cast<float>(Pcm.Num()) / static_cast<float>(ProcSampleRate);
	Wave->SoundGroup = SOUNDGROUP_Effects;
	Wave->bLooping = false;
	Wave->QueueAudio(reinterpret_cast<const uint8*>(Pcm.GetData()), Pcm.Num() * static_cast<int32>(sizeof(int16)));
	GeneratedWaves.Add(Wave);
	if (GeneratedWaves.Num() > 128)
	{
		GeneratedWaves.RemoveAt(0, GeneratedWaves.Num() - 96, EAllowShrinking::No);
	}
	++GeneratedCount;
	return Acoustics->PlaySpatialSound(Wave, Location, Volume, Pitch, InnerRadiusCm, FalloffCm);
}

bool UAcousticsJoinSubsystem::HasFootstepBank(uint8 Set)
{
	if (const bool* Found = FootstepBankPresent.Find(Set))
	{
		return *Found;
	}
	// The same keys UMAFootstepSubsystem resolves: /Game/Audio/Steps/SW_step_<key>_<1..8>.
	static const TCHAR* Keys[7][2] = {
		{ TEXT("asphalt"), nullptr }, { TEXT("concrete"), nullptr }, { TEXT("wood"), nullptr },
		{ TEXT("metal"), nullptr }, { TEXT("grass"), TEXT("gravel") }, { TEXT("glass"), TEXT("gravel") },
		{ TEXT("puddle"), TEXT("slap") }
	};
	bool bFound = false;
	const int32 Index = Set < 7 ? static_cast<int32>(Set) : 1;
	for (int32 k = 0; k < 2 && !bFound; ++k)
	{
		const TCHAR* Key = Keys[Index][k];
		if (!Key)
		{
			continue;
		}
		for (int32 N = 1; N <= 8 && !bFound; ++N)
		{
			const FString Path = FString::Printf(TEXT("/Game/Audio/Steps/SW_step_%s_%d.SW_step_%s_%d"), Key, N, Key, N);
			if (LoadObject<USoundBase>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet))
			{
				bFound = true;
			}
		}
	}
	FootstepBankPresent.Add(Set, bFound);
	return bFound;
}

bool UAcousticsJoinSubsystem::HasVoiceBanks()
{
	if (VoiceBankState != 0)
	{
		return VoiceBankState > 0;
	}
	FAssetRegistryModule& Module = FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry"));
	IAssetRegistry& Registry = Module.Get();
	TArray<FAssetData> Assets;
	Registry.GetAssetsByPath(FName(TEXT("/Game/Authored/Audio/Voices")), Assets, true);
	if (Assets.Num() == 0)
	{
		Registry.GetAssetsByPath(FName(TEXT("/Game/Audio/Voices")), Assets, true);
	}
	VoiceBankState = Assets.Num() > 0 ? 1 : -1;
	return VoiceBankState > 0;
}

void UAcousticsJoinSubsystem::ScanVoices()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	for (int32 i = VoiceBindings.Num() - 1; i >= 0; --i)
	{
		if (!VoiceBindings[i].Component.IsValid())
		{
			VoiceBindings.RemoveAtSwap(i);
		}
	}
	for (TObjectIterator<UMASurvivorStressComponent> It; It; ++It)
	{
		UMASurvivorStressComponent* Comp = *It;
		if (!IsValid(Comp) || Comp->GetWorld() != World)
		{
			continue;
		}
		if (VoiceBindings.ContainsByPredicate([Comp](const FVoiceBinding& B) { return B.Component.Get() == Comp; }))
		{
			continue;
		}
		TWeakObjectPtr<UMASurvivorStressComponent> WeakComp(Comp);
		FDelegateHandle Handle = Comp->OnVoiceLineRequested.AddWeakLambda(this,
			[this, WeakComp](FName VoiceBankId, FName LineId, EMAPersonaDefence, const FText&)
			{
				if (UMASurvivorStressComponent* Stress = WeakComp.Get(); Stress && GetWorld() && Stress->GetWorld() == GetWorld())
				{
					PlayVoiceFallback(Stress, VoiceBankId, LineId);
				}
			});
		VoiceBindings.Add({ WeakComp, Handle });
	}
}

void UAcousticsJoinSubsystem::PlayVoiceFallback(UMASurvivorStressComponent* Stress, FName VoiceBankId, FName LineId)
{
	UWorld* World = GetWorld();
	AActor* Owner = Stress ? Stress->GetOwner() : nullptr;
	if (!World || !Owner || GFallbackFoley == 0 || HasVoiceBanks())
	{
		return;
	}
	const double Now = World->GetTimeSeconds();
	if (const double* Next = NextVoiceTime.Find(Stress); Next && Now < *Next)
	{
		return;
	}
	NextVoiceTime.Add(Stress, Now + 0.65);
	const ACharacter* Character = Cast<ACharacter>(Owner);
	const bool bWhisper = Character && Character->bIsCrouched;
	const uint32 BankHash = GetTypeHash(VoiceBankId);
	const float Pitch = 0.96f + 0.08f * static_cast<float>(BankHash % 9u) / 8.f;
	const FVector At = Owner->GetActorLocation() + FVector(0.f, 0.f, bWhisper ? 65.f : 120.f);
	const TArray<int16> Pcm = MakeVoicePcm(VoiceBankId, LineId, bWhisper);
	PlayProcedural(Pcm, At, bWhisper ? 0.28f : 0.55f, Pitch, 80.f, bWhisper ? 900.f : 2800.f);
}

void UAcousticsJoinSubsystem::SyncAcousticOpenings()
{
	UWorld* World = GetWorld();
	UMAAcousticSubsystem* Bus = World ? World->GetSubsystem<UMAAcousticSubsystem>() : nullptr;
	if (!World || !Bus)
	{
		return;
	}
	// Forget sounds through actors that have gone (streamed-out or destroyed doors/windows).
	for (int32 i = AcousticOpenings.Num() - 1; i >= 0; --i)
	{
		if (!AcousticOpenings[i].Actor.IsValid())
		{
			Bus->UnregisterOpening(AcousticOpenings[i].Handle);
			AcousticOpenings.RemoveAtSwap(i);
		}
	}
	auto Sync = [this, Bus](AActor* Actor, bool bOpen, const FVector& Location)
	{
		const int32 Index = AcousticOpenings.IndexOfByPredicate([Actor](const FAcousticOpening& O) { return O.Actor.Get() == Actor; });
		if (!bOpen)
		{
			if (Index != INDEX_NONE)
			{
				Bus->UnregisterOpening(AcousticOpenings[Index].Handle);
				AcousticOpenings.RemoveAtSwap(Index);
			}
			return;
		}
		if (Index == INDEX_NONE)
		{
			FAcousticOpening& Entry = AcousticOpenings.AddDefaulted_GetRef();
			Entry.Actor = Actor;
			Entry.Handle = Bus->RegisterOpening(Location, 120.f);
		}
	};
	for (TActorIterator<AMADoorActor> It(World); It; ++It)
	{
		AMADoorActor* Door = *It;
		const FVector Centre = Door->GetActorTransform().TransformPosition(FVector(Door->DoorWidth * 0.5f, 0.f, Door->DoorHeight * 0.5f));
		Sync(Door, !Door->IsClosed(), Centre);
	}
	for (TActorIterator<AMABreakableWindowActor> It(World); It; ++It)
	{
		AMABreakableWindowActor* Window = *It;
		Sync(Window, Window->IsShattered(), Window->GetActorLocation());
	}
}

void UAcousticsJoinSubsystem::ClearAcousticOpenings()
{
	UWorld* World = GetWorld();
	UMAAcousticSubsystem* Bus = World ? World->GetSubsystem<UMAAcousticSubsystem>() : nullptr;
	if (Bus)
	{
		for (const FAcousticOpening& Entry : AcousticOpenings)
		{
			Bus->UnregisterOpening(Entry.Handle);
		}
	}
	AcousticOpenings.Empty();
	NextOpeningScan = 0.0;
}
#endif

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
	// Fallback spatial footsteps while the surface banks are not imported (they play through the same acoustics).
	FootstepHandle = UMAFootstepComponent::OnAnyFootstepNoise.AddWeakLambda(this, [this](const AActor* Source, const FMAFootstepEvent& Step)
	{
		UWorld* MyWorld = GetWorld();
		if (!MyWorld || GFallbackFoley == 0 || (Source && Source->GetWorld() != MyWorld) || HasFootstepBank(static_cast<uint8>(Step.Set)))
		{
			return;
		}
		float Volume = Step.Gait == EMAFootstepGait::Sprint ? 0.85f : (Step.Gait == EMAFootstepGait::Walk ? 0.55f : 0.28f);
		if (Step.bLanding)
		{
			Volume *= 1.15f;
		}
		uint32 H = GetTypeHash(FMath::RoundToInt(Step.Location.X));
		H = HashCombine(H, GetTypeHash(FMath::RoundToInt(Step.Location.Y)));
		H = HashCombine(H, GetTypeHash(FMath::RoundToInt(Step.Location.Z)));
		H = HashCombine(H, static_cast<uint32>(GFrameCounter));
		const float Pitch = 0.92f + 0.16f * static_cast<float>(H % 100u) / 100.f;
		const float Range = FMath::Clamp(Step.RadiusCm * 100.f * 1.5f, 400.f, 3200.f);
		const TArray<int16> Pcm = MakeFootstepPcm(Step.Set, static_cast<int32>(H), Step.bLanding);
		PlayProcedural(Pcm, Step.Location, Volume, Pitch, 60.f, Range);
	});
	// Non-gun cues that have no imported asset yet: doors, impacts, bottles and blasts on the world acoustic bus.
	if (UMAAcousticSubsystem* Bus = World.GetSubsystem<UMAAcousticSubsystem>())
	{
		const UMAExplosionHelper* Explosion = World.GetSubsystem<UMAExplosionHelper>();
		const bool bHasBoomAsset = Explosion && !Explosion->BoomSound.IsNull();
		BusHandle = Bus->OnBatch.AddWeakLambda(this, [this, bHasBoomAsset](const FMAAcousticEvent* Events, int32 Num)
		{
			UWorld* MyWorld = GetWorld();
			if (!MyWorld || GFallbackFoley == 0 || !Events || Num <= 0)
			{
				return;
			}
			UStreetAcousticsSubsystem* Acoustics = MyWorld->GetSubsystem<UStreetAcousticsSubsystem>();
			for (int32 i = 0; i < Num; ++i)
			{
				const FMAAcousticEvent& Event = Events[i];
				float Volume = 0.f;
				float Inner = 150.f;
				float Falloff = 4000.f;
				uint32 H = HashCombine(GetTypeHash(static_cast<uint32>(Event.Kind)), static_cast<uint32>(GFrameCounter));
				H = HashCombine(H, static_cast<uint32>(i));
				const float Pitch = 0.94f + 0.12f * static_cast<float>(H % 100u) / 100.f;
				TArray<int16> Pcm;
				switch (Event.Kind)
				{
				case EMAAcousticKind::Explosion:
				{
					if (bHasBoomAsset || (Acoustics && Acoustics->IsSoundPlayingNear(Event.Origin, 300.f)))
					{
						continue;
					}
					Pcm = MakeBoomPcm(static_cast<int32>(H));
					Volume = FMath::Clamp(0.75f * Event.PeakEnergy, 0.4f, 1.2f);
					Inner = 500.f;
					Falloff = FMath::Clamp(Event.MaxRadiusMeters * 100.f, 2000.f, 18000.f);
					break;
				}
				case EMAAcousticKind::DoorBarge:
				{
					if (Acoustics && Acoustics->IsSoundPlayingNear(Event.Origin, 120.f))
					{
						continue;
					}
					Pcm = MakeDoorPcm(static_cast<int32>(H));
					Volume = FMath::Clamp(0.55f * Event.PeakEnergy, 0.25f, 0.9f);
					Falloff = FMath::Clamp(Event.MaxRadiusMeters * 100.f, 800.f, 5000.f);
					break;
				}
				case EMAAcousticKind::MeleeHit:
				{
					if (Acoustics && Acoustics->IsSoundPlayingNear(Event.Origin, 80.f))
					{
						continue;
					}
					Pcm = MakeThudPcm(static_cast<int32>(H));
					Volume = FMath::Clamp(0.5f * Event.PeakEnergy, 0.2f, 0.8f);
					Inner = 50.f;
					Falloff = FMath::Clamp(Event.MaxRadiusMeters * 100.f, 300.f, 2500.f);
					break;
				}
				case EMAAcousticKind::ThrownBottle:
				{
					if (Acoustics && Acoustics->IsSoundPlayingNear(Event.Origin, 150.f))
					{
						continue;
					}
					Pcm = MakeClinkPcm(static_cast<int32>(H));
					Volume = FMath::Clamp(0.45f * Event.PeakEnergy, 0.2f, 0.75f);
					Falloff = FMath::Clamp(Event.MaxRadiusMeters * 100.f, 500.f, 4000.f);
					break;
				}
				default:
					continue; // guns and glass already have their own component sounds; footsteps come from the walkers
				}
				if (!Pcm.IsEmpty())
				{
					PlayProcedural(Pcm, Event.Origin, Volume, Pitch, Inner, Falloff);
				}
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
#if MA_WITH_ACOUSTICS
	if (UWorld* World = GetWorld())
	{
		const double Now = World->GetTimeSeconds();
		if (Now >= NextVoiceScan)
		{
			NextVoiceScan = Now + 0.75;
			ScanVoices();
		}
		if (Now >= NextOpeningScan)
		{
			NextOpeningScan = Now + 0.25;
			SyncAcousticOpenings();
		}
	}
#endif
}

void UAcousticsJoinSubsystem::Deinitialize()
{
#if MA_WITH_ACOUSTICS
	if (UGunSoundSubsystem* Gun = Sounds.Get(); Gun && SoundHandle.IsValid())
	{
		Gun->OnGunSound.Remove(SoundHandle);
	}
	if (FootstepHandle.IsValid())
	{
		UMAFootstepComponent::OnAnyFootstepNoise.Remove(FootstepHandle);
	}
	if (UWorld* World = GetWorld())
	{
		if (UMAAcousticSubsystem* Bus = World->GetSubsystem<UMAAcousticSubsystem>(); Bus && BusHandle.IsValid())
		{
			Bus->OnBatch.Remove(BusHandle);
		}
	}
	ClearAcousticOpenings();
	for (const FVoiceBinding& Binding : VoiceBindings)
	{
		if (UMASurvivorStressComponent* Stress = Binding.Component.Get(); Stress && Binding.Handle.IsValid())
		{
			Stress->OnVoiceLineRequested.Remove(Binding.Handle);
		}
	}
	UE_LOG(LogAcousticsJoin, Display, TEXT("ACOUSTICS join: %d gun sounds taken in, %d spatial foley cues played"), Adopted, GeneratedCount);
#endif
	SoundHandle.Reset();
	FootstepHandle.Reset();
	BusHandle.Reset();
	AcousticOpenings.Empty();
	NextOpeningScan = 0.0;
	VoiceBindings.Empty();
	NextVoiceTime.Empty();
	FootstepBankPresent.Empty();
	GeneratedWaves.Empty();
	Sounds.Reset();
	Super::Deinitialize();
}
