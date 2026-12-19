// P288: tools/P242_City_WaveFour/world/world_roll.py ported to plain C++ (no UObject).
//
// RollWorld(Seed, rules, Result) reproduces roll_world(seed, rules) from world_rules.json:
// terrain heights, sea/coast/beaches, lakes, rivers, forest, settlements + districts, roads + bridges,
// farms and POIs, plus the summary and clamped-rules notes.  Every random draw comes from FMAPyRandom
// in the same order as the Python code (double throughout, ordered containers only).
//
// The JSON rules object keeps file key order: Python dict insertion order feeds the RNG sequence for
// settlement types, district mixes, POI types and prefer/prefer-weight sums.
//
// Coordinates are metres: x east from the west edge, y south from the north edge; cell = row * cols + col.
#pragma once

#include "CoreMinimal.h"

/** Mountains block of the world roll (terrain.mountains). */
struct MAKEALIVE_API FMAWorldMountain
{
	bool bPresent = false;
	bool bHasSide = false;
	FString Side;
	double Extent = 0.0;
	double HeightM = 0.0;
};

/** One lake in the exported world. */
struct MAKEALIVE_API FMAWorldLakeOut
{
	FString Id;
	FVector2D Centre = FVector2D::ZeroVector;
	int32 CentreCell = 0;
	TArray<int32> Cells;
	TArray<int32> BboxCells;
	double AreaKm2 = 0.0;
};

/** One river in the exported world (smoothed polyline + routed cells). */
struct MAKEALIVE_API FMAWorldRiverOut
{
	FString Id;
	TArray<FVector2D> Polyline;
	TArray<int32> Cells;
	int32 SourceCell = 0;
	double WidthM = 0.0;
	double WidthDownstreamM = 0.0;
	FString Mouth;
	double LengthKm = 0.0;
};

/** One district of a settlement. */
struct MAKEALIVE_API FMAWorldDistrictOut
{
	FString Type;
	TArray<int32> Cells;
	bool bHasSeedCell = false;
	int32 SeedCell = -1;
	FVector2D Centre = FVector2D::ZeroVector;
	double AreaKm2 = 0.0;
	double SharePct = 0.0;
	double TargetSharePct = 0.0;
};

/** One settlement (with its districts as cell lists). */
struct MAKEALIVE_API FMAWorldSettlementOut
{
	FString Id;
	FString Name;
	FString Type;
	FVector2D Centre = FVector2D::ZeroVector;
	int32 CentreCell = 0;
	TArray<int32> Cells;
	double AreaKm2 = 0.0;
	double TargetAreaKm2 = 0.0;
	double RadiusM = 0.0;
	bool bIsLargest = false;
	TArray<FMAWorldDistrictOut> Districts;
};

/** One farm field. */
struct MAKEALIVE_API FMAWorldFarmOut
{
	FString Id;
	FString Kind;
	TArray<int32> RectCells;
	TArray<int32> Cells;
	TArray<FVector2D> Polygon;
	double RowAngleDeg = 0.0;
	double AreaKm2 = 0.0;
	bool bHasFarmstead = false;
	FVector2D FarmsteadAt = FVector2D::ZeroVector;
	int32 FarmsteadCell = -1;
};

/** One road (highway/main/local hint) with its local bridge centres. */
struct MAKEALIVE_API FMAWorldRoadOut
{
	FString Id;
	FString Class;
	FString Label;
	TArray<FVector2D> Polyline;
	TArray<int32> Cells;
	double WidthM = 0.0;
	TArray<FVector2D> Bridges;
};

/** One bridge entry derived from a road crossing a river. */
struct MAKEALIVE_API FMAWorldBridgeOut
{
	FString PoiId;
	FVector2D At = FVector2D::ZeroVector;
	int32 Cell = 0;
	TArray<int32> CrossesCells;
	bool bHasRoadId = false;
	FString RoadId;
};

/** One point of interest. Optional fields mirror the extra keys Python adds for bridges/dams. */
struct MAKEALIVE_API FMAWorldPoiOut
{
	FString Id;
	FString Type;
	FString Label;
	FString Name;
	FVector2D At = FVector2D::ZeroVector;
	int32 Cell = 0;
	bool bHasSettlement = false;
	FString Settlement;
	bool bHasSettlementId = false;
	FString SettlementId;
	bool bHasCrossesCell = false;
	int32 CrossesCell = -1;
	bool bHasCrossesCells = false;
	TArray<int32> CrossesCells;
	bool bHasRoadId = false;
	FString RoadId;
	bool bHasRoadClass = false;
	FString RoadClass;
	bool bHasOnRiverCell = false;
	int32 OnRiverCell = -1;
};

/** Land-use percentages of the summary. */
struct MAKEALIVE_API FMAWorldLandUse
{
	double Water = 0.0;
	double Sea = 0.0;
	double Lakes = 0.0;
	double Rivers = 0.0;
	double Forest = 0.0;
	double Farms = 0.0;
	double FarmsOfFlatOpen = 0.0;
	double Settlements = 0.0;
};

/** The summary block (worlds summary). */
struct MAKEALIVE_API FMAWorldSummary
{
	int32 SettlementTotal = 0;
	TArray<TPair<FString, int32>> SettlementsByType;
	TArray<TPair<FString, double>> DistrictsPctOfSettled;
	TArray<TPair<FString, double>> DistrictsPctOfMap;
	TArray<TPair<FString, int32>> PoiCounts;
	int32 FarmSteadCount = 0;
	int32 FarmFieldCount = 0;
	double FarmsOfMapPct = 0.0;
	double FarmEligiblePctOfMap = 0.0;
	double FarmEligiblePctOfLand = 0.0;
	FMAWorldLandUse LandUse;
	int32 Rivers = 0;
	int32 Lakes = 0;
	TArray<FString> CoastEdges;
	int32 CoastDepthRangeM = 0;
	int32 CoastDepthStdM = 0;
	int32 CoastDeepestBayM = 0;
	double LargestWoodPctOfMap = 0.0;
	double LargestForestRectKm2 = 0.0;
	double LargestFarmRectKm2 = 0.0;
	FMAWorldMountain Mountains;
	bool bHasLargestSettlement = false;
	FString LargestSettlementName;
	FString LargestSettlementType;
	int32 MaxHeightM = 0;
};

/** The whole exported world, mirroring world_roll.export_world's result. */
struct MAKEALIVE_API FMAWorldRollResult
{
	int32 Seed = 0;
	FString RegionName;
	double WidthKm = 0.0;
	double HeightKm = 0.0;
	double CropMinKm = 0.0;
	int32 CellM = 0;
	int32 Cols = 0;
	int32 Rows = 0;

	TArray<FString> WaterRows;
	TArray<TArray<int32>> HeightRows;
	TArray<FString> ForestRows;

	TArray<FString> CoastEdges;
	TArray<int32> SeaCells;
	TArray<int32> CoastCells;
	TArray<int32> BeachCells;

	FMAWorldMountain Mountains;
	int32 MaxHeightM = 0;
	TArray<FMAWorldLakeOut> Lakes;
	TArray<FMAWorldRiverOut> Rivers;
	TArray<FMAWorldSettlementOut> Settlements;
	TArray<FMAWorldFarmOut> Farms;
	/** P322: each field cut into parcels (the patchwork the game draws); Id is the field's. Empty on older results. */
	TArray<FMAWorldFarmOut> FarmParcels;
	TArray<FMAWorldPoiOut> Pois;
	TArray<FMAWorldRoadOut> Roads;
	TArray<FMAWorldBridgeOut> Bridges;
	FMAWorldSummary Summary;
	TArray<FString> ClampedRules;
};

namespace MAWorldRoll
{
	/** Loads rules from a world_rules.json path and rolls one world. Returns false and sets OutError on failure. */
	MAKEALIVE_API bool RollWorld(int32 Seed, const FString& RulesPath, FMAWorldRollResult& OutResult, FString& OutError);

	/** Serialises an FMAWorldRollResult as JSON in the same shape as world_roll.py's world json. */
	MAKEALIVE_API FString ResultToJson(const FMAWorldRollResult& Result);

	/** Writes ResultToJson(Result) to Path (UTF-8/UTF-16 via FFileHelper). Returns false on write failure. */
	MAKEALIVE_API bool WriteResultJson(const FMAWorldRollResult& Result, const FString& Path);
}
