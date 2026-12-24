#include "Game/Speed.h"

#include "GroomComponent.h"
#include "HAL/IConsoleManager.h"
#include "Misc/DelayedAutoRegister.h"
#include "UObject/UObjectIterator.h"

namespace
{
	int32 Fast = 1;
	const FName InStreet(TEXT("MAStreetHair"));

	/** A setting, its fast value, and what it was before. Timings: work\gated\S114. */
	struct FKnob
	{
		const TCHAR* Name;
		const TCHAR* Value;
		FString Full;
	};
	FKnob Knobs[] = {
		{ TEXT("r.AntiAliasingMethod"), TEXT("2") },    // TAA, 1 ms where TSR took 5
		{ TEXT("r.HairStrands.Simulation"), TEXT("0") }, // flat hair does not sway
		{ TEXT("r.Shadow.CSM.MaxCascades"), TEXT("2") }, // the moon's shadows: two steps, out to 60 m
		{ TEXT("r.Shadow.DistanceScale"), TEXT("0.5") },
		{ TEXT("r.Shadow.RadiusThreshold"), TEXT("0.04") }, // tiny things cast none
		{ TEXT("r.Shadow.CSMCaching"), TEXT("1") },         // what stands still keeps its moon shadow
		// Volumetric fog budget (RTX 3050 6 GB): 16px grid is 4x cheaper than 8px.
		{ TEXT("r.VolumetricFog.GridPixelSize"), TEXT("16") },
		{ TEXT("r.VolumetricFog.GridSizeZ"), TEXT("64") },
		{ TEXT("r.VolumetricFog.TemporalReprojection"), TEXT("1") },
		// P360: repeated meshes behind buildings (last frame's depth) are not drawn.
		{ TEXT("r.InstanceCulling.OcclusionCull"), TEXT("1") },
		// P360: clouds and ambient occlusion sampled no finer than the picture shows.
		{ TEXT("r.VolumetricCloud.DistanceToSampleMaxCount"), TEXT("45") },
		{ TEXT("r.AmbientOcclusionMaxQuality"), TEXT("20") },
	};
	// Not the shadow resolution: at 1024 the moon leaks into the corridors.

	void Apply()
	{
		// Only the game: the editor's picture routines keep the full look.
		if (GIsEditor)
		{
			return;
		}
		for (FKnob& Knob : Knobs)
		{
			IConsoleVariable* Setting = IConsoleManager::Get().FindConsoleVariable(Knob.Name);
			if (!Setting)
			{
				continue;
			}
			if (Fast && Knob.Full.IsEmpty())
			{
				Knob.Full = Setting->GetString();
			}
			if (!Knob.Full.IsEmpty())
			{
				Setting->Set(Fast ? Knob.Value : *Knob.Full, ECVF_SetByCode);
			}
		}
		for (TObjectIterator<UGroomComponent> Hair; Hair; ++Hair)
		{
			if (Hair->ComponentHasTag(InStreet))
			{
				Hair->SetUseCards(Fast != 0);
			}
		}
	}

	FAutoConsoleVariableRef FastSetting(TEXT("MA.Fast"), Fast,
		TEXT("1: the 60 FPS settings (S114). 0: strand hair, full edge smoothing and moon shadows."),
		FConsoleVariableDelegate::CreateLambda([](IConsoleVariable*) { Apply(); }));

	FDelayedAutoRegisterHelper AtStart(EDelayedRegisterRunPhase::EndOfEngineInit, [] { Apply(); });
}

void Speed::StreetHair(UGroomComponent& Hair)
{
	Hair.ComponentTags.AddUnique(InStreet);
	Hair.SetUseCards(Fast != 0 && !GIsEditor);
}
