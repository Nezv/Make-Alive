#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "MASurvivorPersonaData.generated.h"

/**
 * P215 (SPECS 2.15): who a survivor was before, and the mind they carry now. One persona per authored voice
 * catalogue in tools/P197_Voices_WaveOne/voices (f1..f10, m1..m10), seeded into /Game/Authored/Data/Personas by
 * tools/P256_SurvivorBodies_WaveTwo/survivors/seed_personas.py, so lines and game read the same source.
 * Identified by role/label only: a survivor's own name comes from MANames (P270, SPECS 2.17), never
 * from this label, which is the voice catalogue's ("F1 ER nurse, early 30s"). Looked up through
 * MAData::FindSurvivorPersona; P216 rolls new ones from these.
 */
UENUM(BlueprintType)
enum class EMASurvivorSex : uint8
{
	Female,
	Male,
};

/** P215: coarse age band, read from the voice instruct's age phrase ("in her early thirties"); the label keeps the exact words. */
UENUM(BlueprintType)
enum class EMAPersonaAgeBand : uint8
{
	YoungAdult UMETA(DisplayName = "Young Adult (18-29)"),
	Adult UMETA(DisplayName = "Adult (30-44)"),
	MiddleAged UMETA(DisplayName = "Middle Aged (45-59)"),
	Senior UMETA(DisplayName = "Senior (60+)"),
};

/** P215: the primary Jungian archetype (the voices' full wording, colourings and all, stands in ArchetypeText). */
UENUM(BlueprintType)
enum class EMAPersonaArchetype : uint8
{
	Everyman,
	Caregiver,
	Sage,
	Creator,
	Hero,
	Ruler,
	Jester,
	Magician,
	Trickster,
	Lover,
	Outlaw,
	Innocent,
};

/** P215: the dominant defence mechanism (the voices' full wording stands in DefenceText). */
UENUM(BlueprintType)
enum class EMAPersonaDefence : uint8
{
	Denial,
	Projection,
	Regression,
	Suppression,
	Rationalisation,
	Intellectualisation,
	Identification,
	Compartmentalisation,
	Sublimation,
	Humour,
};

/** P215 (SPECS 2.15): one survivor persona: background (former job, home district, implied skills, what they lost) and psychological profile. */
UCLASS(BlueprintType)
class MAKEALIVE_API UMASurvivorPersonaData : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	/** The short catalogue key ("f1", "m10"): the registry key. The asset's own name is used when this is not set. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona")
	FName PersonaId;

	/** Role label from the voice catalogue, e.g. "F1 ER nurse, early 30s". A role label, never the person's name (that is MANames', P270). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona")
	FText Label;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona")
	EMASurvivorSex Sex = EMASurvivorSex::Female;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona")
	EMAPersonaAgeBand AgeBand = EMAPersonaAgeBand::Adult;

	// ---- Background (SPECS 2.15: who they were before) ----

	/** The job before, e.g. "Emergency-room nurse". */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Background")
	FText FormerJob;

	/** A city_layout district id ("northway", "charforge", ...): where home was. P216 weights stray rolls by it. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Background")
	FName HomeDistrict;

	/** What the former job taught them, in short phrases ("triage", "keeping people talking while she works"). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Background")
	TArray<FText> ImpliedSkills;

	/** What the end took from them (the job, the people, the ordered world it gave them). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Background")
	FText WhatTheyLost;

	/** The voice catalogue's background paragraph, verbatim (character.background in tools/P197_Voices_WaveOne/voices/*_lines.json). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Background")
	FText BackgroundText;

	// ---- Psychological profile (SPECS 2.15) ----

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Mind")
	EMAPersonaArchetype Archetype = EMAPersonaArchetype::Everyman;

	/** The voice catalogue's archetype wording, verbatim (e.g. "Everyman with Jester colouring (Jung); ..."). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Mind")
	FText ArchetypeText;

	/** Big Five neuroticism, 0 (unflappable) to 1 (perpetual alarm). Seeded from the catalogue's words (NeuroticismText). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Mind", meta = (ClampMin = "0", ClampMax = "1"))
	float Neuroticism = 0.2f;

	/** The voice catalogue's neuroticism wording, verbatim (e.g. "High-medium — anxious self-talk loops, ..."). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Mind")
	FText NeuroticismText;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Mind")
	EMAPersonaDefence DefenceMechanism = EMAPersonaDefence::Suppression;

	/** The voice catalogue's defence wording, verbatim (e.g. "Humour and rationalisation; ..."). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Mind")
	FText DefenceText;

	/** Id/ego/superego balance, 0 to 1 each and seeded to sum to 1; FreudText says why. P217 reads the tilt, not the exact split. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Mind", meta = (ClampMin = "0", ClampMax = "1"))
	float IdWeight = 0.2f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Mind", meta = (ClampMin = "0", ClampMax = "1"))
	float EgoWeight = 0.5f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Mind", meta = (ClampMin = "0", ClampMax = "1"))
	float SuperegoWeight = 0.3f;

	/** The voice catalogue's Freudian balance in words, verbatim (character.psychology.freud): what the weights above were read from. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Mind")
	FText FreudText;

	/** The autosuggestion they say under stress (the psyche lines of the catalogue are built on it). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Mind")
	FText Mantra;

	/** The fear underneath (character.psychology.shadow_wound). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Mind")
	FText ShadowWound;

	// ---- Voice and traits ----

	/** The voice bank this persona speaks with: the catalogue id in tools/P197_Voices_WaveOne/voices ("f1_clear_warm"); P218 renders and keys the banks by it. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Voice")
	FName VoiceBankId;

	/** P109 trait ids (MASurvivorData.h's table) that fit this background: P216's rolls lean on these. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Persona|Traits")
	TArray<FName> SuggestedTraitIds;

	/** True for a male persona (the preset side of a roll, UMASurvivorPresetData::bMale). */
	UFUNCTION(BlueprintCallable, BlueprintPure, Category = "MakeAlive|Persona")
	bool IsMale() const;

	virtual FPrimaryAssetId GetPrimaryAssetId() const override;
};
