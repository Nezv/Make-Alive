#pragma once

#include "CoreMinimal.h"
#include "../Data/MASurvivorPersonaData.h"
#include "MAPersonaRoller.generated.h"

/**
 * P216 (SPECS 2.15): one rolled persona: a background (who they were before) and the mind they carry now
 * (Jungian archetype, defence mechanism, neuroticism), derived from a base persona of the 20 seeded in
 * MASurvivorPersonaData and the survivor's two rolled P109 traits. Weighted by home district for strays
 * (a nurse near the hospital, a mechanic in charforge), the archetype and defence are drawn from the sets
 * allowed for that background and never contradict the traits (the rule list is in MAPersonaRoller.cpp).
 * Combinations of an allowed archetype and defence make more people than the 20 bases. The skill nudges
 * are the background's small star adjustments, applied by the caller (Dice::ApplyPersonaRoll clamps 0 to 7).
 * Identified by role only, never a personal name (SPECS 2.10).
 */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAPersonaRoll
{
	GENERATED_BODY()

	/** False on a default-constructed roll (a survivor nobody rolled a persona for): the cards then show nothing. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Persona")
	bool bHasPersona = false;

	/** The base persona of the seeded 20 this roll grew from ("f1" .. "m10"), NAME_None when there is no persona. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Persona")
	FName BasePersonaId;

	/** The background in one line, for the cards: the former job, short ("ER nurse", "Senior NCO"). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Persona")
	FText BackgroundLine;

	/** The base persona's home district (a city_layout district id): where home was. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Persona")
	FName HomeDistrict;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Persona")
	EMAPersonaArchetype Archetype = EMAPersonaArchetype::Everyman;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Persona")
	EMAPersonaDefence Defence = EMAPersonaDefence::Suppression;

	/** Big Five neuroticism, 0 (unflappable) to 1 (perpetual alarm): the base persona's, read by P217. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Persona", meta = (ClampMin = "0", ClampMax = "1"))
	float Neuroticism = 0.2f;

	/** The voice bank of the base persona ("f1_clear_warm"): P218 keys the banks by it. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Persona")
	FName VoiceBankId;

	/** The autosuggestion the base persona says under stress (P217 plays it at the peak). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Persona")
	FText Mantra;

	/** The P109 trait ids that fit this background (the base persona's suggestions): a stray's trait roll may lean on them. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Persona")
	TArray<FName> SuggestedTraitIds;

	/** Stars the background adds to the rolled Cardio/Wits/Fighting/Shooting (0 to 1 each here, clamped on applying). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Persona")
	int32 CardioNudge = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Persona")
	int32 WitsNudge = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Persona")
	int32 FightingNudge = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Persona")
	int32 ShootingNudge = 0;
};

namespace MAPersonaRoller
{
	/**
	 * P216: the deterministic persona of one survivor: the same seed, survivor index, sex, district and traits
	 * roll the same person (the dice seed and the survivor index, on their own stream, so a seed's looks, base
	 * stars and traits are as they were). District is the district the person is found in (a stray) or NAME_None
	 * for a New Game survivor, whose home is not yet placed: it only weights the base pool, never restricts it.
	 * The nudges come back unapplied; the caller adds them to the rolled stars (Dice::ApplyPersonaRoll does).
	 */
	MAKEALIVE_API FMAPersonaRoll Roll(int32 Seed, int32 SurvivorIndex, bool bMale, FName District, const TArray<FName>& TraitIds);

	/** The archetype as the one word the cards show ("Caregiver"). */
	MAKEALIVE_API FString ArchetypeWord(EMAPersonaArchetype Archetype);

	/** The defence mechanism as one word ("Sublimation"), for logs and later cards. */
	MAKEALIVE_API FString DefenceWord(EMAPersonaDefence Defence);

	/** One line with the whole roll, for logs and the self-test. */
	MAKEALIVE_API FString Describe(const FMAPersonaRoll& Roll);

	/**
	 * P216: 50 rolls in a row on the log (MA.PersonaTest runs this): mixed sexes, districts and trait pairs,
	 * each checked against the rule list in the .cpp. Returns the number of rule violations (0 expected).
	 */
	MAKEALIVE_API int32 SelfTest(int32 Seed = 216216);
}
