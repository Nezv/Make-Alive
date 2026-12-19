#include "Game/VfxSettings.h"

#include "GroundWaterActor.h"
#include "HAL/IConsoleManager.h"
#include "Game/Options.h"

// P274: the VFX page's rows. Ranges are the variables' real ranges (UE 5.8 engine source checked 12-14);
// the defaults below are only fallbacks - CaptureDefaults records what the game actually runs today.

namespace
{
	const TArray<FVfxVar>& AllVars()
	{
		//                                  Name                          Label                                Group                Min     Max    Step   Scale Default Decimals Bool  StoredOnly
		// The brief's rows, in the brief's order. No shadow-resolution row: Speed.cpp warns the resolution
		// is not a knob to turn (at 1024 the moon leaks into the corridors).
		static const TArray<FVfxVar> Vars = {
			{ TEXT("Vfx.Shadows"),                     TEXT("Shadows (Low / Medium / High)"),   TEXT("Shadows"),             0.f,     2.f,   1.f,    1,    1.f,  0, false, false }, // level row: Speed.cpp's knobs (see ApplyOne)
			{ TEXT("Vfx.Effects"),                     TEXT("Effects quality"),                 TEXT("Effects"),             0.f,     2.f,   1.f,    1,    1.f,  0, false, false }, // level row: spawn rate + particle LOD bias
			{ TEXT("r.BloomQuality"),                  TEXT("Bloom"),                           TEXT("Post-process"),         0.f,     5.f,   1.f,    1,    5.f,  0, false, false }, // 0 = off (SceneView zeroes the intensity)
			{ TEXT("r.DefaultFeature.MotionBlur"),     TEXT("Motion blur"),                     TEXT("Post-process"),         0.f,     1.f,   1.f,    1,    0.f,  0, true,  false }, // shipped off (DefaultEngine.ini)
			{ TEXT("r.DepthOfFieldQuality"),           TEXT("Depth of field"),                  TEXT("Post-process"),         0.f,     4.f,   1.f,    1,    2.f,  0, false, false }, // 0 = off
			{ TEXT("r.FilmGrainIntensity"),            TEXT("Film grain"),                      TEXT("Post-process"),         0.f,     1.f,  0.05f,  100,    0.f,  2, false, true  }, // no CVar: camera post-process setting
			{ TEXT("r.LensFlareQuality"),              TEXT("Lens flares"),                     TEXT("Post-process"),         0.f,     2.f,   1.f,    1,    2.f,  0, false, false }, // 0 = off
			{ TEXT("r.VignetteIntensity"),             TEXT("Vignette"),                        TEXT("Post-process"),         0.f,     1.f,  0.05f,  100,    0.4f, 2, false, true  }, // no CVar: camera post-process setting
			{ TEXT("r.ViewDistanceScale"),             TEXT("View distance"),                   TEXT("Distance and detail"),  0.25f,   3.f,  0.05f,  100,    1.f,  2, false, false },
			{ TEXT("foliage.DensityScale"),            TEXT("Foliage density"),                 TEXT("Distance and detail"),  0.f,     1.f,  0.05f,  100,    1.f,  2, false, false }, // engine clamps to 0..1 itself
			{ TEXT("Vfx.Texture"),                     TEXT("Texture quality"),                 TEXT("Distance and detail"),  0.f,     2.f,   1.f,    1,    1.f,  0, false, false }, // level row: streaming pool size (MB)
			{ TEXT("r.VolumetricFog"),                 TEXT("Volumetric fog"),                  TEXT("Fog"),                  0.f,     1.f,   1.f,    1,    1.f,  0, true,  false },
			{ TEXT("NightRain.DensityScale"),          TEXT("Rain particles (0-100%)"),         TEXT("Game"),                 0.f,     1.f,  0.01f,  100,    1.f,  2, false, true  }, // no hook: NightRain counts are compiled in
			{ TEXT("GroundWater.Dressed"),             TEXT("Ground water reflections"),        TEXT("Game"),                 0.f,     1.f,   1.f,    1,    1.f,  0, true,  false }, // SetDressed: the wet dressing, reflections included
			{ TEXT("MA.Gore"),                         TEXT("Blood and gore"),                  TEXT("Game"),                 0.f,     1.f,   1.f,    1,    1.f,  0, true,  false }, // Reduced needs a level hook in the gore system (report)
		};
		return Vars;
	}

	bool& bCapturedRef()
	{
		static bool bCaptured = false;
		return bCaptured;
	}
	TMap<FString, int32>& CapturedRef()
	{
		static TMap<FString, int32> Captured;
		return Captured;
	}

	IConsoleVariable* FindVar(const FVfxVar& Var)
	{
		return IConsoleManager::Get().FindConsoleVariable(Var.Name);
	}

	bool IsGroundWaterRow(const FVfxVar& Var)
	{
		return FCString::Strcmp(Var.Name, TEXT("GroundWater.Dressed")) == 0;
	}
	bool IsShadowsRow(const FVfxVar& Var) { return FCString::Strcmp(Var.Name, TEXT("Vfx.Shadows")) == 0; }
	bool IsEffectsRow(const FVfxVar& Var) { return FCString::Strcmp(Var.Name, TEXT("Vfx.Effects")) == 0; }
	bool IsTextureRow(const FVfxVar& Var) { return FCString::Strcmp(Var.Name, TEXT("Vfx.Texture")) == 0; }
	bool IsLevelRow(const FVfxVar& Var)
	{
		return IsShadowsRow(Var) || IsEffectsRow(Var) || IsTextureRow(Var);
	}

	float Quantised(const FVfxVar& Var, float Value)
	{
		float V = FMath::Clamp(Value, Var.Min, Var.Max);
		if (Var.bBool)
		{
			return V >= 0.5f ? 1.f : 0.f;
		}
		if (Var.Step > 0.f)
		{
			V = FMath::RoundToFloat(V / Var.Step) * Var.Step;
		}
		return FMath::Clamp(V, Var.Min, Var.Max);
	}

	void SetCVar(const TCHAR* Name, float Value)
	{
		if (IConsoleVariable* Found = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			Found->Set(*FString::SanitizeFloat(Value), ECVF_SetByCode);
		}
	}
	float GetCVar(const TCHAR* Name, float Fallback)
	{
		const IConsoleVariable* Found = IConsoleManager::Get().FindConsoleVariable(Name);
		return Found ? Found->GetFloat() : Fallback;
	}

	/** Sets the one variable (or the ground-water dressing). Stored-only rows store and stop. */
	void ApplyOne(const FVfxVar& Var, float Value, UWorld* World)
	{
		if (Var.bStoredOnly)
		{
			return;
		}
		const float V = Quantised(Var, Value);
		if (IsGroundWaterRow(Var))
		{
			if (AGroundWater* Water = AGroundWater::Find(World))
			{
				Water->SetDressed(V > 0.5f); // wet materials (their reflections) or the originals back
			}
			return;
		}
		if (IsShadowsRow(Var))
		{
			// Speed.cpp's knobs, so Medium is exactly today's 60 FPS moon shadows. Virtual shadows stay
			// off here: the VIDEO page's Lighting row owns those (CLAUDE.md: coarse pages hang the GPU).
			const int32 Level = FMath::Clamp(FMath::RoundToInt(V), 0, 2);
			const int32 Cascades[3] = { 1, 2, 4 };
			const float DistanceScale[3] = { 0.35f, 0.5f, 1.f };
			const float RadiusThreshold[3] = { 0.08f, 0.04f, 0.02f };
			const int32 Caching[3] = { 0, 1, 1 };
			SetCVar(TEXT("r.Shadow.CSM.MaxCascades"), static_cast<float>(Cascades[Level]));
			SetCVar(TEXT("r.Shadow.DistanceScale"), DistanceScale[Level]);
			SetCVar(TEXT("r.Shadow.RadiusThreshold"), RadiusThreshold[Level]);
			SetCVar(TEXT("r.Shadow.CSMCaching"), static_cast<float>(Caching[Level]));
			return;
		}
		if (IsEffectsRow(Var))
		{
			const int32 Level = FMath::Clamp(FMath::RoundToInt(V), 0, 2);
			const float SpawnRate[3] = { 0.5f, 1.f, 1.5f };
			const int32 ParticleLodBias[3] = { 1, 0, -1 };
			SetCVar(TEXT("r.EmitterSpawnRateScale"), SpawnRate[Level]);
			SetCVar(TEXT("r.ParticleLODBias"), static_cast<float>(ParticleLodBias[Level]));
			return;
		}
		if (IsTextureRow(Var))
		{
			const int32 Level = FMath::Clamp(FMath::RoundToInt(V), 0, 2);
			// Capped at 1400 MB on High to avoid VRAM thrashing on 6 GB laptop GPUs alongside G-Buffer/Mutable/hair.
			const int32 PoolMb[3] = { 400, 1000, 1400 };
			SetCVar(TEXT("r.Streaming.PoolSize"), static_cast<float>(PoolMb[Level]));
			return;
		}
		if (IConsoleVariable* Found = FindVar(Var))
		{
			Found->Set(*FString::SanitizeFloat(V), ECVF_SetByCode);
		}
	}

	/** A level row's live level, read from the CVar its level drives (for the row before it was ever saved). */
	float LiveLevelOf(const FVfxVar& Var)
	{
		if (IsShadowsRow(Var))
		{
			const float Cascades = GetCVar(TEXT("r.Shadow.CSM.MaxCascades"), 2.f);
			return Cascades <= 1.5f ? 0.f : Cascades <= 2.5f ? 1.f : 2.f; // Speed.cpp: 2 (Medium)
		}
		if (IsEffectsRow(Var))
		{
			const float Spawn = GetCVar(TEXT("r.EmitterSpawnRateScale"), 1.f);
			return Spawn < 0.75f ? 0.f : Spawn < 1.25f ? 1.f : 2.f;
		}
		if (IsTextureRow(Var))
		{
			const float Pool = GetCVar(TEXT("r.Streaming.PoolSize"), 0.f);
			if (Pool <= 0.f)
			{
				return 1.f; // unset/auto: today's pool, Medium
			}
			return Pool < 700.f ? 0.f : Pool < 1500.f ? 1.f : 2.f;
		}
		return Var.Default;
	}

	/** One row's value in a preset (before quantising and scaling). Medium is the shipped defaults. */
	float PresetValueOf(const FVfxVar& Var, int32 Level)
	{
		if (Level == 1)
		{
			return MAVfxSettings::DefaultValue(Var);
		}
		const bool bLow = Level == 0;
		if (IsShadowsRow(Var) || IsEffectsRow(Var) || IsTextureRow(Var))
		{
			return bLow ? 0.f : 2.f;
		}
		if (FCString::Strcmp(Var.Name, TEXT("r.BloomQuality")) == 0)
		{
			return bLow ? 0.f : 5.f;
		}
		if (FCString::Strcmp(Var.Name, TEXT("r.DefaultFeature.MotionBlur")) == 0)
		{
			return bLow ? 0.f : 1.f; // High turns it on; Medium (shipped) keeps it off
		}
		if (FCString::Strcmp(Var.Name, TEXT("r.DepthOfFieldQuality")) == 0)
		{
			return bLow ? 0.f : 2.f;
		}
		if (FCString::Strcmp(Var.Name, TEXT("r.FilmGrainIntensity")) == 0)
		{
			return bLow ? 0.f : 0.5f;
		}
		if (FCString::Strcmp(Var.Name, TEXT("r.LensFlareQuality")) == 0)
		{
			return bLow ? 0.f : 2.f;
		}
		if (FCString::Strcmp(Var.Name, TEXT("r.ViewDistanceScale")) == 0)
		{
			return bLow ? 0.6f : 1.5f;
		}
		return bLow ? Var.Min : Var.Max;
	}
}

const TArray<FVfxVar>& MAVfxSettings::Vars()
{
	return AllVars();
}

void MAVfxSettings::CaptureDefaults()
{
	if (bCapturedRef())
	{
		return;
	}
	bCapturedRef() = true;
	for (const FVfxVar& Var : AllVars())
	{
		if (Var.bStoredOnly || IsGroundWaterRow(Var) || IsLevelRow(Var))
		{
			continue;
		}
		if (const IConsoleVariable* Found = FindVar(Var))
		{
			CapturedRef().Add(Var.Name, FMath::RoundToInt(Found->GetFloat() * Var.Scale));
		}
	}
}

float MAVfxSettings::DefaultValue(const FVfxVar& Var)
{
	if (const int32* Captured = CapturedRef().Find(Var.Name))
	{
		return FMath::Clamp(static_cast<float>(*Captured) / static_cast<float>(Var.Scale), Var.Min, Var.Max);
	}
	return Var.Default;
}

int32 MAVfxSettings::DefaultScaled(const FVfxVar& Var)
{
	return FMath::RoundToInt(DefaultValue(Var) * Var.Scale);
}

bool MAVfxSettings::IsSaved(const UMAOptionsSubsystem* Options, const FVfxVar& Var)
{
	return Options && Options->SavedValue(Var.Name) != nullptr;
}

float MAVfxSettings::EffectiveValue(const UMAOptionsSubsystem* Options, const FVfxVar& Var)
{
	if (const int32* Saved = Options ? Options->SavedValue(Var.Name) : nullptr)
	{
		return FMath::Clamp(static_cast<float>(*Saved) / static_cast<float>(Var.Scale), Var.Min, Var.Max);
	}
	if (IsLevelRow(Var))
	{
		return LiveLevelOf(Var);
	}
	if (!Var.bStoredOnly && !IsGroundWaterRow(Var))
	{
		if (const IConsoleVariable* Found = FindVar(Var))
		{
			return FMath::Clamp(Found->GetFloat(), Var.Min, Var.Max);
		}
	}
	return DefaultValue(Var);
}

void MAVfxSettings::SetValue(UMAOptionsSubsystem* Options, const FVfxVar& Var, float Value, bool bSave, UWorld* World)
{
	if (!Options)
	{
		return;
	}
	const float V = Quantised(Var, Value);
	const int32 Scaled = FMath::RoundToInt(V * Var.Scale);
	if (bSave)
	{
		Options->Keep(Var.Name, Scaled);
	}
	else
	{
		Options->Stage(Var.Name, Scaled); // a slider drag: written when the drag ends (SaveNow)
	}
	MarkCustom(Options, bSave); // touching a row turns the preset Custom
	ApplyOne(Var, V, World);
}

void MAVfxSettings::ApplySaved(UMAOptionsSubsystem* Options, UWorld* World)
{
	if (!Options)
	{
		return;
	}
	CaptureDefaults();
	for (const FVfxVar& Var : AllVars())
	{
		if (const int32* Saved = Options->SavedValue(Var.Name))
		{
			ApplyOne(Var, static_cast<float>(*Saved) / static_cast<float>(Var.Scale), World);
		}
	}
}

void MAVfxSettings::ResetRow(UMAOptionsSubsystem* Options, const FVfxVar& Var, UWorld* World)
{
	if (Options)
	{
		Options->Forget(Var.Name);
		MarkCustom(Options, true);
	}
	ApplyOne(Var, DefaultValue(Var), World);
}

void MAVfxSettings::ResetPage(UMAOptionsSubsystem* Options, UWorld* World)
{
	if (!Options)
	{
		return;
	}
	for (const FVfxVar& Var : AllVars())
	{
		Options->Forget(Var.Name);
	}
	Options->Forget(TEXT("VfxPreset")); // no saved rows left: the preset reads Medium (shipped) again
	for (const FVfxVar& Var : AllVars())
	{
		ApplyOne(Var, DefaultValue(Var), World);
	}
}

void MAVfxSettings::AddCapturedDefaults(TMap<FString, int32>& Into)
{
	CaptureDefaults();
	for (const FVfxVar& Var : AllVars())
	{
		if (!Var.bStoredOnly)
		{
			Into.Add(Var.Name, DefaultScaled(Var));
		}
	}
	Into.Add(TEXT("VfxPreset"), 1);
}

int32 MAVfxSettings::PresetIndex(const UMAOptionsSubsystem* Options)
{
	if (!Options)
	{
		return 1;
	}
	if (const int32* Preset = Options->SavedValue(TEXT("VfxPreset")))
	{
		return FMath::Clamp(*Preset, 0, 3);
	}
	for (const FVfxVar& Var : AllVars())
	{
		if (Options->SavedValue(Var.Name))
		{
			return 3; // a row was touched before presets existed: Custom
		}
	}
	return 1; // nothing saved: the shipped look, which is Medium
}

void MAVfxSettings::ApplyPreset(UMAOptionsSubsystem* Options, int32 Level, UWorld* World)
{
	if (!Options)
	{
		return;
	}
	const int32 Clamped = FMath::Clamp(Level, 0, 2);
	for (const FVfxVar& Var : AllVars())
	{
		const float V = Quantised(Var, PresetValueOf(Var, Clamped));
		Options->Keep(Var.Name, FMath::RoundToInt(V * Var.Scale));
		ApplyOne(Var, V, World);
	}
	Options->Keep(TEXT("VfxPreset"), Clamped);
}

void MAVfxSettings::MarkCustom(UMAOptionsSubsystem* Options, bool bSave)
{
	if (!Options)
	{
		return;
	}
	if (bSave)
	{
		Options->Keep(TEXT("VfxPreset"), 3);
	}
	else
	{
		Options->Stage(TEXT("VfxPreset"), 3);
	}
}

bool MAVfxSettings::IsChoiceRow(const FVfxVar& Var)
{
	return IsLevelRow(Var);
}

FString MAVfxSettings::ChoiceText(const FVfxVar& Var, float Value)
{
	static const TCHAR* Names[3] = { TEXT("Low"), TEXT("Medium"), TEXT("High") };
	const int32 Level = FMath::Clamp(FMath::RoundToInt(Value), 0, 2);
	return IsChoiceRow(Var) ? FString(Names[Level]) : FString();
}
