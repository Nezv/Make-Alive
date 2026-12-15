#include "Dice.h"

#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/LODSyncComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GroomAsset.h"
#include "GroomBindingAsset.h"
#include "GroomComponent.h"
#include "Data/MADataRegistry.h"
#include "Data/MAFabricData.h"
#include "Data/MANames.h"
#include "Data/MASurvivorData.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "MASurvivorCharacter.h"
#include "MuCO/CustomizableObject.h"
#include "EngineUtils.h"
#include "Engine/Engine.h"
#include "HAL/IConsoleManager.h"
#include "Math/RandomStream.h"
#include "Misc/PackageName.h"
#include "Speed.h"
#include "Survival/MAPersonaRoller.h"

DEFINE_LOG_CATEGORY_STATIC(LogDice, Log, All);

namespace
{
	constexpr float Apart = 105.f, Away = 628.f;

	/** P011 (S119, SPECS 2.14): the ten melee poses of the new-game screen, poses 11 to 20: what each holds, and where it stands in the pose. From
	 *  assets/poses/melee_11_20/attachments.json (poses/melee/export_melee.py): the rig's world frame (X her left, -Y front, metres) turned into the
	 *  skeleton's mesh space (Y flipped, centimetres, the quaternion's x and z negated). The prop is fixed to the bone at runtime from where the posed bone is. */
	struct FMeleeItem
	{
		const TCHAR* Mesh;   // /Game/Authored/Animations/MenuPoses/Props/<Mesh>
		const TCHAR* Bone;   // what it is attached to
		float Loc[2][3];     // her, his: where the prop's origin (its butt) stands in the pose
		float Rot[2][4];     // her, his: x, y, z, w
	};
	struct FMeleePose
	{
		const TCHAR* Id;     // AS_Melee_<Number>_<Id> under MenuPoses/Her and MenuPoses/His
		int32 Number;
		TArray<FMeleeItem> Items;
	};
	const TArray<FMeleePose>& MeleeSet()
	{
		static const TArray<FMeleePose> Set = {
			{ TEXT("bat_shoulder"), 11, {
				{ TEXT("SM_baseball_bat"), TEXT("hand_r"), { { -22.44f, 21.81f, 114.58f }, { -25.85f, 22.89f, 121.35f } }, { { 0.35608f, 0.12805f, 0.04934f, 0.92432f }, { 0.35608f, 0.12805f, 0.04934f, 0.92432f } } }
			} },
			{ TEXT("crowbar_low"), 12, {
				{ TEXT("SM_crowbar"), TEXT("hand_r"), { { -21.50f, 0.80f, 91.40f }, { -24.14f, 2.25f, 96.34f } }, { { -0.63247f, 0.63245f, 0.31622f, 0.31622f }, { -0.63247f, 0.63245f, 0.31622f, 0.31622f } } }
			} },
			{ TEXT("machete_hip"), 13, {
				{ TEXT("SM_machete"), TEXT("hand_r"), { { -17.53f, 22.85f, 99.58f }, { -21.35f, 24.83f, 105.27f } }, { { -0.77280f, 0.12542f, 0.61409f, 0.09966f }, { -0.77280f, 0.12542f, 0.61409f, 0.09966f } } }
			} },
			{ TEXT("axe_shoulder"), 14, {
				{ TEXT("SM_fire_axe"), TEXT("hand_r"), { { -44.50f, 17.94f, 133.13f }, { -48.33f, 18.80f, 140.86f } }, { { 0.16196f, 0.58271f, -0.21325f, 0.76729f }, { 0.16196f, 0.58271f, -0.21325f, 0.76729f } } }
			} },
			{ TEXT("knife_lips"), 15, {
				{ TEXT("SM_kitchen_knife"), TEXT("hand_r"), { { 2.56f, 34.53f, 117.68f }, { 0.23f, 37.08f, 124.97f } }, { { 0.23374f, 0.05870f, 0.01414f, 0.97042f }, { 0.23374f, 0.05870f, 0.01413f, 0.97042f } } }
			} },
			{ TEXT("pipe_low"), 16, {
				{ TEXT("SM_lead_pipe"), TEXT("hand_r"), { { -30.00f, 20.00f, 96.00f }, { -32.77f, 22.18f, 101.51f } }, { { 0.70710f, 0.00000f, 0.70711f, 0.00001f }, { 0.70710f, 0.00000f, 0.70711f, 0.00001f } } }
			} },
			{ TEXT("sledge_rest"), 17, {
				{ TEXT("SM_sledgehammer"), TEXT("hand_r"), { { 2.00f, 22.00f, 88.00f }, { 0.08f, 24.38f, 92.64f } }, { { -0.98694f, -0.00000f, 0.00001f, 0.16107f }, { -0.98694f, -0.00000f, 0.00001f, 0.16107f } } }
			} },
			{ TEXT("shovel_lean"), 18, {
				{ TEXT("SM_shovel"), TEXT("hand_l"), { { 15.00f, 27.00f, 106.50f }, { 17.46f, 30.06f, 112.12f } }, { { 0.70538f, 0.70711f, 0.04932f, 0.00007f }, { 0.70538f, 0.70711f, 0.04932f, 0.00007f } } }
			} },
			{ TEXT("katana_low_guard"), 19, {
				{ TEXT("SM_katana"), TEXT("hand_r"), { { -18.81f, 30.14f, 89.05f }, { -22.22f, 33.60f, 95.23f } }, { { -0.22501f, 0.27989f, 0.93083f, 0.06766f }, { -0.22501f, 0.27989f, 0.93083f, 0.06767f } } }
			} },
			{ TEXT("tireiron_belt"), 20, {
				{ TEXT("SM_tire_iron"), TEXT("hand_r"), { { -26.80f, 6.91f, 98.04f }, { -29.78f, 7.89f, 102.95f } }, { { 0.69290f, -0.69711f, 0.14099f, 0.11856f }, { 0.69290f, -0.69711f, 0.14099f, 0.11856f } } },
				{ TEXT("SM_belt_loop"), TEXT("pelvis"), { { -4.85f, 2.70f, 92.25f }, { -4.85f, 2.98f, 92.82f } }, { { -0.02973f, 0.05288f, 0.06915f, 0.99576f }, { -0.02973f, 0.05288f, 0.06915f, 0.99576f } } }
			} },
		};
		return Set;
	}

	/** MA.MenuPoses: 1 the new-game screen's three stand in melee poses (S119), 0 in the idle they had. Built beside the idle: it stays until Nez passes the poses. */
	TAutoConsoleVariable<int32> CVarWearClothes(TEXT("MA.WearClothes"), 0, TEXT("0: survivors wear no garments, only the body (its painted underwear), until Nez remodels the clothes and Astra refits them to wave 2's bodies (12-14); 1: the clothes MA.Clothes picks."), ECVF_Default);
	TAutoConsoleVariable<int32> CVarW2BlackMap(TEXT("MA.W2BlackMap"), 0, TEXT("1: dark skin rolls wear wave 2's Black map (near black: its median is sRGB 0.14/0.07/0.05); 0: every roll wears the White map times the rolled tone, the same rule as the MetaHuman face, so face and body match (12-14)."), ECVF_Default);
	TAutoConsoleVariable<int32> CVarBodyW2(TEXT("MA.BodyW2"), 1, TEXT("1: survivors wear wave 2's body (SKM_W2, Astra) under the MetaHuman face and the sewn clothes; 0: the MetaHuman body, wave 3's wardrobe."), ECVF_Default);
	TAutoConsoleVariable<int32> CVarMenuPoses(TEXT("MA.MenuPoses"), 1, TEXT("0: the new-game survivors idle; 1: each stands in one of the ten melee poses with their weapon (S119)."), ECVF_Default);

	/** P270: MA.Names.Sample [count]: logs the first survivor's rolled name for seeds 1..count (default 10). */
	void NamesSample(const TArray<FString>& Args, UWorld* /*World*/)
	{
		const int32 Count = Args.Num() > 0 ? FMath::Max(0, FCString::Atoi(*Args[0])) : 10;
		for (int32 Seed = 1; Seed <= Count; ++Seed)
		{
			const TArray<FRolledSurvivor> Group = Dice::RollGroup(Seed);
			if (Group.Num() > 0)
			{
				UE_LOG(LogDice, Display, TEXT("NAMES sample seed %d: %s (%s, %s %s)"), Seed, *Group[0].FullName(), *Group[0].Culture.ToString(), *Group[0].GivenName, *Group[0].FamilyName);
			}
		}
	}

	FAutoConsoleCommandWithWorldAndArgs NamesSampleCommand(TEXT("MA.Names.Sample"), TEXT("MA.Names.Sample [count]: logs the first survivor's name rolled from seeds 1..count (default 10, P270)."), FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&NamesSample));

	// Tops, then bottoms, then the boots: the names of /Game/Dice/Clothes/SK_<name>, the sewn garments. What a survivor can be (the
	// models, hair, skin and hair tones, stats and the first clothes' colours) is in the survivor preset assets (S123).
	const TCHAR* const Garments[] = { TEXT("tee"), TEXT("shirt"), TEXT("hoodie"), TEXT("jacket_work"), TEXT("jacket_leather"),
		TEXT("jeans"), TEXT("skirt"), TEXT("boots") };

	FLinearColor SkinToneOf(const UMASurvivorPresetData* Preset, int32 Idx)
	{
		return Preset && Preset->SkinTones.IsValidIndex(Idx) ? Preset->SkinTones[Idx] : FLinearColor::White;
	}

	FLinearColor ClothToneOf(const UMASurvivorPresetData* Preset, int32 Idx)
	{
		return Preset && Preset->Wave1ClothTones.IsValidIndex(Idx) ? Preset->Wave1ClothTones[Idx] : FLinearColor::Gray;
	}

	/** Bottoms and skirts keep to the quieter of the cloth tones: BottomColour picks among those. */
	FLinearColor BottomToneOf(const UMASurvivorPresetData* Preset, int32 Idx)
	{
		return Preset && Preset->Wave1BottomToneIndices.IsValidIndex(Idx) ? ClothToneOf(Preset, Preset->Wave1BottomToneIndices[Idx]) : FLinearColor::Gray;
	}

	FLinearColor BootToneOf(const UMASurvivorPresetData* Preset, int32 Idx)
	{
		return Preset && Preset->Wave1BootTones.IsValidIndex(Idx) ? Preset->Wave1BootTones[Idx] : FLinearColor::Gray;
	}

	UMaterialInstanceDynamic* Own(UMeshComponent* Mesh, int32 Slot)
	{
		return Mesh->CreateAndSetMaterialInstanceDynamic(Slot);
	}
}

bool Dice::HasMen()
{
	// Cached only once true: before the data assets are loaded a false must not stick.
	static bool bThere = false;
	if (bThere)
	{
		return true;
	}
	bool bFound;
	if (const UMASurvivorPresetData* Male = MAData::FindSurvivorPreset(true))
	{
		bFound = !Male->CharacterClass.IsNull()
			&& FPackageName::DoesPackageExist(Male->CharacterClass.ToSoftObjectPath().GetLongPackageName())
			&& FPackageName::DoesPackageExist(TEXT("/Game/Dice/Male/Clothes/SK_tee"));
	}
	else
	{
		bFound = FPackageName::DoesPackageExist(TEXT("/Game/Characters/Hero/MetaHumans/MHC_HeroMale/BP_MHC_HeroMale"))
			&& FPackageName::DoesPackageExist(TEXT("/Game/Dice/Male/Clothes/SK_tee"));
	}
	bThere = bFound;
	return bFound;
}

FMutableWardrobeLook Dice::WardrobeFor(const FRolledSurvivor& Who)
{
	FMutableWardrobeLook Look;
	Look.InnerTop = TEXT("Polo"); // the one top of wave 3 so far
	Look.OuterLayer = Who.Top >= Fabric::WorkJacket ? TEXT("Overcoat") : TEXT("None"); // the jackets' wearers (wave 1's tops 3 and 4)
	Look.Bottoms = TEXT("Jeans");
	Look.Footwear = TEXT("Boots");
	Look.Headwear = TEXT("None");
	Look.Dirt = FMath::Clamp(Who.Dirt, 0.f, 1.f);
	// The dyes of the roll: a coat takes the jacket's dye, and the polo under it the under-shirt's; otherwise the polo has its own.
	const bool bCoat = Look.OuterLayer != TEXT("None");
	const FMAFabricRolled& Polo = bCoat && Who.UnderLook.Fabric >= 0 ? Who.UnderLook : Who.ClothTop2;
	if (Polo.Fabric >= 0)
	{
		Look.FabricTint = Polo.A;
	}
	if (bCoat && Who.ClothTop2.Fabric >= 0)
	{
		Look.TintOuterLayer = Who.ClothTop2.A;
	}
	if (Who.ClothBottom2.Fabric >= 0)
	{
		Look.TintBottoms = Who.ClothBottom2.A;
	}
	if (Who.ClothBoots2.Fabric >= 0)
	{
		Look.TintFootwear = Who.ClothBoots2.A;
	}
	return Look;
}

float UDiceWardrobe::BuiltHeightOf(const FRolledSurvivor& Who)
{
	const UMASurvivorPresetData* Preset = MAData::FindSurvivorPreset(Who.bMale);
	return Preset ? Preset->BuiltHeightCm : (Who.bMale ? BuiltHeightMan : BuiltHeight);
}

/** P270: the rolled name in its culture's order; empty when nobody rolled one (MANames::Compose owns the order). */
FString FRolledSurvivor::FullName() const
{
	return MANames::Compose(Culture, GivenName, FamilyName);
}

int32 Dice::RollCitySeed()
{
	return 1 + FMath::RandRange(0, 999998); // P292: positive like a survivor seed, from the menu's own stream
}

TArray<FRolledSurvivor> Dice::RollGroup(int32 Seed)
{
	FRandomStream Random(Seed);
	FRandomStream Dyes(Seed * 7919 + 17); // wave 2's own, so that a seed rolls the same people and wave 1 clothes as before
	const UMASurvivorPresetData* FemalePreset = MAData::FindSurvivorPreset(false);
	const UMASurvivorPresetData* MalePreset = MAData::FindSurvivorPreset(true);
	TArray<FRolledSurvivor> Group;
	for (int32 I = 0; I < 3; ++I)
	{
		FRolledSurvivor One;
		One.bMale = Random.RandRange(0, 1) == 1 && HasMen(); // women and men alike (S117)
		// P270 (SPECS 2.17): the name right after sex is decided, from this survivor's own stream (Seed + index,
		// salted apart from the persona's), so a seed's looks, base stars and traits stay as they were. No two of
		// the three share a family name: a clash re-rolls from the same stream (relatives are not rolled, not now).
		{
			// The persona roller's pattern (MAPersonaRoller HashName): hash the letters, not a name-table hash, so
			// the same seed rolls the same name on every machine, apart from the persona stream (Seed + index + traits).
			uint32 NameHash = HashCombineFast(static_cast<uint32>(Seed), GetTypeHash(I));
			for (const TCHAR* Ch = TEXT("Names"); *Ch; ++Ch)
			{
				NameHash = HashCombineFast(NameHash, static_cast<uint32>(*Ch));
			}
			FRandomStream NameStream(static_cast<int32>(NameHash));
			MANames::FRolled Name = MANames::Roll(NameStream, !One.bMale);
			for (int32 Attempt = 0; Attempt < 16; ++Attempt)
			{
				bool bClash = false;
				for (const FRolledSurvivor& Already : Group)
				{
					bClash |= !Already.FamilyName.IsEmpty() && Already.FamilyName.Equals(Name.FamilyName, ESearchCase::IgnoreCase);
				}
				if (!bClash)
				{
					break;
				}
				Name = MANames::Roll(NameStream, !One.bMale);
			}
			One.GivenName = Name.GivenName;
			One.FamilyName = Name.FamilyName;
			One.Culture = Name.Culture;
		}
		const UMASurvivorPresetData* Preset = One.bMale && MalePreset ? MalePreset : FemalePreset;
		One.Height = Preset ? Random.FRandRange(Preset->MinHeightCm, Preset->MaxHeightCm)
			: (One.bMale ? Random.FRandRange(ShortestMan, TallestMan) : Random.FRandRange(Shortest, Tallest));
		const int32 BeardCount = Preset ? Preset->BeardGrooms.Num() : 0; // Beard 0 is clean-shaven, 1 to BeardCount the grooms
		One.Beard = One.bMale && BeardCount > 0 && Random.FRand() < Preset->BeardChance ? Random.RandRange(1, BeardCount) : 0;
		const int32 SkinCount = Preset && Preset->SkinTones.Num() > 0 ? Preset->SkinTones.Num() : Skins;
		One.Skin = Random.RandRange(0, SkinCount - 1);
		One.Dirt = FMath::Max(0.f, Random.FRandRange(-0.3f, 0.9f));
		One.Eyes = Random.RandRange(0, EyeColours - 1);
		const int32 HairCount = Preset && Preset->HairMeshes.Num() > 0 ? Preset->HairMeshes.Num() : Preset && Preset->HairGrooms.Num() > 0 ? Preset->HairGrooms.Num() : Hairs;
		One.Hair = Random.RandRange(0, HairCount - 1);
		One.HairColour = Preset ? Preset->RollHairToneIndex(Random) : 0; // dark is common, white rare: the weights are the preset's
		One.Top = Random.RandRange(0, Tops - 1);
		const int32 ClothCount = Preset && Preset->Wave1ClothTones.Num() > 0 ? Preset->Wave1ClothTones.Num() : ClothColours;
		One.TopColour = Random.RandRange(0, ClothCount - 1);
		One.Bottom = (Preset ? Random.FRand() < Preset->SkirtChance : (!One.bMale && Random.RandRange(0, 9) >= 8)) ? 1 : 0; // mostly trousers; a skirt is hers
		const int32 BottomToneCount = Preset && Preset->Wave1BottomToneIndices.Num() > 0 ? Preset->Wave1BottomToneIndices.Num() : 1;
		One.BottomColour = Random.RandRange(0, BottomToneCount - 1);
		const int32 BootCount = Preset && Preset->Wave1BootTones.Num() > 0 ? Preset->Wave1BootTones.Num() : BootColours;
		One.BootColour = Random.RandRange(0, BootCount - 1);
		One.ClothTop2 = Fabric::Roll(One.Top <= Fabric::Shirt ? Fabric::Polo : One.Top, Dyes); // wave 2: no jacket, a polo (SPECS 5.25)
		One.ClothBottom2 = Fabric::Roll(Fabric::Jeans + One.Bottom, Dyes);
		One.ClothBoots2 = Fabric::Roll(Fabric::Boots, Dyes);
		One.Age = Preset ? Random.RandRange(Preset->MinAge, FMath::Max(Preset->MinAge, Preset->MaxAge)) : Random.RandRange(18, 45); // the one face there is stays young
		One.Cardio = Preset ? Preset->RollSkillStars(Random, Preset->MinCardio, Preset->MaxCardio) : 1;
		One.Wits = Preset ? Preset->RollSkillStars(Random, Preset->MinWits, Preset->MaxWits) : 1;
		One.Fighting = Preset ? Preset->RollSkillStars(Random, Preset->MinFighting, Preset->MaxFighting) : 1;
		One.Shooting = Preset ? Preset->RollSkillStars(Random, Preset->MinShooting, Preset->MaxShooting) : 1;
		// P109: two non-conflicting traits from the main stream, after the stars, so a seed's looks, age and base
		// stars are as before (the dyes keep their own stream below). Their star modifiers land on the rolled
		// stars here, clamped 0 to 7 (the skills component clamps into 1 to 7 on spawn); the cap points ride on
		// the profile for the attributes hookup, and the multipliers are read through TraitModifiersFor.
		One.Traits = Preset ? Preset->RollTraits(Random, 2)
			: UMASurvivorPresetData::RollTraitsFrom(Random, UMASurvivorPresetData::DefaultTraitTable(), 2);
		const FMASurvivorTraitModifiers TraitMods = Preset ? Preset->ModifiersFor(One.Traits)
			: UMASurvivorPresetData::ModifiersFrom(UMASurvivorPresetData::DefaultTraitTable(), One.Traits);
		One.Cardio = FMath::Clamp(One.Cardio + TraitMods.CardioModifier, 0, 7);
		One.Wits = FMath::Clamp(One.Wits + TraitMods.WitsModifier, 0, 7);
		One.Fighting = FMath::Clamp(One.Fighting + TraitMods.FightingModifier, 0, 7);
		One.Shooting = FMath::Clamp(One.Shooting + TraitMods.ShootingModifier, 0, 7);
		One.TraitMaxHealthModifier = TraitMods.MaxHealthModifier;
		One.TraitMaxStaminaModifier = TraitMods.MaxStaminaModifier;
		// P216: the persona grows from the two traits above on its own stream (Seed + index), so a seed's looks,
		// base stars and traits are as before; only the background's nudges land on the stars, clamped with them.
		ApplyPersonaRoll(One, Seed, I);
		static const int32 UnderOf[] = { Fabric::Tee, Fabric::Henley, Fabric::Shirt };
		One.Under = Dyes.RandRange(0, UE_ARRAY_COUNT(UnderOf) - 1); // from the dyes' stream: the rest of a seed's roll stays as it was
		One.UnderLook = Fabric::Roll(UnderOf[One.Under], Dyes);
		One.Wardrobe = WardrobeFor(One);
		One.bHasWardrobe = true;
		Group.Add(One);
	}
	return Group;
}

FMAPersonaRoll Dice::ApplyPersonaRoll(FRolledSurvivor& Who, int32 Seed, int32 SurvivorIndex, FName District)
{
	Who.Persona = MAPersonaRoller::Roll(Seed, SurvivorIndex, Who.bMale, District, Who.Traits);
	Who.Cardio = FMath::Clamp(Who.Cardio + Who.Persona.CardioNudge, 0, 7);
	Who.Wits = FMath::Clamp(Who.Wits + Who.Persona.WitsNudge, 0, 7);
	Who.Fighting = FMath::Clamp(Who.Fighting + Who.Persona.FightingNudge, 0, 7);
	Who.Shooting = FMath::Clamp(Who.Shooting + Who.Persona.ShootingNudge, 0, 7);
	return Who.Persona;
}

FMASurvivorTraitModifiers Dice::TraitModifiersFor(const FRolledSurvivor& Who)
{
	const UMASurvivorPresetData* Preset = MAData::FindSurvivorPreset(Who.bMale);
	return Preset ? Preset->ModifiersFor(Who.Traits)
		: UMASurvivorPresetData::ModifiersFrom(UMASurvivorPresetData::DefaultTraitTable(), Who.Traits);
}

TArray<TTuple<FText, EMASurvivorTraitKind>> Dice::TraitLinesFor(const FRolledSurvivor& Who)
{
	TArray<TTuple<FText, EMASurvivorTraitKind>> Lines;
	const UMASurvivorPresetData* Preset = MAData::FindSurvivorPreset(Who.bMale);
	const TArray<FMASurvivorTrait>& Table = Preset ? Preset->TraitTable() : UMASurvivorPresetData::DefaultTraitTable();
	for (const FName& Id : Who.Traits)
	{
		for (const FMASurvivorTrait& Trait : Table)
		{
			if (Trait.Id == Id)
			{
				Lines.Add(MakeTuple(Trait.DisplayText, Trait.Kind));
				break;
			}
		}
	}
	return Lines;
}

TArray<int32> Dice::MeleePoseDeal(const TArray<FRolledSurvivor>& Group)
{
	// Seeded by what the roll made (the group does not carry its seed), so that the same roll stands in the same poses on every machine; a shuffle of
	// the ten and the first of them for the first, so that no two of the three share a pose.
	uint32 Hash = 0x9E3779B9u;
	for (const FRolledSurvivor& Who : Group)
	{
		for (const int32 Part : { Who.bMale ? 1 : 0, Who.Beard, Who.Skin, Who.Eyes, Who.Hair, Who.HairColour, Who.Top, Who.TopColour, Who.Bottom, Who.BottomColour,
			Who.Age, FMath::RoundToInt(Who.Height * 10.f) })
		{
			Hash = HashCombineFast(Hash, GetTypeHash(Part));
		}
	}
	FRandomStream Stream(static_cast<int32>(Hash));
	TArray<int32> Order;
	for (int32 I = 0; I < MeleePoses; ++I)
	{
		Order.Add(I);
	}
	for (int32 I = MeleePoses - 1; I > 0; --I)
	{
		Order.Swap(I, Stream.RandRange(0, I));
	}
	Order.SetNum(FMath::Min(Group.Num(), MeleePoses));
	return Order;
}

bool UDiceWardrobe::LoadKit(bool bMale)
{
	const UMASurvivorPresetData* Preset = MAData::FindSurvivorPreset(bMale);
	if (!Preset)
	{
		UE_LOG(LogDice, Warning, TEXT("DICE no survivor preset for %s"), bMale ? TEXT("men") : TEXT("women"));
		return false;
	}
	FDiceKit Kit;
	const FString Folder = bMale ? TEXT("/Game/Dice/Male") : TEXT("/Game/Dice");
	Kit.Who = Preset->CharacterClass.LoadSynchronous();
	Kit.Shape = Preset->BodyMesh.LoadSynchronous();
	if (!Kit.Who || !Kit.Shape)
	{
		return false;
	}
	Kit.Wave2Body = Preset->Wave2Body.LoadSynchronous();
	for (const TSoftObjectPtr<UMaterialInterface>& Skin : Preset->Wave2BodySkins)
	{
		Kit.Wave2Skins.Add(Skin.LoadSynchronous());
	}
	// The order of the preset's HairGrooms is the order of Hair; the first is the one the person was built with.
	for (int32 I = 0; I < Preset->HairGrooms.Num(); ++I)
	{
		Kit.Grooms.Add(Preset->HairGrooms[I].LoadSynchronous());
		Kit.Bindings.Add(Preset->HairBindings.IsValidIndex(I) ? Preset->HairBindings[I].LoadSynchronous() : nullptr);
	}
	// HS01: Astra's roster, when the preset has it: the roll's Hair indexes these and the scalp groom stays hidden.
	for (int32 I = 0; I < Preset->HairMeshes.Num(); ++I)
	{
		USkeletalMesh* Mesh = Preset->HairMeshes[I].LoadSynchronous();
		if (!Mesh)
		{
			Kit.HairMeshes.Empty(); // a missing one: the grooms stand in for all of them, never half and half
			Kit.HairMeshMaterials.Empty();
			break;
		}
		Kit.HairMeshes.Add(Mesh);
		Kit.HairMeshMaterials.Add(Preset->HairMeshMaterials.IsValidIndex(I) ? Preset->HairMeshMaterials[I].LoadSynchronous() : nullptr);
	}
	if (bMale)
	{
		Kit.BeardGrooms.Add(nullptr); // 0: none
		Kit.BeardBindings.Add(nullptr);
		for (int32 I = 0; I < Preset->BeardGrooms.Num(); ++I)
		{
			Kit.BeardGrooms.Add(Preset->BeardGrooms[I].LoadSynchronous());
			Kit.BeardBindings.Add(Preset->BeardBindings.IsValidIndex(I) ? Preset->BeardBindings[I].LoadSynchronous() : nullptr);
		}
	}
	for (const TCHAR* Name : Garments)
	{
		Kit.Clothes.Add(LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%s/Clothes/SK_%s.SK_%s"), *Folder, Name, Name)));
	}
	Kit.Jeans2 = LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%s/Clothes/SK_jeans2.SK_jeans2"), *Folder)); // may be missing: wave 1 never asks
	for (const TCHAR* Name : { TEXT("tee2"), TEXT("henley2"), TEXT("flannel2"), TEXT("polo2") })
	{
		Kit.Tops2.Add(LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%s/Clothes/SK_%s.SK_%s"), *Folder, Name, Name)));
	}
	for (const TCHAR* Name : { TEXT("hoodie_j2"), TEXT("jacket_work_j2"), TEXT("jacket_leather_j2") }) // tops 2 to 4
	{
		Kit.OverJeans2.Add(LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%s/Clothes/SK_%s.SK_%s"), *Folder, Name, Name)));
	}
	for (const TCHAR* Name : { TEXT("tee2_u"), TEXT("henley2_u"), TEXT("flannel2_u") })
	{
		Kit.Under2.Add(LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%s/Clothes/SK_%s.SK_%s"), *Folder, Name, Name)));
	}
	Kit.HairLook = Preset->HairMaterial.LoadSynchronous();
	Kits.Add(Kit);
	return true;
}

namespace
{
	/** MA.Clothes changed in a running game: everybody in it is dressed again (the survivors of the street, the three of the new-game screen). */
	void DressEveryoneAgain(IConsoleVariable*)
	{
		if (!GEngine)
		{
			return;
		}
		for (const FWorldContext& Context : GEngine->GetWorldContexts())
		{
			UWorld* World = Context.World();
			if (!World)
			{
				continue;
			}
			for (TActorIterator<ASurvivorCharacter> It(World); It; ++It)
			{
				It->ReapplyAppearance();
			}
			for (TActorIterator<ADiceStage> It(World); It; ++It)
			{
				It->Redress();
			}
		}
	}
}

bool UDiceWardrobe::Load()
{
	static bool bWatching = false;
	if (!bWatching)
	{
		bWatching = true;
		if (IConsoleVariable* Clothes = IConsoleManager::Get().FindConsoleVariable(TEXT("MA.Clothes")))
		{
			Clothes->SetOnChangedCallback(FConsoleVariableDelegate::CreateStatic(&DressEveryoneAgain));
		}
		CVarMenuPoses.AsVariable()->SetOnChangedCallback(FConsoleVariableDelegate::CreateStatic(&DressEveryoneAgain));
	}
	DirtLayer = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Dice/M_Dirt.M_Dirt"));
	if (!DirtLayer || !LoadKit(false))
	{
		UE_LOG(LogDice, Warning, TEXT("DICE no models: she or /Game/Dice (%d) is not in this build"), DirtLayer != nullptr);
		return false;
	}
	if (Dice::HasMen() && !LoadKit(true))
	{
		UE_LOG(LogDice, Warning, TEXT("DICE his model did not load: the women only"));
	}
	// S118's fabrics, shared by both: without them (no -Dice since) wave 2 falls back to wave 1.
	for (int32 F = 0; F < Fabric::Count; ++F)
	{
		const UMAFabricData* FData = Fabric::DataForFabric(F);
		UMaterialInterface* Material = FData && !FData->BaseMaterial.IsNull() ? FData->BaseMaterial.LoadSynchronous() : nullptr;
		if (!Material)
		{
			UE_LOG(LogDice, Warning, TEXT("DICE fabric %s has no data asset or base material: /Game/Dice/Fabric stands in"), Fabric::Name(F));
			Material = LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/Dice/Fabric/MI_G_%s.MI_G_%s"), Fabric::Name(F), Fabric::Name(F)));
		}
		Fabrics.Add(Material);
	}
	// The eye colours other than her own, as dress.py makes them: left's, then right's. His are the same pattern and colour.
	for (const TCHAR* Side : { TEXT("L"), TEXT("R") })
	{
		for (int32 Colour = 1; Colour < Dice::EyeColours; ++Colour)
		{
			IrisLooks.Add(LoadObject<UTexture>(nullptr, *FString::Printf(TEXT("/Game/Dice/Eyes/T_Iris%s_%d.T_Iris%s_%d"), Side, Colour, Side, Colour)));
		}
	}
	return true;
}

AActor* UDiceWardrobe::Spawn(UWorld& World, const FTransform& At, bool bMale) const
{
	FActorSpawnParameters How;
	How.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	return World.SpawnActor<AActor>(Kit(bMale).Who, At, How);
}

ADiceStage::ADiceStage()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

AActor* ADiceStage::Camera() const
{
	return View;
}

void ADiceStage::Light(const FRotator& From, float Lux, const FLinearColor& Colour, bool bShadows, int32 Priority)
{
	ADirectionalLight* One = GetWorld()->SpawnActor<ADirectionalLight>(FVector(0, 0, 400), From);
	if (UDirectionalLightComponent* Of = One ? Cast<UDirectionalLightComponent>(One->GetLightComponent()) : nullptr)
	{
		Of->SetMobility(EComponentMobility::Movable);
		Of->SetIntensity(Lux);
		Of->SetLightColor(Colour);
		Of->SetCastShadows(bShadows);
		Of->SetForwardShadingPriority(Priority); // one main light, the key: it is the one that lights the dirt layer
	}
}

bool ADiceStage::Build()
{
	Wardrobe = NewObject<UDiceWardrobe>(this);
	Idle = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle.MM_Idle"));
	if (!Wardrobe->Load())
	{
		return false;
	}

	View = GetWorld()->SpawnActor<ACameraActor>();
	View->GetCameraComponent()->bConstrainAspectRatio = false;
	Look(-1);
	// A studio on black: a warm key from the front left, a cool fill from the right, an edge from behind,
	// and a soft one from the camera with no shadows, so that faces read under a fringe.
	Light(FRotator(-32, 145, 0), 4.2f, FLinearColor(1.f, 0.94f, 0.86f), true, 1);
	Light(FRotator(-8, 222, 0), 1.1f, FLinearColor(0.78f, 0.85f, 1.f));
	Light(FRotator(-28, 20, 0), 5.0f, FLinearColor(0.85f, 0.9f, 1.f));
	Light(FRotator(-6, 180, 0), 2.2f, FLinearColor(1.f, 0.96f, 0.92f), false);
	// As off a pale floor, or the shadows under chins and chests are holes.
	Light(FRotator(35, 180, 0), 1.3f, FLinearColor(1.f, 0.93f, 0.86f), false);

	for (int32 Slot = 0; Slot < 3; ++Slot)
	{
		People.Add(nullptr);
		Men.Add(false);
		if (!Place(Slot, false))
		{
			return false;
		}
	}
	return true;
}

AActor* ADiceStage::Place(int32 Slot, bool bMale)
{
	if (People[Slot])
	{
		People[Slot]->Destroy();
	}
	// The camera looks down -X, so +Y is its left. They face +Y as built: turned to face the camera.
	AActor* Person = Wardrobe->Spawn(*GetWorld(), FTransform(FRotator(0, -90, 0), FVector(0, (1 - Slot) * Apart, 0)), bMale);
	People[Slot] = Person;
	Men[Slot] = bMale;
	if (!Person)
	{
		return nullptr;
	}
	if (ULODSyncComponent* Levels = Person->FindComponentByClass<ULODSyncComponent>())
	{
		Levels->ForcedLOD = 0; // the screen is theirs: full detail
	}
	Pose(Slot); // the idle, or the melee pose the deal gave them (P011)
	return Person;
}

void ADiceStage::Pose(int32 Slot)
{
	USkeletalMeshComponent* Body = People.IsValidIndex(Slot) && People[Slot] ? UDiceWardrobe::Part(People[Slot], TEXT("Body")) : nullptr;
	if (!Body)
	{
		return;
	}
	if (Held.Num() <= Slot)
	{
		Held.SetNum(Slot + 1);
	}
	for (UStaticMeshComponent* Old : Held[Slot].Items)
	{
		if (IsValid(Old))
		{
			Old->DestroyComponent();
		}
	}
	Held[Slot].Items.Reset();

	const bool bMale = Men.IsValidIndex(Slot) && Men[Slot];
	const TArray<FMeleePose>& Set = MeleeSet();
	const int32 Which = Poses.IsValidIndex(Slot) ? Poses[Slot] : -1;
	UAnimSequence* Clip = nullptr;
	if (Which >= 0 && Set.IsValidIndex(Which))
	{
		Clip = LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("/Game/Authored/Animations/MenuPoses/%s/AS_Melee_%d_%s.AS_Melee_%d_%s"),
			bMale ? TEXT("His") : TEXT("Her"), Set[Which].Number, Set[Which].Id, Set[Which].Number, Set[Which].Id));
	}
	if (!Clip)
	{
		if (Idle) // MA.MenuPoses 0, or their content is not in this build (tools/unreal/characters/poses/import_menu_poses.py)
		{
			Body->PlayAnimation(Idle, true);
			Body->SetPosition(1.3f * Slot, false); // not breathing in step
		}
		return;
	}

	// One frame, held: the bones as the pose has them now, so that what they hold can be fixed to a bone where the hand is.
	Body->PlayAnimation(Clip, true);
	Body->SetPosition(0.f, false);
	if (UAnimSingleNodeInstance* Node = Body->GetSingleNodeInstance())
	{
		Node->SetPlayRate(0.f);
	}
	Body->TickAnimation(0.f, false);
	Body->RefreshBoneTransforms();
	UMaterialInterface* Steel = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	for (const FMeleeItem& Item : Set[Which].Items)
	{
		const int32 Bone = Body->GetBoneIndex(Item.Bone);
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Authored/Animations/MenuPoses/Props/%s.%s"), Item.Mesh, Item.Mesh));
		if (Bone == INDEX_NONE || !Mesh)
		{
			UE_LOG(LogDice, Warning, TEXT("DICE pose %d: no %s or no bone %s"), Set[Which].Number, Item.Mesh, Item.Bone);
			continue;
		}
		const int32 Sex = bMale ? 1 : 0;
		const FTransform Stands(FQuat(Item.Rot[Sex][0], Item.Rot[Sex][1], Item.Rot[Sex][2], Item.Rot[Sex][3]), FVector(Item.Loc[Sex][0], Item.Loc[Sex][1], Item.Loc[Sex][2]));
		UStaticMeshComponent* Held_ = NewObject<UStaticMeshComponent>(People[Slot], NAME_None, RF_Transient);
		Held_->SetMobility(EComponentMobility::Movable);
		Held_->SetStaticMesh(Mesh);
		Held_->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		if (Steel)
		{
			UMaterialInstanceDynamic* Grey = UMaterialInstanceDynamic::Create(Steel, Held_);
			Grey->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.09f, 0.09f, 0.1f));
			Held_->SetMaterial(0, Grey);
		}
		Held_->RegisterComponent();
		Held_->AttachToComponent(Body, FAttachmentTransformRules::KeepRelativeTransform, Item.Bone);
		Held_->SetRelativeTransform(Stands.GetRelativeTransform(Body->GetBoneTransform(Bone, FTransform::Identity)));
		Held[Slot].Items.Add(Held_);
	}
}

void ADiceStage::Swatch(int32 Which)
{
	for (AActor* One : People)
	{
		if (One)
		{
			One->SetActorHiddenInGame(Which >= 0);
		}
	}
	if (Patch)
	{
		Patch->SetActorHiddenInGame(Which < 0);
	}
	if (Which < 0 || !Wardrobe || !View)
	{
		return;
	}
	if (!Patch)
	{
		// A metre of plane, whose UV runs 0 to 1 over it: a metre, as the garments' flat pattern is (M_Garment).
		AStaticMeshActor* Sheet = GetWorld()->SpawnActor<AStaticMeshActor>(FVector(0, 0, 112), FRotator(-90, 0, 0));
		Sheet->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
		Sheet->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")));
		Sheet->GetStaticMeshComponent()->SetCastShadow(false);
		Patch = Sheet;
	}
	if (UMaterialInstanceDynamic* Look = Wardrobe->Swatched(this, Fabric::Swatch(Which, 0)))
	{
		Cast<AStaticMeshActor>(Patch)->GetStaticMeshComponent()->SetMaterial(0, Look);
	}
	View->SetActorLocationAndRotation(FVector(60, 0, 112), FRotator(0, 180, 0));
	View->GetCameraComponent()->SetFieldOfView(40.f);
}

void ADiceStage::Look(int32 Who)
{
	if (!View)
	{
		return;
	}
	if (Who < 0)
	{
		// Feet at three quarters of the way down the screen: the stats go under them.
		View->SetActorLocationAndRotation(FVector(Away, 0, 112), FRotator(-4.3f, 180, 0));
		View->GetCameraComponent()->SetFieldOfView(40.f);
	}
	else
	{
		const float Tall = Shown.IsValidIndex(Who) ? Shown[Who].Height : 170.f; // the eyes are higher on a tall man
		View->SetActorLocationAndRotation(FVector(190, (1 - Who) * Apart, 155 + (Tall - 170.f) * 0.92f), FRotator(0, 180, 0));
		View->GetCameraComponent()->SetFieldOfView(20.f);
	}
}

void ADiceStage::JeansView(int32 Which)
{
	for (int32 Slot = 0; Slot < People.Num(); ++Slot)
	{
		if (People[Slot])
		{
			People[Slot]->SetActorHiddenInGame(Slot != 1);
		}
	}
	AActor* One = People.IsValidIndex(1) ? People[1] : nullptr;
	if (!One || !View || Which < 0 || Which > 9)
	{
		return;
	}
	const float K = (Shown.IsValidIndex(1) ? Shown[1].Height : 170.f) / 170.f;
	// The person turns (the lights stay where they are); the camera stays on the +X side looking down -X.
	struct FView { float Yaw, Lateral, Up, Away, Fov; };
	static const FView Views[10] = {
		{ -90.f, 0.f, 63.f, 360.f, 38.f },   // front
		{ 180.f, 0.f, 63.f, 360.f, 38.f },   // side
		{ 90.f, 0.f, 63.f, 360.f, 38.f },    // back
		{ -135.f, 0.f, 63.f, 360.f, 38.f },  // three quarters
		{ -90.f, -12.f, 101.f, 85.f, 32.f }, // the front pocket and the waistband
		{ -90.f, 0.f, 95.f, 85.f, 32.f },    // the fly
		{ 90.f, 9.f, 88.f, 85.f, 32.f },     // a back pocket
		{ -90.f, -9.f, 15.f, 80.f, 34.f },   // the hem
		{ 90.f, 0.f, 47.f, 95.f, 34.f },     // behind the knees
		{ 180.f, 0.f, 47.f, 95.f, 34.f } };  // the knee from the side
	const FView& V = Views[Which];
	for (const TCHAR* Slot : { TEXT("Top"), TEXT("Under") }) // the jeans alone: a top would hide the waistband and the pockets
	{
		if (USkeletalMeshComponent* Top = UDiceWardrobe::Part(One, Slot))
		{
			Top->SetHiddenInGame(true);
		}
	}
	One->SetActorRotation(FRotator(0, V.Yaw, 0));
	const float Lift = Shown.IsValidIndex(1) && Shown[1].bMale && Which >= 4 && Which <= 6 ? -8.f : 0.f; // his waistband sits 8 cm lower than hers (jeans2.json)
	View->SetActorLocationAndRotation(FVector(V.Away, V.Lateral * K, (V.Up + Lift) * K), FRotator(0, 180, 0));
	View->GetCameraComponent()->SetFieldOfView(V.Fov);
}

void ADiceStage::TopsView(int32 Which)
{
	for (int32 Slot = 0; Slot < People.Num(); ++Slot)
	{
		if (People[Slot])
		{
			People[Slot]->SetActorHiddenInGame(Slot != 1);
		}
	}
	AActor* One = People.IsValidIndex(1) ? People[1] : nullptr;
	if (!One || !View || Which < 0 || Which > 7)
	{
		return;
	}
	const float K = (Shown.IsValidIndex(1) ? Shown[1].Height : 170.f) / 170.f;
	struct FView { float Yaw, Lateral, Up, Away, Fov; };
	static const FView Views[8] = {
		{ -90.f, 0.f, 118.f, 230.f, 34.f },  // front
		{ -135.f, 0.f, 118.f, 230.f, 34.f }, // three quarters
		{ 90.f, 0.f, 118.f, 230.f, 34.f },   // back
		{ -120.f, 0.f, 138.f, 62.f, 30.f },  // the collar, from a little to the side (tops v3: 146 up framed the bare neck)
		{ -90.f, 0.f, 118.f, 90.f, 36.f },   // the placket and the chest
		{ -90.f, -22.f, 82.f, 80.f, 32.f },  // the cuff
		{ -90.f, 0.f, 98.f, 90.f, 36.f },    // the hem
		{ 90.f, 0.f, 138.f, 85.f, 34.f } }; // the back of the shoulders
	const FView& V = Views[Which];
	One->SetActorRotation(FRotator(0, V.Yaw, 0));
	View->SetActorLocationAndRotation(FVector(V.Away, V.Lateral * K, V.Up * K), FRotator(0, 180, 0));
	View->GetCameraComponent()->SetFieldOfView(V.Fov);
}

USkeletalMeshComponent* UDiceWardrobe::Part(AActor* Person, const TCHAR* Name)
{
	TInlineComponentArray<USkeletalMeshComponent*> Meshes(Person);
	for (USkeletalMeshComponent* Mesh : Meshes)
	{
		if (Mesh->GetName() == Name)
		{
			return Mesh;
		}
	}
	return nullptr;
}

void UDiceWardrobe::Wear(AActor* Person, const TCHAR* Slot, USkeletalMesh* Mesh, const FLinearColor& Colour, const Fabric::FRolled& Look, bool bBoots) const
{
	USkeletalMeshComponent* Body = Part(Person, TEXT("Body"));
	USkeletalMeshComponent* Cloth = Part(Person, Slot);
	if (!Body)
	{
		return;
	}
	if (!Cloth)
	{
		Cloth = NewObject<USkeletalMeshComponent>(Person, Slot);
		Cloth->SetupAttachment(Body);
		Cloth->RegisterComponent();
		Cloth->bUseAttachParentBound = true;
	}
	if (CVarWearClothes.GetValueOnGameThread() == 0)
	{
		Mesh = nullptr; // MA.WearClothes 0: the slot stays, empty
	}
	Cloth->EmptyOverrideMaterials(); // from the mesh's own material, whichever wave this survivor wore before
	if (Cloth->GetSkeletalMeshAsset() != Mesh)
	{
		Cloth->SetSkeletalMesh(Mesh);
		Cloth->SetLeaderPoseComponent(Body, true);
	}
	const bool bFabric = Fabric::Wave() >= 2 && Fabrics.IsValidIndex(Look.Fabric) && Fabrics[Look.Fabric];
	const UMAFabricData* FData = !Look.AssetId.IsNone() ? MAData::FindFabric(Look.AssetId) : Fabric::DataForFabric(Look.Fabric);
	const float TileScale = FData ? FData->TilesPerMScale : (bBoots ? 0.3f : 1.f);
	for (int32 I = 0; Mesh && I < Cloth->GetNumMaterials(); ++I)
	{
		if (bFabric)
		{
			// S118: the fabric's instance, in this garment's dyes, with the folds the garment already has (wave 1's own Normal).
			UTexture* Folds = nullptr;
			UTexture* Stitches = nullptr; // wave 2's own meshes: their seams, stitches and pockets (the detail map)
			if (const UMaterialInterface* Now = Cloth->GetMaterial(I))
			{
				if (Now->GetName() == TEXT("M_Hardware")) // rivets and buttons: plain steel, no dye
				{
					continue;
				}
				if (!Now->GetTextureParameterValue(FName(TEXT("FoldNormal")), Folds) || !Folds)
				{
					Now->GetTextureParameterValue(FName(TEXT("Normal")), Folds);
				}
				Now->GetTextureParameterValue(FName(TEXT("DetailMap")), Stitches);
			}
			UMaterialInstanceDynamic* Made = UMaterialInstanceDynamic::Create(Fabrics[Look.Fabric], Cloth);
			Cloth->SetMaterial(I, Made);
			Made->SetVectorParameterValue(TEXT("Colour"), Look.A);
			Made->SetVectorParameterValue(TEXT("Colour2"), Look.B);
			Made->SetVectorParameterValue(TEXT("Colour3"), Look.C);
			// Only jeans and boots are stitched in tan, the material's own thread: a shirt is sewn in its cloth's colour (the fabric asset's bMatchThreadToCloth).
			if (FData && FData->bMatchThreadToCloth)
			{
				Made->SetVectorParameterValue(TEXT("Thread"), Look.A * 0.72f);
			}
			if (Folds)
			{
				Made->SetTextureParameterValue(TEXT("FoldNormal"), Folds);
			}
			if (Stitches)
			{
				Made->SetTextureParameterValue(TEXT("DetailMap"), Stitches);
			}
			if (!FMath::IsNearlyEqual(TileScale, 1.f)) // the boots' flat pattern is the whole boot, not metres: a tile a hand across
			{
				float Per = 10.f;
				Fabrics[Look.Fabric]->GetScalarParameterValue(FName(TEXT("TilesPerM")), Per);
				Made->SetScalarParameterValue(TEXT("TilesPerM"), Per * TileScale);
			}
		}
		else if (UMaterialInstanceDynamic* Own_ = Own(Cloth, I))
		{
			Own_->SetVectorParameterValue(TEXT("Colour"), Colour);
		}
	}
}

UMaterialInstanceDynamic* UDiceWardrobe::Swatched(UObject* Outer, const Fabric::FRolled& Look) const
{
	if (!Fabrics.IsValidIndex(Look.Fabric) || !Fabrics[Look.Fabric])
	{
		return nullptr;
	}
	UMaterialInstanceDynamic* Made = UMaterialInstanceDynamic::Create(Fabrics[Look.Fabric], Outer);
	Made->SetVectorParameterValue(TEXT("Colour"), Look.A);
	Made->SetVectorParameterValue(TEXT("Colour2"), Look.B);
	Made->SetVectorParameterValue(TEXT("Colour3"), Look.C);
	return Made;
}

void ADiceStage::Show(const TArray<FRolledSurvivor>& Group)
{
	Shown = Group;
	Poses.Init(-1, 3);
	if (CVarMenuPoses.GetValueOnGameThread() > 0)
	{
		const TArray<int32> Deal = Dice::MeleePoseDeal(Group);
		for (int32 Slot = 0; Slot < Deal.Num() && Slot < 3; ++Slot)
		{
			Poses[Slot] = Deal[Slot];
		}
	}
	for (int32 Slot = 0; Slot < People.Num() && Slot < Group.Num(); ++Slot)
	{
		if (Men[Slot] != Group[Slot].bMale && !Place(Slot, Group[Slot].bMale))
		{
			continue;
		}
		People[Slot]->SetActorScale3D(FVector(Group[Slot].Height / UDiceWardrobe::BuiltHeightOf(Group[Slot])));
		Wardrobe->Dress(People[Slot], Group[Slot], true);
		// A body whose mesh was swapped (the wardrobe's merged mesh, or the first back) forgets its pose: stand them in it again, now and when Mutable's update lands.
		USkeletalMeshComponent* Body = UDiceWardrobe::Part(People[Slot], TEXT("Body"));
		if (Body)
		{
			auto Replay = [Stage = TWeakObjectPtr<ADiceStage>(this), Slot]()
			{
				if (Stage.IsValid())
				{
					Stage->Pose(Slot);
				}
			};
			Replay();
			UMutableWardrobeComponent* Mutable = People[Slot]->FindComponentByClass<UMutableWardrobeComponent>();
			if (Mutable && Mutable->IsBuilt() && !Mutable->ComponentHasTag(TEXT("IdleBound")))
			{
				Mutable->ComponentTags.Add(TEXT("IdleBound"));
				Mutable->OnUpdatedNative.AddLambda([Replay](bool) { Replay(); });
			}
		}
	}
}

bool ADiceStage::BuildAndRoll(int32 Seed)
{
	if (!Build())
	{
		return false;
	}
	Show(Dice::RollGroup(Seed));
	return true;
}

void ADiceStage::Reroll(int32 Seed)
{
	if (Wardrobe)
	{
		Show(Dice::RollGroup(Seed));
	}
}

void ADiceStage::Redress()
{
	if (Wardrobe && Shown.Num() > 0)
	{
		const TArray<FRolledSurvivor> Again = Shown;
		Show(Again);
	}
}

FLinearColor UDiceWardrobe::TopColour(const FRolledSurvivor& Who)
{
	return ClothToneOf(MAData::FindSurvivorPreset(Who.bMale), Who.TopColour);
}

FString UDiceWardrobe::Describe(const FRolledSurvivor& Who)
{
	const UMASurvivorPresetData* Preset = MAData::FindSurvivorPreset(Who.bMale);
	const FString Hair = Preset && Preset->HairTones.IsValidIndex(Who.HairColour) ? Preset->HairTones[Who.HairColour].Name.ToString() : FString(TEXT("Dark"));
	static const TCHAR* const Colour[Dice::ClothColours] = { TEXT("charcoal"), TEXT("olive"), TEXT("blue"), TEXT("rust"), TEXT("sand"),
		TEXT("white"), TEXT("burgundy"), TEXT("grey"), TEXT("teal"), TEXT("black") };
	static const TCHAR* const Top[Dice::Tops] = { TEXT("tee"), TEXT("shirt"), TEXT("long top"), TEXT("long jacket"), TEXT("short jacket") };
	if (Fabric::Wave() >= 2 && Who.ClothTop2.Fabric >= 0)
	{
		return FString::Printf(TEXT("%s hair%s, %s %s"), *Hair, Who.Beard > 0 ? TEXT(" and beard") : TEXT(""), *Who.ClothTop2.Word,
			Who.Top <= Fabric::Shirt ? TEXT("polo shirt") : Top[FMath::Clamp(Who.Top, 0, Dice::Tops - 1)]);
	}
	return FString::Printf(TEXT("%s hair%s, %s %s"), *Hair, Who.Beard > 0 ? TEXT(" and beard") : TEXT(""),
		Colour[FMath::Clamp(Who.TopColour, 0, Dice::ClothColours - 1)], Top[FMath::Clamp(Who.Top, 0, Dice::Tops - 1)]);
}

bool UDiceWardrobe::WearsMutable(const AActor* Person)
{
	const UMutableWardrobeComponent* Wardrobe = Person ? Person->FindComponentByClass<UMutableWardrobeComponent>() : nullptr;
	return Wardrobe && Wardrobe->IsBuilt();
}

bool UDiceWardrobe::PrepareMutable(AActor* Person, const FRolledSurvivor& Who) const
{
	USkeletalMeshComponent* Body = Part(Person, TEXT("Body"));
	if (!Body)
	{
		return false;
	}
	const TCHAR* Path = Who.bMale ? TEXT("/Game/Authored/Characters/Mutable/CO_Survivor_Pilot_M.CO_Survivor_Pilot_M")
		: TEXT("/Game/Authored/Characters/Mutable/CO_Survivor_Pilot_F.CO_Survivor_Pilot_F");
	UCustomizableObject* CO = LoadObject<UCustomizableObject>(nullptr, Path, nullptr, LOAD_Quiet | LOAD_NoWarn);
#if WITH_EDITOR
	if (CO && !CO->IsCompiled())
	{
		UMutableGraphLib::CompileNow(CO, false);	// an editor session has the COs uncompiled; a cooked game carries them compiled
	}
#endif
	if (!CO || !CO->IsCompiled())
	{
		static bool bWarned = false;
		UE_CLOG(!bWarned, LogDice, Warning, TEXT("DICE wave 3: %s %s: wave 2 stands in"), Path, CO ? TEXT("is not compiled") : TEXT("is not in this build"));
		bWarned = true;
		return false;
	}
	UMutableWardrobeComponent* Wardrobe = Person->FindComponentByClass<UMutableWardrobeComponent>();
	if (!Wardrobe)
	{
		Wardrobe = NewObject<UMutableWardrobeComponent>(Person, TEXT("Wardrobe"));
		Person->AddInstanceComponent(Wardrobe);
		Wardrobe->RegisterComponent();
	}
	if (!Wardrobe->IsBuilt())
	{
		// What wave 1 or 2 put on the body (their dyed skin, the dirt layer) is not the wardrobe's body's.
		Body->EmptyOverrideMaterials();
		for (int32 I = 0; I < Body->GetNumMaterials(); ++I)
		{
			Body->SetOverlayMaterial(static_cast<UMaterialInterface*>(nullptr), true, I);
		}
	}
	Wardrobe->Object = CO;
	return Wardrobe->Build(CO, Body);
}

void UDiceWardrobe::ReleaseMutable(AActor* Person)
{
	if (UMutableWardrobeComponent* Wardrobe = Person ? Person->FindComponentByClass<UMutableWardrobeComponent>() : nullptr)
	{
		if (Wardrobe->IsBuilt())
		{
			Wardrobe->Release();
			if (USkeletalMeshComponent* Body = Part(Person, TEXT("Body")))
			{
				Body->EmptyOverrideMaterials(); // the wardrobe's materials were the mesh's own; wave 1 and 2 dye the original again
			}
		}
	}
}

void UDiceWardrobe::Dress(AActor* Person, const FRolledSurvivor& Who, bool bCloseUp) const
{
	const FDiceKit& Kit = this->Kit(Who.bMale);
	const UMASurvivorPresetData* Preset = MAData::FindSurvivorPreset(Who.bMale);
	const FLinearColor SkinTone = SkinToneOf(Preset, Who.Skin);
	// Wave 3 (S127): the Mutable wardrobe's merged mesh is the body; where it cannot be had, the person wears wave 2.
	// HS01: wave 2's body is not the Mutable wardrobe's: where it is worn, the sewn clothes of wave 2 dress it.
	USkeletalMeshComponent* Torso = Part(Person, TEXT("Body"));
	const bool bW2Body = Torso && CVarBodyW2.GetValueOnGameThread() != 0 && Kit.Wave2Body && Kit.Wave2Skins.Num() > 0 && Kit.Wave2Skins[0];
	const bool bMutable = !bW2Body && Fabric::Wave() == 3 && PrepareMutable(Person, Who);
	if (!bMutable)
	{
		ReleaseMutable(Person);
	}
	if (bW2Body)
	{
		if (Torso->GetSkeletalMeshAsset() != Kit.Wave2Body)
		{
			Torso->SetSkeletalMesh(Kit.Wave2Body);
			Torso->HideBoneByName(TEXT("head"), PBO_None); // the MetaHuman face stays; the welded head is under it
			TInlineComponentArray<USkeletalMeshComponent*> Followers(Person);
			for (USkeletalMeshComponent* Follower : Followers)
			{
				if (Follower != Torso && Follower->LeaderPoseComponent.Get() == Torso)
				{
					Follower->SetLeaderPoseComponent(Torso, true); // its bone map was made for the old mesh
				}
			}
		}
	}
	else if (Torso && Kit.Wave2Body && Torso->GetSkeletalMeshAsset() == Kit.Wave2Body && Kit.Shape)
	{
		Torso->SetSkeletalMesh(Kit.Shape); // MA.BodyW2 0 in a running game: the MetaHuman body again
		Torso->EmptyOverrideMaterials();
	}
	// Skin: the face's and the body's own materials, tinted alike, with the dirt over both.
	// HS01: the dark rolls on wave 2's body use its Black map, whose own colour is already dark; the multiplier is eased there (a root of the ratio
	// to the map's tone) and the face's follows, so that face and body meet at the neck in the same brown instead of the face going black.
	const bool bW2Black = bW2Body && CVarW2BlackMap.GetValueOnGameThread() != 0 && Preset && Who.Skin >= Preset->Wave2BlackFromSkin && Kit.Wave2Skins.IsValidIndex(1) && Kit.Wave2Skins[1];
	auto Ease = [](const FLinearColor& C, float Power) { return FLinearColor(FMath::Pow(C.R, Power), FMath::Pow(C.G, Power), FMath::Pow(C.B, Power), 1.f); };
	const FLinearColor FaceTone = bW2Black ? Ease(SkinTone, 0.5f) : SkinTone;
	for (const TCHAR* Name : { TEXT("Body"), TEXT("Face") })
	{
		USkeletalMeshComponent* Mesh = Part(Person, Name);
		if (bW2Body && Mesh && Mesh == Torso)
		{
			// Wave 2's body: the White or Black map, the dice tone as the same multiplier the face has (the Black map is already its tone's darkness), the dirt in its own material.
			const bool bBlack = bW2Black;
			FLinearColor Multiply = SkinTone;
			if (bBlack && Preset->SkinTones.IsValidIndex(Preset->Wave2BlackFromSkin))
			{
				const FLinearColor Base = Preset->SkinTones[Preset->Wave2BlackFromSkin];
				Multiply = Ease(FLinearColor(SkinTone.R / Base.R, SkinTone.G / Base.G, SkinTone.B / Base.B, 1.f), 0.5f);
			}
			Mesh->EmptyOverrideMaterials();
			for (int32 I = 0; I < Mesh->GetNumMaterials(); ++I)
			{
				Mesh->SetMaterial(I, Kit.Wave2Skins[bBlack ? 1 : 0]);
				UMaterialInstanceDynamic* Made = Own(Mesh, I);
				Made->SetVectorParameterValue(TEXT("Basecolor Global Multiply Post-Bake"), Multiply);
				Made->SetScalarParameterValue(TEXT("Dirt"), Who.Dirt);
				Mesh->SetOverlayMaterial(static_cast<UMaterialInterface*>(nullptr), true, I);
			}
			continue;
		}
		if (!Mesh || (bMutable && FCString::Strcmp(Name, TEXT("Body")) == 0)) // the body's skin and dirt are the wardrobe's (DirtAmount, its baked skin)
		{
			continue;
		}
		for (int32 I = 0; I < Mesh->GetNumMaterials(); ++I)
		{
			const UMaterialInterface* Now = Mesh->GetMaterial(I);
			const FString Base = Now && Now->GetMaterial() ? Now->GetMaterial()->GetName() : FString();
			if (Base == TEXT("M_skin_unified_baked"))
			{
				if (!bMutable) // the wardrobe's body has its baked tone, which the face keeps too
				{
					Own(Mesh, I)->SetVectorParameterValue(TEXT("Basecolor Global Multiply Post-Bake"), FaceTone);
				}
			}
			else if (Base == TEXT("M_eye_eyeball_unified"))
			{
				// Her eyes are built with the colour baked into a picture, so another colour is another picture.
				UMaterialInstanceDynamic* Eye = Own(Mesh, I);
				const int32 Side = Eye->Parent->GetName().Contains(TEXT("EyeL")) ? 0 : 1;
				UTexture* Iris = nullptr;
				if (Who.Eyes > 0)
				{
					Iris = IrisLooks[Side * (Dice::EyeColours - 1) + Who.Eyes - 1];
				}
				else
				{
					Eye->Parent->GetTextureParameterValue(FName(TEXT("Iris Basecolor Baked")), Iris);
				}
				if (Iris)
				{
					Eye->SetTextureParameterValue(TEXT("Iris Basecolor Baked"), Iris);
				}
			}
		}
		// The dirt lies on the skin alone: not on eyes, teeth or lashes.
		UMaterialInstanceDynamic* Grime = Who.Dirt > 0.01f ? UMaterialInstanceDynamic::Create(DirtLayer, Mesh) : nullptr;
		if (Grime)
		{
			Grime->SetScalarParameterValue(TEXT("Dirt"), Who.Dirt);
		}
		for (int32 I = 0; I < Mesh->GetNumMaterials(); ++I)
		{
			const UMaterialInterface* Now = Mesh->GetMaterial(I);
			if (Now && Now->GetMaterial() && Now->GetMaterial()->GetName() == TEXT("M_skin_unified_baked"))
			{
				Mesh->SetOverlayMaterial(Grime, true, I);
			}
		}
	}

	// Hair: the style, then its colour, and the brows with it.
	const FMASurvivorHairTone Tone = Preset && Preset->HairTones.IsValidIndex(Who.HairColour) ? Preset->HairTones[Who.HairColour] : FMASurvivorHairTone();
	if (Who.bMale)
	{
		// His beard is a groom of its own on his head, made when the first bearded man is dressed and hidden on a clean-shaven one.
		TInlineComponentArray<UGroomComponent*> Grooms(Person);
		UGroomComponent* Scalp = nullptr;
		UGroomComponent* Chin = nullptr;
		for (UGroomComponent* One : Grooms)
		{
			if (One->GetName() == TEXT("Hair"))
			{
				Scalp = One;
			}
			else if (One->GetName() == TEXT("Beard"))
			{
				Chin = One;
			}
		}
		const bool bWants = Kit.BeardGrooms.IsValidIndex(Who.Beard) && Kit.BeardGrooms[Who.Beard] && Kit.BeardBindings[Who.Beard];
		if (bWants && !Chin && Scalp)
		{
			Chin = NewObject<UGroomComponent>(Person, TEXT("Beard"));
			Chin->SetupAttachment(Scalp->GetAttachParent(), Scalp->GetAttachSocketName());
			Chin->RegisterComponent();
		}
		if (Chin)
		{
			Chin->SetVisibility(bWants);
			if (bWants && Chin->GroomAsset != Kit.BeardGrooms[Who.Beard])
			{
				Chin->EmptyOverrideMaterials();
				Chin->SetGroomAsset(Kit.BeardGrooms[Who.Beard], Kit.BeardBindings[Who.Beard]);
				Chin->SetForcedLOD(bCloseUp ? 0 : -1);
			}
		}
	}
	// HS01: the parametric hair roster. The hair skeleton's bones are not turned like the MetaHuman's (a leader pose would swing the hair 90 degrees
	// about the head), so the hair is one rigid piece on the face's head bone: attached at the "head" socket, with the head's reference pose taken back off.
	// The sway bones stay in reference pose. The MetaHuman scalp groom is hidden while it is worn; eyebrows, lashes and the beard keep theirs.
	USkeletalMeshComponent* HairFace = Part(Person, TEXT("Face"));
	const bool bHairMesh = Kit.HairMeshes.IsValidIndex(Who.Hair) && Kit.HairMeshes[Who.Hair] && HairFace && HairFace->GetSkeletalMeshAsset();
	USkeletalMeshComponent* HairBody = bHairMesh ? HairFace : nullptr;
	USkeletalMeshComponent* HairMesh = Part(Person, TEXT("HairMesh"));
	if (bHairMesh)
	{
		if (!HairMesh)
		{
			HairMesh = NewObject<USkeletalMeshComponent>(Person, TEXT("HairMesh"));
			HairMesh->SetupAttachment(HairFace, TEXT("head"));
			HairMesh->RegisterComponent();
			HairMesh->bUseAttachParentBound = true;
		}
		if (HairMesh->GetSkeletalMeshAsset() != Kit.HairMeshes[Who.Hair])
		{
			HairMesh->SetSkeletalMesh(Kit.HairMeshes[Who.Hair]);
		}
		const FReferenceSkeleton& Ref = HairFace->GetSkeletalMeshAsset()->GetRefSkeleton();
		FTransform HeadAtRest = FTransform::Identity;
		for (int32 Bone = Ref.FindBoneIndex(TEXT("head")); Bone != INDEX_NONE; Bone = Ref.GetParentIndex(Bone))
		{
			HeadAtRest = HeadAtRest * Ref.GetRefBonePose()[Bone];
		}
		HairMesh->SetRelativeTransform(HeadAtRest.Inverse());
		HairMesh->SetVisibility(true);
		HairMesh->EmptyOverrideMaterials();
		UMaterialInterface* Style = Kit.HairMeshMaterials.IsValidIndex(Who.Hair) ? Kit.HairMeshMaterials[Who.Hair] : nullptr;
		for (int32 I = 0; I < HairMesh->GetNumMaterials(); ++I)
		{
			if (Style)
			{
				HairMesh->SetMaterial(I, Style);
			}
			if (UMaterialInstanceDynamic* Strands = Own(HairMesh, I))
			{
				Strands->SetScalarParameterValue(TEXT("hairMelanin"), Tone.Melanin);
				Strands->SetScalarParameterValue(TEXT("hairRedness"), Tone.Redness);
				Strands->SetScalarParameterValue(TEXT("WhiteAmount"), Tone.White);
				Strands->SetVectorParameterValue(TEXT("hairDye"), FLinearColor::White); // no dye: the tone alone
				Strands->SetScalarParameterValue(TEXT("HairLength"), 1.f);
			}
		}
	}
	else if (HairMesh)
	{
		HairMesh->SetVisibility(false); // this person's roll has no mesh hair (the groom fallback): the hair mesh of a previous roll goes
	}
	TInlineComponentArray<UGroomComponent*> Hairs(Person);
	for (UGroomComponent* Hair : Hairs)
	{
		if (!bCloseUp)
		{
			Speed::StreetHair(*Hair); // lashes too: they have no flat version and are not drawn from there
		}
		const bool bHead = Hair->GetName() == TEXT("Hair");
		if (!bHead && Hair->GetName() != TEXT("Eyebrows") && Hair->GetName() != TEXT("Beard"))
		{
			continue;
		}
		if (bHead && bHairMesh && HairBody)
		{
			Hair->SetVisibility(false); // HS01: the mesh hair is worn instead
			continue;
		}
		if (bHead)
		{
			Hair->SetVisibility(true);
		}
		if (bHead && Kit.Grooms.IsValidIndex(Who.Hair) && Kit.Bindings.IsValidIndex(Who.Hair) && Kit.Grooms[Who.Hair] && Kit.Bindings[Who.Hair]
			&& Hair->GroomAsset != Kit.Grooms[Who.Hair])
		{
			Hair->EmptyOverrideMaterials();
			Hair->SetGroomAsset(Kit.Grooms[Who.Hair], Kit.Bindings[Who.Hair]);
			Hair->SetForcedLOD(bCloseUp ? 0 : -1); // in the street her hair thins with distance
		}
		const TArray<FName> Slots = Hair->GetMaterialSlotNames();
		for (int32 I = 0; I < Hair->GetNumMaterials(); ++I)
		{
			// Her strand material goes on strands only: the flat strips and the far-off shell have their own.
			const FString Slot = Slots.IsValidIndex(I) ? Slots[I].ToString() : FString();
			const bool bStrands = !Slot.Contains(TEXT("Cards")) && !Slot.Contains(TEXT("Helmet"));
			if (bHead && bStrands && Kit.HairLook && !Cast<UMaterialInstanceDynamic>(Hair->GetMaterial(I)))
			{
				Hair->SetMaterial(I, Kit.HairLook);
			}
			if (UMaterialInstanceDynamic* Strands = Own(Hair, I))
			{
				Strands->SetScalarParameterValue(TEXT("hairMelanin"), Tone.Melanin);
				Strands->SetScalarParameterValue(TEXT("hairRedness"), Tone.Redness);
				Strands->SetScalarParameterValue(TEXT("WhiteAmount"), Tone.White);
			}
		}
	}

	if (bMutable)
	{
		// The sewn garments of waves 1 and 2 stay off once the wardrobe's polo, coat, jeans and boots are in the body's mesh.
		// Until its first update is done (seconds, asynchronous) they stay on, so nobody stands there in underwear.
		auto TakeOffSewn = [](AActor* Who2)
		{
			for (const TCHAR* Slot : { TEXT("Top"), TEXT("Under"), TEXT("Bottom"), TEXT("Boots") })
			{
				if (USkeletalMeshComponent* Cloth = Part(Who2, Slot))
				{
					Cloth->SetSkeletalMesh(nullptr);
				}
			}
		};
		bool bWaiting = false;
		if (UMutableWardrobeComponent* Wardrobe = Person->FindComponentByClass<UMutableWardrobeComponent>())
		{
			Wardrobe->Apply(Who.bHasWardrobe ? Who.Wardrobe : Dice::WardrobeFor(Who));
			bWaiting = !Wardrobe->HasMesh();
			if (bWaiting && !Wardrobe->ComponentHasTag(TEXT("SewnOffBound")))
			{
				Wardrobe->ComponentTags.Add(TEXT("SewnOffBound"));
				Wardrobe->OnUpdatedNative.AddWeakLambda(Wardrobe, [Weak = TWeakObjectPtr<AActor>(Person), TakeOffSewn](bool bOk)
				{
					if (bOk && Weak.IsValid() && Fabric::Wave() == 3)
					{
						TakeOffSewn(Weak.Get());
					}
				});
			}
		}
		if (!bWaiting)
		{
			TakeOffSewn(Person);
			return;
		}
	}
	USkeletalMesh* Top = Kit.Clothes[Who.Top];
	const bool bJeans2 = Fabric::Wave() >= 2 && Who.Bottom == 0 && Kit.Jeans2;
	if (bJeans2 && Kit.OverJeans2.IsValidIndex(Who.Top - 2) && Kit.OverJeans2[Who.Top - 2])
	{
		Top = Kit.OverJeans2[Who.Top - 2];
	}
	if (Fabric::Wave() >= 2) // S118 step 3: wave 2's inner tops, the other tops stay wave 1's until step 4
	{
		// A tee or a shirt worn by itself is a polo (SPECS 5.25); the tee, henley and flannel wait to go under a jacket.
		const int32 Inner = Who.Inner >= 0 ? Who.Inner : (Who.Top <= Fabric::Shirt ? 3 : -1);
		if (Kit.Tops2.IsValidIndex(Inner) && Kit.Tops2[Inner])
		{
			Top = Kit.Tops2[Inner];
		}
	}
	Wear(Person, TEXT("Top"), Top, ClothToneOf(Preset, Who.TopColour), Who.ClothTop2);
	// An open jacket has a shirt under it (SPECS 5.25): without one it hung over a bare chest.
	const bool bOpen = Fabric::Wave() >= 2 && Who.Inner < 0 && (Who.Top == Fabric::WorkJacket || Who.Top == Fabric::LeatherJacket);
	Wear(Person, TEXT("Under"), bOpen && Kit.Under2.IsValidIndex(Who.Under) ? Kit.Under2[Who.Under].Get() : nullptr, ClothToneOf(Preset, 7), // wave 1's grey
		Who.UnderLook.Fabric >= 0 ? Who.UnderLook : Fabric::Swatch(Fabric::Jersey, 1));
	USkeletalMesh* Bottom = Kit.Clothes[Dice::Tops + Who.Bottom];
	if (bJeans2) // S118: wave 2's jeans, wave 1's stay as they are
	{
		Bottom = Kit.Jeans2;
	}
	Wear(Person, TEXT("Bottom"), Bottom, BottomToneOf(Preset, Who.BottomColour), Who.ClothBottom2);
	Wear(Person, TEXT("Boots"), Kit.Clothes[Dice::Tops + Dice::Bottoms], BootToneOf(Preset, Who.BootColour), Who.ClothBoots2, true);
}
