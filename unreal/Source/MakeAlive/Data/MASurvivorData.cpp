#include "Data/MASurvivorData.h"

FPrimaryAssetId UMASurvivorPresetData::GetPrimaryAssetId() const
{
	return FPrimaryAssetId(TEXT("MASurvivorPreset"), PresetId.IsNone() ? GetFName() : PresetId);
}

int32 UMASurvivorPresetData::RollSkillStars(FRandomStream& Random, int32 MinStars, int32 MaxStars) const
{
	MinStars = FMath::Clamp(MinStars, 0, 5);
	MaxStars = FMath::Clamp(FMath::Max(MinStars, MaxStars), 0, 5);

	int32 Total = 0;
	for (int32 Stars = MinStars; Stars <= MaxStars; ++Stars)
	{
		if (SkillStarWeights.IsValidIndex(Stars))
		{
			Total += FMath::Max(SkillStarWeights[Stars], 0);
		}
	}
	if (Total <= 0)
	{
		return Random.RandRange(MinStars, MaxStars);
	}

	int32 Left = Random.RandRange(0, Total - 1);
	for (int32 Stars = MinStars; Stars <= MaxStars; ++Stars)
	{
		if (!SkillStarWeights.IsValidIndex(Stars))
		{
			continue;
		}
		Left -= FMath::Max(SkillStarWeights[Stars], 0);
		if (Left < 0)
		{
			return Stars;
		}
	}
	return MaxStars;
}

int32 UMASurvivorPresetData::RollHairToneIndex(FRandomStream& Random) const
{
	int32 Total = 0;
	for (const FMASurvivorHairTone& Tone : HairTones)
	{
		Total += FMath::Max(Tone.Weight, 0);
	}
	if (Total <= 0)
	{
		return 0;
	}

	int32 Left = Random.RandRange(0, Total - 1);
	for (int32 Index = 0; Index < HairTones.Num(); ++Index)
	{
		Left -= FMath::Max(HairTones[Index].Weight, 0);
		if (Left < 0)
		{
			return Index;
		}
	}
	return 0;
}

// ---- P109: the 24 rolled traits (mirrored by TRAITS in tools/unreal/seed_authored_data.py) --------------------------------

const TArray<FMASurvivorTrait>& UMASurvivorPresetData::DefaultTraitTable()
{
	// 8 positive, 8 neutral, 8 flaw. Stars +/-1, caps +/-10/15, multipliers 0.8..1.3: a trait bends a build, it does not make one.
	// No personal names anywhere (SPECS 2.10); backgrounds go with the voice personas (P216), not with these.
	static const TArray<FMASurvivorTrait> Table = []
	{
		TArray<FMASurvivorTrait> Built;
		auto Make = [](FName Id, const TCHAR* Display, EMASurvivorTraitKind Kind, FName Conflict1 = NAME_None, FName Conflict2 = NAME_None, FName Conflict3 = NAME_None)
		{
			FMASurvivorTrait Trait;
			Trait.Id = Id;
			Trait.DisplayText = FText::FromString(Display);
			Trait.Kind = Kind;
			for (const FName Conflict : { Conflict1, Conflict2, Conflict3 })
			{
				if (!Conflict.IsNone())
				{
					Trait.ConflictsWith.Add(Conflict);
				}
			}
			return Trait;
		};

		// Positive.
		{
			FMASurvivorTrait Trait = Make(TEXT("steady_hands"), TEXT("Steady Hands"), EMASurvivorTraitKind::Positive, TEXT("tremor"), TEXT("hot_temper"));
			Trait.ShootingModifier = 1;
			Trait.RecoilMultiplier = 0.9f;
			Trait.ScopeSwayMultiplier = 0.9f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("quiet_step"), TEXT("Quiet Step"), EMASurvivorTraitKind::Positive, TEXT("clumsy"), TEXT("hot_temper"));
			Trait.WitsModifier = 1;
			Trait.CrouchNoiseMultiplier = 0.8f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("pack_mule"), TEXT("Pack Mule"), EMASurvivorTraitKind::Positive, TEXT("bad_knee"), TEXT("asthma"), TEXT("frail"));
			Trait.CardioModifier = 1;
			Trait.MaxStaminaModifier = 15.f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("former_medic"), TEXT("Former Medic"), EMASurvivorTraitKind::Positive);
			Trait.WitsModifier = 1;
			Trait.MaxHealthModifier = 10.f;
			Trait.SearchSpeedMultiplier = 1.15f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("track_sprinter"), TEXT("Track Sprinter"), EMASurvivorTraitKind::Positive, TEXT("bad_knee"), TEXT("asthma"), TEXT("frail"));
			Trait.CardioModifier = 1;
			Trait.MaxStaminaModifier = 10.f;
			Trait.StaminaCostMultiplier = 0.9f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("warehouse_lifter"), TEXT("Warehouse Lifter"), EMASurvivorTraitKind::Positive, TEXT("bad_knee"), TEXT("frail"));
			Trait.FightingModifier = 1;
			Trait.MaxStaminaModifier = 10.f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("scrapper"), TEXT("Scrapper"), EMASurvivorTraitKind::Positive, TEXT("clumsy"));
			Trait.FightingModifier = 1;
			Trait.MeleePowerMultiplier = 1.1f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("eagle_eyes"), TEXT("Eagle Eyes"), EMASurvivorTraitKind::Positive, TEXT("poor_eyesight"));
			Trait.ShootingModifier = 1;
			Trait.ScopeSwayMultiplier = 0.8f;
			Built.Add(Trait);
		}

		// Neutral: a quirk with a small up and a small down (or two small ups in different places).
		{
			FMASurvivorTrait Trait = Make(TEXT("night_owl"), TEXT("Night Owl"), EMASurvivorTraitKind::Neutral, TEXT("light_sleeper"));
			Trait.SearchSpeedMultiplier = 1.15f;
			Trait.StaminaCostMultiplier = 1.1f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("tinkerer"), TEXT("Tinkerer"), EMASurvivorTraitKind::Neutral, TEXT("tremor"));
			Trait.ReloadTimeMultiplier = 0.85f;
			Trait.SearchSpeedMultiplier = 1.05f;
			Trait.MeleePowerMultiplier = 0.95f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("people_reader"), TEXT("People Reader"), EMASurvivorTraitKind::Neutral);
			Trait.WitsModifier = 1;
			Trait.FightingModifier = -1;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("early_riser"), TEXT("Early Riser"), EMASurvivorTraitKind::Neutral, TEXT("light_sleeper"));
			Trait.StaminaCostMultiplier = 0.9f;
			Trait.SearchSpeedMultiplier = 0.95f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("stubborn"), TEXT("Stubborn"), EMASurvivorTraitKind::Neutral, TEXT("cautious"));
			Trait.MaxHealthModifier = 10.f;
			Trait.StaminaCostMultiplier = 1.1f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("cautious"), TEXT("Cautious"), EMASurvivorTraitKind::Neutral, TEXT("stubborn"), TEXT("hot_temper"));
			Trait.CrouchNoiseMultiplier = 0.85f;
			Trait.MeleePowerMultiplier = 0.9f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("restless"), TEXT("Restless"), EMASurvivorTraitKind::Neutral, TEXT("bad_knee"), TEXT("light_sleeper"));
			Trait.CardioModifier = 1;
			Trait.MaxStaminaModifier = -10.f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("meticulous"), TEXT("Meticulous"), EMASurvivorTraitKind::Neutral, TEXT("hot_temper"));
			Trait.SearchSpeedMultiplier = 1.1f;
			Trait.ReloadTimeMultiplier = 1.1f;
			Built.Add(Trait);
		}

		// Flaw: trade-off flaws keep one small up beside the bigger down.
		{
			FMASurvivorTrait Trait = Make(TEXT("bad_knee"), TEXT("Bad Knee"), EMASurvivorTraitKind::Flaw, TEXT("pack_mule"), TEXT("warehouse_lifter"), TEXT("track_sprinter"));
			Trait.CardioModifier = -1;
			Trait.MaxStaminaModifier = -10.f;
			Trait.StaminaCostMultiplier = 1.15f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("poor_eyesight"), TEXT("Poor Eyesight"), EMASurvivorTraitKind::Flaw, TEXT("eagle_eyes"));
			Trait.ShootingModifier = -1;
			Trait.ScopeSwayMultiplier = 1.3f;
			Trait.RecoilMultiplier = 1.1f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("clumsy"), TEXT("Clumsy"), EMASurvivorTraitKind::Flaw, TEXT("quiet_step"), TEXT("scrapper"));
			Trait.FightingModifier = -1;
			Trait.MeleePowerMultiplier = 0.9f;
			Trait.CrouchNoiseMultiplier = 1.2f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("asthma"), TEXT("Asthma"), EMASurvivorTraitKind::Flaw, TEXT("track_sprinter"), TEXT("pack_mule"));
			Trait.CardioModifier = -1;
			Trait.MaxStaminaModifier = -15.f;
			Trait.StaminaCostMultiplier = 1.2f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("light_sleeper"), TEXT("Light Sleeper"), EMASurvivorTraitKind::Flaw, TEXT("night_owl"), TEXT("early_riser"), TEXT("restless"));
			Trait.WitsModifier = 1;
			Trait.MaxStaminaModifier = -10.f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("tremor"), TEXT("Tremor"), EMASurvivorTraitKind::Flaw, TEXT("steady_hands"), TEXT("tinkerer"));
			Trait.ShootingModifier = -1;
			Trait.ScopeSwayMultiplier = 1.25f;
			Trait.ReloadTimeMultiplier = 1.15f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("hot_temper"), TEXT("Hot Temper"), EMASurvivorTraitKind::Flaw, TEXT("steady_hands"), TEXT("quiet_step"), TEXT("cautious"));
			Trait.FightingModifier = 1;
			Trait.CrouchNoiseMultiplier = 1.2f;
			Trait.RecoilMultiplier = 1.15f;
			Built.Add(Trait);
		}
		{
			FMASurvivorTrait Trait = Make(TEXT("frail"), TEXT("Frail"), EMASurvivorTraitKind::Flaw, TEXT("pack_mule"), TEXT("warehouse_lifter"), TEXT("track_sprinter"));
			Trait.MaxHealthModifier = -15.f;
			Trait.FightingModifier = -1;
			Built.Add(Trait);
		}
		return Built;
	}();
	return Table;
}

const TArray<FMASurvivorTrait>& UMASurvivorPresetData::TraitTable() const
{
	return Traits.Num() > 0 ? Traits : DefaultTraitTable();
}

const FMASurvivorTrait* UMASurvivorPresetData::FindTrait(FName Id) const
{
	for (const FMASurvivorTrait& Trait : TraitTable())
	{
		if (Trait.Id == Id)
		{
			return &Trait;
		}
	}
	return nullptr;
}

bool UMASurvivorPresetData::TraitsConflict(const FMASurvivorTrait& A, const FMASurvivorTrait& B)
{
	return A.Id == B.Id || A.ConflictsWith.Contains(B.Id) || B.ConflictsWith.Contains(A.Id);
}

TArray<FName> UMASurvivorPresetData::RollTraitsFrom(FRandomStream& Random, const TArray<FMASurvivorTrait>& Table, int32 Count)
{
	TArray<FName> Out;
	if (Count <= 0 || Table.Num() == 0)
	{
		return Out;
	}
	// A shuffle of the whole table on the caller's stream, then the first non-conflicting ones: the same stream rolls the same traits.
	TArray<int32> Order;
	for (int32 I = 0; I < Table.Num(); ++I)
	{
		Order.Add(I);
	}
	for (int32 I = Order.Num() - 1; I > 0; --I)
	{
		Order.Swap(I, Random.RandRange(0, I));
	}
	TArray<const FMASurvivorTrait*> Taken;
	for (const int32 Index : Order)
	{
		if (Out.Num() >= Count)
		{
			break;
		}
		bool bConflict = false;
		for (const FMASurvivorTrait* One : Taken)
		{
			if (TraitsConflict(Table[Index], *One))
			{
				bConflict = true;
				break;
			}
		}
		if (!bConflict)
		{
			Taken.Add(&Table[Index]);
			Out.Add(Table[Index].Id);
		}
	}
	return Out;
}

TArray<FName> UMASurvivorPresetData::RollTraits(FRandomStream& Random, int32 Count) const
{
	return RollTraitsFrom(Random, TraitTable(), Count);
}

FMASurvivorTraitModifiers UMASurvivorPresetData::ModifiersFrom(const TArray<FMASurvivorTrait>& Table, const TArray<FName>& TraitIds)
{
	FMASurvivorTraitModifiers Mods;
	auto Multiply = [](float& Sum, float TraitMultiplier)
	{
		if (TraitMultiplier > 0.f)
		{
			Sum *= TraitMultiplier;
		}
	};
	for (const FName& Id : TraitIds)
	{
		const FMASurvivorTrait* Trait = nullptr;
		for (const FMASurvivorTrait& Candidate : Table)
		{
			if (Candidate.Id == Id)
			{
				Trait = &Candidate;
				break;
			}
		}
		if (!Trait)
		{
			continue; // an id the table does not know bends nothing
		}
		Mods.CardioModifier += Trait->CardioModifier;
		Mods.WitsModifier += Trait->WitsModifier;
		Mods.FightingModifier += Trait->FightingModifier;
		Mods.ShootingModifier += Trait->ShootingModifier;
		Mods.MaxHealthModifier += Trait->MaxHealthModifier;
		Mods.MaxStaminaModifier += Trait->MaxStaminaModifier;
		Multiply(Mods.StaminaCostMultiplier, Trait->StaminaCostMultiplier);
		Multiply(Mods.SearchSpeedMultiplier, Trait->SearchSpeedMultiplier);
		Multiply(Mods.CrouchNoiseMultiplier, Trait->CrouchNoiseMultiplier);
		Multiply(Mods.MeleePowerMultiplier, Trait->MeleePowerMultiplier);
		Multiply(Mods.RecoilMultiplier, Trait->RecoilMultiplier);
		Multiply(Mods.ReloadTimeMultiplier, Trait->ReloadTimeMultiplier);
		Multiply(Mods.ScopeSwayMultiplier, Trait->ScopeSwayMultiplier);
	}
	return Mods;
}

FMASurvivorTraitModifiers UMASurvivorPresetData::ModifiersFor(const TArray<FName>& TraitIds) const
{
	return ModifiersFrom(TraitTable(), TraitIds);
}
