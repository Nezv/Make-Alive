#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "UObject/Object.h"
#include "Dice.generated.h"

class ACameraActor;
class UAnimSequence;
class UGroomAsset;
class UGroomBindingAsset;
class UMaterialInterface;
class USkeletalMesh;
class USkeletalMeshComponent;

/** One rolled survivor: how she looks (S104: what can change while the game runs) and what she can do (S030). */
struct FRolledSurvivor
{
	float Height = 170.f; // cm
	int32 Skin = 1;
	float Dirt = 0.f;     // 0 to 1
	int32 Eyes = 0;
	int32 Hair = 0, HairColour = 0;
	int32 Top = 0, TopColour = 0, Bottom = 0, BottomColour = 0, BootColour = 0;

	int32 Age = 25;
	int32 Cardio = 1, Wits = 1, Fighting = 1, Shooting = 1; // stars, 0 to 5
};

namespace Dice
{
	constexpr int32 Skins = 6, EyeColours = 5, Hairs = 10, HairColours = 8, Tops = 5, Bottoms = 2, ClothColours = 10, BootColours = 3;
	constexpr float Shortest = 158.f, Tallest = 182.f;

	/** The same seed rolls the same three (S030). */
	TArray<FRolledSurvivor> RollGroup(int32 Seed);
}

/** Her and everything a roll puts on her: the new-game screen's three and the street's use the same (S104, S031). */
UCLASS()
class UDiceWardrobe : public UObject
{
	GENERATED_BODY()

public:
	static constexpr float BuiltHeight = 169.8f; // cm, as MetaHuman built her

	/** False when her model or the dice content is not in this build (unreal.ps1 -Hero, -Dice). */
	bool Load();
	/** The built woman, not yet dressed. */
	AActor* Spawn(UWorld& World, const FTransform& At) const;
	/** Everything the roll says but the height, which is the scale of whatever carries her. */
	void Dress(AActor* Person, const FRolledSurvivor& Who, bool bCloseUp) const;
	/** Her body's mesh: what a walking pawn animates, with the dressed woman following it. */
	USkeletalMesh* BodyMesh() const { return Shape; }
	USkeletalMesh* TopMesh(const FRolledSurvivor& Who) const { return Clothes.IsValidIndex(Who.Top) ? Clothes[Who.Top] : nullptr; }
	static FLinearColor TopColour(const FRolledSurvivor& Who);
	static USkeletalMeshComponent* Part(AActor* Person, const TCHAR* Name);
	/** "Ginger hair, olive hoodie": how to tell them apart, as they have no names (SPECS 2.10). */
	static FString Describe(const FRolledSurvivor& Who);

private:
	void Wear(AActor* Person, const TCHAR* Slot, USkeletalMesh* Mesh, const FLinearColor& Colour) const;

	UPROPERTY() TObjectPtr<UClass> Her;
	UPROPERTY() TObjectPtr<USkeletalMesh> Shape;
	UPROPERTY() TArray<TObjectPtr<UGroomAsset>> Grooms;
	UPROPERTY() TArray<TObjectPtr<UGroomBindingAsset>> Bindings;
	UPROPERTY() TArray<TObjectPtr<USkeletalMesh>> Clothes;
	UPROPERTY() TArray<TObjectPtr<UTexture>> IrisLooks;
	UPROPERTY() TObjectPtr<UMaterialInterface> HairLook;
	UPROPERTY() TObjectPtr<UMaterialInterface> DirtLayer;
};

/** The new-game screen's three: the built MetaHuman woman, three times, each dressed and coloured by a roll. */
UCLASS()
class ADiceStage : public AActor
{
	GENERATED_BODY()

public:
	ADiceStage();
	/** The camera, the lights and the three. False when she is not in this build. */
	bool Build();
	void Show(const TArray<FRolledSurvivor>& Group);
	AActor* Camera() const;
	/** Close in on one of them (-1: all three again), for the pictures of faces. */
	void Look(int32 Who);

private:
	void Light(const FRotator& From, float Lux, const FLinearColor& Colour, bool bShadows = true, int32 Priority = 0);

	UPROPERTY() TObjectPtr<UDiceWardrobe> Wardrobe;
	UPROPERTY() TArray<TObjectPtr<AActor>> People;
	UPROPERTY() TObjectPtr<ACameraActor> View;
	UPROPERTY() TObjectPtr<UAnimSequence> Idle;
};
