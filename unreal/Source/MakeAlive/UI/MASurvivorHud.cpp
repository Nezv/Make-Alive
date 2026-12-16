#include "UI/MASurvivorHud.h"

#include "UI/Cards.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "GameFramework/Pawn.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "Items/Loot.h"
#include "Game/MAGameState.h"
#include "Items/MAInventoryComponent.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Character/MASurvivorPlayerController.h"
#include "Survivor/Condition/MAPlagueReanimationSubsystem.h" // W006: the fever badge polls its seconds here
#include "Survivor/Condition/MASurvivorSkillsComponent.h" // W004: the improvement toast binds OnSkillImproved
#include "Survivor/Condition/MASurvivorStressComponent.h" // W007 (P217): the stress bar and heartbeat vignette poll it
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

// A named namespace: in a unity build the anonymous ones of several files become one.
namespace MASurvivorHudParts
{
	constexpr int32 ZOrder = 5; // under the switching menu (20) and the options page (50)
	constexpr float PanelWidth = 330.f;
	constexpr float LabelWidth = 68.f;
	constexpr float BarWidth = 180.f;
	constexpr float BarHeight = 12.f;
	/** Seconds between two looks for something to search: a look is an overlap and traces, not for every frame. */
	constexpr float LookEvery = 0.15f;
	/** W001: how wide the Exhausted vignette's edge strips are. The centre stays clear (the crosshair). */
	constexpr float VignetteStrip = 70.f;
	/** W004: how long the skill-improved toast stays up. */
	constexpr float ToastSeconds = 2.5f;

	/** P110: seconds as m:ss under an hour, h:mm:ss over it (the wipe summary's time survived). */
	inline FString SurvivedText(float Seconds)
	{
		const int32 Total = FMath::Max(0, FMath::FloorToInt(Seconds));
		if (Total >= 3600)
		{
			return FString::Printf(TEXT("%d:%02d:%02d"), Total / 3600, (Total / 60) % 60, Total % 60);
		}
		return FString::Printf(TEXT("%d:%02d"), Total / 60, Total % 60);
	}
}

class SMASurvivorHud : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SMASurvivorHud) {}
	SLATE_END_ARGS()

	void Construct(const FArguments&)
	{
		const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
		SetVisibility(TAttribute<EVisibility>::CreateSP(this, &SMASurvivorHud::WholeVisibility));
		ChildSlot
		[
			SNew(SOverlay)
			+ SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)
			[
				Vignette()
			]
			+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(30, 0, 0, 30)
			[
				SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(0.f, 0.f, 0.f, 0.65f)).Padding(14, 10)
				[
					SNew(SBox).WidthOverride(MASurvivorHudParts::PanelWidth)
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
						[
							// P270: whose panel this is (their rolled name, MANames; the card words when no name was rolled).
							SNew(STextBlock)
							.Text_Lambda([this]() { return FText::FromString(SurvivorLabel()); })
							.Font(FCoreStyle::GetDefaultFontStyle("Bold", 14))
							.ColorAndOpacity(FLinearColor(1.f, 0.62f, 0.08f))
						]
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
						[
							SAssignNew(PackStrip, SWrapBox)
							.PreferredSize(MASurvivorHudParts::PanelWidth)
							.InnerSlotPadding(FVector2D(6.f, 4.f))
						]
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 2)
							[VitalLine(TEXT("Health"), true, FLinearColor(0.65f, 0.05f, 0.03f))]
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 2)
							[VitalLine(TEXT("Stamina"), false, FLinearColor(1.f, 0.62f, 0.08f))]
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 2)
							[StressLine()]
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 2)
							[StatusLine()]
					]
				]
			]
			+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 170)
			[
				SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(0.f, 0.f, 0.f, 0.7f)).Padding(16, 7)
				.Visibility(this, &SMASurvivorHud::PromptVisibility)
				[
					SurvivorCards::Words(TEXT("[E] Search"), 15, FLinearColor::White, "Bold")
				]
			]
			// W004: the skill-improved toast, above the search prompt, shown for ToastSeconds.
			+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 212)
			[
				SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(0.f, 0.f, 0.f, 0.7f)).Padding(16, 7)
				.Visibility(this, &SMASurvivorHud::ToastVisibility)
				[
					SNew(STextBlock)
					.Text_Lambda([this]() { return FText::FromString(Toast); })
					.Font(FCoreStyle::GetDefaultFontStyle("Bold", 14))
					.ColorAndOpacity(FLinearColor(1.f, 0.62f, 0.08f))
				]
			]
			// P110: the death cinematic's banner, over the pull-back (the controller owns its 2.5 s).
			+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0, 110, 0, 0)
			[
				SNew(SVerticalBox)
				.Visibility(this, &SMASurvivorHud::LostVisibility)
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
					[SurvivorCards::Words(TEXT("SURVIVOR LOST"), 34, FLinearColor(0.72f, 0.1f, 0.06f), "Bold")]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 4, 0, 0)
					[
						SNew(STextBlock)
						.Text_Lambda([this]() { return FText::FromString(LostLine); })
						.Font(FCoreStyle::GetDefaultFontStyle("Regular", 15))
						.ColorAndOpacity(FLinearColor(0.75f, 0.75f, 0.75f))
					]
			]
			// P110: the community wiped (SPECS 2.2): dark and desaturated, with the way back to the
			// menu. Visible (not HitTestInvisible) while up, so its button takes the click; the
			// root follows in WholeVisibility.
			+ SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)
			[
				SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(0.015f, 0.015f, 0.02f, 0.95f)).Padding(24)
				.Visibility(this, &SMASurvivorHud::WipeVisibility)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 50, 0, 0)
						[SurvivorCards::Words(TEXT("COMMUNITY WIPED"), 44, FLinearColor(0.62f, 0.62f, 0.62f), "Bold")]
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 2, 0, 0)
						[SurvivorCards::Words(TEXT("GAME LOST"), 20, FLinearColor(0.5f, 0.08f, 0.05f), "Bold")]
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 22, 0, 0)
						[
							SNew(STextBlock)
							.Text_Lambda([this]() { return FText::FromString(WipeText); })
							.Font(FCoreStyle::GetDefaultFontStyle("Regular", 16))
							.ColorAndOpacity(FLinearColor(0.78f, 0.78f, 0.78f))
							.Justification(ETextJustify::Center)
						]
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 30, 0, 0)
						[
							SNew(SButton)
							.OnClicked_Lambda([this]()
							{
								if (AMASurvivorPlayerController* Own = OwnerPc.Get())
								{
									Own->ReturnToMainMenuAfterWipe();
								}
								return FReply::Handled();
							})
							[
								SurvivorCards::Words(TEXT("Return to Main Menu"), 16, FLinearColor::White, "Bold")
							]
						]
				]
			]
		];
		SetItems(TArray<FMAInventoryItem>());
	}

	/** Null hides the whole HUD, and so does the survivor being destroyed. */
	void SetSurvivor(const ASurvivorCharacter* Who) { Survivor = Who; }
	void SetSearchable(bool bThere) { bSearchable = bThere; }
	/** W006: plague fever seconds left for the shown survivor (0 = no fever), polled by the owner each frame. */
	void SetFeverSeconds(float Seconds) { FeverSeconds = Seconds; }

	/** P110: the controller behind the wipe button (set per frame by the owner; read on the click). */
	void SetOwnerPc(AMASurvivorPlayerController* Owner) { OwnerPc = Owner; }
	/** P110: the death cinematic's banner (the controller's pull-back owns its timing). */
	void SetLost(bool bShow, const FString& Line) { bLostShown = bShow; LostLine = Line; }
	/** P110: the community wipe summary (built once by the owner at the wipe). */
	void SetWipe(bool bShow, const FString& Summary) { bWipeShown = bShow; WipeText = Summary; }

	/** W004: a skill gained a star: show the toast (a new one replaces the old and restarts its timer). */
	void ShowToast(const FString& Text) { Toast = Text; ToastLeft = MASurvivorHudParts::ToastSeconds; }
	void HideToast() { Toast.Reset(); ToastLeft = 0.f; }
	void TickToast(float DeltaSeconds)
	{
		if (ToastLeft > 0.f)
		{
			ToastLeft -= DeltaSeconds;
			if (ToastLeft <= 0.f) { HideToast(); }
		}
	}

	void SetItems(const TArray<FMAInventoryItem>& Items)
	{
		PackStrip->ClearChildren();
		bool bAny = false;
		for (const FMAInventoryItem& Item : Items)
		{
			if (Item.Quantity <= 0)
			{
				continue;
			}
			bAny = true;
			const FString Called = Item.DisplayName.IsEmpty() ? Item.ItemId.ToString() : Item.DisplayName.ToString();
			PackStrip->AddSlot()
			[
				SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
				.BorderBackgroundColor(FLinearColor(0.08f, 0.08f, 0.08f, 0.9f))
				.Padding(7, 3)
				[
					SurvivorCards::Words(FString::Printf(TEXT("%s x%d"), *Called, Item.Quantity), 11, FLinearColor::White)
				]
			];
		}
		if (!bAny)
		{
			PackStrip->AddSlot()[SurvivorCards::Words(TEXT("Pack empty"), 11, FLinearColor(0.45f, 0.45f, 0.45f))];
		}
	}

private:
	// P110: the lost banner keeps the root up through the cinematic, and the wipe needs the root
	// hit-testable for its button (the comment above this group is the pre-P110 rule).
	EVisibility WholeVisibility() const
	{
		if (bWipeShown)
		{
			return EVisibility::Visible;
		}
		return (Survivor.IsValid() || bLostShown) ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
	}
	EVisibility PromptVisibility() const { return bSearchable ? EVisibility::HitTestInvisible : EVisibility::Collapsed; }
	EVisibility ToastVisibility() const { return ToastLeft > 0.f && !Toast.IsEmpty() ? EVisibility::HitTestInvisible : EVisibility::Collapsed; }
	/** P110: the lost banner, under the wipe (which covers it). */
	EVisibility LostVisibility() const { return bLostShown && !bWipeShown ? EVisibility::HitTestInvisible : EVisibility::Collapsed; }
	/** P110: the wipe summary, the only hit-testable part of this HUD. */
	EVisibility WipeVisibility() const { return bWipeShown ? EVisibility::Visible : EVisibility::Collapsed; }

	/** Health or stamina of the survivor, and the most of it: both 0 without one. */
	void ReadVital(bool bHealth, float& Now, float& Most) const
	{
		Now = 0.f;
		Most = 0.f;
		const ASurvivorCharacter* Who = Survivor.Get();
		if (const UMASurvivorAttributeSet* Vitals = Who ? Who->GetAttributes() : nullptr)
		{
			Now = bHealth ? Vitals->GetHealth() : Vitals->GetStamina();
			// W001: the bars' ceilings are the effective ones (P104): Trauma shrinks Health's, Fatigue stamina's.
			Most = bHealth ? Vitals->GetEffectiveMaxHealth() : Vitals->GetEffectiveMaxStamina();
		}
	}

	/** P270: the shown survivor's label: their rolled name (MANames), else their card words (Describe). */
	FString SurvivorLabel() const
	{
		const ASurvivorCharacter* Who = Survivor.Get();
		if (!Who)
		{
			return FString();
		}
		const FString FullName = Who->GetProfile().FullName();
		return FullName.IsEmpty() ? UDiceWardrobe::Describe(Who->GetProfile()) : FullName;
	}

	FOptionalSize FilledWidth(bool bHealth) const
	{
		float Now, Most;
		ReadVital(bHealth, Now, Most);
		return FOptionalSize(Most > 0.f ? MASurvivorHudParts::BarWidth * FMath::Clamp(Now / Most, 0.f, 1.f) : 0.f);
	}

	FText VitalNumbers(bool bHealth) const
	{
		float Now, Most;
		ReadVital(bHealth, Now, Most);
		return FText::FromString(FString::Printf(TEXT("%d / %d"), FMath::CeilToInt(FMath::Max(Now, 0.f)), FMath::CeilToInt(FMath::Max(Most, 0.f))));
	}

	/** The name, the bar and the numbers. */
	TSharedRef<SWidget> VitalLine(const TCHAR* Label, bool bHealth, const FLinearColor& Colour)
	{
		const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
		return SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
			[
				SNew(SBox).WidthOverride(MASurvivorHudParts::LabelWidth)
				[
					SurvivorCards::Words(Label, 12, FLinearColor(0.75f, 0.75f, 0.75f))
				]
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
			[
				SNew(SBox).WidthOverride(MASurvivorHudParts::BarWidth).HeightOverride(MASurvivorHudParts::BarHeight)
				[
					SNew(SOverlay)
					+ SOverlay::Slot()
					[
						SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(0.08f, 0.08f, 0.08f))
					]
					+ SOverlay::Slot().HAlign(HAlign_Left)
					[
						SNew(SBox).WidthOverride_Lambda([this, bHealth]() { return FilledWidth(bHealth); })
						[
							SNew(SBorder).BorderImage(White).BorderBackgroundColor(Colour).Padding(FMargin(0.f))
						]
					]
				]
			]
			+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).HAlign(HAlign_Right)
			[
				SNew(STextBlock)
				.Text_Lambda([this, bHealth]() { return VitalNumbers(bHealth); })
				.Font(FCoreStyle::GetDefaultFontStyle("Bold", 11))
				.ColorAndOpacity(FLinearColor::White)
			];
	}

	/** W007 (P217): the shown survivor's stress component, polled like the vitals above (the Exhausted flag's
	 *  pattern: the replicated reads are the same on the server and a client, no binding to keep per switch). */
	const UMASurvivorStressComponent* StressOf() const
	{
		const ASurvivorCharacter* Who = Survivor.Get();
		return Who ? Who->GetStressComponent() : nullptr;
	}

	float Stress01Now() const
	{
		const UMASurvivorStressComponent* Stress = StressOf();
		return Stress ? Stress->GetStress01() : 0.f;
	}

	bool PeakingNow() const
	{
		const UMASurvivorStressComponent* Stress = StressOf();
		return Stress && Stress->IsPeaking();
	}

	/** W007: high stress (65+) or any running peak brings the heartbeat vignette up. */
	bool StressVignetteNow() const
	{
		const UMASurvivorStressComponent* Stress = StressOf();
		return Stress && (Stress->IsPeaking() || Stress->GetStress01() >= 0.65f);
	}

	FOptionalSize StressFilledWidth() const
	{
		return FOptionalSize(MASurvivorHudParts::BarWidth * Stress01Now());
	}

	FText StressNumbers() const
	{
		const UMASurvivorStressComponent* Stress = StressOf();
		return FText::FromString(FString::Printf(TEXT("%d"), Stress ? FMath::RoundToInt(Stress->GetStress()) : 0));
	}

	/** W007: mauve while stressed, hot red while the peak reaction runs (the peak, shown). */
	FSlateColor StressColour() const
	{
		return PeakingNow() ? FLinearColor(1.f, 0.18f, 0.12f) : FLinearColor(0.72f, 0.42f, 0.82f);
	}

	/** W007: the stress row, in the vitals rows' shape (label, bar, number). Collapsed while calm (stress at
	 *  most 2 of 100), so a settled survivor's panel looks as it did. */
	TSharedRef<SWidget> StressLine()
	{
		const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
		const TAttribute<FSlateColor> Colour = TAttribute<FSlateColor>::CreateSP(this, &SMASurvivorHud::StressColour);
		return SNew(SHorizontalBox)
			.Visibility_Lambda([this]() { return Stress01Now() > 0.02f ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
			[
				SNew(SBox).WidthOverride(MASurvivorHudParts::LabelWidth)
				[
					SurvivorCards::Words(TEXT("Stress"), 12, FLinearColor(0.75f, 0.75f, 0.75f))
				]
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
			[
				SNew(SBox).WidthOverride(MASurvivorHudParts::BarWidth).HeightOverride(MASurvivorHudParts::BarHeight)
				[
					SNew(SOverlay)
					+ SOverlay::Slot()
					[
						SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(0.08f, 0.08f, 0.08f))
					]
					+ SOverlay::Slot().HAlign(HAlign_Left)
					[
						SNew(SBox).WidthOverride_Lambda([this]() { return StressFilledWidth(); })
						[
							SNew(SBorder).BorderImage(White).BorderBackgroundColor(Colour).Padding(FMargin(0.f))
						]
					]
				]
			]
			+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).HAlign(HAlign_Right)
			[
				SNew(STextBlock)
				.Text_Lambda([this]() { return StressNumbers(); })
				.Font(FCoreStyle::GetDefaultFontStyle("Bold", 11))
				.ColorAndOpacity(FLinearColor::White)
			];
	}

	/** W001/W006: 0 Trauma, 1 Fatigue, 2 Infection, 3 Bleeding (0 or 1), 4 Fever (seconds left): what the status
	 *  chips show. All zero without a survivor (the fever seconds are the owner's poll, see SetFeverSeconds). */
	float StatusValue(int32 Kind) const
	{
		if (Kind == 4)
		{
			return FeverSeconds;
		}
		const ASurvivorCharacter* Who = Survivor.Get();
		const UMASurvivorAttributeSet* Vitals = Who ? Who->GetAttributes() : nullptr;
		if (!Vitals)
		{
			return 0.f;
		}
		switch (Kind)
		{
		case 0: return Vitals->GetTrauma();
		case 1: return Vitals->GetFatigue();
		case 2: return Vitals->GetInfection();
		default: return Vitals->IsBleeding() ? 1.f : 0.f;
		}
	}

	EVisibility StatusVisibility(int32 Kind) const
	{
		const float Value = StatusValue(Kind);
		return (Kind == 4 ? Value > 0.f : Value > 0.5f) ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
	}

	/** W006: the fever badge's countdown, m:ss (ceil, so it opens on 3:00 and reaches 0:00 only at the end). */
	FText FeverText() const
	{
		const int32 Total = FMath::CeilToInt(FMath::Max(FeverSeconds, 0.f));
		return FText::FromString(FString::Printf(TEXT("Fever %d:%02d"), Total / 60, Total % 60));
	}

	FText StatusText(int32 Kind) const
	{
		switch (Kind)
		{
		case 0: return FText::FromString(FString::Printf(TEXT("Trauma %d"), FMath::RoundToInt(StatusValue(0))));
		case 1: return FText::FromString(FString::Printf(TEXT("Fatigue %d"), FMath::RoundToInt(StatusValue(1))));
		case 2: return FText::FromString(FString::Printf(TEXT("Infection %d%%"), FMath::RoundToInt(StatusValue(2))));
		case 3: return FText::FromString(TEXT("Bleeding"));
		case 4: return FeverText(); // W006
		default: return FText::GetEmpty();
		}
	}

	/** W001: the small vitals chips under the bars. A chip is collapsed while its vital is nothing, so a healthy
	 *  survivor's panel looks as it did. Colours stay in the bars' family. */
	TSharedRef<SWidget> StatusLine()
	{
		const FLinearColor Colours[] = { FLinearColor(1.f, 0.45f, 0.2f), FLinearColor(1.f, 0.62f, 0.08f), FLinearColor(0.55f, 0.9f, 0.35f), FLinearColor(1.f, 0.15f, 0.1f), FLinearColor(0.95f, 0.9f, 0.35f) }; // W006: Fever last
		TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
		for (int32 Kind = 0; Kind < 5; ++Kind)
		{
			Row->AddSlot().AutoWidth().Padding(0, 0, 10, 0)
			[
				SNew(STextBlock)
				.Text_Lambda([this, Kind]() { return StatusText(Kind); })
				.Visibility_Lambda([this, Kind]() { return StatusVisibility(Kind); })
				.Font(FCoreStyle::GetDefaultFontStyle("Bold", 11))
				.ColorAndOpacity(Colours[Kind])
			];
		}
		return Row;
	}

	/** W001: State.Exhausted right now. Polling the replicated flag reads the same transitions
	 *  ASurvivorCharacter::OnExhaustedChanged broadcasts, without a UObject to bind that dynamic delegate to
	 *  (this HUD's owner is a plain class, like the inventory binding above it). */
	bool ExhaustedNow() const
	{
		const ASurvivorCharacter* Who = Survivor.Get();
		return Who && Who->IsExhausted();
	}

	EVisibility VignetteVisibility() const { return (ExhaustedNow() || StressVignetteNow()) ? EVisibility::HitTestInvisible : EVisibility::Collapsed; }

	/** The pulse: dark red at the edges, alpha breathing while Exhausted holds. W007: at high stress the same
	 *  strips become a heartbeat (a sharper beat, faster while the peak reaction runs); Exhausted keeps the
	 *  strips when both hold at once. */
	FSlateColor VignetteColour() const
	{
		if (ExhaustedNow())
		{
			const float Pulse = 0.5f + 0.5f * static_cast<float>(FMath::Sin(FPlatformTime::Seconds() * 6.0));
			return FLinearColor(0.35f, 0.02f, 0.01f, 0.14f + 0.2f * Pulse);
		}
		if (StressVignetteNow())
		{
			const float Rate = PeakingNow() ? 9.0 : 6.0;
			const float Beat = FMath::Pow(0.5f + 0.5f * static_cast<float>(FMath::Sin(FPlatformTime::Seconds() * Rate)), 3.f);
			const float Alpha = FMath::Clamp(0.1f + 0.18f * Stress01Now() + 0.16f * Beat, 0.f, 0.45f);
			return FLinearColor(0.3f, 0.01f, 0.02f, Alpha);
		}
		return FLinearColor(0.f, 0.f, 0.f, 0.f);
	}

	/** W001/W007: the Exhausted/stress vignette: edge strips only, so the centre (the crosshair) is never covered. */
	TSharedRef<SWidget> Vignette()
	{
		const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");
		const TAttribute<FSlateColor> Colour = TAttribute<FSlateColor>::CreateSP(this, &SMASurvivorHud::VignetteColour);
		return SNew(SOverlay)
			.Visibility(this, &SMASurvivorHud::VignetteVisibility)
			+ SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Top)
			[
				SNew(SBox).HeightOverride(MASurvivorHudParts::VignetteStrip)
				[
					SNew(SBorder).BorderImage(White).BorderBackgroundColor(Colour)
				]
			]
			+ SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Bottom)
			[
				SNew(SBox).HeightOverride(MASurvivorHudParts::VignetteStrip)
				[
					SNew(SBorder).BorderImage(White).BorderBackgroundColor(Colour)
				]
			]
			+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Fill)
			[
				SNew(SBox).WidthOverride(MASurvivorHudParts::VignetteStrip)
				[
					SNew(SBorder).BorderImage(White).BorderBackgroundColor(Colour)
				]
			]
			+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Fill)
			[
				SNew(SBox).WidthOverride(MASurvivorHudParts::VignetteStrip)
				[
					SNew(SBorder).BorderImage(White).BorderBackgroundColor(Colour)
				]
			];
	}

	TWeakObjectPtr<const ASurvivorCharacter> Survivor;
	TSharedPtr<SWrapBox> PackStrip;
	bool bSearchable = false;
	float FeverSeconds = 0.f; // W006: owner-polled plague fever seconds (0 = no fever)
	FString Toast; // W004
	float ToastLeft = 0.f; // W004
	TWeakObjectPtr<AMASurvivorPlayerController> OwnerPc; // P110: the wipe button's way back
	bool bLostShown = false; // P110
	FString LostLine; // P110
	bool bWipeShown = false; // P110
	FString WipeText; // P110
};

bool FMASurvivorHud::ByItself()
{
	// The same runs as ByItself() in Options.cpp: keep the two lists the same.
	FString Ignored;
	for (const TCHAR* Run : { TEXT("MAWalk="), TEXT("MakeAliveCheck="), TEXT("MakeAliveShots="), TEXT("MAGroupShots="), TEXT("MADiceSheet="), TEXT("ScopeShots=") })
	{
		if (FParse::Value(FCommandLine::Get(), Run, Ignored))
		{
			return true;
		}
	}
	return !FPlatformMisc::GetEnvironmentVariable(TEXT("MA_SHOTS")).IsEmpty();
}

FMASurvivorHud::FMASurvivorHud()
	: bNoPlayer(ByItself())
{
}

FMASurvivorHud::~FMASurvivorHud()
{
	Detach();
}

void FMASurvivorHud::Attach(const AMASurvivorPlayerController& Owner)
{
	if (bNoPlayer || Widget.IsValid())
	{
		return;
	}
	// The owner's own viewport only: with several players in the editor, the engine's may be another's.
	const ULocalPlayer* Local = Owner.GetLocalPlayer();
	UGameViewportClient* Viewport = Local ? Local->ViewportClient.Get() : nullptr;
	if (!Viewport)
	{
		return;
	}
	Widget = SNew(SMASurvivorHud);
	Viewport->AddViewportWidgetContent(Widget.ToSharedRef(), MASurvivorHudParts::ZOrder);
	WidgetViewport = Viewport;
}

void FMASurvivorHud::Detach()
{
	WipeSummaryText.Reset(); // P110
	bWipeTextBuilt = false; // P110
	WatchInventory(nullptr);
	WatchSkills(nullptr); // W004
	if (Widget.IsValid())
	{
		if (UGameViewportClient* Viewport = WidgetViewport.Get())
		{
			Viewport->RemoveViewportWidgetContent(Widget.ToSharedRef());
		}
		Widget.Reset();
	}
	WidgetViewport.Reset();
	Shown.Reset();
}

void FMASurvivorHud::Show(APawn* Pawn)
{
	const ASurvivorCharacter* Who = Cast<ASurvivorCharacter>(Pawn);
	if (!Widget.IsValid() || Who == Shown.Get())
	{
		return;
	}
	Shown = Who;
	Widget->SetSurvivor(Who);
	Widget->SetSearchable(false);
	Widget->HideToast(); // W004: the old survivor's toast does not follow the switch
	UntilLook = 0.f;
	WatchInventory(Who ? Who->GetInventory() : nullptr);
	WatchSkills(Who ? Who->GetSkills() : nullptr); // W004: the improvement toast binds here
}

void FMASurvivorHud::Update(const AMASurvivorPlayerController& Owner, float DeltaSeconds)
{
	Attach(Owner);
	if (!Widget.IsValid())
	{
		return;
	}
	Widget->TickToast(DeltaSeconds); // W004: before the look throttle's early return, so the toast always expires
	Show(Owner.GetPawn());

	// W006 (P107 hookup 5): the fever badge polls the subsystem each frame, like the Exhausted flag below. The
	// fever state is server-side only, so this is exact on the listen host; a remote client's world holds no
	// fever records and reads 0 (no badge) until a replicated mirror lands.
	float FeverSeconds = 0.f;
	if (const ASurvivorCharacter* Who = Shown.Get())
	{
		if (UMAPlagueReanimationSubsystem* Plague = UMAPlagueReanimationSubsystem::Get(Who->GetWorld()))
		{
			FeverSeconds = Plague->GetPlagueFeverSecondsRemaining(Who);
		}
	}
	Widget->SetFeverSeconds(FeverSeconds);

	// P110: the death banner follows the controller's cinematic, and the wipe summary is built once,
	// on the first wiped frame (its counters froze at the wipe in the game state). Both read the
	// replicated game state, so they agree on the server and on a client.
	const AMAGameState* GS = Owner.GetWorld() ? Owner.GetWorld()->GetGameState<AMAGameState>() : nullptr;
	const bool bWiped = GS && GS->IsCommunityWiped();
	if (bWiped && !bWipeTextBuilt)
	{
		WipeSummaryText = BuildWipeSummary(GS);
		bWipeTextBuilt = true;
	}
	// On the last survivor's own death the pull-back plays first; the wipe overlay settles over it.
	const bool bShowWipe = bWiped && !(Owner.IsDeathCinematicActive() && Owner.DeathCinematicRemaining() > 0.f);
	Widget->SetWipe(bShowWipe, WipeSummaryText);
	Widget->SetOwnerPc(const_cast<AMASurvivorPlayerController*>(&Owner));
	const bool bLost = Owner.IsDeathCinematicActive() && !bShowWipe;
	Widget->SetLost(bLost, bLost ? LostLineFor(Owner, GS) : FString());

	UntilLook -= DeltaSeconds;
	if (UntilLook > 0.f)
	{
		return;
	}
	UntilLook = MASurvivorHudParts::LookEvery;

	// As ASurvivorCharacter::Search looks, so the prompt is there when E would find something.
	const ASurvivorCharacter* Who = Shown.Get();
	bool bThere = false;
	if (Who && !Owner.Picking())
	{
		const FVector Looking = FRotator(0.f, Owner.GetControlRotation().Yaw, 0.f).Vector();
		bThere = ALootContainer::Reached(Who->GetWorld(), Who->GetActorLocation(), Looking, Who) != nullptr;
	}
	Widget->SetSearchable(bThere);
}

void FMASurvivorHud::WatchInventory(UMAInventoryComponent* Pack)
{
	if (UMAInventoryComponent* Old = Watched.Get())
	{
		Old->OnInventoryUpdated.Remove(WatchedHandle);
	}
	WatchedHandle.Reset();
	Watched = Pack;
	if (Pack)
	{
		WatchedHandle = Pack->OnInventoryUpdated.AddRaw(this, &FMASurvivorHud::ListInventory);
	}
	ListInventory();
}

void FMASurvivorHud::ListInventory()
{
	if (!Widget.IsValid())
	{
		return;
	}
	const UMAInventoryComponent* Pack = Watched.Get();
	Widget->SetItems(Pack ? Pack->GetItems() : TArray<FMAInventoryItem>());
}

// W004: the plain multicast delegate's binding mirrors WatchInventory's (stored handle, dropped on switch).
void FMASurvivorHud::WatchSkills(UMASurvivorSkillsComponent* Skills)
{
	if (UMASurvivorSkillsComponent* Old = WatchedSkills.Get())
	{
		Old->OnSkillImproved.Remove(WatchedSkillHandle);
	}
	WatchedSkillHandle.Reset();
	WatchedSkills = Skills;
	if (Skills)
	{
		WatchedSkillHandle = Skills->OnSkillImproved.AddRaw(this, &FMASurvivorHud::SkillImproved);
	}
}

void FMASurvivorHud::SkillImproved(EMASurvivorSkill Skill, int32 NewStars)
{
	if (!Widget.IsValid())
	{
		return;
	}
	Widget->ShowToast(FString::Printf(TEXT("%s Improved (%s)"),
		*UMASurvivorSkillsComponent::GetSkillDisplayName(Skill), *SurvivorCards::StarsText(NewStars)));
}

// P110: the wipe and lost lines call survivors by their card's words (Describe). The HUD label and
// the TAB card show their rolled name instead (MANames, P270, SPECS 2.17).
FString FMASurvivorHud::BuildWipeSummary(const AMAGameState* GS) const
{
	FString Lines;
	if (!GS)
	{
		return Lines;
	}
	Lines += FString::Printf(TEXT("Time survived: %s\n"), *MASurvivorHudParts::SurvivedText(GS->GetTimeSurvivedSeconds()));
	Lines += FString::Printf(TEXT("Zombies killed: %d\n"), GS->GetZombiesKilled());
	Lines += FString::Printf(TEXT("Containers searched: %d\n\n"), GS->GetContainersSearched());
	for (const FMAFallenSurvivor& Record : GS->GetFallen())
	{
		const ASurvivorCharacter* Who = Record.Survivor.Get();
		const FString Called = Who ? UDiceWardrobe::Describe(Who->GetProfile()) : TEXT("Survivor");
		Lines += FString::Printf(TEXT("%s - %s\n"), *Called, *Record.CauseText);
	}
	return Lines;
}

FString FMASurvivorHud::LostLineFor(const AMASurvivorPlayerController& Owner, const AMAGameState* GS) const
{
	const ASurvivorCharacter* Who = Owner.GetDeathCinematicFallen();
	if (!Who)
	{
		Who = Cast<ASurvivorCharacter>(Owner.GetPawn());
	}
	if (!Who)
	{
		return FString();
	}
	const FMAFallenSurvivor* Record = GS ? GS->FindFallen(Who) : nullptr;
	const FString Cause = (Record && !Record->CauseText.IsEmpty()) ? Record->CauseText : TEXT("killed");
	return FString::Printf(TEXT("%s - %s"), *UDiceWardrobe::Describe(Who->GetProfile()), *Cause);
}
