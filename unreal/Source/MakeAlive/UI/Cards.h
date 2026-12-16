#pragma once

#include "CoreMinimal.h"
#include "Survivor/Creation/Dice.h"
#include "Data/MASurvivorData.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

class UMASurvivorSkillsComponent;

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

	/**
	 * P108: one survivor's card from explicit star counts (Cardio, Wits, Fighting, Shooting): the age and the
	 * four skills, each with seven squares (skills run 1 to 7 in play; a rolled count of 0 to 5 fills that many).
	 * P109: under the skills, the rolled traits (text and kind), coloured by kind: green a strength, pale a quirk,
	 * red a flaw.
	 * P216: under the age, the persona's background in one line and its archetype as one word, when rolled.
	 * P270 (SPECS 2.17): the title line is the survivor's rolled name (MANames), when one was rolled.
	 */
	inline TSharedRef<SWidget> CardWithStars(int32 Age, float HeightCm, const int32 Stars[4],
		const TArray<TTuple<FText, EMASurvivorTraitKind>>& Traits = {},
		const FString& PersonaBackground = FString(), const FString& PersonaArchetype = FString(),
		const FString& FullName = FString())
	{
		const FLinearColor Pale(0.75f, 0.75f, 0.75f);
		TSharedRef<SVerticalBox> Rows = SNew(SVerticalBox);
		if (!FullName.IsEmpty())
		{
			Rows->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 0, 0, 4)
				[Words(FullName, 16, FLinearColor::White, "Bold")];
		}
		Rows->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 0, 0, 6)
			[Words(FString::Printf(TEXT("Age %d  -  %.2f m"), Age, HeightCm / 100.f), 14, FLinearColor::White, "Bold")];
		if (!PersonaBackground.IsEmpty())
		{
			Rows->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 0, 0, 2)
				[Words(PersonaBackground, 12, Pale)];
		}
		if (!PersonaArchetype.IsEmpty())
		{
			Rows->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 0, 0, 6)
				[Words(PersonaArchetype, 12, FLinearColor(0.9f, 0.85f, 0.7f), "Bold")];
		}
		const TCHAR* Names[] = { TEXT("Cardio"), TEXT("Wits"), TEXT("Fighting"), TEXT("Shooting") };
		for (int32 Index = 0; Index < 4; ++Index)
		{
			const int32 Filled = FMath::Clamp(Stars[Index], 0, 7);
			TSharedRef<SHorizontalBox> Line = SNew(SHorizontalBox);
			Line->AddSlot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(90)[Words(Names[Index], 13, Pale)]];
			for (int32 Star = 0; Star < 7; ++Star)
			{
				Line->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(2, 0)
					[Square(12, Star < Filled ? FLinearColor(1.f, 0.62f, 0.08f) : FLinearColor(0.08f, 0.08f, 0.08f))];
			}
			Rows->AddSlot().AutoHeight().Padding(0, 2)[Line];
		}
		for (const TTuple<FText, EMASurvivorTraitKind>& Trait : Traits)
		{
			const FLinearColor Colour = Trait.Get<1>() == EMASurvivorTraitKind::Positive ? FLinearColor(0.55f, 0.85f, 0.55f)
				: Trait.Get<1>() == EMASurvivorTraitKind::Flaw ? FLinearColor(0.9f, 0.55f, 0.5f) : Pale;
			Rows->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 1)
				[Words(Trait.Get<0>().ToString(), 12, Colour)];
		}
		return Rows;
	}

	/** One survivor's card from the rolled stars (the new-game screen, and the switching menu before skills land). */
	inline TSharedRef<SWidget> Card(const FRolledSurvivor& Who)
	{
		const int32 Stars[] = { Who.Cardio, Who.Wits, Who.Fighting, Who.Shooting };
		return CardWithStars(Who.Age, Who.Height, Stars, Dice::TraitLinesFor(Who),
			Who.Persona.bHasPersona ? Who.Persona.BackgroundLine.ToString() : FString(),
			Who.Persona.bHasPersona ? MAPersonaRoller::ArchetypeWord(Who.Persona.Archetype) : FString(),
			Who.FullName()); // P270: the title line (the dice screen and the TAB wheel both build this card)
	}

	/** Seven star glyphs for a star count (0 to 7, clamped): the HUD skill-improved toast's "(star string)". */
	MAKEALIVE_API FString StarsText(int32 Stars);

	/**
	 * P108: one survivor's card with the live skills when Skills is given (the switching menu after spawn: the
	 * replicated 1..7 stars, not the rolled profile), else the rolled stars. Age and height are the profile's.
	 */
	MAKEALIVE_API TSharedRef<SWidget> Card(const FRolledSurvivor& Who, const UMASurvivorSkillsComponent* Skills);
}
