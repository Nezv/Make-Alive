#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "MASurvivorPlayerController.generated.h"

class ASurvivorCharacter;
class FMASurvivorHud;
class SWidget;
class UGameViewportClient;

/**
 * Player controller for the street (S125): owns the TAB + mouse-wheel community switcher overlay
 * and requests authoritative possession transfer to unowned community survivors.
 * Owns the local player's survival HUD too (S126).
 */
UCLASS()
class MAKEALIVE_API AMASurvivorPlayerController : public APlayerController
{
	GENERATED_BODY()

public:
	virtual void PlayerTick(float DeltaTime) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void SetPawn(APawn* InPawn) override;

	UFUNCTION(Server, Reliable)
	void Server_SwitchToSurvivor(ASurvivorCharacter* Target);

	bool Picking() const { return Menu.IsValid(); }
	int32 Pointing() const { return Choice; }
	int32 PlayingIndex() const;
	bool SwitchToIndex(int32 Index);
	void OpenSwitchMenu();
	void CloseSwitchMenu();
	void StepSwitchChoice(int32 Delta);

private:
	TSharedPtr<SWidget> Menu;
	TWeakObjectPtr<UGameViewportClient> MenuViewport;
	int32 Choice = 0;
	/** Local controllers only: made on the first tick, gone at EndPlay. */
	TSharedPtr<FMASurvivorHud> SurvivalHud;
};
