#pragma once

#include "CoreMinimal.h"

class UMAOptionsSubsystem;
class UWorld;

/** P274: one VFX variable on the options VFX page. Most rows are ONE engine or game variable, shown with
 *  its real name and set directly (a slider over Min..Max, quantised to Step; booleans are on/off). The
 *  save key is Name itself, so options.txt lines read like the console variable. Values are saved as
 *  integers: the real value times Scale (the options file only holds ints).
 *  Three rows are level choices instead (Vfx.Shadows, Vfx.Effects, Vfx.Texture: 0 Low, 1 Medium, 2 High),
 *  because their engine CVar groups have no single level variable; ApplyOne maps a level onto its group
 *  (the shadow knobs are Speed.cpp's, so Medium is exactly today's 60 FPS look). A Preset row
 *  (Low/Medium/High/Custom, save key VfxPreset) sets every row; touching a row turns it Custom.
 *  bStoredOnly rows have no console variable in UE 5.8 (film grain and vignette intensities are camera
 *  post-process settings; the rain plugin's drop counts are compiled in): the row stores the value and
 *  nothing reads it yet, which the report names. GroundWater.Dressed is not a CVar either: it drives
 *  AGroundWater::SetDressed (the wet dressing, reflections included). */
struct FVfxVar
{
	const TCHAR* Name;   // save key and console variable name (GroundWater.Dressed / stored-only rows: key only)
	const TCHAR* Label;  // what Nez reads
	const TCHAR* Group;  // heading on the page
	float Min, Max, Step;
	int32 Scale;
	float Default;       // fallback when no CVar could be captured; the captured value wins (see CaptureDefaults)
	int32 Decimals;
	bool bBool = false;
	bool bStoredOnly = false;
};

/** The VFX page's variables. Defaults are what the game runs today: Speed.cpp's 60 FPS values (TAA aside,
 *  which the VIDEO page owns) are Medium's shadow knobs, and CaptureDefaults records the running values
 *  before the first Apply, so a first start looks unchanged. */
namespace MAVfxSettings
{
	const TArray<FVfxVar>& Vars();

	/** Records every variable's live value (process-wide, once: console variables are global anyway). Called
	 *  from the options' CaptureDefaults, before the first Apply, when Speed.cpp's values are already on. */
	void CaptureDefaults();
	/** The value Reset goes back to: the captured one, else the table default. */
	float DefaultValue(const FVfxVar& Var);
	/** DefaultValue in save units (times Scale, rounded). */
	int32 DefaultScaled(const FVfxVar& Var);
	/** What the row shows: the saved choice, else the live CVar, else the default. */
	float EffectiveValue(const UMAOptionsSubsystem* Options, const FVfxVar& Var);
	bool IsSaved(const UMAOptionsSubsystem* Options, const FVfxVar& Var);

	/** Quantises to Step, stores it (Keep when bSave, Stage during a slider drag) and applies it at once. */
	void SetValue(UMAOptionsSubsystem* Options, const FVfxVar& Var, float Value, bool bSave, UWorld* World);
	/** Applies every saved row. Runs after the VIDEO Lighting block in the options' Apply, so a saved
	 *  r.Shadow.DistanceScale wins over that block's SM5/SM6 value; unsaved rows are left alone, so the
	 *  Lighting choice and Speed.cpp still stand until Nez touches the row. */
	void ApplySaved(UMAOptionsSubsystem* Options, UWorld* World);
	/** Forgets the row's saved choice and puts the CVar (or the ground-water dressing) back to its default. */
	void ResetRow(UMAOptionsSubsystem* Options, const FVfxVar& Var, UWorld* World);
	/** Every row back to its default, saved choices forgotten. */
	void ResetPage(UMAOptionsSubsystem* Options, UWorld* World);
	/** Adds each captured default to a save map (the options' ResetDefaults, so the reset page also resets
	 *  the running CVars in this session, not only at the next start). Stored-only rows are skipped. */
	void AddCapturedDefaults(TMap<FString, int32>& Into);

	// The Preset row (0 Low, 1 Medium, 2 High, 3 Custom; save key VfxPreset, never a table row).
	/** The preset the page shows: the saved one, else Custom when any row was touched, else Medium (shipped). */
	int32 PresetIndex(const UMAOptionsSubsystem* Options);
	/** Writes every row for the level (Medium = the captured defaults) plus VfxPreset, and applies them at once. */
	void ApplyPreset(UMAOptionsSubsystem* Options, int32 Level, UWorld* World);
	/** VfxPreset = Custom (3), through the same channel the row itself used (Keep, or Stage on a drag). */
	void MarkCustom(UMAOptionsSubsystem* Options, bool bSave);

	/** Level rows (Vfx.Shadows / Vfx.Effects / Vfx.Texture) show Low/Medium/High, not 0/1/2. */
	bool IsChoiceRow(const FVfxVar& Var);
	FString ChoiceText(const FVfxVar& Var, float Value);
}
