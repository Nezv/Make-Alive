// P290: tools/P242_City_WaveFour/buildings/barricades.py (build_barricades) in plain C++ (no UObject).
//
// Build(FMACityLayout&, ...) reads the city layout produced by MACityGen (P289), draws the same barricades
// as the Python reference for the same seed and fills Layout.Barricades (the layout's barricades block)
// plus OutData with the full Python result shape (counts, clusters, items) for the parity dump.
//
// Every random draw comes from FMAPyRandom in Python's order (double throughout, ordered containers only,
// Python 3.12 compensated float sum replayed where Python uses sum()). Fire-escape edge keep-outs are read
// from the library entries (models/library/library.json) because FMACityLayout does not carry spec.style.
// Coordinates are city metres (x east, y up, z south): Unreal cm = (x, z, y) * 100, yaw = -rot_y.
#pragma once

#include "CoreMinimal.h"
#include "City/Generate/MACityLayout.h"

/** One barricade item as the city json "barricades.items" writes it (includes road_uid, state, species). */
struct MAKEALIVE_API FMABarricadeItem
{
	FString Id;
	FString Cluster;
	FString Kind;
	FString Model;
	FString State;
	FString Species;
	/** Position in city metres (x east, y up, z south), rounded to 0.01. */
	FVector AtM = FVector::ZeroVector;
	/** Long axis unit direction on the ground (x, z), rounded to 0.0001. */
	FVector2D Dir = FVector2D(1.0, 0.0);
	double YawDeg = 0.0;
	/** width across dir, length along dir, height, metres, rounded to 0.01. */
	FVector SizeM = FVector::ZeroVector;
	FString Road;
	FString RoadUid;
	bool bHasState = false;
	bool bHasSpecies = false;
};

/** One barricade cluster (city json "barricades.clusters"). */
struct MAKEALIVE_API FMABarricadeCluster
{
	FString Id;
	FString Kind;
	FString Story;
	FString District;
	FString Zone;
	FString Road;
	FString RoadName;
	/** Cluster centre in city metres (x, road_y, z), rounded x/z. */
	FVector AtM = FVector::ZeroVector;
	double YawDeg = 0.0;
	double GapM = 0.0;
	bool bBlocksWalk = false;
	TArray<FMABarricadeItem> Items;
};

/** The full barricades result: the city json "barricades" block. */
struct MAKEALIVE_API FMABarricadesData
{
	int32 Seed = 0;
	int32 Version = 1;
	/** Sorted (key, count) pairs for each of the four count maps. */
	TArray<TPair<FString, int32>> ClustersByKind;
	TArray<TPair<FString, int32>> ItemsByKind;
	TArray<TPair<FString, int32>> VehiclesByModel;
	TArray<TPair<FString, int32>> VehiclesByState;
	TArray<FMABarricadeCluster> Clusters;
	TArray<FMABarricadeItem> Items;
};

namespace MABarricadeGen
{
	/**
	 * Generates the barricades of Layout.Seed from Layout and fills Layout.Barricades + OutData.
	 * LibraryPath is models/library/library.json (empty uses the repository default).
	 * Returns false and sets OutError on a missing/unreadable library file.
	 */
	MAKEALIVE_API bool Build(FMACityLayout& Layout, const FString& LibraryPath, FMABarricadesData& OutData, FString& OutError);

	/** Copies OutData.Items into Layout.Barricades (called by Build; exposed for callers with cached data). */
	MAKEALIVE_API void ApplyToLayout(const FMABarricadesData& Data, FMACityLayout& Layout);

	/** Serialises OutData as the barricades JSON (seed, version, counts, clusters, items). */
	MAKEALIVE_API FString ToJson(const FMABarricadesData& Data);

	/** Writes ToJson(Data) to Path. Returns false on write failure. */
	MAKEALIVE_API bool WriteJson(const FMABarricadesData& Data, const FString& Path);
}
