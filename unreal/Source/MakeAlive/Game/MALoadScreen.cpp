#include "Game/MALoadScreen.h"

#include "Game/MASaveFile.h"
#include "Styling/CoreStyle.h"
#include "UI/Cards.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"

namespace
{
	const FLinearColor Faint(0.6f, 0.6f, 0.6f, 1.f);
	const FLinearColor Fault(0.85f, 0.45f, 0.3f, 1.f);

	FString Played(double Seconds)
	{
		const int32 Minutes = FMath::FloorToInt(Seconds / 60.0);
		return Minutes >= 60 ? FString::Printf(TEXT("%d h %02d min played"), Minutes / 60, Minutes % 60)
			: FString::Printf(TEXT("%d min played"), Minutes);
	}

	FString Date(const FDateTime& Utc)
	{
		const FDateTime Local = Utc + (FDateTime::Now() - FDateTime::UtcNow());
		return FString::Printf(TEXT("%04d-%02d-%02d  %02d:%02d"), Local.GetYear(), Local.GetMonth(), Local.GetDay(), Local.GetHour(), Local.GetMinute());
	}

	const TCHAR* Why(MASaveFile::EState State)
	{
		switch (State)
		{
		case MASaveFile::EState::Older: return TEXT("Made by an older version of the game: it cannot be loaded.");
		case MASaveFile::EState::Newer: return TEXT("Made by a newer version of the game: it cannot be loaded.");
		default: return TEXT("Damaged: it cannot be loaded.");
		}
	}

	TSharedRef<SWidget> Row(const MASaveFile::FListed& One, const TFunction<void(FName)>& OnPick)
	{
		using SurvivorCards::Words;
		const bool bGood = One.State == MASaveFile::EState::Good;
		const TSharedRef<SVerticalBox> Lines = SNew(SVerticalBox);
		auto Line = [&Lines](const FString& Text, int32 Size, const FLinearColor& Colour, const char* Weight = "Regular")
		{
			Lines->AddSlot().AutoHeight().Padding(0, 1)[Words(Text, Size, Colour, Weight)];
		};
		Line(bGood ? (One.Names.IsEmpty() ? FString(TEXT("Saved game")) : One.Names) : One.Slot.ToString(), 20, bGood ? FLinearColor::White : Faint, "Bold");
		if (bGood)
		{
			Line(FString::Printf(TEXT("%s  ·  %s  ·  %s"), *One.City, *Played(One.PlayedSeconds), *Date(One.Saved)), 14, Faint);
			if (One.bFromBackup)
			{
				Line(TEXT("The last save is damaged: this is the one before it."), 13, Fault);
			}
		}
		else
		{
			Line(Date(One.Saved), 14, Faint);
			Line(Why(One.State), 13, Fault);
		}

		const TSharedRef<SHorizontalBox> Content = SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)[Lines];
		if (bGood)
		{
			const FName Slot = One.Slot;
			Content->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(16, 0, 0, 0)
			[
				SNew(SButton)
				.ContentPadding(FMargin(28, 9))
				.OnClicked_Lambda([OnPick, Slot]() { OnPick(Slot); return FReply::Handled(); })
				[Words(TEXT("Load"), 18, FLinearColor::Black, "Bold")]
			];
		}
		return SNew(SBorder)
			.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
			.BorderBackgroundColor(FLinearColor(0.035f, 0.035f, 0.04f, 1.f))
			.Padding(FMargin(20, 12))
			[Content];
	}
}

TSharedRef<SWidget> MALoadScreen::Make(TFunction<void(FName)> OnPick, TFunction<void()> OnBack)
{
	using SurvivorCards::Words;
	const TSharedRef<SScrollBox> List = SNew(SScrollBox);
	const TArray<MASaveFile::FListed> Saves = MASaveFile::List();
	for (const MASaveFile::FListed& One : Saves)
	{
		List->AddSlot().Padding(0, 0, 0, 10)[Row(One, OnPick)];
	}
	if (Saves.IsEmpty())
	{
		List->AddSlot().HAlign(HAlign_Center).Padding(0, 40)[Words(TEXT("There are no saved games yet."), 18, Faint)];
	}
	UE_LOG(LogTemp, Display, TEXT("LOAD screen: %d saved games"), Saves.Num());
	for (const MASaveFile::FListed& One : Saves)
	{
		UE_LOG(LogTemp, Display, TEXT("LOAD screen row: %s state %d%s | %s | %s | %.0f s"), *One.Slot.ToString(), static_cast<int32>(One.State),
			One.bFromBackup ? TEXT(" (backup)") : TEXT(""), *One.Names, *One.City, One.PlayedSeconds);
	}

	return SNew(SBorder)
		.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
		.BorderBackgroundColor(FLinearColor::Black)
		.HAlign(HAlign_Center)
		.OnMouseButtonDown_Lambda([](const FGeometry&, const FPointerEvent&) { return FReply::Handled(); })
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 28, 0, 18)[Words(TEXT("LOAD GAME"), 14, Faint, "Bold")]
			+ SVerticalBox::Slot().FillHeight(1.f)[SNew(SBox).WidthOverride(760.f)[List]]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 16, 0, 28)
				[
					SNew(SButton)
					.ContentPadding(FMargin(36, 10))
					.OnClicked_Lambda([OnBack]() { OnBack(); return FReply::Handled(); })
					[Words(TEXT("Back"), 18, FLinearColor::Black, "Bold")]
				]
		];
}
