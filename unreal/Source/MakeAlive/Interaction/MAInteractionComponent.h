#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Interaction/MAInteractable.h"
#include "MAInteractionComponent.generated.h"

/** P351: where a look for something to use starts from. */
struct FMAInteractionView
{
	/** The survivor's middle: reach, facing and sight. */
	FVector From = FVector::ZeroVector;
	/** The camera: what is pointed at. */
	FVector Eye = FVector::ZeroVector;
	FVector Dir = FVector::ForwardVector;
};

/**
 * P351: a survivor's hand. On the local player's machine it looks for the one thing E would use (about ten times a
 * second, and again at the press), which the HUD shows; the press goes to the server, which asks the target again
 * what it offers, checks the reach and does it. AI on the server calls Interact directly.
 */
UCLASS()
class MAKEALIVE_API UMAInteractionComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UMAInteractionComponent();

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** What E would use now; null when nothing. */
	AActor* GetFocusedActor() const { return Focus.Get(); }
	/** Valid while GetFocusedActor is not null. */
	const FMAInteractionOption& GetFocusedOption() const { return FocusOption; }

	/** Local player: uses what is focused. False when there is nothing. */
	bool InteractFocused();
	/** Server: User does Verb with Target, if Target offers it and it is within reach. */
	bool Interact(AActor* Target, FName Verb, int32 Index = INDEX_NONE);

	/** The best option around View for User, by the rules every interactable shares. Null when there is none. */
	static AActor* FindBest(const APawn& User, const FMAInteractionView& View, FMAInteractionOption& Out);

private:
	UFUNCTION(Server, Reliable)
	void Server_Interact(AActor* Target, FName Verb, int32 Index);

	void RefreshFocus();
	void SetFocus(AActor* Actor, const FMAInteractionOption& Option);

	TWeakObjectPtr<AActor> Focus;
	FMAInteractionOption FocusOption;
};
