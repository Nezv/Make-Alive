// What lies on a seeded city's ground, for its textures and its grass (P320): a 1 m grid of what may grow where, and
// the blend of ground textures at each corner of the drawn ground.
#pragma once

#include "CoreMinimal.h"
#include "City/Generate/MACityLayout.h"

class FMACityTerrain;
class FMACityWater;

/** What grows on a square metre. None: paved, ploughed, built on or under water. */
enum class EMACityCover : uint8
{
	None,
	Meadow,
	Lawn,
	Forest,
	Shore,
	Pasture,
	/** A grass square in town (a slab of its own). */
	Green
};

class MAKEALIVE_API FMACityGroundMap
{
public:
	/** Water and Terrain must be Init-ed with the same layout; Terrain must outlive the map. */
	void Init(const FMACityLayout& Layout, const FMACityWater& Water, const FMACityTerrain& Terrain);

	/** What grows at P (city metres) and how high its foot stands (metres). */
	EMACityCover At(const FVector2D& P, double& OutHeightM) const;

	/** The ground textures at corner I, K of the water's grid: R lawn, G forest floor, B shore, A bare dirt; what is
	 *  left over is meadow. Rock is the material's own, from the slope. */
	FColor Blend(int32 I, int32 K) const;

private:
	const FMACityTerrain* Land = nullptr;
	FVector2D Min = FVector2D::ZeroVector;
	int32 Width = 0;
	int32 Depth = 0;
	TArray<uint8> Cells;
	double PastureY = 0.0;
	double GreenY = 0.0;
	/** Per corner of the drawn ground. */
	int32 CornersX = 0;
	TArray<FColor> Blends;
};
