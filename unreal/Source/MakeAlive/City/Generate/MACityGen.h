// P289: tools/P242_City_WaveFour/world/city_gen.py + tools/P242_City_WaveFour/buildings/city_layout.py (library mode) in plain C++ (no UObject).
//
// MACityGen::Generate rolls the world with MAWorldRoll (P288), picks the baked library entries from
// models/library/library.json (P285) and lays out the runtime city: roads, lots, districts, settlements,
// POIs, farms and angled field rows, road-side grid streets, military compound, town square, wave-3
// parcels, forest, lamps, plazas, cover/clutter and spawn.  Every random draw comes from FMAPyRandom
// in Python's order (double throughout, ordered containers only), so the same seed gives the same city.
// Buildings are library entries only: no spec making / openings / interior planning (the baked sidecar
// models/library/<id>.json supplies each entry's openings and room graph).
//
// Coordinates are the city's local metres (x east, y up, z south): Unreal cm = (x, z, y) * 100, yaw = -rot_y.
// Bars are P290; this fills the city layout and writes the parity dump JSON.
#pragma once

#include "CoreMinimal.h"
#include "City/Generate/MACityLayout.h"

namespace MACityGen
{
	/** Default paths relative to the project / repository. */
	const TCHAR* DefaultRulesPath();
	const TCHAR* DefaultLibraryPath();

	/**
	 * Generates one city into OutLayout (replacing it).
	 * Empty RulesPath / LibraryPath use the repository defaults (tools/P242_City_WaveFour/world/world_rules.json,
	 * models/library/library.json).  Returns false and sets OutError on a missing file or a generation error.
	 */
	MAKEALIVE_API bool Generate(int32 Seed, const FString& RulesPath, const FString& LibraryPath,
		FMACityLayout& OutLayout, FString& OutError);

	/** Serialises an FMACityLayout as the parity dump JSON (city json shape minus specs/barricades/provenance). */
	MAKEALIVE_API FString LayoutToJson(const FMACityLayout& Layout);

	/** Writes LayoutToJson(Layout) to Path. Returns false on write failure. */
	MAKEALIVE_API bool WriteLayoutJson(const FMACityLayout& Layout, const FString& Path);
}
