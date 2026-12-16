#pragma once

#include "CoreMinimal.h"
#include "Fabric.generated.h"

class UMAFabricData;

/** What one garment is dyed: the fabric and its three dyes (linear). B is the denim's weft, a melange's other tone; C a plaid's second stripe. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAFabricRolled
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Fabric")
	int32 Fabric = -1;

	/** The id of the fabric's data asset (S123): "leather_boots" is not "leather", though both are the leather fabric. None: Fabric decides. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Fabric")
	FName AssetId;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Fabric")
	FLinearColor A = FLinearColor::Gray;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Fabric")
	FLinearColor B = FLinearColor::Gray;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Fabric")
	FLinearColor C = FLinearColor::Gray;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Fabric")
	FString Word; // "indigo", "oatmeal": how to tell it apart
};

/**
 * S118: the survivors' clothes, wave 2. Each garment is a fabric (tools/P258_Clothes_WaveThree/characters/garments/fabric/make.py, the material
 * /Game/Dice/Fabric/MI_G_<fabric>) in dyes from the garment type's own palette. Wave 1's one flat colour (S104) stays, beside it:
 * the console's MA.Clothes (or -MAClothes=) says which a survivor wears when dressed.
 */
namespace Fabric
{
	/** The order of make.py's FABRICS. */
	enum EFabric : int32 { Denim, Twill, Canvas, Jersey, Rib, Flannel, Fleece, Leather, Pique, Count };

	using FRolled = FMAFabricRolled;

	/** The garments, in the order of Dice.cpp's Garments: tops, then bottoms, then the boots. */
	enum EGarment : int32 { Tee, Shirt, Hoodie, WorkJacket, LeatherJacket, Jeans, Skirt, Boots, Henley, Polo, Garments }; // the henley and the polo are wave 2's only

	/** The fabric a garment is cut from. */
	EFabric Of(int32 Garment);
	/** The material instance's name for a fabric: "denim" is MI_G_denim. */
	MAKEALIVE_API const TCHAR* Name(int32 Fabric);
	/** A dye from the garment's palette, the common ones more often. */
	MAKEALIVE_API FRolled Roll(int32 Garment, FRandomStream& Random);
	/** A fabric's own dye for a picture of it: the Nth of the palette of a garment cut from it. */
	MAKEALIVE_API FRolled Swatch(int32 Fabric, int32 Nth);
	/** The id of the garment's fabric data asset: the fabric's name, but "leather_boots" for the boots (S123). */
	MAKEALIVE_API FName AssetIdForGarment(int32 Garment);
	/** The fabric's data asset (dyes, material, thread); null when /Game/Authored/Data has none (S123). */
	MAKEALIVE_API const UMAFabricData* DataForGarment(int32 Garment);
	MAKEALIVE_API const UMAFabricData* DataForFabric(int32 FabricIdx);
	/** 1: the first clothes, one colour (S104). 2: these fabrics. 3: the Mutable wardrobe (S127; 2 where its Customizable Objects are missing). `MA.Clothes`, or -MAClothes=2 on the command line. */
	int32 Wave();
	MAKEALIVE_API void SetWave(int32 To);
}
