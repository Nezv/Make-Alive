#pragma once

#include "CoreMinimal.h"
#include "InputModifiers.h"
#include "ScopeLookModifier.generated.h"

/** Add to the Look mapping: the mouse turns as many times slower as the scope magnifies.
 *  It reads the UScopeComponent on the player's pawn or controller; without one it changes nothing. */
UCLASS(meta = (DisplayName = "Scope look speed"))
class MAKEALIVESCOPE_API UScopeLookModifier : public UInputModifier
{
	GENERATED_BODY()

protected:
	virtual FInputActionValue ModifyRaw_Implementation(const UEnhancedPlayerInput* PlayerInput,
		FInputActionValue CurrentValue, float DeltaTime) override;
};
