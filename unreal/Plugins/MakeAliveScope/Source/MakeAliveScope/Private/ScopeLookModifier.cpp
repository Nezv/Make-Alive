#include "ScopeLookModifier.h"

#include "EnhancedPlayerInput.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "ScopeComponent.h"

FInputActionValue UScopeLookModifier::ModifyRaw_Implementation(const UEnhancedPlayerInput* PlayerInput,
	FInputActionValue CurrentValue, float DeltaTime)
{
	const APlayerController* Player = PlayerInput ? Cast<APlayerController>(PlayerInput->GetOuter()) : nullptr;
	if (!Player)
	{
		return CurrentValue;
	}
	const UScopeComponent* Scope = Player->GetPawn() ? Player->GetPawn()->FindComponentByClass<UScopeComponent>() : nullptr;
	if (!Scope)
	{
		Scope = Player->FindComponentByClass<UScopeComponent>();
	}
	if (Scope)
	{
		return FInputActionValue(CurrentValue.GetValueType(), CurrentValue.Get<FVector>() * Scope->GetLookScale());
	}
	return CurrentValue;
}
