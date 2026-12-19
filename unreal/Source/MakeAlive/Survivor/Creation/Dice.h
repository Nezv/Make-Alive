#pragma once

#include "CoreMinimal.h"
#include "City/Generate/MACityLayout.h"
#include "Survivor/Creation/Fabric.h"
#include "Survivor/Creation/MutableWardrobe.h"
#include "GameFramework/Actor.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "UObject/Object.h"
#include "Data/MASurvivorData.h"
#include "Survivor/Creation/MAPersonaRoller.h"
#include "Templates/Tuple.h"
#include "Dice.generated.h"

class ACameraActor;
class UAnimSequence;
class UGroomAsset;
class UGroomBindingAsset;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMeshComponent;
class USkeletalMesh;
class USkeletalMeshComponent;

/** One rolled survivor: how they look (S104: what can change while the game runs) and what they can do (S030). Women and men (S117). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FRolledSurvivor
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	bool bMale = false;

	/** P270 (SPECS 2.17): this survivor's rolled name (MANames, from names.json): given name, family name and culture ("french", ...), rolled right after sex on the survivor's own seeded stream. Empty on a profile nobody rolled a name for. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	FString GivenName;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	FString FamilyName;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	FName Culture;

	/** P270: the full name in the culture's order (family first for Japanese and Chinese); empty when no name was rolled. */
	FString FullName() const;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 Beard = 0;      // 0: none; men only, from the Beards of tools/P258_Clothes_WaveThree/characters/dice/setup.py

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	float Height = 170.f; // cm

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 Skin = 1;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	float Dirt = 0.f;     // 0 to 1

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 Eyes = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 Hair = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 HairColour = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 Top = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 TopColour = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 Bottom = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 BottomColour = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 BootColour = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 Inner = -1;      // wave 2 only, for the pictures: 0 the tee, 1 the henley, 2 the button shirt, whatever Top is (-1: Top decides: the tee, the shirt)

	// wave 2 (S118): the fabric and dyes of the top, the bottom and the boots, worn when MA.Clothes is 2
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	FMAFabricRolled ClothTop2;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	FMAFabricRolled ClothBottom2;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	FMAFabricRolled ClothBoots2;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 Under = 0;           // wave 2: what is under an open jacket: 0 the tee, 1 the henley, 2 the button shirt (SPECS 5.25)

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	FMAFabricRolled UnderLook;

	/** Wave 3 (S127, MA.Clothes 3): what the Mutable wardrobe puts on this person. Rolled with them, so that every machine of a game dresses them alike; unset (bHasWardrobe false), Dice::WardrobeFor makes it from the rest. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	bool bHasWardrobe = false;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	FMutableWardrobeLook Wardrobe;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 Age = 25;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 Cardio = 1;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 Wits = 1;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 Fighting = 1;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	int32 Shooting = 1; // stars, 0 to 5 from the preset, then the traits' modifiers (clamped 0 to 7, P109)

	/** P109: the two trait ids this survivor rolled (from the preset's trait table; trait words, not the survivor's own name: that is MANames', P270). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	TArray<FName> Traits;

	/** P109: the traits' points on the preset base MaxHealth, summed at roll time; the spawn hookup in the attributes adds it (P109 report). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	float TraitMaxHealthModifier = 0.f;

	/** P109: the traits' points on the preset base MaxStamina, summed at roll time; the spawn hookup in the attributes adds it (P109 report). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	float TraitMaxStaminaModifier = 0.f;

	/** P216 (SPECS 2.15): the rolled persona (background and mind, from the seeded 20 and the traits above). bHasPersona false when nobody rolled one. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Survivor")
	FMAPersonaRoll Persona;

	FMAFabricRolled& Cloth2At(int32 Idx)
	{
		return Idx == 0 ? ClothTop2 : (Idx == 1 ? ClothBottom2 : ClothBoots2);
	}
	const FMAFabricRolled& Cloth2At(int32 Idx) const
	{
		return Idx == 0 ? ClothTop2 : (Idx == 1 ? ClothBottom2 : ClothBoots2);
	}
};

/** The three New Game chose, carried to the street. Kept only while the game runs: nothing is saved yet. */
UCLASS()
class MAKEALIVE_API USurvivorGroup : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	UPROPERTY()
	TArray<FRolledSurvivor> Chosen;

	/** P292: the city seed New Game rolled for this game (shown on the dice screen; the Dev page can type
	 *  one instead). Carried across the level change like Chosen; the runtime-city loader reads it there.
	 *  0 while nobody rolled one. */
	UPROPERTY()
	int32 CitySeed = 0;

	/** The layout the Map Dice screen previewed for PreviewLayoutSeed: the runtime loader reuses it, so what was
	 *  previewed is exactly what is built. */
	bool bHasPreviewLayout = false;
	int32 PreviewLayoutSeed = 0;
	FMACityLayout PreviewLayout;
};

namespace Dice
{
	constexpr int32 Skins = 6, EyeColours = 5, Hairs = 10, HairColours = 8, Tops = 5, Bottoms = 2, ClothColours = 10, BootColours = 3;
	constexpr int32 Beards = 7; // none and six
	/** Nez 12-17: every survivor, either sex, is 165 cm give or take 3. The built heights (BuiltHeightOf) only set the scale: a man built at 178.9 shrinks a little, nobody is stretched tall. */
	constexpr float Shortest = 162.f, Tallest = 168.f;
	constexpr float ShortestMan = Shortest, TallestMan = Tallest;

	/** True when the man's model and his dice content are in this build (-Hero with hero_male.json, then -Dice): the roll draws men only then. */
	MAKEALIVE_API bool HasMen();

	/** The wave 3 look of a person: polo, jeans and boots, the overcoat for a jacket's wearer, the dyes of the roll, the dirt. */
	MAKEALIVE_API FMutableWardrobeLook WardrobeFor(const FRolledSurvivor& Who);

	/** The same seed rolls the same three (S030). */
	MAKEALIVE_API TArray<FRolledSurvivor> RollGroup(int32 Seed);

	/** P292: a fresh city seed for New Game (positive, like the survivor seeds the menu rolls). */
	MAKEALIVE_API int32 RollCitySeed();

	/** P109: the summed modifiers of a rolled survivor's traits (from their preset's trait table, else the built-in 24). */
	MAKEALIVE_API FMASurvivorTraitModifiers TraitModifiersFor(const FRolledSurvivor& Who);

	/** P109: a rolled survivor's traits as the cards show them (display text and kind, in roll order; unknown ids skipped). */
	MAKEALIVE_API TArray<TTuple<FText, EMASurvivorTraitKind>> TraitLinesFor(const FRolledSurvivor& Who);

	/**
	 * P216: rolls Who's persona from Seed + SurvivorIndex (MAPersonaRoller), stores it on Who and adds its
	 * skill nudges to Who's stars (clamped 0 to 7, with the traits'). RollGroup calls it for every New Game
	 * survivor (District NAME_None). A stray NPC hookup (P118, when it lands): build the FRolledSurvivor,
	 * roll its traits, then call this once with the world seed, the stray's index and the district it was
	 * found in, before the survivor character is spawned from it.
	 */
	MAKEALIVE_API FMAPersonaRoll ApplyPersonaRoll(FRolledSurvivor& Who, int32 Seed, int32 SurvivorIndex, FName District = NAME_None);

	constexpr int32 MeleePoses = 10; // SPECS 2.14: poses 11 to 20 of S119, the only ones in the game (firearm 1-10 and bare-handed 21-30 wait for wave 2)

	/** Which of the ten melee poses (0 to 9, poses 11-20) each of the group stands in: all different, the same for the same roll (P011). */
	MAKEALIVE_API TArray<int32> MeleePoseDeal(const TArray<FRolledSurvivor>& Group);
}

/** What one sex is made of: the built person, the hairstyles and beards bound to the head, the clothes sewn on the body (S104, S117). */
USTRUCT()
struct FDiceKit
{
	GENERATED_BODY()

	UPROPERTY() TObjectPtr<UClass> Who;
	/** HS01: wave 2's body and its White and Black skin materials; the MetaHuman Shape stays for the grooms' and wave 3's sake. */
	UPROPERTY() TObjectPtr<USkeletalMesh> Wave2Body;
	UPROPERTY() TArray<TObjectPtr<UMaterialInterface>> Wave2Skins;
	UPROPERTY() TObjectPtr<USkeletalMesh> Shape;
	UPROPERTY() TArray<TObjectPtr<UGroomAsset>> Grooms;
	UPROPERTY() TArray<TObjectPtr<UGroomBindingAsset>> Bindings;
	/** HS01: the parametric hair roster (skeletal meshes with their material instances); when present, Who.Hair indexes these instead of Grooms. */
	UPROPERTY() TArray<TObjectPtr<USkeletalMesh>> HairMeshes;
	UPROPERTY() TArray<TObjectPtr<UMaterialInterface>> HairMeshMaterials;
	UPROPERTY() TArray<TObjectPtr<UGroomAsset>> BeardGrooms;
	UPROPERTY() TArray<TObjectPtr<UGroomBindingAsset>> BeardBindings;
	UPROPERTY() TArray<TObjectPtr<USkeletalMesh>> Clothes;
	/** Wave 2's jeans (S118): sewn with a waistband, pockets, loops and hardware; worn instead of the first bottom when MA.Clothes is 2. */
	UPROPERTY() TObjectPtr<USkeletalMesh> Jeans2;
	/** Wave 2's inner tops (S118 step 3), in this order: the tee, the henley, the button shirt. May be missing: wave 1 never asks. */
	UPROPERTY() TArray<TObjectPtr<USkeletalMesh>> Tops2;
	/** Wave 1's long top and two jackets again, pushed out to sit over wave 2's jeans, which came through them (dress.py). */
	UPROPERTY() TArray<TObjectPtr<USkeletalMesh>> OverJeans2;
	/** Wave 2's tee, henley and button shirt again, shaped to go in under the open jackets (dress.py). */
	UPROPERTY() TArray<TObjectPtr<USkeletalMesh>> Under2;
	UPROPERTY() TObjectPtr<UMaterialInterface> HairLook;
};

/** Her and everything a roll puts on her: the new-game screen's three and the street's use the same (S104, S031). */
UCLASS()
class MAKEALIVE_API UDiceWardrobe : public UObject
{
	GENERATED_BODY()

public:
	static constexpr float BuiltHeight = 169.8f; // cm, as MetaHuman built her
	static constexpr float BuiltHeightMan = 178.9f; // and him
	/** The height the person was built at: the survivor preset's BuiltHeightCm (S123), else the two above. */
	static float BuiltHeightOf(const FRolledSurvivor& Who);

	/** False when her model or the dice content is not in this build (unreal.ps1 -Hero, -Dice). */
	bool Load();
	/** The built woman or man, not yet dressed. */
	AActor* Spawn(UWorld& World, const FTransform& At, bool bMale = false) const;
	/** Everything the roll says but the height, which is the scale of whatever carries her. */
	void Dress(AActor* Person, const FRolledSurvivor& Who, bool bCloseUp) const;
	/** Her body's mesh: what a walking pawn animates, with the dressed woman following it. */
	USkeletalMesh* BodyMesh() const { return Kits.Num() > 0 ? Kits[0].Shape.Get() : nullptr; }
	USkeletalMesh* TopMesh(const FRolledSurvivor& Who) const { const FDiceKit& K = Kit(Who.bMale); return K.Clothes.IsValidIndex(Who.Top) ? K.Clothes[Who.Top] : nullptr; }
	static FLinearColor TopColour(const FRolledSurvivor& Who);
	static USkeletalMeshComponent* Part(AActor* Person, const TCHAR* Name);
	/** True while the Mutable wardrobe (MA.Clothes 3) dresses this person's body. */
	static bool WearsMutable(const AActor* Person);
	/** A fabric as a dyed material, for its picture (S118); null when its content is not in this build. */
	UMaterialInstanceDynamic* Swatched(UObject* Outer, const Fabric::FRolled& Look) const;
	/** "Ginger hair, olive hoodie": how to tell them apart by their look; a survivor's own name is MANames' (P270, SPECS 2.17). */
	static FString Describe(const FRolledSurvivor& Who);

private:
	/** Wave 3: the wardrobe component on the Person's body, built; false where the content is missing (the person then wears wave 2). */
	bool PrepareMutable(AActor* Person, const FRolledSurvivor& Who) const;
	static void ReleaseMutable(AActor* Person);
	void Wear(AActor* Person, const TCHAR* Slot, USkeletalMesh* Mesh, const FLinearColor& Colour, const Fabric::FRolled& Look, bool bBoots = false) const;
	bool LoadKit(bool bMale);
	const FDiceKit& Kit(bool bMale) const { return Kits[bMale && Kits.Num() > 1 && Kits[1].Who ? 1 : 0]; }

	UPROPERTY() TArray<FDiceKit> Kits; // her, then him when he is in this build
	UPROPERTY() TArray<TObjectPtr<UTexture>> IrisLooks;
	UPROPERTY() TArray<TObjectPtr<UMaterialInterface>> Fabrics; // /Game/Dice/Fabric/MI_G_<fabric>, the order of Fabric::EFabric (S118)
};

/** What one of the three holds in the pose they stand in (the weapon, and the belt loop of the tire iron). */
USTRUCT()
struct FDiceHeld
{
	GENERATED_BODY()

	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Items;
};

/** The new-game screen's three: the built MetaHuman woman, three times, each dressed and coloured by a roll. */
UCLASS()
class MAKEALIVE_API ADiceStage : public AActor
{
	GENERATED_BODY()

public:
	ADiceStage();
	/** The camera, the lights and the three. False when she is not in this build. */
	bool Build();
	void Show(const TArray<FRolledSurvivor>& Group);
	/** The three again, in the clothes MA.Clothes asks for now. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Dice")
	void Redress();
	/** For the pictures of the pilot (P006): Build, then roll the seed's three and show them. False when she is not in this build. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Dice")
	bool BuildAndRoll(int32 Seed);
	/** The seed's three on the stage already built. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Dice")
	void Reroll(int32 Seed);
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Dice")
	TArray<AActor*> GetPeople() const { TArray<AActor*> Out; for (const TObjectPtr<AActor>& One : People) { Out.Add(One); } return Out; }
	AActor* Camera() const;
	/** Close in on one of them (-1: all three again), for the pictures of faces. */
	void Look(int32 Who);
	/** S118: the middle survivor alone, seen as the jeans pictures want: 0 front, 1 side, 2 back, 3 three quarters, then close on 4 the front pocket,
	 *  5 the fly, 6 a back pocket, 7 the hem, 8 behind the knees, 9 the knee from the side. */
	void JeansView(int32 Which);
	/** S118 step 3: the middle survivor alone, seen as the tops' pictures want: 0 front, 1 three quarters, 2 back (the whole of them down to the knees), then
	 *  close on 3 the collar, 4 the placket and chest, 5 the cuff, 6 the hem, 7 the back of the shoulders. */
	void TopsView(int32 Which);
	/** P011: the melee pose (0 to 9, S119's 11-20) the slot's person stands in, -1 when they stand in the idle (MA.MenuPoses 0, or the content is not in this build). */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|Dice")
	int32 PoseOf(int32 Slot) const { return Poses.IsValidIndex(Slot) ? Poses[Slot] : -1; }
	/** The slot's person is a woman or a man (S117): the other sex's is put in its place. */
	AActor* Place(int32 Slot, bool bMale);
	/** A square of one fabric in the stage's light, close up, in place of the three (S118's swatches). -1: the three again. */
	void Swatch(int32 Which);

private:
	/** P011: the slot's person into the pose the deal gave them (or the idle), the weapon in their hand. Again after the body's mesh is swapped. */
	void Pose(int32 Slot);
	void Light(const FRotator& From, float Lux, const FLinearColor& Colour, bool bShadows = true, int32 Priority = 0);

	UPROPERTY() TObjectPtr<UDiceWardrobe> Wardrobe;
	UPROPERTY() TArray<TObjectPtr<AActor>> People;
	TArray<bool> Men;
	TArray<FRolledSurvivor> Shown;
	TArray<int32> Poses;                 // per slot: 0 to 9 (poses 11-20), -1 idle
	UPROPERTY() TArray<FDiceHeld> Held;  // per slot
	UPROPERTY() TObjectPtr<ACameraActor> View;
	UPROPERTY() TObjectPtr<UAnimSequence> Idle;
	UPROPERTY() TObjectPtr<AActor> Patch;
};
