// The lie of the land under a seeded city: one height per corner of the water's grid. Water is the reference: shores
// climb from the bed to one level plane, where the town, the farms and the roads are (people level what they build on).
// Away from them and from the shores the ground rises into hills that grow towards the world's own heights, carved by
// running water (stream power erosion) and slumped to rest (a talus angle).
#pragma once

#include "CoreMinimal.h"
#include "City/Generate/MACityLayout.h"

class FMACityWater;

class MAKEALIVE_API FMACityTerrain
{
public:
	/** Water must already be Init-ed with the same layout: the two share corners. */
	void Init(const FMACityLayout& Layout, const FMACityWater& Water);

	/** Height of a corner, city metres. */
	float At(int32 I, int32 K) const { return Height[K * (CountX + 1) + I]; }
	/** Height at any point of the ground, on the same triangles as the drawn mesh (diagonal from corner 0,0 to 1,1). */
	double HeightAt(const FVector2D& P) const;
	/** Corners each way, and every height row by row: for pictures of the land. */
	int32 CornersX() const { return CountX + 1; }
	int32 CornersZ() const { return CountZ + 1; }
	const TArray<float>& Heights() const { return Height; }
	/** The highest ground, and where it is. */
	double TopM() const { return Top; }
	FVector2D Peak() const { return PeakAt; }

private:
	FVector2D Min = FVector2D::ZeroVector;
	double StepM = 10.0;
	double Plane = 0.0;
	double Top = 0.0;
	FVector2D PeakAt = FVector2D::ZeroVector;
	int32 CountX = 0;
	int32 CountZ = 0;
	TArray<float> Height;
};
