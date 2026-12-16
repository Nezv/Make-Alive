#include "Survivor/Creation/Fabric.h"

#include "Data/MADataRegistry.h"
#include "Data/MAFabricData.h"
#include "HAL/IConsoleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"

DEFINE_LOG_CATEGORY_STATIC(LogFabric, Log, All);

namespace
{
	TAutoConsoleVariable<int32> CVarClothes(TEXT("MA.Clothes"), 3, // 2 shipped (Nez, 12-10, SPECS 5.29); 3 (S127) when its Customizable Objects are in the build, else 2
		TEXT("Which clothes the survivors wear when dressed (S118). 1: the first, one colour each. 2: the sewn clothes, in fabrics. 3: the Mutable wardrobe on the MetaHuman bodies (S127; 2 when CO_Survivor_Pilot_F is not in this build)."), ECVF_Default);

	/** Wave 3 needs its Customizable Objects: the first check that finds them sticks (a build without -Mutable content never asks again). */
	bool HasWave3()
	{
		static bool bThere = false;
		if (!bThere)
		{
			bThere = FPackageName::DoesPackageExist(TEXT("/Game/Authored/Characters/Mutable/CO_Survivor_Pilot_F"));
		}
		return bThere;
	}

	// The dyes are in the fabric data assets (/Game/Authored/Data, S123), no longer here. Nez (12-09): neutral tones only,
	// nothing green, blue or red; very dark ones are fine (SPECS 5.23).

	/** What stands in when a fabric has no data asset: grey, so that a build without the assets still dresses people. */
	Fabric::FRolled Grey(int32 Garment, FName AssetId)
	{
		Fabric::FRolled Out;
		Out.Fabric = Fabric::Of(Garment);
		Out.AssetId = AssetId;
		Out.A = FLinearColor::Gray;
		Out.B = FLinearColor::Gray;
		Out.C = FLinearColor::Gray;
		Out.Word = TEXT("grey");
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

FName Fabric::AssetIdForGarment(int32 Garment)
{
	return Garment == Boots ? FName(TEXT("leather_boots")) : FName(Name(Of(Garment)));
}

const UMAFabricData* Fabric::DataForGarment(int32 Garment)
{
	return MAData::FindFabric(AssetIdForGarment(Garment));
}

const UMAFabricData* Fabric::DataForFabric(int32 FabricIdx)
{
	return MAData::FindFabric(FName(Name(FabricIdx)));
}

Fabric::FRolled Fabric::Roll(int32 Garment, FRandomStream& Random)
{
	static bool bWarnedMissing = false;
	const UMAFabricData* Data = DataForGarment(Garment);
	FMAFabricDyeEntry Dye;
	if (Data && Data->RollDye(Random, Dye))
	{
		FRolled Out;
		Out.Fabric = Of(Garment);
		Out.AssetId = Data->FabricId.IsNone() ? AssetIdForGarment(Garment) : Data->FabricId;
		Out.A = Dye.ColorA;
		Out.B = Dye.ColorB;
		Out.C = Dye.ColorC;
		Out.Word = Dye.Word.ToString();
		return Out;
	}
	if (!bWarnedMissing)
	{
		bWarnedMissing = true;
		UE_LOG(LogFabric, Warning, TEXT("FABRIC no dyes for %s (garment %d): grey stands in. Is /Game/Authored/Data in this build?"),
			*AssetIdForGarment(Garment).ToString(), Garment);
	}
	return Grey(Garment, AssetIdForGarment(Garment));
}

Fabric::FRolled Fabric::Swatch(int32 FabricIdx, int32 Nth)
{
	const int32 Idx = FMath::Clamp(FabricIdx, 0, Count - 1);
	const UMAFabricData* Data = DataForFabric(Idx);
	if (Data && Data->Palette.Num() > 0)
	{
		const FMAFabricDyeEntry& Dye = Data->Palette[FMath::Abs(Nth) % Data->Palette.Num()];
		FRolled Out;
		Out.Fabric = Idx;
		Out.AssetId = Data->FabricId.IsNone() ? FName(Name(Idx)) : Data->FabricId;
		Out.A = Dye.ColorA;
		Out.B = Dye.ColorB;
		Out.C = Dye.ColorC;
		Out.Word = Dye.Word.ToString();
		return Out;
	}
	FRolled Out;
	Out.Fabric = Idx;
	Out.AssetId = FName(Name(Idx));
	Out.A = FLinearColor::Gray;
	Out.B = FLinearColor::Gray;
	Out.C = FLinearColor::Gray;
	Out.Word = TEXT("grey");
	return Out;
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
	const int32 Asked = CVarClothes.GetValueOnGameThread();
	return Asked >= 3 ? (HasWave3() ? 3 : 2) : (Asked == 2 ? 2 : 1);
}

void Fabric::SetWave(int32 To)
{
	Wave(); // the command line's first
	CVarClothes.AsVariable()->Set(*FString::FromInt(To), ECVF_SetByCode);
}
