#include "Fabric.h"

#include "HAL/IConsoleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace
{
	TAutoConsoleVariable<int32> CVarClothes(TEXT("MA.Clothes"), 1,
		TEXT("Which clothes the survivors wear when dressed (S118). 1: the first, one colour each. 2: fabrics and palettes."), ECVF_Default);

	/** One dye of a palette, sRGB hex before wear (S118's plan). A is the main one. B and C are the denim's weft, a plaid's stripes, left out when tonal. */
	struct FDye
	{
		const TCHAR* Word;
		const TCHAR* A;
		const TCHAR* B;
		const TCHAR* C;
		int32 Weight;
	};

	const FDye Denim[] = {
		{ TEXT("indigo"), TEXT("22304A"), TEXT("6E7C98"), nullptr, 40 }, { TEXT("stone wash"), TEXT("3E5878"), TEXT("90A2BA"), nullptr, 30 },
		{ TEXT("light blue"), TEXT("7891AE"), TEXT("B4C2D2"), nullptr, 10 }, { TEXT("black"), TEXT("2B2B2F"), TEXT("56565A"), nullptr, 12 },
		{ TEXT("grey"), TEXT("5B5F66"), TEXT("8C8C90"), nullptr, 8 } };
	const FDye Twill[] = {
		{ TEXT("khaki"), TEXT("8F8466"), nullptr, nullptr, 28 }, { TEXT("olive"), TEXT("545A3D"), nullptr, nullptr, 22 },
		{ TEXT("charcoal"), TEXT("38393C"), nullptr, nullptr, 18 }, { TEXT("navy"), TEXT("2C3346"), nullptr, nullptr, 18 },
		{ TEXT("black"), TEXT("232325"), nullptr, nullptr, 14 } };
	const FDye Canvas[] = {
		{ TEXT("brown"), TEXT("7E5F3D"), nullptr, nullptr, 28 }, { TEXT("olive"), TEXT("565A3A"), nullptr, nullptr, 22 },
		{ TEXT("navy"), TEXT("2A3245"), nullptr, nullptr, 18 }, { TEXT("black"), TEXT("222224"), nullptr, nullptr, 14 },
		{ TEXT("moss grey"), TEXT("696857"), nullptr, nullptr, 18 } };
	const FDye Jersey[] = {
		{ TEXT("heather grey"), TEXT("8E8E8E"), nullptr, nullptr, 20 }, { TEXT("off-white"), TEXT("D6D0C2"), nullptr, nullptr, 18 },
		{ TEXT("faded black"), TEXT("2E2E31"), nullptr, nullptr, 16 }, { TEXT("navy"), TEXT("2D3447"), nullptr, nullptr, 14 },
		{ TEXT("olive"), TEXT("5B5C42"), nullptr, nullptr, 10 }, { TEXT("faded maroon"), TEXT("5C3035"), nullptr, nullptr, 8 },
		{ TEXT("mustard"), TEXT("A07E3C"), nullptr, nullptr, 7 }, { TEXT("brick"), TEXT("7B4B3B"), nullptr, nullptr, 7 } };
	const FDye Henley[] = {
		{ TEXT("oatmeal"), TEXT("B4A88F"), nullptr, nullptr, 26 }, { TEXT("grey"), TEXT("7D7D7D"), nullptr, nullptr, 22 },
		{ TEXT("charcoal"), TEXT("3B3C3F"), nullptr, nullptr, 20 }, { TEXT("olive"), TEXT("5A5B42"), nullptr, nullptr, 16 },
		{ TEXT("navy"), TEXT("2C3346"), nullptr, nullptr, 16 } };
	const FDye Flannel[] = { // the ground, then the stripes; the chambray is woven plain
		{ TEXT("red plaid"), TEXT("7A2524"), TEXT("1D1B1B"), nullptr, 24 }, { TEXT("blue plaid"), TEXT("2F4A60"), TEXT("2E4A3A"), TEXT("1C1C22"), 24 },
		{ TEXT("grey plaid"), TEXT("8A8A88"), TEXT("3A3A3C"), TEXT("C2BFB6"), 18 }, { TEXT("brown plaid"), TEXT("5C4332"), TEXT("9C8464"), TEXT("2A2420"), 18 },
		{ TEXT("chambray"), TEXT("7D93AE"), TEXT("7F95B0"), TEXT("7B91AB"), 16 } };
	const FDye Fleece[] = {
		{ TEXT("heather grey"), TEXT("8A8A8C"), nullptr, nullptr, 22 }, { TEXT("charcoal"), TEXT("3A3B3E"), nullptr, nullptr, 20 },
		{ TEXT("black"), TEXT("202022"), nullptr, nullptr, 16 }, { TEXT("navy"), TEXT("263046"), nullptr, nullptr, 16 },
		{ TEXT("forest"), TEXT("2F4234"), nullptr, nullptr, 14 }, { TEXT("oatmeal"), TEXT("B3A894"), nullptr, nullptr, 12 } };
	const FDye LeatherJacket[] = {
		{ TEXT("black"), TEXT("1B1B1C"), nullptr, nullptr, 36 }, { TEXT("dark brown"), TEXT("3C2B21"), nullptr, nullptr, 30 },
		{ TEXT("tan"), TEXT("6E4C33"), nullptr, nullptr, 20 }, { TEXT("oxblood"), TEXT("3F201E"), nullptr, nullptr, 14 } };
	const FDye Boots[] = {
		{ TEXT("dark brown"), TEXT("3C2B21"), nullptr, nullptr, 45 }, { TEXT("black"), TEXT("1C1C1C"), nullptr, nullptr, 35 },
		{ TEXT("wheat nubuck"), TEXT("8C6A45"), nullptr, nullptr, 20 } };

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
	default: return Waffle; // the henley
	}
}

const TCHAR* Fabric::Name(int32 Fabric)
{
	static const TCHAR* const Names[Count] = { TEXT("denim"), TEXT("twill"), TEXT("canvas"), TEXT("jersey"), TEXT("waffle"), TEXT("flannel"),
		TEXT("fleece"), TEXT("leather") };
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
	static const int32 GarmentOf[Count] = { Jeans, Skirt, WorkJacket, Tee, Henley, Shirt, Hoodie, LeatherJacket };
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
