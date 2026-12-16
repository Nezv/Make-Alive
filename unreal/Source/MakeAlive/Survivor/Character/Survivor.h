#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Survivor.generated.h"

/** Puts the standard man or woman on a character: body on its mesh, Head following, soles at the capsule's bottom. */
void DressSurvivor(ACharacter* Who, USkeletalMeshComponent* Head, bool bFemale);

/** A standard survivor (S029) walking up and down a pavement, to be looked at. Body and head are two meshes on
 *  Unreal's mannequin skeleton, the head following the body; the walk is the mannequin's own. */
UCLASS()
class MAKEALIVE_API AWalkingSurvivor : public ACharacter
{
	GENERATED_BODY()

public:
	AWalkingSurvivor();
	/** Dresses it and sends it from where it stands to End and back, for good. */
	void Walk(bool bFemale, const FVector& End);
	virtual void Tick(float DeltaSeconds) override;
	/** For the check run: both meshes on and animating, the head's height over the soles, a foot's place in the body. */
	bool Wearing() const;
	float HeadHeight() const;
	FVector FootPlace() const;

	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Head;

private:
	FVector From, To;
};
