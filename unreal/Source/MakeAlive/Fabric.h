#pragma once

#include "CoreMinimal.h"

/**
 * S118: the survivors' clothes, wave 2. Each garment is a fabric (tools/unreal/characters/garments/fabric/make.py, the material
 * /Game/Dice/Fabric/MI_G_<fabric>) in dyes from the garment type's own palette. Wave 1's one flat colour (S104) stays, beside it:
 * the console's MA.Clothes (or -MAClothes=) says which a survivor wears when dressed.
 */
namespace Fabric
{
	/** The order of make.py's FABRICS. */
	enum EFabric : int32 { Denim, Twill, Canvas, Jersey, Rib, Flannel, Fleece, Leather, Pique, Count };

	/** What one garment is dyed: the fabric and its three dyes (linear). B is the denim's weft, a melange's other tone; C a plaid's second stripe. */
	struct FRolled
	{
		int32 Fabric = -1;
		FLinearColor A = FLinearColor::Gray, B = FLinearColor::Gray, C = FLinearColor::Gray;
		const TCHAR* Word = TEXT(""); // "indigo", "oatmeal": how to tell it apart
	};

	/** The garments, in the order of Dice.cpp's Garments: tops, then bottoms, then the boots. */
	enum EGarment : int32 { Tee, Shirt, Hoodie, WorkJacket, LeatherJacket, Jeans, Skirt, Boots, Henley, Polo, Garments }; // the henley and the polo are wave 2's only

	/** The fabric a garment is cut from. */
	EFabric Of(int32 Garment);
	/** The material instance's name for a fabric: "denim" is MI_G_denim. */
	const TCHAR* Name(int32 Fabric);
	/** A dye from the garment's palette, the common ones more often. */
	FRolled Roll(int32 Garment, FRandomStream& Random);
	/** A fabric's own dye for a picture of it: the Nth of the palette of a garment cut from it. */
	FRolled Swatch(int32 Fabric, int32 Nth);
	/** 1: the first clothes, one colour (S104). 2: these fabrics. `MA.Clothes`, or -MAClothes=2 on the command line. */
	int32 Wave();
	void SetWave(int32 To);
}
