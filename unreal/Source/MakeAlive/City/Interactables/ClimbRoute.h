#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ClimbRoute.generated.h"

/** One way up a fire escape as a line of feet positions, ground first, roof last. Placed by build_street.py;
 *  ASurvivorCharacter follows it. */
UCLASS()
class AClimbRoute : public AActor
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, Category = "Climb") TArray<FVector> Points;
	/** Out of the wall: you walk against it to get on at the ground, along it to get on at the roof. */
	UPROPERTY(EditAnywhere, Category = "Climb") FVector Out = FVector::ForwardVector;

	float Length() const;
	FVector At(float Along) const;
};
