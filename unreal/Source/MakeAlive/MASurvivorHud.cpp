#include "MASurvivorHud.h"

#include "Cards.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "GameFramework/Pawn.h"
#include "HAL/PlatformMisc.h"
#include "Loot.h"
#include "MAInventoryComponent.h"
#include "MASurvivorAttributes.h"
#include "MASurvivorCharacter.h"
#include "MASurvivorPlayerController.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SWrapBox.h"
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
			+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(30, 0, 0, 30)
			[
				SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(0.f, 0.f, 0.f, 0.65f)).Padding(14, 10)
				[
					SNew(SBox).WidthOverride(MASurvivorHudParts::PanelWidth)
					[
						SNew(SVerticalBox)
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
		];
		SetItems(TArray<FMAInventoryItem>());
	}

	/** Null hides the whole HUD, and so does the survivor being destroyed. */
	void SetSurvivor(const ASurvivorCharacter* Who) { Survivor = Who; }
	void SetSearchable(bool bThere) { bSearchable = bThere; }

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
	EVisibility WholeVisibility() const { return Survivor.IsValid() ? EVisibility::HitTestInvisible : EVisibility::Collapsed; }
	EVisibility PromptVisibility() const { return bSearchable ? EVisibility::HitTestInvisible : EVisibility::Collapsed; }

	/** Health or stamina of the survivor, and the most of it: both 0 without one. */
	void ReadVital(bool bHealth, float& Now, float& Most) const
	{
		Now = 0.f;
		Most = 0.f;
		const ASurvivorCharacter* Who = Survivor.Get();
		if (const UMASurvivorAttributeSet* Vitals = Who ? Who->GetAttributes() : nullptr)
		{
			Now = bHealth ? Vitals->GetHealth() : Vitals->GetStamina();
			Most = bHealth ? Vitals->GetMaxHealth() : Vitals->GetMaxStamina();
		}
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

	TWeakObjectPtr<const ASurvivorCharacter> Survivor;
	TSharedPtr<SWrapBox> PackStrip;
	bool bSearchable = false;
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
	WatchInventory(nullptr);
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
	UntilLook = 0.f;
	WatchInventory(Who ? Who->GetInventory() : nullptr);
}

void FMASurvivorHud::Update(const AMASurvivorPlayerController& Owner, float DeltaSeconds)
{
	Attach(Owner);
	if (!Widget.IsValid())
	{
		return;
	}
	Show(Owner.GetPawn());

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
