#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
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

/** The new-game screen's three: the built MetaHuman woman, three times, each dressed and coloured by a roll. */
UCLASS()
class ADiceStage : public AActor
{
	GENERATED_BODY()

public:
	ADiceStage();
	/** The camera, the lights and the three. False when she is not in this build (unreal.ps1 -Hero, dice/setup.py). */
	bool Build();
	void Show(const TArray<FRolledSurvivor>& Group);
	AActor* Camera() const;
	/** Close in on one of them (-1: all three again), for the pictures of faces. */
	void Look(int32 Who);

private:
	void Light(const FRotator& From, float Lux, const FLinearColor& Colour, bool bShadows = true, int32 Priority = 0);
	void Dress(int32 Slot, const FRolledSurvivor& Who);
	USkeletalMeshComponent* Part(AActor* Person, const TCHAR* Name) const;
	void Wear(AActor* Person, const TCHAR* Slot, USkeletalMesh* Mesh, const FLinearColor& Colour);

	UPROPERTY() TArray<TObjectPtr<AActor>> People;
	UPROPERTY() TObjectPtr<ACameraActor> View;
	UPROPERTY() TArray<TObjectPtr<UGroomAsset>> Grooms;
	UPROPERTY() TArray<TObjectPtr<UGroomBindingAsset>> Bindings;
	UPROPERTY() TArray<TObjectPtr<USkeletalMesh>> Clothes;
	UPROPERTY() TArray<TObjectPtr<UTexture>> IrisLooks;
	UPROPERTY() TObjectPtr<UMaterialInterface> HairLook;
	UPROPERTY() TObjectPtr<UMaterialInterface> DirtLayer;
	UPROPERTY() TObjectPtr<UAnimSequence> Idle;
};
