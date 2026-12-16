#include "UI/Cards.h"

#include "Survivor/Condition/MASurvivorSkillsComponent.h"

namespace SurvivorCards
{
	FString StarsText(int32 Stars)
	{
		const int32 Filled = FMath::Clamp(Stars, 0, 7);
		FString Text;
		for (int32 Star = 0; Star < 7; ++Star)
		{
			Text += Star < Filled ? TEXT("\u2605") : TEXT("\u2606");
		}
		return Text;
	}

	TSharedRef<SWidget> Card(const FRolledSurvivor& Who, const UMASurvivorSkillsComponent* Skills)
	{
		int32 Stars[] = { Who.Cardio, Who.Wits, Who.Fighting, Who.Shooting };
		if (Skills)
		{
			Stars[0] = Skills->GetCardioStars();
			Stars[1] = Skills->GetWitsStars();
			Stars[2] = Skills->GetFightingStars();
			Stars[3] = Skills->GetShootingStars();
		}
		return CardWithStars(Who.Age, Who.Height, Stars, Dice::TraitLinesFor(Who),
			Who.Persona.bHasPersona ? Who.Persona.BackgroundLine.ToString() : FString(),
			Who.Persona.bHasPersona ? MAPersonaRoller::ArchetypeWord(Who.Persona.Archetype) : FString());
	}
}
