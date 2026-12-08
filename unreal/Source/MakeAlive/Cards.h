#pragma once

#include "CoreMinimal.h"
#include "Dice.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

/** The pieces of a survivor's card: the new-game screen's and the switching menu's. */
namespace SurvivorCards
{
	inline TSharedRef<STextBlock> Words(const FString& Text, int32 Size, const FLinearColor& Colour, const char* Weight = "Regular")
	{
		return SNew(STextBlock).Text(FText::FromString(Text)).Font(FCoreStyle::GetDefaultFontStyle(Weight, Size)).ColorAndOpacity(Colour);
	}

	inline TSharedRef<SWidget> Square(float Side, const FLinearColor& Colour)
	{
		return SNew(SBox).WidthOverride(Side).HeightOverride(Side)
			[SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(Colour)];
	}

	/** One survivor's card: the age and the four skills, each with five squares. No names (SPECS 2.10). */
	inline TSharedRef<SWidget> Card(const FRolledSurvivor& Who)
	{
		const FLinearColor Pale(0.75f, 0.75f, 0.75f);
		TSharedRef<SVerticalBox> Rows = SNew(SVerticalBox);
		Rows->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 0, 0, 6)
			[Words(FString::Printf(TEXT("Age %d  -  %.2f m"), Who.Age, Who.Height / 100.f), 14, FLinearColor::White, "Bold")];
		const TPair<const TCHAR*, int32> Skills[] = {
			{ TEXT("Cardio"), Who.Cardio }, { TEXT("Wits"), Who.Wits }, { TEXT("Fighting"), Who.Fighting }, { TEXT("Shooting"), Who.Shooting } };
		for (const TPair<const TCHAR*, int32>& Skill : Skills)
		{
			TSharedRef<SHorizontalBox> Line = SNew(SHorizontalBox);
			Line->AddSlot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(90)[Words(Skill.Key, 13, Pale)]];
			for (int32 Star = 0; Star < 5; ++Star)
			{
				Line->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(2, 0)
					[Square(12, Star < Skill.Value ? FLinearColor(1.f, 0.62f, 0.08f) : FLinearColor(0.08f, 0.08f, 0.08f))];
			}
			Rows->AddSlot().AutoHeight().Padding(0, 2)[Line];
		}
		return Rows;
	}
}
