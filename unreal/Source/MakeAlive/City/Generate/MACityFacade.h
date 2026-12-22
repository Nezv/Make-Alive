// P370: what the city's walls can look like. A building's wall kind comes from the library (spec.style.wall); the
// generator gives every building one of the kind's looks (FMACityBuilding::Facade, an index into Looks()) so that
// neighbours differ, and the runtime makes the materials from the same table.
#pragma once

#include "CoreMinimal.h"

namespace MACityFacade
{
	enum class EWall : uint8 { Brick, Stone, Render, Siding, Corrugated, Glass, Concrete, Num };

	/** The Pattern parameter of M_Building (tools/unreal/rebuild_city_materials.py). */
	enum EPattern { Plain = 0, Bricks = 1, CutStone = 2, Panels = 3, Boards = 4, Ribs = 5, Shingles = 6 };

	struct FLook
	{
		EWall Wall;
		const TCHAR* WallHex;  // sRGB
		const TCHAR* TrimHex;  // frames, sills, cornices
		const TCHAR* RoofHex;  // a pitched roof's covering
		float Rough;
		float Grime;           // 0..1: how dark the foot of the wall and the rain streaks go
		int32 Pattern;
	};

	inline const TArray<FLook>& Looks()
	{
		// real materials' colours, weathered: nothing clean, nothing bright
		static const TArray<FLook> Table = {
			{EWall::Brick, TEXT("6a3f35"), TEXT("6e6a5f"), TEXT("3b3a3a"), 0.88f, 0.75f, Bricks},      // red
			{EWall::Brick, TEXT("56342d"), TEXT("4a4038"), TEXT("44382f"), 0.86f, 0.90f, Bricks},      // dark red
			{EWall::Brick, TEXT("5c4a3d"), TEXT("3a3632"), TEXT("35393c"), 0.88f, 0.85f, Bricks},      // brown
			{EWall::Brick, TEXT("7d6b4f"), TEXT("5c5648"), TEXT("4a3b33"), 0.90f, 0.70f, Bricks},      // yellow stock
			{EWall::Brick, TEXT("5d5c58"), TEXT("383836"), TEXT("3b3a3a"), 0.84f, 0.80f, Bricks},      // painted grey
			{EWall::Stone, TEXT("7b7668"), TEXT("5d594e"), TEXT("3b4145"), 0.86f, 0.75f, CutStone},    // limestone
			{EWall::Stone, TEXT("5f6163"), TEXT("3f4143"), TEXT("35393c"), 0.82f, 0.70f, CutStone},    // granite
			{EWall::Stone, TEXT("75644d"), TEXT("54493a"), TEXT("44382f"), 0.88f, 0.80f, CutStone},    // sandstone
			{EWall::Stone, TEXT("484846"), TEXT("343433"), TEXT("3b3a3a"), 0.90f, 1.00f, CutStone},    // soot-black
			{EWall::Render, TEXT("80704f"), TEXT("5f5a4c"), TEXT("5a3a2e"), 0.90f, 0.75f, Plain},      // ochre
			{EWall::Render, TEXT("837d6c"), TEXT("4d4a42"), TEXT("44382f"), 0.91f, 0.85f, Plain},      // pale
			{EWall::Render, TEXT("596355"), TEXT("6b6a5e"), TEXT("3b3a3a"), 0.89f, 0.80f, Plain},      // green
			{EWall::Render, TEXT("566069"), TEXT("6a6b69"), TEXT("35393c"), 0.88f, 0.75f, Plain},      // blue-grey
			{EWall::Render, TEXT("77584b"), TEXT("5e564a"), TEXT("5a3a2e"), 0.90f, 0.80f, Plain},      // terracotta
			{EWall::Siding, TEXT("85837a"), TEXT("55544f"), TEXT("3b3a3a"), 0.84f, 0.75f, Boards},     // off-white
			{EWall::Siding, TEXT("505e68"), TEXT("7f7d74"), TEXT("35393c"), 0.84f, 0.70f, Boards},     // blue
			{EWall::Siding, TEXT("56614f"), TEXT("7b796d"), TEXT("44382f"), 0.85f, 0.75f, Boards},     // green
			{EWall::Siding, TEXT("5e3531"), TEXT("7a776c"), TEXT("3b3a3a"), 0.86f, 0.80f, Boards},     // barn red
			{EWall::Siding, TEXT("63655f"), TEXT("44443f"), TEXT("4a3b33"), 0.85f, 0.80f, Boards},     // grey
			{EWall::Corrugated, TEXT("5f4a3c"), TEXT("3a322c"), TEXT("5a4a40"), 0.80f, 0.95f, Ribs},   // rust
			{EWall::Corrugated, TEXT("6a6d6e"), TEXT("46494b"), TEXT("565a5c"), 0.70f, 0.75f, Ribs},   // bare steel
			{EWall::Corrugated, TEXT("4c5a50"), TEXT("353b37"), TEXT("474f4a"), 0.76f, 0.80f, Ribs},   // green paint
			{EWall::Glass, TEXT("3f4a52"), TEXT("2c3134"), TEXT("383b3c"), 0.60f, 0.45f, Plain},       // blue-grey
			{EWall::Glass, TEXT("414d49"), TEXT("2b302e"), TEXT("383b3c"), 0.62f, 0.50f, Plain},       // green-grey
			{EWall::Glass, TEXT("4b443c"), TEXT("2f2b27"), TEXT("383b3c"), 0.60f, 0.50f, Plain},       // bronze
			{EWall::Concrete, TEXT("5e5f5c"), TEXT("424341"), TEXT("383b3c"), 0.90f, 0.85f, Panels},   // concrete
			{EWall::Concrete, TEXT("6b6960"), TEXT("4b4a44"), TEXT("44403a"), 0.91f, 0.95f, Panels},   // sandy concrete
			{EWall::Concrete, TEXT("4c4e4e"), TEXT("383a3a"), TEXT("383b3c"), 0.88f, 1.00f, Panels},   // wet dark concrete
		};
		return Table;
	}

	/** The library's name for a wall. */
	inline EWall KindOf(const FString& Wall)
	{
		if (Wall == TEXT("brick")) return EWall::Brick;
		if (Wall == TEXT("stone")) return EWall::Stone;
		if (Wall == TEXT("render")) return EWall::Render;
		if (Wall == TEXT("siding")) return EWall::Siding;
		if (Wall == TEXT("corrugated")) return EWall::Corrugated;
		if (Wall == TEXT("curtain") || Wall == TEXT("glass")) return EWall::Glass;
		return EWall::Concrete;
	}

	/** The indexes into Looks() of one wall kind. */
	inline TArray<int32> LooksOf(EWall Wall)
	{
		TArray<int32> Out;
		for (int32 I = 0; I < Looks().Num(); ++I)
		{
			if (Looks()[I].Wall == Wall) Out.Add(I);
		}
		return Out;
	}
}
