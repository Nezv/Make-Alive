#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Interaction/MAInteractable.h"
#include "ClimbRoute.generated.h"

class AClimbRoute;
class AMABreakableWindowActor;
class UBoxComponent;

UINTERFACE(MinimalAPI, meta = (CannotImplementInterfaceInBlueprint))
class UMATraverser : public UInterface
{
	GENERATED_BODY()
};

/** P355: a body the city's ways through can move: up a fire escape, over a window sill. The survivor implements it. */
class MAKEALIVE_API IMATraverser
{
	GENERATED_BODY()

public:
	/** On a route or going over a sill now. */
	virtual bool IsTraversing() const = 0;
	/** Server: gets on Route at its ground end, or its roof end. False if it cannot now. */
	virtual bool ClimbOn(AClimbRoute& Route, bool bFromTop) = 0;
	/** Server: goes over Window's sill; the capsule's middle passes Apex and ends at Landing. False if it cannot now. */
	virtual bool GoThrough(AMABreakableWindowActor& Window, const FVector& Apex, const FVector& Landing) = 0;
};

/** One way up a fire escape as a line of feet positions, ground first, roof last. Placed by build_street.py and
 *  UMACityGameplaySubsystem; "Climb" at either end (P355), and the survivor follows the line. */
UCLASS()
class AClimbRoute : public AActor, public IMAInteractable
{
	GENERATED_BODY()

public:
	AClimbRoute();

	UPROPERTY(EditAnywhere, Category = "Climb") TArray<FVector> Points;
	/** Out of the wall. */
	UPROPERTY(EditAnywhere, Category = "Climb") FVector Out = FVector::ForwardVector;

	float Length() const;
	FVector At(float Along) const;

	virtual void GetInteractions(const APawn& User, TArray<FMAInteractionOption>& Options) const override;
	virtual bool ExecuteInteraction(APawn& User, FName Verb, int32 Index) override;

	// Every machine places its own copy from the same city: named after its place, so a client's "Climb" reaches the server's.
	virtual bool IsNameStableForNetworking() const override { return true; }
	virtual bool IsSupportedForNetworking() const override { return true; }

protected:
	virtual void OnConstruction(const FTransform& Transform) override;

private:
	/** What queries find at each end: it blocks nothing. 0 the ground, 1 the roof. */
	UPROPERTY(VisibleAnywhere, Category = "Climb")
	TObjectPtr<UBoxComponent> Ends[2];
};
