// The lie of the land under a seeded city: one height per corner of the water's grid. Water is the reference: shores
// climb from the bed to one level plane, where the town, the farms and the roads are (people level what they build on).
// Away from them and from the shores the ground rises into hills (the world's own heights over a seeded field of
// rolling hills and ridges), carved by running water (stream power erosion) and slumped to rest (a talus angle).
// Rivers run downhill: level with the sea next to the town, the farms and the shores, climbing their valleys upstream
// in the open country. Past the map's edge the same hills go on towards the horizon (SampleOuterHeight).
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

	/** The level plane (the town's ground) and the flat water's surface (sea, lakes, rivers by the town). */
	double PlaneM() const { return Plane; }
	double BaseSurfaceM() const { return Base; }
	/** The water's surface over a corner, city metres: the flat surface, or a river's higher surface upstream. Dry
	 *  corners next to a river carry the river's surface too, so a mesh over a bank cell tucks under the bank. */
	double WaterSurfaceAt(int32 I, int32 K) const;
	double WaterSurfaceAt(const FVector2D& P) const;
	/** Corners where a river runs above the flat surface (its sloped stretches). */
	int32 SlopedRiverCorners() const { return SlopedCorners; }
	/** Height anywhere, also outside the map: inside it is HeightAt; outside, the ground runs on from the map's edge
	 *  (exactly its height there) into far hills and ridges, or down under the sea where the edge looks onto it. */
	double SampleOuterHeight(const FVector2D& P) const;
	/** 0..1: how much the map's edge nearest P looks onto the sea (blurred the farther out P is). */
	double SeaFacing(const FVector2D& P) const;

private:
	FVector2D Min = FVector2D::ZeroVector;
	FVector2D Max = FVector2D::ZeroVector;
	double StepM = 10.0;
	double Plane = 0.0;
	double Base = -1.6;
	double Top = 0.0;
	double NoiseX = 0.0;
	double NoiseZ = 0.0;
	FVector2D PeakAt = FVector2D::ZeroVector;
	int32 CountX = 0;
	int32 CountZ = 0;
	int32 SlopedCorners = 0;
	TArray<float> Height;
	/** Per corner: the water's surface, and how far into the sea or a lake it is (no rivers). */
	TArray<float> Surface;
	TArray<float> Sea;
	FMACityRelief Relief;

	/** Bilinear sample of a corner grid, clamped to the map. */
	double SampleGrid(const TArray<float>& Grid, const FVector2D& P) const;
};
