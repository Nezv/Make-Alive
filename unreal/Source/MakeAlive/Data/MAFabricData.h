#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "UObject/SoftObjectPtr.h"
#include "MAFabricData.generated.h"

class UMaterialInterface;

/** One dye of a fabric's palette: the three colours of Fabric::FRolled (S118), and how often it is rolled. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAFabricDyeEntry
{
	GENERATED_BODY()

	/** "indigo", "oatmeal": how to tell it apart. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Fabric")
	FName Word;

	/** Linear, as are B and C. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Fabric")
	FLinearColor ColorA = FLinearColor::Gray;

	/** The denim's weft, a melange's other tone. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Fabric")
	FLinearColor ColorB = FLinearColor::Gray;

	/** A plaid's second stripe. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Fabric")
	FLinearColor ColorC = FLinearColor::Gray;

	/** Against the other entries' weights; 0 is never rolled. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|Fabric", meta = (ClampMin = "0"))
	float Weight = 1.f;
};

/** S123: one fabric's material and the dyes it comes in. */
UCLASS(BlueprintType)
class MAKEALIVE_API UMAFabricData : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	/** The asset's own name is used when this is not set. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Fabric")
	FName FabricId;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Fabric")
	TSoftObjectPtr<UMaterialInterface> BaseMaterial;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Fabric")
	TArray<FMAFabricDyeEntry> Palette;

	/** The thread (stitching, weft) takes the cloth's colour instead of its own. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Fabric")
	bool bMatchThreadToCloth = false;

	/** Texture tiles to the metre. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "MakeAlive|Fabric", meta = (ClampMin = "0.01"))
	float TilesPerMScale = 1.f;

	/** A dye from the palette, by weight; the same stream rolls the same dye.
	 *  False, with OutDye left at its defaults, when no entry has a weight above 0. */
	UFUNCTION(BlueprintCallable, BlueprintPure = false, Category = "MakeAlive|Fabric")
	bool RollDye(UPARAM(ref) FRandomStream& Random, FMAFabricDyeEntry& OutDye) const;

	virtual FPrimaryAssetId GetPrimaryAssetId() const override;
};
