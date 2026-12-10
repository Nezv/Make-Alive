#include "Fabric.h"

#include "HAL/IConsoleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace
{
	TAutoConsoleVariable<int32> CVarClothes(TEXT("MA.Clothes"), 2, // shipped (Nez, 12-10, SPECS 5.29)
		TEXT("Which clothes the survivors wear when dressed (S118). 1: the first, one colour each. 2: the new clothes, in fabrics."), ECVF_Default);

	/** One dye of a palette, sRGB hex before wear (S118's plan). A is the main one. B and C are the denim's weft, a plaid's stripes, left out when tonal. */
	struct FDye
	{
		const TCHAR* Word;
		const TCHAR* A;
		const TCHAR* B;
		const TCHAR* C;
		int32 Weight;
	};

	// Nez (12-09): neutral tones only, nothing green, blue or red; very dark ones are fine. Blacks, greys, off-whites and the
	// warm neutrals (brown, tan, khaki, oatmeal), kept low in saturation.
	const FDye Denim[] = {
		{ TEXT("black"), TEXT("232326"), TEXT("4C4C50"), nullptr, 38 }, { TEXT("washed black"), TEXT("3A3A3D"), TEXT("6E6E72"), nullptr, 28 },
		{ TEXT("charcoal"), TEXT("4A4B4F"), TEXT("7A7A7E"), nullptr, 18 }, { TEXT("grey"), TEXT("6A6B6E"), TEXT("9C9C9E"), nullptr, 8 },
		{ TEXT("stone"), TEXT("8E8A80"), TEXT("B8B4AA"), nullptr, 4 } };
	const FDye Twill[] = {
		{ TEXT("khaki"), TEXT("8C8470"), nullptr, nullptr, 26 }, { TEXT("stone"), TEXT("77746C"), nullptr, nullptr, 22 },
		{ TEXT("charcoal"), TEXT("38393C"), nullptr, nullptr, 20 }, { TEXT("dark brown"), TEXT("3A2F27"), nullptr, nullptr, 16 },
		{ TEXT("black"), TEXT("232325"), nullptr, nullptr, 16 } };
	const FDye Canvas[] = {
		{ TEXT("brown"), TEXT("5E4A38"), nullptr, nullptr, 26 }, { TEXT("sand"), TEXT("85795F"), nullptr, nullptr, 20 },
		{ TEXT("charcoal"), TEXT("3C3D40"), nullptr, nullptr, 20 }, { TEXT("black"), TEXT("222224"), nullptr, nullptr, 16 },
		{ TEXT("stone grey"), TEXT("6F6E69"), nullptr, nullptr, 18 } };
	const FDye Jersey[] = {
		{ TEXT("heather grey"), TEXT("8E8E8E"), nullptr, nullptr, 22 }, { TEXT("off-white"), TEXT("D6D0C2"), nullptr, nullptr, 20 },
		{ TEXT("faded black"), TEXT("2E2E31"), nullptr, nullptr, 18 }, { TEXT("charcoal"), TEXT("424346"), nullptr, nullptr, 14 },
		{ TEXT("oatmeal"), TEXT("B4A88F"), nullptr, nullptr, 12 }, { TEXT("taupe"), TEXT("6F655B"), nullptr, nullptr, 8 },
		{ TEXT("dark brown"), TEXT("3A2F28"), nullptr, nullptr, 6 } };
	const FDye Henley[] = {
		{ TEXT("oatmeal"), TEXT("B4A88F"), nullptr, nullptr, 26 }, { TEXT("grey"), TEXT("7D7D7D"), nullptr, nullptr, 22 },
		{ TEXT("charcoal"), TEXT("3B3C3F"), nullptr, nullptr, 22 }, { TEXT("black"), TEXT("252527"), nullptr, nullptr, 16 },
		{ TEXT("taupe"), TEXT("70665C"), nullptr, nullptr, 14 } };
	// The ground, then the dark band, then the thin lines (make.py's SETT). Tops v3 (Nez, 12-10: "other colours"): five plaids that
	// differ at a glance, all neutral (SPECS 5.23).
	const FDye Flannel[] = {
		{ TEXT("charcoal plaid"), TEXT("45464A"), TEXT("161618"), TEXT("9A9A9C"), 24 }, { TEXT("black and grey plaid"), TEXT("85858A"), TEXT("19191B"), TEXT("C8C8C6"), 22 },
		{ TEXT("off-white plaid"), TEXT("CFC8B8"), TEXT("4A4540"), TEXT("1E1C1A"), 18 }, { TEXT("dark brown plaid"), TEXT("4A3A2E"), TEXT("1E1813"), TEXT("A08A6C"), 20 },
		{ TEXT("tan plaid"), TEXT("9A8566"), TEXT("4C3D2E"), TEXT("E0D6C2"), 16 } };
	// The polo's (SPECS 5.25, Nez 12-10), the reference's grey first.
	const FDye PoloKnit[] = {
		{ TEXT("grey"), TEXT("A2A3A5"), nullptr, nullptr, 24 }, { TEXT("black"), TEXT("232325"), nullptr, nullptr, 22 },
		{ TEXT("charcoal"), TEXT("3E3F43"), nullptr, nullptr, 20 }, { TEXT("off-white"), TEXT("D3CDBF"), nullptr, nullptr, 14 },
		{ TEXT("taupe"), TEXT("6F655B"), nullptr, nullptr, 12 }, { TEXT("dark brown"), TEXT("3A2F28"), nullptr, nullptr, 8 } };
	const FDye Fleece[] = {
		{ TEXT("heather grey"), TEXT("8A8A8C"), nullptr, nullptr, 24 }, { TEXT("charcoal"), TEXT("3A3B3E"), nullptr, nullptr, 22 },
		{ TEXT("black"), TEXT("202022"), nullptr, nullptr, 18 }, { TEXT("dark brown"), TEXT("3A2F29"), nullptr, nullptr, 14 },
		{ TEXT("oatmeal"), TEXT("B3A894"), nullptr, nullptr, 14 }, { TEXT("taupe"), TEXT("6C645B"), nullptr, nullptr, 8 } };
	const FDye LeatherJacket[] = {
		{ TEXT("black"), TEXT("1B1B1C"), nullptr, nullptr, 40 }, { TEXT("dark brown"), TEXT("3C2B21"), nullptr, nullptr, 32 },
		{ TEXT("tan"), TEXT("6E5440"), nullptr, nullptr, 18 }, { TEXT("espresso"), TEXT("261D18"), nullptr, nullptr, 10 } };
	const FDye Boots[] = {
		{ TEXT("dark brown"), TEXT("3C2B21"), nullptr, nullptr, 45 }, { TEXT("black"), TEXT("1C1C1C"), nullptr, nullptr, 35 },
		{ TEXT("wheat nubuck"), TEXT("86705A"), nullptr, nullptr, 20 } };

	struct FSet
	{
		const FDye* Dyes;
		int32 Num;
	};
	template <int32 N>
	FSet Set(const FDye (&Of)[N])
	{
		return { Of, N };
	}

	FSet PaletteOf(int32 Garment)
	{
		switch (Garment)
		{
		case Fabric::Tee: return Set(Jersey);
		case Fabric::Shirt: return Set(Flannel);
		case Fabric::Hoodie: return Set(Fleece);
		case Fabric::WorkJacket: return Set(Canvas);
		case Fabric::LeatherJacket: return Set(LeatherJacket);
		case Fabric::Jeans: return Set(Denim);
		case Fabric::Skirt: return Set(Twill);
		case Fabric::Boots: return Set(Boots);
		case Fabric::Polo: return Set(PoloKnit);
		default: return Set(Henley);
		}
	}

	FLinearColor Hex(const TCHAR* Text)
	{
		return FLinearColor::FromSRGBColor(FColor::FromHex(FString(Text)));
	}

	FLinearColor Scaled(const FLinearColor& Of, float By, float Plus = 0.f)
	{
		return FLinearColor(Of.R * By + Plus, Of.G * By + Plus, Of.B * By + Plus, 1.f);
	}

	Fabric::FRolled Make(int32 Garment, const FDye& Dye)
	{
		Fabric::FRolled Out;
		Out.Fabric = Fabric::Of(Garment);
		Out.Word = Dye.Word;
		Out.A = Hex(Dye.A);
		if (Dye.B)
		{
			Out.B = Hex(Dye.B);
		}
		else
		{
			// Tonal: a melange's other tone, a twill's lighter weft, leather rubbed paler.
			switch (Out.Fabric)
			{
			case Fabric::Leather: Out.B = Scaled(Out.A, 1.8f, 0.01f); break;
			case Fabric::Twill:
			case Fabric::Canvas: Out.B = Scaled(Out.A, 1.12f); break;
			default: Out.B = Scaled(Out.A, 1.3f, 0.01f); break;
			}
		}
		// The plaid's second stripe: halfway to the first, if the palette gives none.
		Out.C = Dye.C ? Hex(Dye.C) : (Out.Fabric == Fabric::Flannel ? FLinearColor::LerpUsingHSV(Out.A, Out.B, 0.5f) : Scaled(Out.A, 0.7f));
		return Out;
	}
}

Fabric::EFabric Fabric::Of(int32 Garment)
{
	switch (Garment)
	{
	case Tee: return Jersey;
	case Shirt: return Flannel;
	case Hoodie: return Fleece;
	case WorkJacket: return Canvas;
	case LeatherJacket:
	case Boots: return Leather;
	case Jeans: return Denim;
	case Skirt: return Twill;
	case Polo: return Pique;
	default: return Rib; // the henley (a fine rib since tops v3, 12-10: the waffle read as a thermal)
	}
}

const TCHAR* Fabric::Name(int32 Fabric)
{
	static const TCHAR* const Names[Count] = { TEXT("denim"), TEXT("twill"), TEXT("canvas"), TEXT("jersey"), TEXT("rib"), TEXT("flannel"),
		TEXT("fleece"), TEXT("leather"), TEXT("pique") };
	return Names[FMath::Clamp(Fabric, 0, Count - 1)];
}

Fabric::FRolled Fabric::Roll(int32 Garment, FRandomStream& Random)
{
	const FSet Palette = PaletteOf(Garment);
	int32 Total = 0;
	for (int32 I = 0; I < Palette.Num; ++I)
	{
		Total += Palette.Dyes[I].Weight;
	}
	int32 Left = Random.RandRange(0, Total - 1);
	for (int32 I = 0; I < Palette.Num; ++I)
	{
		Left -= Palette.Dyes[I].Weight;
		if (Left < 0)
		{
			return Make(Garment, Palette.Dyes[I]);
		}
	}
	return Make(Garment, Palette.Dyes[0]);
}

Fabric::FRolled Fabric::Swatch(int32 Fabric, int32 Nth)
{
	static const int32 GarmentOf[Count] = { Jeans, Skirt, WorkJacket, Tee, Henley, Shirt, Hoodie, LeatherJacket, Polo };
	const int32 Garment = GarmentOf[FMath::Clamp(Fabric, 0, Count - 1)];
	const FSet Palette = PaletteOf(Garment);
	return Make(Garment, Palette.Dyes[Nth % Palette.Num]);
}

int32 Fabric::Wave()
{
	static bool bRead = false;
	if (!bRead)
	{
		bRead = true;
		int32 FromLine = 0;
		if (FParse::Value(FCommandLine::Get(), TEXT("MAClothes="), FromLine) && FromLine >= 1)
		{
			CVarClothes.AsVariable()->Set(*FString::FromInt(FromLine), ECVF_SetByCode);
		}
	}
	return CVarClothes.GetValueOnGameThread() == 2 ? 2 : 1;
}

void Fabric::SetWave(int32 To)
{
	Wave(); // the command line's first
	CVarClothes.AsVariable()->Set(*FString::FromInt(To), ECVF_SetByCode);
}
