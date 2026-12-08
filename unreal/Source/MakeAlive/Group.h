#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Dice.h"
#include "GameFramework/Character.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Group.generated.h"

class AWalker;
class UPoseableMeshComponent;
class SWidget;

/** The three New Game chose, carried to the street. Kept only while the game runs: nothing is saved yet. */
UCLASS()
class USurvivorGroup : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	TArray<FRolledSurvivor> Chosen;
};

/** One of the group not being played: stands where they were left. */
UCLASS()
class ACompanion : public ACharacter
{
	GENERATED_BODY()

public:
	ACompanion();
	/** The dressed woman, who follows this character's own unseen body. */
	UPROPERTY() TObjectPtr<AActor> Look;
	int32 Member = 0;
};

/** The player's group (S031), on the walker: there is one player pawn and it takes the place and the looks of
 *  whoever is chosen, while the one left behind stays standing there. Hold TAB for the three, turn the mouse wheel,
 *  let go to switch. One gun and its ammunition serve all three. */
UCLASS()
class UGroupPlay : public UActorComponent
{
	GENERATED_BODY()

public:
	UGroupPlay();
	/** Dresses the walker as the first and puts the other two before them. False when her content is not there. */
	bool Begin(const TArray<FRolledSurvivor>& Three);
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** Which of the three is being played, which one the menu points at, and whether it is up. */
	int32 Playing() const { return Mine; }
	int32 Pointing() const { return Choice; }
	bool Picking() const { return Menu.IsValid(); }
	const TArray<TObjectPtr<ACompanion>>& Companions() const { return Others; }
	bool Dressed() const;
	/** How much higher or lower these eyes are than the standard body's, cm. */
	float EyeShift() const;

private:
	AWalker* Walker() const;
	AActor* Make(const FRolledSurvivor& Who, ACharacter* Carrier);
	void Give(AActor* Person, ACharacter* Carrier);
	void Size(ACharacter* Carrier, const FRolledSurvivor& Who);
	void Open();
	void Close();
	bool SwitchTo(int32 Member);
	void DressHands();
	void HideOwnHead(bool bHide);

	UPROPERTY() TObjectPtr<UDiceWardrobe> Wardrobe;
	UPROPERTY() TObjectPtr<AActor> Look; // the one being played
	UPROPERTY() TArray<TObjectPtr<ACompanion>> Others;
	// The gun's own copies of the body (NightGuns): the one seen from behind, and the arms seen from the eyes.
	UPROPERTY() TObjectPtr<UPoseableMeshComponent> FromBehind;
	UPROPERTY() TObjectPtr<UPoseableMeshComponent> Arms;
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Sleeve;
	TArray<FRolledSurvivor> Group;
	int32 Mine = 0, Choice = 0;
	bool bHeld = false;    // the dressed one follows the gun's body (seen from behind), not the walking one
	bool bInHead = false;
	TSharedPtr<SWidget> Menu;
};
