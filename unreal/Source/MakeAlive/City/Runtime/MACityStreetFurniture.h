// Visuals 4: gritty facades and street furniture for the runtime city. Self-contained: MACityRuntime.cpp makes one
// call, after the lamps and barricades are spawned (see Build).
//
//   1. Facades. The library buildings are drawn as one HISM per archetype with the flat grey M_Building / M_Glass
//      (city_library.py), which lit as primer white. Build splits every `Drawn_<id>` HISM into up to seven weathering
//      variants chosen by a hash of the building's own position (the same city always weathers the same way), and gives
//      each variant its own material instances: dark concrete, grimy brick and dark slate/olive walls, darker trim, a dark
//      roof, black metal frames and a dark, dusty, reflective glass. The materials need the BaseColor / Roughness /
//      Metallic / GrimeStrength / GroundZ parameters that tools\unreal\rebuild_city_materials.py (and city_library.py)
//      write into M_Building and M_Glass (world-space noise weathering inside the material); a library without them
//      falls back to the engine basic-shape material's "Color" for every slot, glass included (colour only). The log
//      lists the slot names of the first meshes and how many instances took which path. Ground / plinth / pad slots are
//      dark concrete. "Grey_<id>" boxes (a missing library mesh) are weathered like the drawn meshes.
//   2. The existing lamp posts (Layout.Lamps, engine shapes with no material) are painted dark iron.
//   3. Street furniture, all instanced engine shapes: black pipe railings along paved plazas and along the raised lot
//      pads of hospital / civic / commercial buildings (with openings, none near a door or over a road), vintage dark
//      iron lamp posts along the pavements, and post-and-wire perimeter fences round
//      industrial lots and some empty parcels (gaps at doors, roads and the player's start).
#pragma once

#include "CoreMinimal.h"

class AActor;
class UWorld;
struct FMACityLayout;
class FMACityWater;
class FMACityTerrain;

namespace MACityStreetFurniture
{
	/** Weathers the facades, paints the lamps and spawns the furniture. Returns the new actors (tagged MACityRuntime)
	 *  for the subsystem to track and destroy on Clear(). Call after SpawnBuildings and SpawnLamps. */
	TArray<AActor*> Build(UWorld* World, const FMACityLayout& Layout, const FMACityWater& Water, const FMACityTerrain& Terrain);
}
