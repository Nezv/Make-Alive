#pragma once

#include "CoreMinimal.h"

/**
 * The water on a patch of ground, on a grid. No actors, no rendering: heights in, water out.
 *
 * The ground's hollows are found with a priority flood from the places water can leave (drains, the map's edge):
 * every hollow gets its spill height, its own curve of volume against level, and the area of ground that runs into
 * it. Rain adds volume, drying takes it from the wet surface, so a deep hollow with a big catchment fills first and
 * dries last. Lengths are centimetres, times seconds.
 */
class GROUNDWATER_API FWaterField
{
public:
	struct FCell
	{
		float Bed = 0.f;        // height of the ground as water sees it
		float Cover = 0.f;      // height of the highest thing over the cell
		float Open = 1.f;       // 1 under the open sky, 0 covered, soft at the edge
		float Film = 0.f;       // how wet the surface is, 0..1
		float DrySeconds = 200.f;
		float KerbDist = 1e4f;  // distance to the nearest kerb step; negative on the high side
		FVector2f Flow = FVector2f::ZeroVector; // gutter direction (length 1), 2 on a drain's grate
		int32 Basin = -1;
		bool bGround = false;
		bool bDrain = false;
		bool bRoad = false;     // the low side of a kerb, or open road
	};

	struct FBasin
	{
		TArray<float> Beds;     // the cells' beds, lowest first
		TArray<double> Sums;    // running sums of Beds
		double Capacity = 0;    // cm3 at the spill level
		double Volume = 0;
		float Spill = 0.f;
		float Level = 0.f;
		int32 Catchment = 0;    // open cells whose rain ends up here
		int32 WetCells = 0;
	};

	struct FRates
	{
		float Rain = 0.0030f;   // cm/s of water at full rain (game time: a hollow fills in minutes)
		float Evaporate = 0.0012f; // cm/s off standing water in ordinary weather
		float WetSeconds = 18.f;   // dry ground to wet under full rain
		float GutterRise = 15.f;
		float GutterFall = 90.f;
	};

	void Init(int32 InWidth, int32 InHeight, float InCell, FVector2D InOrigin, float InBaseZ);
	/** Survey result for one cell: whether it is ground at all, its height, the height of what is over it. */
	void SetSurvey(int32 Index, bool bGround, float GroundZ, float CoverZ);
	/** Kerbs, gutters, drains, the shape of the surface, then the hollows. */
	void Build(int32 Seed);
	/** One step of weather. Rain 0..1, Drying 0 (damp night) .. 2 (strong sun). */
	void Step(float Seconds, float Rain, float Drying);
	void Clear();

	/** Standing water over a cell, cm (0 when dry). */
	float Depth(int32 Index) const;
	/** Depth, negative above the water line: what the texture holds, so the water's edge is a clean contour. */
	float SignedDepth(int32 Index) const;
	int32 IndexAt(FVector2D At) const; // -1 outside

	TArray<FCell> Cells;
	TArray<FBasin> Basins;
	FRates Rates;
	int32 Width = 0, Height = 0;
	float Cell = 10.f;
	FVector2D Origin = FVector2D::ZeroVector;
	float BaseZ = 0.f;
	float Gutter = 0.f;         // how much the gutters run, 0..1

private:
	void FindKerbs();
	void Shape(int32 Seed);
	void Flood();
	void Level(FBasin& Basin) const;
};
