#pragma once

#include "CoreMinimal.h"
#include "AIController.h"
#include "MASurvivorAIController.generated.h"

/**
 * AI controller assigned to community survivors whenever no player is possessing them (S125).
 * Keeps them grounded and alive without a PlayerState, ready for StateTree behavior.
 */
UCLASS()
class MAKEALIVE_API AMASurvivorAIController : public AAIController
{
	GENERATED_BODY()

public:
	AMASurvivorAIController();

protected:
	virtual void OnPossess(APawn* InPawn) override;
	virtual void OnUnPossess() override;
};
