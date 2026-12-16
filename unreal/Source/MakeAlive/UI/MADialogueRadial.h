// P187 (COOP-03 / S056.1, SPECS 2.8, 2.9): right-click / T conversation with a survivor, Slate only (no UMG
// assets), built like MASurvivorHud / Options build theirs: FMADialogueRadial owns one SMADialogueRadial
// widget in the owner's viewport, AMASurvivorPlayerController opens/closes it and owns the input.
//
// Two kinds of speaker (the controller decides which): a companion of the player's community gets the five
// plan options (Follow me / Continue talking / Hold & guard here / Head back to Safehouse & rest / Trade
// gear); a stray from a P269 NPC group keeps its own orders and gets Hi (the opening line) / Continue talking
// (who they are, background only) / Join us? (a stub: logged, answered "Not now.") / Trade (only when their
// persona does not refuse it) / Leave.
//
// Lines live in MADialogueLines below: one table in code (archetype greetings, state barks, order acks) so
// they can move to data later. Subtitles only: no voice files exist yet (30-40 voice banks planned, SPECS 2.16;
// P218 plays them). A stray never reveals its archetype (SPECS 2.16: personas surface with group time);
// their background line is what they say about themselves.
#pragma once

#include "CoreMinimal.h"
#include "Survivor/Companions/MASurvivorAIController.h" // P187: EMACompanionOrder (the dialogue's order options and acks)

class ASurvivorCharacter;
class AMASurvivorPlayerController;
class SMADialogueRadial;
class SWidget;
class UGameViewportClient;

/** P187: every subtitle the dialogue can say, from the speaker's persona/archetype and state. */
namespace MADialogueLines
{
	/**
	 * P187: true when a stray's persona refuses trade. No hostile flag exists in the P215/P216 persona data
	 * today, so the Outlaw archetype (the one hostile-leaning archetype in code) is the gate until a real
	 * hostile marker lands; the archetype word itself is never shown to the player (SPECS 2.16). Companions
	 * always trade.
	 */
	MAKEALIVE_API bool StrayRefusesTrade(const ASurvivorCharacter* Speaker);

	/** P187: the opening "Hi": a state bark first (bleeding, sick, stressed, tired), then the companion's
	 *  archetype line, or a generic line for a stranger (never their archetype). */
	MAKEALIVE_API FString GreetingFor(const ASurvivorCharacter* Speaker, bool bCompanion);

	/** P187: "Continue talking": a companion reports exact vitals, traits and its current order; a stranger
	 *  says who they were (the persona background line, else their card description) plus a state line. */
	MAKEALIVE_API FString ContinueFor(const ASurvivorCharacter* Speaker, bool bCompanion);

	/** P187: the Join us? stub's answer (recruiting is a later item; the controller logs the ask). */
	MAKEALIVE_API FString JoinAnswerFor(const ASurvivorCharacter* Speaker);

	/** P187: what a companion says when an order is given (logged on the server as the order lands). */
	MAKEALIVE_API FString OrderAckFor(EMACompanionOrder Order);
}

/**
 * P187: the dialogue card of one conversation: title (the speaker called by their card's words, never a
 * name, SPECS 2.10), the current subtitle line, the option buttons for their kind, and the trade view (two
 * pack columns, click to give/take one). Options that close or reorder run next widget Tick (the Options
 * page's deferred-rebuild pattern), never inside the click that owns them.
 */
class MAKEALIVE_API FMADialogueRadial
{
public:
	FMADialogueRadial(AMASurvivorPlayerController* Owner, ASurvivorCharacter* Speaker, bool bCompanion);
	~FMADialogueRadial();

	/** Its inventory-less owner is not copied (the widget binds back to the controller). */
	FMADialogueRadial(const FMADialogueRadial&) = delete;
	FMADialogueRadial& operator=(const FMADialogueRadial&) = delete;

	/** Puts the card into the owner's viewport once there is one (mirrors FMASurvivorHud::Attach). */
	void Attach(const AMASurvivorPlayerController& Owner);
	/** Takes the card off the screen (also from the destructor). */
	void Detach();

	/** The root widget, for the controller's SetWidgetToFocus while the dialogue is up. */
	TSharedPtr<SWidget> GetWidget() const;
	bool IsAttached() const { return Widget.IsValid(); }

private:
	TSharedPtr<SMADialogueRadial> Widget;
	TWeakObjectPtr<UGameViewportClient> WidgetViewport;
	TWeakObjectPtr<ASurvivorCharacter> Speaker;
	bool bCompanion = false;
	bool bTradeAllowed = false;
	FString Greeting;
};
