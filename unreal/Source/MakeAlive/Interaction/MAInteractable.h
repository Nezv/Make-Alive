#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"
#include "MAInteractable.generated.h"

class APawn;

/** P351: one thing a survivor could do with an interactable now (open this door, take that item). */
struct FMAInteractionOption
{
	/** What ExecuteInteraction is asked to do. */
	FName Verb;
	/** Which part of the actor, when it has several (an item lying in a drawer). */
	int32 Index = INDEX_NONE;
	/** The words after "[E]". */
	FText Prompt;
	/** World box that is looked at and that the reach is measured to. */
	FBox Bounds = FBox(ForceInit);
	/** Flat distance from the survivor's middle to Bounds. */
	float ReachCm = 130.f;
	/** Small things lying together: the camera has to point at it. Off: standing towards it is enough. */
	bool bAimed = false;
	/** Off: used through what stands between (a vehicle's hull, a door's own frame). */
	bool bNeedsSight = true;
};

UINTERFACE(MinimalAPI, meta = (CannotImplementInterfaceInBlueprint))
class UMAInteractable : public UInterface
{
	GENERATED_BODY()
};

/**
 * P351: anything a survivor can use with E. The actor only says what it offers and does it; UMAInteractionComponent
 * chooses the target, shows the prompt, sends the request and checks the reach, the same way for every kind of thing.
 * A new interactable implements this and nothing else: no key, no RPC, no search for the player.
 *
 * The actor needs a collision shape that queries find (any object type) within reach of the survivor.
 */
class MAKEALIVE_API IMAInteractable
{
	GENERATED_BODY()

public:
	/** Adds what User can do here now. Runs on the player's machine and on the server, so it reads replicated state only. */
	virtual void GetInteractions(const APawn& User, TArray<FMAInteractionOption>& Out) const = 0;
	/** Server: does it. Verb and Index are of an option GetInteractions gave just now, within reach. False if refused. */
	virtual bool ExecuteInteraction(APawn& User, FName Verb, int32 Index) = 0;
	/** The local player looks at option Verb of part Index; NAME_None: no longer. For highlights, this machine only. */
	virtual void SetInteractionFocus(FName Verb, int32 Index) {}
};
