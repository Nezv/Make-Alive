#include "UI/MADialogueRadial.h" // same folder (the module root is not an include path: subfolder files prefix ../, root files do not)

#include "UI/Cards.h"                              // SurvivorCards::Words (the HUD/Options text style)
#include "Survivor/Creation/Dice.h"                               // UDiceWardrobe::Describe + Dice::TraitLinesFor (card words; header names are MANames', P270)
#include "Items/MAInventoryComponent.h"               // the trade columns' packs (replicated reads, both sides)
#include "Survivor/Character/MASurvivorAttributes.h"               // bleeding / infection / fatigue shares for the state barks
#include "Survivor/Character/MASurvivorCharacter.h"                // the speaker: profile, persona, stress, exhaustion
#include "Survivor/Character/MASurvivorPlayerController.h"         // P187: the controller owns opening, orders, trade and closing
#include "Survivor/Condition/MASurvivorStressComponent.h" // P217: stressed/peaking reads for the state barks
#include "Data/MASurvivorPersonaData.h"         // EMAPersonaArchetype (companion flavour; a stranger's is never shown)
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "GameFramework/Pawn.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

// ---------------------------------------------------------------------------------------------------------------------
// P187: the lines table. One place, so the subtitles can move to data later (voices are P218). State barks
// outrank flavour: bleeding first, then sick, then stressed, then tired. Archetype lines are for the player's
// own companions only (their cards already show the archetype word, P216); a stranger is never read by
// archetype here (SPECS 2.16), only by their state and their background line.

namespace
{
	/** P187: the speaker's urgent state as one bark, or empty: bleeding > sick > stressed/peaking > tired. */
	FString StateLineFor(const ASurvivorCharacter* Speaker)
	{
		if (!Speaker)
		{
			return FString();
		}
		const UMASurvivorAttributeSet* Vitals = Speaker->GetAttributes();
		if (Vitals && Vitals->IsBleeding())
		{
			return TEXT("Hey... I'm bleeding pretty bad.");
		}
		if (Vitals && Vitals->IsSymptomatic())
		{
			return TEXT("Hey... this infection's not letting go of me.");
		}
		const UMASurvivorStressComponent* Stress = Speaker->GetStressComponent();
		if (Stress && (Stress->IsPeaking() || Stress->GetStress() >= 65.f))
		{
			return TEXT("Hey... give me a second — my head's loud today.");
		}
		const float FatigueShare = Vitals ? FMath::Clamp(Vitals->GetFatigue() / FMath::Max(Vitals->GetMaxStamina(), 1.f), 0.f, 1.f) : 0.f;
		if (Speaker->IsExhausted() || FatigueShare >= 0.6f)
		{
			return TEXT("Hey... I could use a rest.");
		}
		return FString();
	}

	/** P187: tiredness as a share of the stamina cap (0 without vitals): the Continue lines' "tired" read. */
	float FatigueShareOf(const ASurvivorCharacter* Speaker)
	{
		const UMASurvivorAttributeSet* Vitals = Speaker ? Speaker->GetAttributes() : nullptr;
		return Vitals ? FMath::Clamp(Vitals->GetFatigue() / FMath::Max(Vitals->GetMaxStamina(), 1.f), 0.f, 1.f) : 0.f;
	}

	/** P187: a stranger's short state sentence for Continue talking (empty when they are holding up). */
	FString StrangerStateLineFor(const ASurvivorCharacter* Speaker)
	{
		if (!Speaker)
		{
			return FString();
		}
		const UMASurvivorAttributeSet* Vitals = Speaker->GetAttributes();
		if (Vitals && Vitals->IsBleeding())
		{
			return TEXT("Bleeding, but still walking.");
		}
		if (Vitals && Vitals->IsSymptomatic())
		{
			return TEXT("Sick — a bite got me.");
		}
		const UMASurvivorStressComponent* Stress = Speaker->GetStressComponent();
		if (Stress && (Stress->IsPeaking() || Stress->GetStress() >= 65.f))
		{
			return TEXT("Jumping at shadows today.");
		}
		if (Speaker->IsExhausted() || FatigueShareOf(Speaker) >= 0.6f)
		{
			return TEXT("Dead on my feet.");
		}
		return FString();
	}

	/** P187: the companion greeting table, one line per archetype (EMAPersonaArchetype order, Data header). */
	const TCHAR* CompanionGreetingFor(EMAPersonaArchetype Archetype)
	{
		switch (Archetype)
		{
		case EMAPersonaArchetype::Caregiver: return TEXT("Hey — you holding up okay?");
		case EMAPersonaArchetype::Sage: return TEXT("Hey. Quiet out here, for once.");
		case EMAPersonaArchetype::Creator: return TEXT("Hey. I'm listening.");
		case EMAPersonaArchetype::Hero: return TEXT("Hey. Say the word.");
		case EMAPersonaArchetype::Ruler: return TEXT("Hey. What do you need?");
		case EMAPersonaArchetype::Jester: return TEXT("Hey! Still alive — don't look so surprised.");
		case EMAPersonaArchetype::Magician: return TEXT("Hey. Give me a beat, I'm taking this in.");
		case EMAPersonaArchetype::Trickster: return TEXT("Hey. Careful where you say that.");
		case EMAPersonaArchetype::Lover: return TEXT("Hey. Glad it's you out here.");
		case EMAPersonaArchetype::Outlaw: return TEXT("Hey. Make it quick.");
		case EMAPersonaArchetype::Innocent: return TEXT("Hey — hi. Okay.");
		case EMAPersonaArchetype::Everyman:
		default: return TEXT("Hey. Still here.");
		}
	}

	/** P187: a stranger's greeting table (no archetype: SPECS 2.16). Picked deterministically by persona id. */
	const TArray<const TCHAR*>& StrangerGreetings()
	{
		static const TArray<const TCHAR*> Lines = {
			TEXT("Hey."),
			TEXT("Hi."),
			TEXT("Hey — easy now. State your business."),
		};
		return Lines;
	}
}

bool MADialogueLines::StrayRefusesTrade(const ASurvivorCharacter* Speaker)
{
	// P187: no hostile flag exists in the persona data today (P215/P216), so the Outlaw archetype is the
	// trade gate until one lands. Internal only: the word is never shown (SPECS 2.16).
	return Speaker && Speaker->GetPersona().bHasPersona && Speaker->GetPersona().Archetype == EMAPersonaArchetype::Outlaw;
}

FString MADialogueLines::GreetingFor(const ASurvivorCharacter* Speaker, bool bCompanion)
{
	if (!Speaker)
	{
		return TEXT("Hey.");
	}
	if (const FString StateLine = StateLineFor(Speaker); !StateLine.IsEmpty())
	{
		return StateLine;
	}
	if (bCompanion && Speaker->GetPersona().bHasPersona)
	{
		return CompanionGreetingFor(Speaker->GetPersona().Archetype);
	}
	const TArray<const TCHAR*>& Lines = StrangerGreetings();
	const uint32 Pick = static_cast<uint32>(GetTypeHash(Speaker->GetPersonaId()) + Speaker->GetProfile().Age + Speaker->GetProfile().Hair);
	return Lines[Pick % static_cast<uint32>(Lines.Num())];
}

FString MADialogueLines::ContinueFor(const ASurvivorCharacter* Speaker, bool bCompanion)
{
	if (!Speaker)
	{
		return TEXT("...");
	}
	if (!bCompanion)
	{
		// P187 stranger: who they were (background line, else the card description), plus a state line.
		// Never the archetype (SPECS 2.16: personas surface with group time, not to strangers).
		const FMAPersonaRoll& Persona = Speaker->GetPersona();
		FString Line = (Persona.bHasPersona && !Persona.BackgroundLine.IsEmpty())
			? Persona.BackgroundLine.ToString()
			: UDiceWardrobe::Describe(Speaker->GetProfile());
		if (!Line.IsEmpty())
		{
			Line += TEXT(". ");
		}
		const FString StateLine = StrangerStateLineFor(Speaker);
		Line += StateLine.IsEmpty() ? TEXT("Just keeping our heads down.") : StateLine;
		if (StrayRefusesTrade(Speaker))
		{
			Line += TEXT(" Not trading, mind.");
		}
		return Line;
	}

	// P187 companion: the exact status report (plan P187 option 2), over the replicated vitals.
	const UMASurvivorAttributeSet* Vitals = Speaker->GetAttributes();
	const float HealthPct = Vitals && Vitals->GetEffectiveMaxHealth() > 0.f
		? 100.f * Vitals->GetHealth() / Vitals->GetEffectiveMaxHealth()
		: 0.f;
	FString Line = FString::Printf(TEXT("Health %d%%. Trauma %d, Fatigue %d, Infection %d%%."),
		FMath::RoundToInt(HealthPct),
		Vitals ? FMath::RoundToInt(Vitals->GetTrauma()) : 0,
		Vitals ? FMath::RoundToInt(Vitals->GetFatigue()) : 0,
		Vitals ? FMath::RoundToInt(Vitals->GetInfection()) : 0);
	if (Vitals && Vitals->IsBleeding())
	{
		Line += TEXT(" I'm bleeding — I need a Bandage.");
	}
	else if (HealthPct < 40.f)
	{
		Line += TEXT(" Hurting bad — a Bandage would help.");
	}
	if (FatigueShareOf(Speaker) >= 0.6f || Speaker->IsExhausted())
	{
		Line += TEXT(" Dead tired.");
	}
	if (const UMASurvivorStressComponent* Stress = Speaker->GetStressComponent(); Stress && Stress->IsPeaking())
	{
		Line += TEXT(" Stressed to the teeth right now.");
	}

	TArray<FString> TraitWords;
	for (const TTuple<FText, EMASurvivorTraitKind>& Trait : Dice::TraitLinesFor(Speaker->GetProfile()))
	{
		TraitWords.Add(Trait.Get<0>().ToString());
	}
	if (!TraitWords.IsEmpty())
	{
		Line += FString::Printf(TEXT(" Traits: %s."), *FString::Join(TraitWords, TEXT(", ")));
	}

	if (const AMASurvivorAIController* Brain = Cast<AMASurvivorAIController>(Speaker->GetController()))
	{
		switch (Brain->GetOrder())
		{
		case EMACompanionOrder::HoldAndGuardSpot: Line += TEXT(" Holding this spot."); break;
		case EMACompanionOrder::RestAtSafehouse: Line += TEXT(" Resting here."); break;
		case EMACompanionOrder::Roam: Line += TEXT(" Out roaming."); break;
		case EMACompanionOrder::FollowLeader:
		default: Line += TEXT(" Following you."); break;
		}
	}
	return Line;
}

FString MADialogueLines::JoinAnswerFor(const ASurvivorCharacter* Speaker)
{
	const UMASurvivorAttributeSet* Vitals = Speaker ? Speaker->GetAttributes() : nullptr;
	if (Vitals && Vitals->IsBleeding())
	{
		return TEXT("Not now — and I need to sit down before I fall down.");
	}
	return TEXT("Not now. We're getting by on our own.");
}

FString MADialogueLines::OrderAckFor(EMACompanionOrder Order)
{
	switch (Order)
	{
	case EMACompanionOrder::HoldAndGuardSpot: return TEXT("Holding here.");
	case EMACompanionOrder::RestAtSafehouse: return TEXT("Heading back to rest.");
	case EMACompanionOrder::Roam: return TEXT("Roaming.");
	case EMACompanionOrder::FollowLeader:
	default: return TEXT("On you — lead the way.");
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// P187: the card itself (SMADialogueRadial), in the HUD's Slate style: a dark bordered panel, bottom centre.

namespace MADialogueRadialParts
{
	constexpr int32 ZOrder = 30; // above the HUD (5) and the TAB wheel (20), under Options (50)
}

class SMADialogueRadial : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SMADialogueRadial) {}
		SLATE_ARGUMENT(TWeakObjectPtr<AMASurvivorPlayerController>, OwnerPc)
		SLATE_ARGUMENT(TWeakObjectPtr<ASurvivorCharacter>, Speaker)
		SLATE_ARGUMENT(bool, bCompanion)
		SLATE_ARGUMENT(bool, bTradeAllowed)
		SLATE_ARGUMENT(FString, Greeting)
		SLATE_ARGUMENT(FString, SpeakerTitle)
	SLATE_END_ARGS()

	void Construct(const FArguments& Args)
	{
		OwnerPc = Args._OwnerPc;
		Speaker = Args._Speaker;
		bCompanion = Args._bCompanion;
		bTradeAllowed = Args._bTradeAllowed;
		Line = Args._Greeting;
		Title = Args._SpeakerTitle;

		const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");

		OptionsList = SNew(SVerticalBox);
		if (bCompanion)
		{
			// P187 / plan option list for your own group (SPECS 2.8: "go straight up follow me" is one click).
			AddOption(TEXT("Follow me"), [this]() { QueueOrder(EMACompanionOrder::FollowLeader); });
			AddOption(TEXT("Continue talking"), [this]() { TalkMore(); });
			AddOption(TEXT("Hold & guard here"), [this]() { QueueOrder(EMACompanionOrder::HoldAndGuardSpot); });
			AddOption(TEXT("Head back to Safehouse & rest"), [this]() { QueueOrder(EMACompanionOrder::RestAtSafehouse); });
			AddOption(TEXT("Trade gear"), [this]() { EnterTrade(); });
		}
		else
		{
			// P187 stray: Hi already greeted above; no orders (their group keeps its own), recruiting is a stub.
			AddOption(TEXT("Continue talking"), [this]() { TalkMore(); });
			AddOption(TEXT("Join us?"), [this]() { AskJoin(); });
			if (bTradeAllowed)
			{
				AddOption(TEXT("Trade"), [this]() { EnterTrade(); });
			}
			AddOption(TEXT("Leave"), [this]() { bPendingClose = true; });
		}
		OptionsList->AddSlot().AutoHeight().Padding(0, 8, 0, 0)
			[SurvivorCards::Words(TEXT("Esc: leave"), 11, FLinearColor(0.55f, 0.55f, 0.55f))];

		LeftList = SNew(SVerticalBox);
		RightList = SNew(SVerticalBox);
		TradePanel = SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.f)
					[SurvivorCards::Words(TEXT("Your pack: click to give 1"), 12, FLinearColor(0.75f, 0.75f, 0.75f), "Bold")]
				+ SHorizontalBox::Slot().FillWidth(1.f).Padding(14, 0, 0, 0)
					[
						// P270: the header is dynamic (Stranger until Continue talking), so this column head is too.
						SNew(STextBlock)
						.Text_Lambda([this]() { return FText::FromString(FString::Printf(TEXT("%s: click to take 1"), *Title)); })
						.Font(FCoreStyle::GetDefaultFontStyle("Bold", 12))
						.ColorAndOpacity(FLinearColor(0.75f, 0.75f, 0.75f))
					]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.f)[LeftList.ToSharedRef()]
				+ SHorizontalBox::Slot().FillWidth(1.f).Padding(14, 0, 0, 0)[RightList.ToSharedRef()]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)
			[
				SNew(SButton)
				.OnClicked_Lambda([this]() { ExitTrade(); return FReply::Handled(); })
				.ContentPadding(FMargin(10.f, 4.f))
				[HAlignLeft(SurvivorCards::Words(TEXT("Back"), 14, FLinearColor::White, "Bold"))]
			];

		SetVisibility(TAttribute<EVisibility>::CreateSP(this, &SMADialogueRadial::WholeVisibility));
		ChildSlot
		[
			SNew(SOverlay)
			+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 90)
			[
				SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(0.f, 0.f, 0.f, 0.88f)).Padding(18, 12)
				[
					SNew(SBox).WidthOverride(560.f)
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
							[
								// P270: bound, not baked: a stranger's header becomes their name at Continue talking (TalkMore).
								SNew(STextBlock)
								.Text_Lambda([this]() { return FText::FromString(Title); })
								.Font(FCoreStyle::GetDefaultFontStyle("Bold", 14))
								.ColorAndOpacity(FLinearColor(1.f, 0.62f, 0.08f))
							]
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)
							[
								SNew(STextBlock)
								.Text_Lambda([this]() { return FText::FromString(Line); })
								.Font(FCoreStyle::GetDefaultFontStyle("Regular", 15))
								.ColorAndOpacity(FLinearColor::White)
								.AutoWrapText(true)
							]
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)
							[
								// UE 5.8 overlay slots carry no Visibility argument: Tick sets each panel's own.
								SNew(SOverlay)
								+ SOverlay::Slot()[OptionsList.ToSharedRef()]
								+ SOverlay::Slot()[TradePanel.ToSharedRef()]
							]
					]
				]
			]
		];
	}

	virtual bool SupportsKeyboardFocus() const override { return true; }

	virtual FReply OnKeyDown(const FGeometry&, const FKeyEvent& Pressed) override
	{
		if (Pressed.GetKey() == EKeys::Escape)
		{
			bPendingClose = true; // runs in Tick, never under the key event (the Options tab pattern)
			return FReply::Handled();
		}
		return FReply::Unhandled();
	}

	virtual void Tick(const FGeometry&, const double, const float DeltaSeconds) override
	{
		if (OptionsList.IsValid())
		{
			OptionsList->SetVisibility(Mode == EMADialogueMode::Dialogue ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
		}
		if (TradePanel.IsValid())
		{
			TradePanel->SetVisibility(Mode == EMADialogueMode::Trade ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
		}
		// Deferred closes: the option click that asked for them is over by now.
		if (bPendingOrder)
		{
			bPendingOrder = false;
			if (OwnerPc.IsValid())
			{
				OwnerPc->Dialogue_ChooseOrder(PendingOrder);
			}
			return; // the controller closed the card: touch nothing of ours after this
		}
		if (bPendingClose)
		{
			bPendingClose = false;
			if (OwnerPc.IsValid())
			{
				OwnerPc->CloseDialogue();
			}
			return;
		}
		// Trade lists poll the replicated packs (a transfer lands on the server first): rebuild on change.
		if (Mode == EMADialogueMode::Trade)
		{
			TradePollLeft -= DeltaSeconds;
			if (TradePollLeft <= 0.f)
			{
				TradePollLeft = 0.25f;
				if (TradeSignature() != LastTradeSignature)
				{
					RebuildTradeLists();
				}
			}
		}
	}

private:
	enum class EMADialogueMode : uint8
	{
		Dialogue,
		Trade,
	};

	EVisibility WholeVisibility() const
	{
		return Speaker.IsValid() ? EVisibility::Visible : EVisibility::Collapsed;
	}

	/** One left-aligned option button (the HUD wipe button's shape, the options page's words). */
	TSharedRef<SWidget> HAlignLeft(TSharedRef<SWidget> Inside)
	{
		return SNew(SBox).HAlign(HAlign_Left)[Inside];
	}

	void AddOption(const FString& Label, TFunction<void()> Press)
	{
		OptionsList->AddSlot().AutoHeight().Padding(0, 2)
		[
			SNew(SButton)
			.OnClicked_Lambda([Press]() { Press(); return FReply::Handled(); })
			.ContentPadding(FMargin(10.f, 5.f))
			[HAlignLeft(SurvivorCards::Words(Label, 15, FLinearColor::White, "Bold"))]
		];
	}

	void QueueOrder(EMACompanionOrder Order)
	{
		PendingOrder = Order;
		bPendingOrder = true;
	}

	void TalkMore()
	{
		if (ASurvivorCharacter* Who = Speaker.Get())
		{
			Line = MADialogueLines::ContinueFor(Who, bCompanion);
			// P270 (SPECS 2.17): they introduce themselves here: a stranger's header leaves "Stranger" for their rolled name.
			const FString FullName = Who->GetProfile().FullName();
			if (!FullName.IsEmpty())
			{
				Title = FullName;
			}
		}
	}

	void AskJoin()
	{
		// P187 stub: the controller logs the ask (recruiting is a later item) and hands back the answer line.
		if (OwnerPc.IsValid())
		{
			Line = OwnerPc->Dialogue_JoinUs();
		}
		else if (ASurvivorCharacter* Who = Speaker.Get())
		{
			Line = MADialogueLines::JoinAnswerFor(Who);
		}
	}

	void EnterTrade()
	{
		Mode = EMADialogueMode::Trade;
		Line = TEXT("Trade gear — click an item to give or take one.");
		RebuildTradeLists();
	}

	void ExitTrade()
	{
		Mode = EMADialogueMode::Dialogue;
		if (ASurvivorCharacter* Who = Speaker.Get())
		{
			Line = MADialogueLines::GreetingFor(Who, bCompanion);
		}
	}

	/** The player's own pack (right column's source, left column's list). */
	UMAInventoryComponent* PlayerPack() const
	{
		AMASurvivorPlayerController* Owner = OwnerPc.Get();
		ASurvivorCharacter* Mine = Owner ? Cast<ASurvivorCharacter>(Owner->GetPawn()) : nullptr;
		return Mine ? Mine->GetInventory() : nullptr;
	}

	/** The speaker's pack (the take side). */
	UMAInventoryComponent* SpeakerPack() const
	{
		ASurvivorCharacter* Who = Speaker.Get();
		return Who ? Who->GetInventory() : nullptr;
	}

	/** Both packs as one string (ids and quantities, in stack order): any change rebuilds the columns. */
	FString TradeSignature() const
	{
		FString Sig;
		for (const UMAInventoryComponent* Pack : { PlayerPack(), SpeakerPack() })
		{
			Sig += TEXT("|");
			if (Pack)
			{
				for (const FMAInventoryItem& Item : Pack->GetItems())
				{
					Sig += FString::Printf(TEXT("%s:%d;"), *Item.ItemId.ToString(), Item.Quantity);
				}
			}
		}
		return Sig;
	}

	/** One trade column: a button per stack (give/take exactly 1), or the empty-pack line. */
	void FillTradeColumn(TSharedRef<SVerticalBox> List, UMAInventoryComponent* Pack, bool bGiveSide)
	{
		List->ClearChildren();
		bool bAny = false;
		if (Pack)
		{
			for (const FMAInventoryItem& Item : Pack->GetItems())
			{
				if (Item.Quantity <= 0)
				{
					continue;
				}
				bAny = true;
				const FString Called = Item.DisplayName.IsEmpty() ? Item.ItemId.ToString() : Item.DisplayName.ToString();
				const FName ItemId = Item.ItemId;
				List->AddSlot().AutoHeight().Padding(0, 2)
				[
					SNew(SButton)
					.OnClicked_Lambda([this, ItemId, bGiveSide]() {
						if (OwnerPc.IsValid())
						{
							OwnerPc->Dialogue_TradeItem(ItemId, bGiveSide);
						}
						return FReply::Handled();
					})
					.ContentPadding(FMargin(8.f, 4.f))
					[HAlignLeft(SurvivorCards::Words(
						FString::Printf(TEXT("%s x%d  [%s]"), *Called, Item.Quantity, bGiveSide ? TEXT("Give 1") : TEXT("Take 1")),
						13, FLinearColor::White))]
				];
			}
		}
		if (!bAny)
		{
			List->AddSlot().AutoHeight()
				[SurvivorCards::Words(TEXT("Pack empty"), 12, FLinearColor(0.45f, 0.45f, 0.45f))];
		}
	}

	void RebuildTradeLists()
	{
		if (!LeftList.IsValid() || !RightList.IsValid())
		{
			return;
		}
		FillTradeColumn(LeftList.ToSharedRef(), PlayerPack(), true);
		FillTradeColumn(RightList.ToSharedRef(), SpeakerPack(), false);
		LastTradeSignature = TradeSignature();
	}

	TWeakObjectPtr<AMASurvivorPlayerController> OwnerPc;
	TWeakObjectPtr<ASurvivorCharacter> Speaker;
	bool bCompanion = false;
	bool bTradeAllowed = false;
	FString Title;
	FString Line;
	EMADialogueMode Mode = EMADialogueMode::Dialogue;

	TSharedPtr<SVerticalBox> OptionsList;
	TSharedPtr<SVerticalBox> TradePanel;
	TSharedPtr<SVerticalBox> LeftList;
	TSharedPtr<SVerticalBox> RightList;

	bool bPendingOrder = false;
	EMACompanionOrder PendingOrder = EMACompanionOrder::FollowLeader;
	bool bPendingClose = false;

	float TradePollLeft = 0.f;
	FString LastTradeSignature;
};

// ---------------------------------------------------------------------------------------------------------------------
// FMADialogueRadial: the owner-flavoured handle (Attach/Detach mirror FMASurvivorHud).

FMADialogueRadial::FMADialogueRadial(AMASurvivorPlayerController* Owner, ASurvivorCharacter* InSpeaker, bool bInCompanion)
	: Speaker(InSpeaker)
	, bCompanion(bInCompanion)
{
	// Trade is a companion's 5th option always; a stray trades only when their persona does not refuse it.
	bTradeAllowed = bCompanion || !MADialogueLines::StrayRefusesTrade(InSpeaker);
	Greeting = MADialogueLines::GreetingFor(InSpeaker, bCompanion);
}

FMADialogueRadial::~FMADialogueRadial()
{
	Detach();
}

TSharedPtr<SWidget> FMADialogueRadial::GetWidget() const
{
	return Widget.IsValid() ? StaticCastSharedPtr<SWidget>(Widget) : TSharedPtr<SWidget>();
}

void FMADialogueRadial::Attach(const AMASurvivorPlayerController& Owner)
{
	if (Widget.IsValid())
	{
		return;
	}
	const ULocalPlayer* Local = Owner.GetLocalPlayer();
	UGameViewportClient* Viewport = Local ? Local->ViewportClient.Get() : nullptr;
	if (!Viewport || !Speaker.IsValid())
	{
		return;
	}
	// P270 (SPECS 2.17): companions are headed by their rolled name (MANames) from the first line;
	// a stranger is headed "Stranger" until Continue talking, when they give their name (TalkMore).
	const FString FullName = Speaker->GetProfile().FullName();
	const FString SpeakerTitle = bCompanion
		? (FullName.IsEmpty() ? UDiceWardrobe::Describe(Speaker->GetProfile()) : FullName)
		: FString(TEXT("Stranger"));
	Widget = SNew(SMADialogueRadial)
		.OwnerPc(TWeakObjectPtr<AMASurvivorPlayerController>(const_cast<AMASurvivorPlayerController*>(&Owner)))
		.Speaker(Speaker)
		.bCompanion(bCompanion)
		.bTradeAllowed(bTradeAllowed)
		.Greeting(Greeting)
		.SpeakerTitle(SpeakerTitle);
	Viewport->AddViewportWidgetContent(StaticCastSharedPtr<SWidget>(Widget).ToSharedRef(), MADialogueRadialParts::ZOrder);
	WidgetViewport = Viewport;
}

void FMADialogueRadial::Detach()
{
	if (Widget.IsValid())
	{
		if (UGameViewportClient* Viewport = WidgetViewport.Get())
		{
			Viewport->RemoveViewportWidgetContent(StaticCastSharedPtr<SWidget>(Widget).ToSharedRef());
		}
		Widget.Reset();
	}
	WidgetViewport.Reset();
}
