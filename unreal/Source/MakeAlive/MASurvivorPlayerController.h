#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "MASurvivorPlayerController.generated.h"

class ACameraActor;
class ASurvivorCharacter;
class FMASurvivorHud;
class SWidget;
class UGameViewportClient;

/**
 * Player controller for the street (S125): owns the TAB + mouse-wheel community switcher overlay
 * and requests authoritative possession transfer to unowned community survivors.
 * Owns the local player's survival HUD too (S126).
 *
 * P110 additions: permadeath handoff. When the possessed survivor is marked fallen in the game
 * state, the view pulls slowly back from the corpse for 2.5 s ("SURVIVOR LOST" rides the HUD),
 * then possession passes to the next living survivor; on a community wipe the pulled-back view
 * freezes behind the HUD's summary and the mouse comes up for its button.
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

	/** P110: the 2.5 s pull-back over the fallen pawn is running (the HUD's SURVIVOR LOST reads this). */
	bool IsDeathCinematicActive() const { return bDeathCinematic; }
	/** P110: the survivor the running death cinematic is over (null outside one). */
	ASurvivorCharacter* GetDeathCinematicFallen() const { return DeathFallenPawn.Get(); }
	/** P110: seconds left of the pull-back (0 or below once it settles): the wipe overlay waits for it. */
	float DeathCinematicRemaining() const { return DeathCinematicLeft; }

	/** P110: the wipe screen's button: clears the active save slot, then back to the main menu. */
	void ReturnToMainMenuAfterWipe();

private:
	/** P110: polls the replicated fallen list: a new record for the possessed pawn starts the cinematic. */
	void TickFallenWatch();
	/** P110: starts the slow pull-back over FallenPawn (which is this controller's pawn). */
	void BeginDeathCinematic(ASurvivorCharacter* FallenPawn);
	/** P110: advances the pull-back; at its end, hands possession to the next living survivor. */
	void TickDeathCinematic(float DeltaSeconds);

	/** P110: death handoff: like Server_SwitchToSurvivor, without the living swap's ground/climb guards
	 *  (the current pawn is a ragdoll) and without recycling an AI onto the corpse. */
	UFUNCTION(Server, Reliable)
	void Server_HandoffAfterDeath(ASurvivorCharacter* Target);

	TSharedPtr<SWidget> Menu;
	TWeakObjectPtr<UGameViewportClient> MenuViewport;
	int32 Choice = 0;
	/** Local controllers only: made on the first tick, gone at EndPlay. */
	TSharedPtr<FMASurvivorHud> SurvivalHud;

	// ---- P110: the death cinematic (local only; the pull-back camera is a local cosmetic actor) -------------------

	/** Fallen records already seen by TickFallenWatch. */
	int32 SeenFallenCount = 0;
	/** The pawn the cinematic runs over (this controller's fallen pawn). */
	TWeakObjectPtr<ASurvivorCharacter> DeathFallenPawn;
	/** The pulled-back view in PlayerTick: a local ACameraActor the camera manager blends to. */
	TWeakObjectPtr<ACameraActor> DeathCamActor;
	FVector DeathCamStart = FVector::ZeroVector;
	FVector DeathCamEnd = FVector::ZeroVector;
	FVector DeathCamCorpse = FVector::ZeroVector;
	/** Seconds left of the pull-back (the plan's 2.5 s); below 0 the handoff is being retried. */
	float DeathCinematicLeft = 0.f;
	bool bDeathCinematic = false;
	/** The mouse is up for the wipe screen's button. */
	bool bWipeCursorShown = false;
};
