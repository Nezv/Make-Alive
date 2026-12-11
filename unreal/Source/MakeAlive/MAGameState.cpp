#include "MAGameState.h"

#include "Dice.h"
#include "MASurvivorCharacter.h"
#include "Net/UnrealNetwork.h"

AMAGameState::AMAGameState()
{
	bReplicates = true;
}

void AMAGameState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMAGameState, Community);
}

void AMAGameState::RegisterSurvivor(ASurvivorCharacter* Survivor)
{
	if (!HasAuthority() || !Survivor || Community.Contains(Survivor))
	{
		return;
	}
	Community.Add(Survivor);
	OnCommunityUpdated.Broadcast();
}

void AMAGameState::OnRep_Community()
{
	OnCommunityUpdated.Broadcast();
}

UDiceWardrobe* AMAGameState::GetOrLoadWardrobe()
{
	if (!bWardrobeAttempted)
	{
		bWardrobeAttempted = true;
		SharedWardrobe = NewObject<UDiceWardrobe>(this);
		bWardrobeLoaded = SharedWardrobe->Load();
		if (!bWardrobeLoaded)
		{
			SharedWardrobe = nullptr;
		}
	}
	return bWardrobeLoaded ? SharedWardrobe.Get() : nullptr;
}
