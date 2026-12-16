#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "ClothCompare.generated.h"

class ACameraActor;
class ACharacter;
class APlayerController;
class UDiceWardrobe;
class UPhysicsAsset;
class USkeletalMesh;
class USkeletalMeshComponent;

/** S118, the cloth test (SPECS 5.27, 5.28): our woman walks round a plain place in the long coat, and keys 1, 2, 3 change what
 *  moves the coat: 1 the bones, as all clothes are now; 2 NeDO; 3 Chaos Cloth. python tools/P258_Clothes_WaveTwo/cloth_compare/run.py */
UCLASS()
class AClothCompareMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AClothCompareMode();
	virtual void StartPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	void Ground();
	bool Woman();
	void Walk(float DeltaSeconds);
	void Watch(APlayerController& Player, float DeltaSeconds);
	void Choose(int32 Which);

	UPROPERTY() TObjectPtr<UDiceWardrobe> Wardrobe;
	UPROPERTY() TObjectPtr<ACharacter> Carrier;
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Coat;
	UPROPERTY() TObjectPtr<ACameraActor> View;
	TArray<float> Frames[3]; // seconds a frame, for the report on quitting
	int32 Engine = 0, Leg = 0;
	float Waiting = 0.f, Since = 0.f, Smooth = 1.f / 60.f;
	float Behind = 0.f, Turn = 0.f, Tilt = -6.f;
	bool bChosen = false; // once a key is pressed it stops changing by itself
	FString TestFolder;   // -MAClothTest=<folder>
	float Alive = 0.f;
	int32 Taken = 0;
};

/** The editor's part of the cloth test: gives the coat's mesh its Chaos Cloth data. Called by tools/P258_Clothes_WaveTwo/cloth_compare/coat_in.py. */
UCLASS()
class UClothCompareLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** The mesh's first section becomes cloth: held on the bones above PinHeight (cm, in the mesh's own space) and out beyond
	 *  HalfWidth (the sleeves), free to move up to Reach cm at FreeHeight and below, colliding with Body. False outside the
	 *  editor, or when the engine refuses. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive")
	static bool MakeCoatCloth(USkeletalMesh* Mesh, UPhysicsAsset* Body, float PinHeight, float FreeHeight, float HalfWidth, float Reach);
};
