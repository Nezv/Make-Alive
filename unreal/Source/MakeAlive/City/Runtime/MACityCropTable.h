// P369: what MACityCrops.cpp (the plants) and MACityCropsGround.cpp (soil, canopies, trees) both read. The sizes are
// those of tools/P369_Fields_WaveOne/build_crops.py (FAR and the tiles): change them together.
#pragma once

#include "City/Runtime/MACityCrops.h"

namespace MACrops
{
	struct FSpec
	{
		const TCHAR* Name;
		/** Metres between rows; for a square patch its side. */
		double Row;
		/** A tile's length along the row. */
		double Tile;
		/** The height of the ploughed ridge under it. */
		double Ridge;
		/** The height of the picture the far cards and canopies wear. */
		double Picture;
		bool bPatch;
	};

	/** By EMACrop, the planted eight and the ploughed plot. */
	inline const FSpec Specs[] = {
		{ TEXT("corn"), 0.65, 2.0, 0.09, 2.75, false },
		{ TEXT("wheat"), 1.6, 1.6, 0.0, 1.15, true },
		{ TEXT("sunflower"), 0.6, 2.0, 0.08, 2.15, false },
		{ TEXT("sorghum"), 0.65, 2.0, 0.09, 3.0, false },
		{ TEXT("soy"), 0.5, 2.0, 0.07, 0.62, false },
		{ TEXT("cabbage"), 0.75, 2.0, 0.08, 0.45, false },
		{ TEXT("pumpkin"), 2.4, 2.4, 0.0, 0.45, true },
		{ TEXT("stubble"), 1.6, 1.6, 0.0, 0.2, true },
		{ TEXT("ploughed"), 0.9, 2.0, 0.16, 0.0, false },
	};

	constexpr int32 PlantedCrops = 8;
	constexpr int32 Variants = 3;
	/** Where each kind of mesh is in AMACityCrops::Meshes. */
	constexpr int32 WeedMesh = PlantedCrops * Variants;
	constexpr int32 RidgeMesh = WeedMesh + 2;
	constexpr int32 CardsMesh = RidgeMesh + 1;
	constexpr int32 BaleMesh = CardsMesh + PlantedCrops;
	constexpr int32 TreeMesh = BaleMesh + 2;
	constexpr int32 MeshCount = TreeMesh + 2;

	inline const TCHAR* CropName(EMACrop Crop)
	{
		return Crop == EMACrop::Orchard ? TEXT("orchard") : Crop == EMACrop::Pasture ? TEXT("pasture")
			: Specs[static_cast<int32>(Crop)].Name;
	}
}
