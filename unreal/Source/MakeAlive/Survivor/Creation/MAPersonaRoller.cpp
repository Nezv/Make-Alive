#include "Survivor/Creation/MAPersonaRoller.h"

#include "Data/MADataRegistry.h"
#include "Data/MASurvivorData.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Math/RandomStream.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAPersonaRoller, Log, All);

// P216 (SPECS 2.15): rolled personas for new survivors and stray NPCs. A roll grows from a base persona of the
// seeded 20 (MASurvivorPersonaData, P215) in three weighted draws on one stream (seed, survivor index, sex,
// district, traits hashed together, so the same inputs roll the same person on every machine):
//   1. the base background, weighted by district (home district and its sector: a nurse near the hospital in
//      northway, a mechanic in industrial charforge);
//   2. the archetype, drawn from the archetypes allowed for that background, bent by the two rolled traits;
//   3. the defence, drawn from the defences allowed for that archetype, likewise bent by the traits.
// Combinations of (background, allowed archetype, allowed defence) make more people than the 20 bases.
// The rule list the draws enforce (also checked by SelfTest):
//   R1 sex: the base persona's sex matches the survivor's (her voice bank on her body, SPECS 2.10: no names).
//   R2 district: home-district and sector matches only add weight; any base may still come up anywhere.
//   R3 background-archetype: the archetype is in the background's allowed set (the base's own always is).
//   R4 archetype-defence: the defence is in the archetype's allowed set (DefencesForArchetype below).
//   R5 trait forbids: hot_temper never Innocent (nor Suppression), restless never Ruler, cautious never
//      Outlaw, frail never Hero or Ruler, meticulous never Regression or Denial.
//   R6 trait bends (weights only, never a break of R3/R4): medic/people skills toward Caregiver, tinkerer
//      toward Creator, steady/meticulous eyes toward Sage, soldier traits toward Hero, night traits toward
//      Jester/Trickster, street traits toward Outlaw (the table in the archetype draw).
//   R7 skills: the nudges are the background profile's own 0/1 stars, inside the dice clamp (0 to 7).
// With no seeded persona assets (before seed_personas.py runs, or uncooked: P215's report) the built-in
// profiles below stand in, field for field the seeded values, like DefaultTraitTable stands in for traits.

namespace
{
	/** One background of the 20 (mirrors seed_personas.py's BACKGROUNDS, plus the short card line, the allowed
	 *  archetypes and the skill nudges the roller adds). Sex is the profile's, and R1 filters on it. */
	struct FBackgroundProfile
	{
		FName Id;
		bool bMale = false;
		FText JobLine;      // the background in one line, for the cards
		FName HomeDistrict; // a city_layout district id
		EMAPersonaArchetype AuthoredArchetype = EMAPersonaArchetype::Everyman;
		EMAPersonaDefence AuthoredDefence = EMAPersonaDefence::Suppression;
		float Neuroticism = 0.2f;
		FName VoiceBankId;
		FText Mantra;
		TArray<FName> SuggestedTraitIds; // P109 ids that fit this background (seed_personas.py's lists)
		TArray<EMAPersonaArchetype> AllowedArchetypes; // R3
		int32 Nudges[4] = { 0, 0, 0, 0 }; // Cardio, Wits, Fighting, Shooting (R7)
	};

	const TArray<FBackgroundProfile>& BackgroundProfiles()
	{
		static const TArray<FBackgroundProfile> Profiles = []
		{
			TArray<FBackgroundProfile> Built;
			auto Make = [](FName Id, bool bMale, const TCHAR* JobLine, FName District,
				EMAPersonaArchetype Archetype, EMAPersonaDefence Defence, float Neuroticism, FName VoiceBankId, const TCHAR* Mantra,
				const TArray<FName>& Suggested, const TArray<EMAPersonaArchetype>& Allowed,
				int32 Cardio, int32 Wits, int32 Fighting, int32 Shooting)
			{
				FBackgroundProfile Profile;
				Profile.Id = Id;
				Profile.bMale = bMale;
				Profile.JobLine = FText::FromString(JobLine);
				Profile.HomeDistrict = District;
				Profile.AuthoredArchetype = Archetype;
				Profile.AuthoredDefence = Defence;
				Profile.Neuroticism = Neuroticism;
				Profile.VoiceBankId = VoiceBankId;
				Profile.Mantra = FText::FromString(Mantra);
				Profile.SuggestedTraitIds = Suggested;
				Profile.AllowedArchetypes = Allowed;
				Profile.Nudges[0] = Cardio;
				Profile.Nudges[1] = Wits;
				Profile.Nudges[2] = Fighting;
				Profile.Nudges[3] = Shooting;
				return Profile;
			};

			using A = EMAPersonaArchetype;
			using D = EMAPersonaDefence;
			Built.Add(Make(TEXT("f1"), false, TEXT("ER nurse"), TEXT("northway"), A::Caregiver, D::Sublimation, 0.35f, TEXT("f1_clear_warm"),
				TEXT("Breathe. Triage. Next."), { TEXT("former_medic"), TEXT("steady_hands"), TEXT("meticulous") },
				{ A::Caregiver, A::Sage, A::Everyman }, 0, 1, 0, 0));
			Built.Add(Make(TEXT("f2"), false, TEXT("Trucker / mechanic"), TEXT("charforge"), A::Creator, D::Suppression, 0.20f, TEXT("f2_mature_low"),
				TEXT("If it can be fixed, fix it."), { TEXT("tinkerer"), TEXT("pack_mule"), TEXT("stubborn") },
				{ A::Creator, A::Everyman, A::Sage }, 1, 0, 0, 0));
			Built.Add(Make(TEXT("f3"), false, TEXT("Con artist"), TEXT("centre"), A::Trickster, D::Intellectualisation, 0.10f, TEXT("f3_sociopath"),
				TEXT("Everyone is negotiable."), { TEXT("people_reader"), TEXT("night_owl"), TEXT("cautious") },
				{ A::Trickster, A::Magician, A::Lover }, 0, 1, 0, 0));
			Built.Add(Make(TEXT("f4"), false, TEXT("Fire captain"), TEXT("centre"), A::Hero, D::Suppression, 0.20f, TEXT("f4_deep_calm"),
				TEXT("Assess. Assign. Act."), { TEXT("pack_mule"), TEXT("steady_hands"), TEXT("eagle_eyes") },
				{ A::Hero, A::Ruler, A::Caregiver, A::Everyman }, 0, 0, 1, 0));
			Built.Add(Make(TEXT("f5"), false, TEXT("Electrical engineer"), TEXT("charforge"), A::Sage, D::Intellectualisation, 0.50f, TEXT("f5_engineer"),
				TEXT("Recalculate."), { TEXT("tinkerer"), TEXT("meticulous"), TEXT("eagle_eyes") },
				{ A::Sage, A::Creator, A::Magician }, 0, 1, 0, 0));
			Built.Add(Make(TEXT("f6"), false, TEXT("Sex worker"), TEXT("old_town"), A::Lover, D::Humour, 0.50f, TEXT("f6_sex_worker"),
				TEXT("I read them first. Always first."), { TEXT("people_reader"), TEXT("quiet_step"), TEXT("cautious") },
				{ A::Lover, A::Trickster, A::Jester, A::Sage }, 0, 1, 0, 0));
			Built.Add(Make(TEXT("f7"), false, TEXT("Senior NCO"), TEXT("military_outpost"), A::Ruler, D::Suppression, 0.20f, TEXT("f7_military_senior"),
				TEXT("Standards hold."), { TEXT("steady_hands"), TEXT("meticulous"), TEXT("early_riser") },
				{ A::Ruler, A::Hero, A::Sage }, 0, 0, 0, 1));
			Built.Add(Make(TEXT("f8"), false, TEXT("Junior soldier"), TEXT("military_outpost"), A::Hero, D::Identification, 0.65f, TEXT("f8_military_junior"),
				TEXT("Stand tall. Copy."), { TEXT("track_sprinter"), TEXT("stubborn"), TEXT("early_riser") },
				{ A::Hero, A::Innocent, A::Everyman }, 0, 0, 1, 0));
			Built.Add(Make(TEXT("f9"), false, TEXT("Staff officer"), TEXT("military_outpost"), A::Sage, D::Intellectualisation, 0.20f, TEXT("f9_military_officer"),
				TEXT("Plan, branch, sequel."), { TEXT("meticulous"), TEXT("cautious"), TEXT("eagle_eyes") },
				{ A::Sage, A::Ruler, A::Creator }, 0, 1, 0, 0));
			Built.Add(Make(TEXT("f10"), false, TEXT("Bartender"), TEXT("old_town"), A::Everyman, D::Humour, 0.50f, TEXT("f10_bargirl"),
				TEXT("Everybody eats, everybody calms down."), { TEXT("people_reader"), TEXT("night_owl"), TEXT("stubborn") },
				{ A::Everyman, A::Lover, A::Jester, A::Caregiver }, 0, 1, 0, 0));
			Built.Add(Make(TEXT("m1"), true, TEXT("University student"), TEXT("west_district"), A::Everyman, D::Humour, 0.65f, TEXT("m1_baritone"),
				TEXT("I've got this. I totally got this."), { TEXT("night_owl"), TEXT("restless"), TEXT("people_reader") },
				{ A::Everyman, A::Jester, A::Innocent }, 0, 1, 0, 0));
			Built.Add(Make(TEXT("m2"), true, TEXT("Retired senior NCO"), TEXT("military_outpost"), A::Ruler, D::Suppression, 0.20f, TEXT("m2_weathered_low"),
				TEXT("Discipline holds."), { TEXT("steady_hands"), TEXT("pack_mule"), TEXT("meticulous") },
				{ A::Ruler, A::Sage, A::Hero }, 0, 0, 0, 1));
			Built.Add(Make(TEXT("m3"), true, TEXT("Junior infantry"), TEXT("military_outpost"), A::Hero, D::Identification, 0.65f, TEXT("m3_tenor_young"),
				TEXT("Stay on mission."), { TEXT("track_sprinter"), TEXT("eagle_eyes"), TEXT("stubborn") },
				{ A::Hero, A::Everyman, A::Innocent }, 0, 0, 1, 0));
			Built.Add(Make(TEXT("m4"), true, TEXT("Father"), TEXT("west_district"), A::Caregiver, D::Sublimation, 0.20f, TEXT("m4_bass_measured"),
				TEXT("Count heads. Everyone's accounted for."), { TEXT("pack_mule"), TEXT("early_riser"), TEXT("stubborn") },
				{ A::Caregiver, A::Everyman, A::Hero }, 1, 0, 0, 0));
			Built.Add(Make(TEXT("m5"), true, TEXT("Police officer"), TEXT("centre"), A::Sage, D::Intellectualisation, 0.35f, TEXT("m5_ex_cop"),
				TEXT("Observing. Assessing. Continue."), { TEXT("eagle_eyes"), TEXT("cautious"), TEXT("meticulous") },
				{ A::Sage, A::Ruler, A::Everyman, A::Hero }, 0, 0, 0, 1));
			Built.Add(Make(TEXT("m6"), true, TEXT("Retired widower"), TEXT("west_district"), A::Sage, D::Sublimation, 0.40f, TEXT("m6_old_man"),
				TEXT("Steady now. Steady."), { TEXT("cautious"), TEXT("people_reader"), TEXT("frail") },
				{ A::Sage, A::Everyman, A::Caregiver }, 0, 1, 0, 0));
			Built.Add(Make(TEXT("m7"), true, TEXT("Street dealer"), TEXT("old_town"), A::Magician, D::Rationalisation, 0.50f, TEXT("m7_drug_dealer"),
				TEXT("Everything's negotiable."), { TEXT("people_reader"), TEXT("night_owl"), TEXT("cautious") },
				{ A::Magician, A::Trickster, A::Lover }, 0, 1, 0, 0));
			Built.Add(Make(TEXT("m8"), true, TEXT("Ex-convict"), TEXT("pear_harbour"), A::Outlaw, D::Projection, 0.65f, TEXT("m8_criminal"),
				TEXT("Nobody's coming to help. Fine."), { TEXT("quiet_step"), TEXT("scrapper"), TEXT("stubborn") },
				{ A::Outlaw, A::Trickster, A::Magician }, 0, 0, 1, 0));
			Built.Add(Make(TEXT("m9"), true, TEXT("Recovering addict"), TEXT("old_town"), A::Innocent, D::Denial, 0.85f, TEXT("m9_addict"),
				TEXT("I'm clean. I'm clean. Focus."), { TEXT("tremor"), TEXT("light_sleeper"), TEXT("restless") },
				{ A::Innocent, A::Everyman, A::Jester }, 1, 0, 0, 0));
			Built.Add(Make(TEXT("m10"), true, TEXT("Functional alcoholic"), TEXT("west_district"), A::Lover, D::Denial, 0.65f, TEXT("m10_alcoholic"),
				TEXT("No more. ...No more today."), { TEXT("people_reader"), TEXT("tremor"), TEXT("stubborn") },
				{ A::Lover, A::Jester, A::Everyman, A::Caregiver }, 0, 1, 0, 0));
			return Built;
		}();
		return Profiles;
	}

	const FBackgroundProfile* ProfileFor(FName Id)
	{
		for (const FBackgroundProfile& Profile : BackgroundProfiles())
		{
			if (Profile.Id == Id)
			{
				return &Profile;
			}
		}
		return nullptr;
	}

	/** The sector of a district (city_layout's DISTRICT_SECTOR), with the street's other names folded in:
	 *  the hospital stands in northway (P215), centre_downtown and main_street are the centre. */
	FName SectorOf(FName District)
	{
		if (District == TEXT("hospital"))
		{
			return TEXT("northway");
		}
		if (District == TEXT("centre_downtown") || District == TEXT("main_street"))
		{
			return TEXT("centre");
		}
		if (District == TEXT("old_town") || District == TEXT("glassfield"))
		{
			return TEXT("old_town");
		}
		if (District == TEXT("centre") || District == TEXT("the_star"))
		{
			return TEXT("centre");
		}
		if (District == TEXT("northway"))
		{
			return TEXT("modern");
		}
		if (District == TEXT("charforge") || District == TEXT("pear_harbour") || District == TEXT("military_outpost"))
		{
			return TEXT("industrial");
		}
		if (District == TEXT("west_district") || District == TEXT("se_peninsula") || District == TEXT("privlands") || District == TEXT("farm_belt"))
		{
			return TEXT("suburb");
		}
		if (District == TEXT("forest"))
		{
			return TEXT("wild");
		}
		return NAME_None;
	}

	/** R4: the defences an archetype can honestly wear. Every authored pair of the 20 is in its set. */
	const TArray<EMAPersonaDefence>& DefencesForArchetype(EMAPersonaArchetype Archetype)
	{
		using D = EMAPersonaDefence;
		static const TArray<EMAPersonaDefence> Everyman = { D::Humour, D::Suppression, D::Identification, D::Rationalisation };
		static const TArray<EMAPersonaDefence> Caregiver = { D::Sublimation, D::Suppression, D::Humour, D::Identification };
		static const TArray<EMAPersonaDefence> Sage = { D::Intellectualisation, D::Rationalisation, D::Suppression, D::Sublimation };
		static const TArray<EMAPersonaDefence> Creator = { D::Sublimation, D::Intellectualisation, D::Suppression, D::Humour };
		static const TArray<EMAPersonaDefence> Hero = { D::Suppression, D::Identification, D::Sublimation, D::Humour };
		static const TArray<EMAPersonaDefence> Ruler = { D::Suppression, D::Rationalisation, D::Compartmentalisation, D::Sublimation };
		static const TArray<EMAPersonaDefence> Jester = { D::Humour, D::Sublimation, D::Suppression };
		static const TArray<EMAPersonaDefence> Magician = { D::Rationalisation, D::Intellectualisation, D::Projection, D::Compartmentalisation };
		static const TArray<EMAPersonaDefence> Trickster = { D::Intellectualisation, D::Rationalisation, D::Humour, D::Projection };
		static const TArray<EMAPersonaDefence> Lover = { D::Sublimation, D::Humour, D::Denial, D::Identification };
		static const TArray<EMAPersonaDefence> Outlaw = { D::Projection, D::Rationalisation, D::Denial, D::Humour };
		static const TArray<EMAPersonaDefence> Innocent = { D::Denial, D::Regression, D::Identification, D::Suppression };
		switch (Archetype)
		{
		case EMAPersonaArchetype::Caregiver: return Caregiver;
		case EMAPersonaArchetype::Sage: return Sage;
		case EMAPersonaArchetype::Creator: return Creator;
		case EMAPersonaArchetype::Hero: return Hero;
		case EMAPersonaArchetype::Ruler: return Ruler;
		case EMAPersonaArchetype::Jester: return Jester;
		case EMAPersonaArchetype::Magician: return Magician;
		case EMAPersonaArchetype::Trickster: return Trickster;
		case EMAPersonaArchetype::Lover: return Lover;
		case EMAPersonaArchetype::Outlaw: return Outlaw;
		case EMAPersonaArchetype::Innocent: return Innocent;
		case EMAPersonaArchetype::Everyman: default: return Everyman;
		}
	}

	/** Hashes a name's letters into the seed: GetTypeHash(FName) follows the runtime name table, so it differs
	 *  between machines; the letters do not (the same seed rolls the same person everywhere, Dice::RollGroup). */
	uint32 HashName(uint32 Hash, FName Name)
	{
		const FString Text = Name.ToString();
		for (int32 Index = 0; Index < Text.Len(); ++Index)
		{
			Hash = HashCombineFast(Hash, static_cast<uint32>(Text[Index]));
		}
		return Hash;
	}

	/** "former_medic,steady_hands": the trait id lists of the log lines. */
	FString JoinNames(const TArray<FName>& Names)
	{
		FString Text;
		for (int32 Index = 0; Index < Names.Num(); ++Index)
		{
			if (Index > 0)
			{
				Text += TEXT(",");
			}
			Text += Names[Index].ToString();
		}
		return Text;
	}

	/** One weighted pick: the index, or INDEX_NONE when no weight is over 0. */
	template <typename T>
	int32 PickWeighted(FRandomStream& Stream, const TArray<T>& Items, const TArray<int32>& Weights)
	{
		int32 Total = 0;
		for (int32 Weight : Weights)
		{
			Total += FMath::Max(Weight, 0);
		}
		if (Total <= 0 || Items.Num() == 0)
		{
			return INDEX_NONE;
		}
		int32 Left = Stream.RandRange(0, Total - 1);
		for (int32 Index = 0; Index < Items.Num(); ++Index)
		{
			Left -= Weights.IsValidIndex(Index) ? FMath::Max(Weights[Index], 0) : 0;
			if (Left < 0)
			{
				return Index;
			}
		}
		return Items.Num() - 1;
	}

	/** A base persona ready to roll from: the seeded asset's fields where there is one, else its profile's. */
	struct FBasePersona
	{
		FName Id;
		FText BackgroundLine;
		FName HomeDistrict;
		EMAPersonaArchetype AuthoredArchetype = EMAPersonaArchetype::Everyman;
		EMAPersonaDefence AuthoredDefence = EMAPersonaDefence::Suppression;
		float Neuroticism = 0.2f;
		FName VoiceBankId;
		FText Mantra;
		TArray<FName> SuggestedTraitIds;
		TArray<EMAPersonaArchetype> AllowedArchetypes;
		int32 Nudges[4] = { 0, 0, 0, 0 };
	};

	TArray<FBasePersona> BasePool(bool bMale)
	{
		TArray<FBasePersona> Pool;
		for (const UMASurvivorPersonaData* Persona : MAData::GetAllSurvivorPersonas())
		{
			if (!Persona || Persona->IsMale() != bMale)
			{
				continue; // R1
			}
			const FBackgroundProfile* Profile = ProfileFor(Persona->PersonaId);
			FBasePersona Base;
			Base.Id = Persona->PersonaId;
			Base.BackgroundLine = Profile ? Profile->JobLine : Persona->FormerJob; // the short line the card shows
			Base.HomeDistrict = Persona->HomeDistrict.IsNone() && Profile ? Profile->HomeDistrict : Persona->HomeDistrict;
			Base.AuthoredArchetype = Persona->Archetype;
			Base.AuthoredDefence = Persona->DefenceMechanism;
			Base.Neuroticism = Persona->Neuroticism;
			Base.VoiceBankId = Persona->VoiceBankId;
			Base.Mantra = Persona->Mantra;
			Base.SuggestedTraitIds = Persona->SuggestedTraitIds;
			Base.AllowedArchetypes = Profile ? Profile->AllowedArchetypes : TArray<EMAPersonaArchetype>{ Persona->Archetype };
			if (!Base.AllowedArchetypes.Contains(Persona->Archetype))
			{
				Base.AllowedArchetypes.Add(Persona->Archetype); // R3: the base's own archetype is always allowed
			}
			if (Profile)
			{
				for (int32 I = 0; I < 4; ++I)
				{
					Base.Nudges[I] = Profile->Nudges[I];
				}
			}
			Pool.Add(Base);
		}
		if (Pool.Num() == 0) // nothing seeded yet: the built-in profiles stand in (the file header)
		{
			for (const FBackgroundProfile& Profile : BackgroundProfiles())
			{
				if (Profile.bMale != bMale)
				{
					continue; // R1
				}
				FBasePersona Base;
				Base.Id = Profile.Id;
				Base.BackgroundLine = Profile.JobLine;
				Base.HomeDistrict = Profile.HomeDistrict;
				Base.AuthoredArchetype = Profile.AuthoredArchetype;
				Base.AuthoredDefence = Profile.AuthoredDefence;
				Base.Neuroticism = Profile.Neuroticism;
				Base.VoiceBankId = Profile.VoiceBankId;
				Base.Mantra = Profile.Mantra;
				Base.SuggestedTraitIds = Profile.SuggestedTraitIds;
				Base.AllowedArchetypes = Profile.AllowedArchetypes;
				for (int32 I = 0; I < 4; ++I)
				{
					Base.Nudges[I] = Profile.Nudges[I];
				}
				Pool.Add(Base);
			}
		}
		return Pool;
	}

	/** R5/R6 for the archetype draw: the rolled traits bend the weights, and four of them forbid outright. */
	void BendArchetypes(const TArray<FName>& TraitIds, TArray<EMAPersonaArchetype>& Archetypes, TArray<int32>& Weights)
	{
		using A = EMAPersonaArchetype;
		auto At = [&](A Archetype) -> int32
		{
			return Archetypes.IndexOfByKey(Archetype);
		};
		auto Bump = [&](A Archetype, int32 Delta)
		{
			const int32 Index = At(Archetype);
			if (Weights.IsValidIndex(Index))
			{
				Weights[Index] = FMath::Max(Weights[Index] + Delta, 0);
			}
		};
		auto Forbid = [&](A Archetype)
		{
			const int32 Index = At(Archetype);
			if (Weights.IsValidIndex(Index))
			{
				Weights[Index] = 0;
			}
		};
		for (const FName& Id : TraitIds)
		{
			if (Id == TEXT("former_medic") || Id == TEXT("people_reader")) { Bump(A::Caregiver, 20); }
			else if (Id == TEXT("tinkerer")) { Bump(A::Creator, 20); Bump(A::Magician, 5); }
			else if (Id == TEXT("meticulous")) { Bump(A::Sage, 10); Bump(A::Ruler, 5); }
			else if (Id == TEXT("steady_hands")) { Bump(A::Sage, 5); Bump(A::Hero, 5); }
			else if (Id == TEXT("eagle_eyes")) { Bump(A::Sage, 5); }
			else if (Id == TEXT("early_riser")) { Bump(A::Ruler, 10); }
			else if (Id == TEXT("stubborn")) { Bump(A::Hero, 10); Bump(A::Ruler, 10); }
			else if (Id == TEXT("track_sprinter") || Id == TEXT("warehouse_lifter") || Id == TEXT("scrapper") || Id == TEXT("pack_mule")) { Bump(A::Hero, 10); }
			else if (Id == TEXT("night_owl")) { Bump(A::Jester, 10); Bump(A::Trickster, 10); }
			else if (Id == TEXT("quiet_step")) { Bump(A::Trickster, 10); }
			else if (Id == TEXT("restless")) { Bump(A::Jester, 10); Forbid(A::Ruler); }
			else if (Id == TEXT("cautious")) { Bump(A::Sage, 10); Forbid(A::Outlaw); }
			else if (Id == TEXT("hot_temper")) { Bump(A::Outlaw, 10); Bump(A::Hero, 10); Bump(A::Jester, 5); Forbid(A::Innocent); }
			else if (Id == TEXT("bad_knee") || Id == TEXT("asthma")) { Bump(A::Everyman, 10); }
			else if (Id == TEXT("tremor") || Id == TEXT("clumsy") || Id == TEXT("poor_eyesight")) { Bump(A::Everyman, 10); Bump(A::Innocent, 5); }
			else if (Id == TEXT("light_sleeper")) { Bump(A::Sage, 5); }
			else if (Id == TEXT("frail")) { Bump(A::Everyman, 10); Forbid(A::Hero); Forbid(A::Ruler); }
			// an id the P109 table does not know bends nothing, like ModifiersFrom
		}
	}

	/** R5/R6 for the defence draw: hot_temper cannot suppress, meticulous never regresses or denies. */
	void BendDefences(const TArray<FName>& TraitIds, TArray<EMAPersonaDefence>& Defences, TArray<int32>& Weights)
	{
		using D = EMAPersonaDefence;
		auto Bump = [&](D Defence, int32 Delta)
		{
			const int32 Index = Defences.IndexOfByKey(Defence);
			if (Weights.IsValidIndex(Index))
			{
				Weights[Index] = FMath::Max(Weights[Index] + Delta, 0);
			}
		};
		auto Forbid = [&](D Defence)
		{
			const int32 Index = Defences.IndexOfByKey(Defence);
			if (Weights.IsValidIndex(Index))
			{
				Weights[Index] = 0;
			}
		};
		for (const FName& Id : TraitIds)
		{
			if (Id == TEXT("hot_temper")) { Forbid(D::Suppression); }
			else if (Id == TEXT("meticulous")) { Forbid(D::Regression); Forbid(D::Denial); }
			else if (Id == TEXT("former_medic") || Id == TEXT("people_reader")) { Bump(D::Sublimation, 10); }
			else if (Id == TEXT("night_owl") || Id == TEXT("restless")) { Bump(D::Humour, 5); }
		}
	}

	/** The self-test's rule check for one roll (R1 to R5, R7; the bends of R6 only move weights). */
	FString RuleViolation(const FMAPersonaRoll& Rolled, bool bMale, const TArray<FName>& TraitIds)
	{
		if (!Rolled.bHasPersona)
		{
			return TEXT("no persona rolled");
		}
		const FString Id = Rolled.BasePersonaId.ToString();
		if ((bMale && !Id.StartsWith(TEXT("m"))) || (!bMale && !Id.StartsWith(TEXT("f"))))
		{
			return FString::Printf(TEXT("R1 sex: base %s on a %s survivor"), *Id, bMale ? TEXT("male") : TEXT("female"));
		}
		const FBackgroundProfile* Profile = ProfileFor(Rolled.BasePersonaId);
		if (Profile && !Profile->AllowedArchetypes.Contains(Rolled.Archetype) && Rolled.Archetype != Profile->AuthoredArchetype)
		{
			return FString::Printf(TEXT("R3 background: %s (%s) allows no %s"), *Id, *Profile->JobLine.ToString(), *MAPersonaRoller::ArchetypeWord(Rolled.Archetype));
		}
		if (!DefencesForArchetype(Rolled.Archetype).Contains(Rolled.Defence))
		{
			return FString::Printf(TEXT("R4 defence: %s cannot wear %s"), *MAPersonaRoller::ArchetypeWord(Rolled.Archetype), *MAPersonaRoller::DefenceWord(Rolled.Defence));
		}
		for (const FName& Trait : TraitIds)
		{
			const EMAPersonaArchetype A = Rolled.Archetype;
			if ((Trait == TEXT("hot_temper") && (A == EMAPersonaArchetype::Innocent || Rolled.Defence == EMAPersonaDefence::Suppression))
				|| (Trait == TEXT("restless") && A == EMAPersonaArchetype::Ruler)
				|| (Trait == TEXT("cautious") && A == EMAPersonaArchetype::Outlaw)
				|| (Trait == TEXT("frail") && (A == EMAPersonaArchetype::Hero || A == EMAPersonaArchetype::Ruler))
				|| (Trait == TEXT("meticulous") && (Rolled.Defence == EMAPersonaDefence::Regression || Rolled.Defence == EMAPersonaDefence::Denial)))
			{
				return FString::Printf(TEXT("R5 traits: %s forbids %s/%s"), *Trait.ToString(), *MAPersonaRoller::ArchetypeWord(A), *MAPersonaRoller::DefenceWord(Rolled.Defence));
			}
		}
		if (Rolled.BackgroundLine.IsEmpty() || Rolled.Mantra.IsEmpty() || Rolled.VoiceBankId.IsNone())
		{
			return TEXT("empty background, mantra or voice bank");
		}
		const int32 Nudges[] = { Rolled.CardioNudge, Rolled.WitsNudge, Rolled.FightingNudge, Rolled.ShootingNudge };
		for (int32 Nudge : Nudges)
		{
			if (Nudge < 0 || Nudge > 1)
			{
				return TEXT("R7 nudges outside 0..1");
			}
		}
		return FString();
	}
}

namespace MAPersonaRoller
{
	FString ArchetypeWord(EMAPersonaArchetype Archetype)
	{
		switch (Archetype)
		{
		case EMAPersonaArchetype::Caregiver: return TEXT("Caregiver");
		case EMAPersonaArchetype::Sage: return TEXT("Sage");
		case EMAPersonaArchetype::Creator: return TEXT("Creator");
		case EMAPersonaArchetype::Hero: return TEXT("Hero");
		case EMAPersonaArchetype::Ruler: return TEXT("Ruler");
		case EMAPersonaArchetype::Jester: return TEXT("Jester");
		case EMAPersonaArchetype::Magician: return TEXT("Magician");
		case EMAPersonaArchetype::Trickster: return TEXT("Trickster");
		case EMAPersonaArchetype::Lover: return TEXT("Lover");
		case EMAPersonaArchetype::Outlaw: return TEXT("Outlaw");
		case EMAPersonaArchetype::Innocent: return TEXT("Innocent");
		case EMAPersonaArchetype::Everyman: default: return TEXT("Everyman");
		}
	}

	FString DefenceWord(EMAPersonaDefence Defence)
	{
		switch (Defence)
		{
		case EMAPersonaDefence::Projection: return TEXT("Projection");
		case EMAPersonaDefence::Regression: return TEXT("Regression");
		case EMAPersonaDefence::Suppression: return TEXT("Suppression");
		case EMAPersonaDefence::Rationalisation: return TEXT("Rationalisation");
		case EMAPersonaDefence::Intellectualisation: return TEXT("Intellectualisation");
		case EMAPersonaDefence::Identification: return TEXT("Identification");
		case EMAPersonaDefence::Compartmentalisation: return TEXT("Compartmentalisation");
		case EMAPersonaDefence::Sublimation: return TEXT("Sublimation");
		case EMAPersonaDefence::Humour: return TEXT("Humour");
		case EMAPersonaDefence::Denial: default: return TEXT("Denial");
		}
	}

	FString Describe(const FMAPersonaRoll& Rolled)
	{
		if (!Rolled.bHasPersona)
		{
			return TEXT("(no persona)");
		}
		return FString::Printf(TEXT("%s: %s | %s / %s | neuroticism %.2f | C%+d W%+d F%+d S%+d | voice %s | traits %s"),
			*Rolled.BasePersonaId.ToString(), *Rolled.BackgroundLine.ToString(), *ArchetypeWord(Rolled.Archetype), *DefenceWord(Rolled.Defence),
			Rolled.Neuroticism, Rolled.CardioNudge, Rolled.WitsNudge, Rolled.FightingNudge, Rolled.ShootingNudge,
			*Rolled.VoiceBankId.ToString(),
			*JoinNames(Rolled.SuggestedTraitIds));
	}

	FMAPersonaRoll Roll(int32 Seed, int32 SurvivorIndex, bool bMale, FName District, const TArray<FName>& TraitIds)
	{
		FMAPersonaRoll Rolled;
		// One stream per person, hashed from everything the roll must agree with: the same inputs, the same person.
		uint32 Hash = static_cast<uint32>(Seed);
		Hash = HashCombineFast(Hash, GetTypeHash(SurvivorIndex));
		Hash = HashCombineFast(Hash, GetTypeHash(bMale ? 1 : 0));
		Hash = HashName(Hash, District);
		for (const FName& Id : TraitIds)
		{
			Hash = HashName(Hash, Id);
		}
		FRandomStream Stream(static_cast<int32>(Hash));

		// 1. The background: the seeded bases of this sex, district-weighted (R1, R2).
		const TArray<FBasePersona> Pool = BasePool(bMale);
		if (Pool.Num() == 0)
		{
			return Rolled; // no persona to grow from: bHasPersona stays false, the cards show nothing
		}
		const FName Sector = SectorOf(District);
		TArray<int32> BaseWeights;
		for (const FBasePersona& Base : Pool)
		{
			int32 Weight = 10;
			if (!District.IsNone() && Base.HomeDistrict == District)
			{
				Weight += 40;
			}
			if (!Sector.IsNone() && SectorOf(Base.HomeDistrict) == Sector)
			{
				Weight += 15;
			}
			BaseWeights.Add(Weight);
		}
		const int32 BaseIndex = PickWeighted(Stream, Pool, BaseWeights);
		const FBasePersona& Base = Pool[BaseIndex >= 0 ? BaseIndex : Stream.RandRange(0, Pool.Num() - 1)];

		// 2. The archetype: allowed for this background, the base's own weighted heaviest, bent by the traits (R3, R5, R6). Combinations make more people than the 20.
		TArray<EMAPersonaArchetype> Archetypes = Base.AllowedArchetypes;
		if (!Archetypes.Contains(Base.AuthoredArchetype))
		{
			Archetypes.Add(Base.AuthoredArchetype);
		}
		TArray<int32> ArchetypeWeights;
		for (const EMAPersonaArchetype Archetype : Archetypes)
		{
			ArchetypeWeights.Add(Archetype == Base.AuthoredArchetype ? 40 : 10);
		}
		BendArchetypes(TraitIds, Archetypes, ArchetypeWeights);
		int32 ArchetypeIndex = PickWeighted(Stream, Archetypes, ArchetypeWeights);
		if (ArchetypeIndex < 0) // every allowed archetype forbidden by the traits: the base's own stands
		{
			ArchetypeIndex = Archetypes.IndexOfByKey(Base.AuthoredArchetype);
		}
		const EMAPersonaArchetype Archetype = Archetypes.IsValidIndex(ArchetypeIndex) ? Archetypes[ArchetypeIndex] : Base.AuthoredArchetype;

		// 3. The defence: allowed for that archetype, the base's own heaviest where it fits, bent by the traits (R4, R5, R6).
		TArray<EMAPersonaDefence> Defences = DefencesForArchetype(Archetype);
		TArray<int32> DefenceWeights;
		for (const EMAPersonaDefence Defence : Defences)
		{
			DefenceWeights.Add(Defence == Base.AuthoredDefence ? 40 : 10);
		}
		BendDefences(TraitIds, Defences, DefenceWeights);
		int32 DefenceIndex = PickWeighted(Stream, Defences, DefenceWeights);
		if (DefenceIndex < 0)
		{
			DefenceIndex = Defences.IndexOfByKey(Base.AuthoredDefence);
			if (DefenceIndex < 0)
			{
				DefenceIndex = 0;
			}
		}

		Rolled.bHasPersona = true;
		Rolled.BasePersonaId = Base.Id;
		Rolled.BackgroundLine = Base.BackgroundLine;
		Rolled.HomeDistrict = Base.HomeDistrict;
		Rolled.Archetype = Archetype;
		Rolled.Defence = Defences.IsValidIndex(DefenceIndex) ? Defences[DefenceIndex] : Base.AuthoredDefence;
		Rolled.Neuroticism = FMath::Clamp(Base.Neuroticism, 0.f, 1.f);
		Rolled.VoiceBankId = Base.VoiceBankId;
		Rolled.Mantra = Base.Mantra;
		Rolled.SuggestedTraitIds = Base.SuggestedTraitIds;
		Rolled.CardioNudge = Base.Nudges[0];
		Rolled.WitsNudge = Base.Nudges[1];
		Rolled.FightingNudge = Base.Nudges[2];
		Rolled.ShootingNudge = Base.Nudges[3];
		return Rolled;
	}

	int32 SelfTest(int32 Seed)
	{
		static const FName Districts[] = { TEXT("northway"), TEXT("charforge"), TEXT("military_outpost"), TEXT("old_town"), TEXT("centre"),
			TEXT("west_district"), TEXT("pear_harbour"), TEXT("hospital"), TEXT("glassfield"), TEXT("farm_belt") };
		FRandomStream Stream(Seed);
		int32 Violations = 0;
		for (int32 I = 0; I < 50; ++I)
		{
			const bool bMale = Stream.RandRange(0, 1) == 1;
			const FName District = Districts[I % UE_ARRAY_COUNT(Districts)];
			const TArray<FName> Traits = UMASurvivorPresetData::RollTraitsFrom(Stream, UMASurvivorPresetData::DefaultTraitTable(), 2);
			const FMAPersonaRoll Rolled = Roll(Seed, I, bMale, District, Traits);
			const FString Violation = RuleViolation(Rolled, bMale, Traits);
			if (!Violation.IsEmpty())
			{
				++Violations;
			}
			UE_LOG(LogMAPersonaRoller, Log, TEXT("PERSONA %02d seed %d %s %s traits[%s] -> %s | home %s | mantra \"%s\"%s"),
				I, Seed, bMale ? TEXT("man") : TEXT("woman"), *District.ToString(),
				*JoinNames(Traits),
				*Describe(Rolled), *Rolled.HomeDistrict.ToString(), *Rolled.Mantra.ToString(),
				Violation.IsEmpty() ? TEXT("") : *FString::Printf(TEXT(" | VIOLATION: %s"), *Violation));
		}
		UE_LOG(LogMAPersonaRoller, Log, TEXT("PERSONA TEST seed %d: 50 rolls, %d violations"), Seed, Violations);
		return Violations;
	}
}

namespace
{
	/** MA.PersonaTest [seed]: the 50-roll self-test on the log (no editor needed beyond the game running). */
	void RunPersonaTest(const TArray<FString>& Args, UWorld* /*World*/)
	{
		MAPersonaRoller::SelfTest(Args.Num() > 0 ? FCString::Atoi(*Args[0]) : 216216);
	}

	FAutoConsoleCommandWithWorldAndArgs PersonaTestCommand(TEXT("MA.PersonaTest"),
		TEXT("MA.PersonaTest [seed]: logs 50 rolled personas (P216) and counts rule violations."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&RunPersonaTest));
}
