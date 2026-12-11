#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameStateBase.h"
#include "MAGameState.generated.h"

class ASurvivorCharacter;
class UDiceWardrobe;

/**
 * Replicated match state for the street (S125): holds the shared survivor community
 * and caches a single transient UDiceWardrobe per machine.
 */
UCLASS()
class MAKEALIVE_API AMAGameState : public AGameStateBase
{
	GENERATED_BODY()

public:
	AMAGameState();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Registers a spawned survivor in the replicated community (authority). */
	void RegisterSurvivor(ASurvivorCharacter* Survivor);

	const TArray<TObjectPtr<ASurvivorCharacter>>& GetCommunity() const { return Community; }

	DECLARE_MULTICAST_DELEGATE(FOnCommunityUpdated);
	FOnCommunityUpdated OnCommunityUpdated;

	/** Returns the shared wardrobe, loading it once per game state if available. */
	UDiceWardrobe* GetOrLoadWardrobe();

private:
	UPROPERTY(ReplicatedUsing = OnRep_Community)
	TArray<TObjectPtr<ASurvivorCharacter>> Community;

	UFUNCTION()
	void OnRep_Community();

	UPROPERTY(Transient)
	TObjectPtr<UDiceWardrobe> SharedWardrobe;

	bool bWardrobeAttempted = false;
	bool bWardrobeLoaded = false;
};
