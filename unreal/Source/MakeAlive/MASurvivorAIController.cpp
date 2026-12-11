#include "MASurvivorAIController.h"

#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"

AMASurvivorAIController::AMASurvivorAIController()
{
	bSetControlRotationFromPawnOrientation = false;
	bWantsPlayerState = false;
	bAttachToPawn = false;
}

void AMASurvivorAIController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);
	if (ACharacter* Char = Cast<ACharacter>(InPawn))
	{
		Char->bUseControllerRotationYaw = false;
		if (UCharacterMovementComponent* Movement = Char->GetCharacterMovement())
		{
			Movement->bOrientRotationToMovement = true;
			Movement->StopMovementImmediately();
		}
	}
}

void AMASurvivorAIController::OnUnPossess()
{
	Super::OnUnPossess();
}
