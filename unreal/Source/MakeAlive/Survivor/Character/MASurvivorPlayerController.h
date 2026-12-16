#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "Survivor/Companions/MASurvivorAIController.h" // P187: EMACompanionOrder (the dialogue order RPCs below)
#include "MASurvivorPlayerController.generated.h"

class ACameraActor;
class ASurvivorCharacter;
class FMADialogueRadial;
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
 *
 * P187 additions: right-click (not aiming) / T talk. Within 3.2 m of a survivor the card opens (companion:
 * the 5 plan options; stray: greeting/continue/join-stub/trade/leave), the speaker's brain pauses and faces
 * the player (AMASurvivorAIController::BeginTalking), orders and the trade swap ride Server RPCs the server
 * re-validates (same pawn, alive, still close), and Esc / leaving range / death ends it.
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

	/** P273: gets the held survivor into (bEnter) or out of a drivable car, on the server. */
	UFUNCTION(Server, Reliable)
	void Server_UseVehicle(class AMADrivableVehicle* Vehicle, bool bEnter);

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

	// ---- P187: talk dialogue (right-click when not aiming, or T) ---------------------------------------------------

	/** P187: a conversation card is up (the widget calls CloseDialogue/Dialogue_* back into here). */
	bool IsDialogueOpen() const { return Dialogue.IsValid(); }
	/** P187: who is being talked to (null outside a conversation). */
	ASurvivorCharacter* GetTalkSpeaker() const { return TalkSpeaker.Get(); }
	/** P187: ends the conversation: queues the close for the next tick (CloseDialogueNow; immediate on EndPlay). */
	void CloseDialogue();
	/** P187 stray Join us? stub: logs the ask and returns the "Not now." answer line (recruiting is later). */
	FString Dialogue_JoinUs();
	/** P187 companion option: hands Order to the speaker on the server, then closes (one click, SPECS 2.8). */
	void Dialogue_ChooseOrder(EMACompanionOrder Order);
	/** P187 trade option: give/take exactly one of ItemId, decided and moved on the server. */
	void Dialogue_TradeItem(FName ItemId, bool bGiveToSpeaker);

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

	// ---- P187: the talk input, card and its server RPCs -----------------------------------------------------------

	/** P187: the nearest talkable survivor in look range (3.2 m, view cone, clear line), null when none. */
	ASurvivorCharacter* FindTalkCandidate() const;
	/** P187: opens the card on Speaker (local UI now; the pause goes to the server), null-safe. */
	void TryOpenDialogue(ASurvivorCharacter* Speaker);
	/** P187: per tick while open: Esc, speaker gone/dead or walked off closes the card. */
	void TickDialogueOpen();
	/**
	 * P187: the real close (card down, speaker resumed, focus back). CloseDialogue only queues it (below):
	 * the widget asks for closes from inside its own Tick/clicks, and removing a Slate widget under its own
	 * Tick is not a risk worth taking — the next PlayerTick runs this instead.
	 */
	void CloseDialogueNow();
	/** P187: a queued order from the card (Dialogue_ChooseOrder), executed with the close on the next tick. */
	bool bPendingDialogueOrder = false;
	EMACompanionOrder PendingDialogueOrder = EMACompanionOrder::FollowLeader;
	/** P187: a queued close (CloseDialogue), executed on the next tick. */
	bool bPendingDialogueClose = false;
	/**
	 * P187 server validation shared by the dialogue RPCs: Speaker is a living, AI-held survivor (not our
	 * pawn, not climbing), and still within TalkRangeCm when bRequireNearby. bOutIsCompanion says whether
	 * they are in the player's community (orders) or a stray (never ordered). Ending a talk skips nearby.
	 */
	bool ValidateTalkSpeaker(ASurvivorCharacter* Speaker, bool bRequireNearby, bool& bOutIsCompanion) const;
	/** P187: pauses (true) or resumes (false) the speaker's brain (BeginTalking/EndTalking on the server). */
	UFUNCTION(Server, Reliable)
	void Server_SetTalking(ASurvivorCharacter* Speaker, bool bTalking);
	/** P187: a companion order from the card, applied on the server (strays are rejected here). */
	UFUNCTION(Server, Reliable)
	void Server_DialogueOrder(ASurvivorCharacter* Speaker, EMACompanionOrder Order);
	/** P187: moves one ItemId between our pawn and the speaker, on the server (hostile strays refuse). */
	UFUNCTION(Server, Reliable)
	void Server_DialogueTrade(ASurvivorCharacter* Speaker, FName ItemId, bool bGiveToSpeaker);

	TSharedPtr<SWidget> Menu;
	TWeakObjectPtr<UGameViewportClient> MenuViewport;
	int32 Choice = 0;
	/** Local controllers only: made on the first tick, gone at EndPlay. */
	TSharedPtr<FMASurvivorHud> SurvivalHud;

	// ---- P187: the open conversation (local only; the pause/orders/trade are server RPCs above) -----------------------

	/** P187: the card, up while Dialogue is valid (its Attach owns the viewport slot). */
	TSharedPtr<FMADialogueRadial> Dialogue;
	/** P187: who the card is talking to, and the pawn that opened it (a possession change closes the card). */
	TWeakObjectPtr<ASurvivorCharacter> TalkSpeaker;
	TWeakObjectPtr<ASurvivorCharacter> TalkOpenerPawn;
	/** P187: EndPlay closes silently (no RPC into a tearing-down world; the speaker's brain dies with it). */
	bool bDialogueSilentClose = false;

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
