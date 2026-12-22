#include "MACityGenInternal.h"

#include <algorithm>
#include <cmath>
#include <limits>

namespace MACityGenDetail
{
	// ------------------------------------------------------------------ constants

	static bool StrLess(const FString& A, const FString& B)
	{
		return A.Compare(B, ESearchCase::CaseSensitive) < 0;
	}

	const TArray<FArchetypeDef>& ArchetypeDefs()
	{
		static TArray<FArchetypeDef> Defs;
		if (Defs.Num() == 0)
		{
			auto Make = [](const TCHAR* Key, const TCHAR* Zone, const TCHAR* Sector, const TCHAR* Use, int32 Size,
				const TCHAR* Shape, const TCHAR* Roof, double FpW, double FpD, double LotW, double LotD)
			{
				FArchetypeDef D;
				D.Key = Key;
				D.Zone = Zone;
				D.Sector = Sector;
				D.Use = Use;
				D.Size = Size;
				D.FShape = Shape;
				D.FRoof = Roof;
				D.FpW = FpW;
				D.FpD = FpD;
				D.LotW = LotW;
				D.LotD = LotD;
				return D;
			};
			Defs.Add(Make(TEXT("tower_a"), TEXT("core"), TEXT("centre"), TEXT("commercial"), 5, nullptr, nullptr, 22.0, 20.0, 26.0, 26.0));
			Defs.Add(Make(TEXT("tower_b"), TEXT("core"), TEXT("centre"), TEXT("mixed"), 5, nullptr, nullptr, 22.0, 20.0, 26.0, 26.0));
			Defs.Add(Make(TEXT("hospital"), TEXT("core"), TEXT("modern"), TEXT("commercial"), 4, nullptr, nullptr, -1.0, -1.0, 30.0, 26.0));
			Defs.Add(Make(TEXT("townhall"), TEXT("core"), TEXT("centre"), TEXT("commercial"), 4, nullptr, nullptr, -1.0, -1.0, 30.0, 25.0));
			Defs.Add(Make(TEXT("slab"), TEXT("core"), TEXT("centre"), TEXT("mixed"), 4, nullptr, nullptr, -1.0, -1.0, 30.0, 26.0));
			Defs.Add(Make(TEXT("school"), TEXT("mid"), TEXT("modern"), TEXT("commercial"), 3, TEXT("U"), nullptr, -1.0, -1.0, 28.0, 24.0));
			Defs.Add(Make(TEXT("police"), TEXT("mid"), TEXT("centre"), TEXT("commercial"), 3, nullptr, nullptr, -1.0, -1.0, 26.0, 24.0));
			Defs.Add(Make(TEXT("walkup_a"), TEXT("mid"), TEXT("old_town"), TEXT("mixed"), 3, nullptr, nullptr, -1.0, -1.0, 22.0, 24.0));
			Defs.Add(Make(TEXT("walkup_b"), TEXT("mid"), TEXT("old_town"), TEXT("residential"), 3, nullptr, nullptr, -1.0, -1.0, 22.0, 24.0));
			Defs.Add(Make(TEXT("walkup_c"), TEXT("mid"), TEXT("centre"), TEXT("mixed"), 3, nullptr, nullptr, -1.0, -1.0, 24.0, 24.0));
			Defs.Add(Make(TEXT("walkup_d"), TEXT("mid"), TEXT("modern"), TEXT("residential"), 3, nullptr, nullptr, -1.0, -1.0, 26.0, 24.0));
			Defs.Add(Make(TEXT("military_hq"), TEXT("border"), TEXT("industrial"), TEXT("commercial"), 2, nullptr, nullptr, -1.0, -1.0, 28.0, 30.0));
			Defs.Add(Make(TEXT("warehouse"), TEXT("mid"), TEXT("industrial"), TEXT("commercial"), 2, nullptr, nullptr, -1.0, -1.0, 26.0, 19.5));
			Defs.Add(Make(TEXT("fire_station"), TEXT("mid"), TEXT("industrial"), TEXT("commercial"), 2, nullptr, nullptr, -1.0, -1.0, 28.0, 26.0));
			Defs.Add(Make(TEXT("supermarket"), TEXT("mid"), TEXT("centre"), TEXT("commercial"), 2, nullptr, nullptr, -1.0, -1.0, 24.0, 24.0));
			Defs.Add(Make(TEXT("shop"), TEXT("mid"), TEXT("old_town"), TEXT("mixed"), 2, nullptr, nullptr, -1.0, -1.0, 20.0, 22.0));
			Defs.Add(Make(TEXT("house_a"), TEXT("border"), TEXT("suburb"), TEXT("residential"), 1, nullptr, TEXT("hip"), -1.0, -1.0, 18.0, 20.0));
			Defs.Add(Make(TEXT("house_b"), TEXT("border"), TEXT("suburb"), TEXT("residential"), 1, nullptr, TEXT("hip"), -1.0, -1.0, 18.0, 20.0));
			Defs.Add(Make(TEXT("house_c"), TEXT("border"), TEXT("suburb"), TEXT("residential"), 1, nullptr, TEXT("hip"), -1.0, -1.0, 18.0, 20.0));
			Defs.Add(Make(TEXT("barracks"), TEXT("border"), TEXT("industrial"), TEXT("residential"), 1, nullptr, nullptr, -1.0, -1.0, 24.0, 26.0));
			Defs.Add(Make(TEXT("armory"), TEXT("border"), TEXT("industrial"), TEXT("commercial"), 1, nullptr, nullptr, -1.0, -1.0, 24.0, 26.0));
			Defs.Add(Make(TEXT("barn"), TEXT("border"), TEXT("industrial"), TEXT("commercial"), 1, nullptr, TEXT("hip"), -1.0, -1.0, 24.0, 26.0));
		}
		return Defs;
	}

	const TArray<FString>& SpeciesList()
	{
		static TArray<FString> L;
		if (L.Num() == 0)
		{
			L.Add(TEXT("spruce_tall"));
			L.Add(TEXT("pine_tall"));
			L.Add(TEXT("fir_dense"));
			L.Add(TEXT("oak_broad"));
			L.Add(TEXT("birch_slender"));
			L.Add(TEXT("pine_sapling"));
			// P335: Poly Haven pine card trees
			L.Add(TEXT("pine_01_a"));
			L.Add(TEXT("pine_01_b"));
			L.Add(TEXT("pine_01_c"));
		}
		return L;
	}

	// P347: pine_01 card weight eased (fringe 63% -> 57%, inner 58% -> 41%), still the forest's main conifer
	const TArray<double>& TreeWeightFringe()
	{
		static TArray<double> W = {1.0, 1.0, 1.0, 1.1, 1.1, 1.2, 2.8, 2.8, 2.8};
		return W;
	}

	const TArray<double>& TreeWeightInner()
	{
		static TArray<double> W = {3.0, 3.0, 3.0, 0.35, 0.35, 0.7, 2.4, 2.4, 2.4};
		return W;
	}

	const TArray<FString>& FarmNeeds()
	{
		static TArray<FString> N = {TEXT("barns"), TEXT("silos"), TEXT("crop rows"), TEXT("tractors"), TEXT("wooden fences (S059)")};
		return N;
	}

	static const TMap<FString, TArray<FString>>& ProvisionNeedsMap()
	{
		static TMap<FString, TArray<FString>> Map;
		if (Map.Num() == 0)
		{
			Map.Add(TEXT("military"), {TEXT("command room"), TEXT("radio mast"), TEXT("map tables"), TEXT("officer quarters"), TEXT("high-tier weapons and ammo")});
			Map.Add(TEXT("harbour_warehouse"), {TEXT("boathouse doors"), TEXT("cranes"), TEXT("shipping containers"), TEXT("boats (S058)")});
			Map.Add(TEXT("castle_townhall"), {TEXT("clock and bell portico"), TEXT("civic hall"), TEXT("stone masonry trim")});
			Map.Add(TEXT("police"), {TEXT("booking lobby"), TEXT("holding cells"), TEXT("armory and evidence room"), TEXT("patrol lot")});
			Map.Add(TEXT("school"), {TEXT("classrooms"), TEXT("gym"), TEXT("lockers"), TEXT("fenced yard and playground"), TEXT("backpack loot")});
			Map.Add(TEXT("hospital"), {TEXT("covered ambulance bay"), TEXT("ER sliding doors"), TEXT("ward and OR interiors"), TEXT("helipad"), TEXT("medical loot")});
			Map.Add(TEXT("fire_station"), {TEXT("twin apparatus bays"), TEXT("hose tower"), TEXT("melee tools (S080)")});
			Map.Add(TEXT("supermarket"), {TEXT("wide open aisles"), TEXT("checkouts"), TEXT("cold storage"), TEXT("food loot")});
			Map.Add(TEXT("gas_station"), {TEXT("fuel canopy"), TEXT("pumps"), TEXT("convenience store"), TEXT("fuel loot")});
		}
		return Map;
	}

	const TMap<FString, FVector2D>& CoverSizes()
	{
		static TMap<FString, FVector2D> Map;
		if (Map.Num() == 0)
		{
			Map.Add(TEXT("sedan_wreck"), FVector2D(1.94, 4.8));
			Map.Add(TEXT("pickup_wreck"), FVector2D(2.174, 5.62));
			Map.Add(TEXT("jersey_barrier"), FVector2D(0.61, 3.07));
			Map.Add(TEXT("dumpster_closed"), FVector2D(1.98, 1.25));
			Map.Add(TEXT("dumpster_open"), FVector2D(1.98, 1.562));
			Map.Add(TEXT("shipping_container"), FVector2D(2.64, 6.26));
			Map.Add(TEXT("sandbag_wall"), FVector2D(2.994, 0.689));
		}
		return Map;
	}

	const TArray<FString>& ClutterNames()
	{
		static TArray<FString> L = {TEXT("TinCan"), TEXT("CardboardBox"), TEXT("PaintBucket"), TEXT("Bottle")};
		return L;
	}

	const TArray<double>& ClutterWeights()
	{
		static TArray<double> W = {0.46, 0.26, 0.16, 0.12};
		return W;
	}

	FString DistrictSector(const FString& District)
	{
		if (District == TEXT("old_town") || District == TEXT("glassfield")) return TEXT("old_town");
		if (District == TEXT("centre") || District == TEXT("the_star")) return TEXT("centre");
		if (District == TEXT("northway")) return TEXT("modern");
		if (District == TEXT("charforge") || District == TEXT("pear_harbour") || District == TEXT("military_outpost")) return TEXT("industrial");
		return TEXT("suburb");
	}

	FString WorldToLegacyDistrict(const FString& D)
	{
		if (D == TEXT("downtown")) return TEXT("centre");
		if (D == TEXT("old_town")) return TEXT("old_town");
		if (D == TEXT("residential")) return TEXT("northway");
		if (D == TEXT("suburbs")) return TEXT("west_district");
		if (D == TEXT("industrial")) return TEXT("charforge");
		if (D == TEXT("harbour")) return TEXT("pear_harbour");
		if (D == TEXT("commercial_strip")) return TEXT("centre");
		if (D == TEXT("civic")) return TEXT("northway");
		if (D == TEXT("park")) return TEXT("the_star");
		return TEXT("centre");
	}

	static const double TierW[6] = {0.0, 10.0, 8.0, 6.0, 5.0, 4.0};
	static const double TierCurb[6] = {0.0, 3.5, 2.5, 2.0, 1.5, 0.5};
	const double FloorY = 0.42;
	const double PavementY = 0.12;
	const double RoadY = 0.0;
	const double FarmY = -0.02;
	const double ForestY = -0.05;
	const double WaterY = -1.60;

	// ------------------------------------------------------------------ constructor / crop

	FRollCity::FRollCity(const FMAWorldRollResult& InWorld, int32 InSeed, const FLibrary& InLibrary)
		: World(InWorld), Seed(InSeed), Library(InLibrary), Rng(FString::Printf(TEXT("citygen:%d"), Seed))
	{
		Gaps.Reset();
		Notes.Reset();
		Cols = World.Cols;
		Rows = World.Rows;
		CellM = World.CellM;
		WaterRows = World.WaterRows;
		ForestRows = World.ForestRows;
		for (const FMAWorldSettlementOut& S : World.Settlements)
		{
			FSettlementOut O;
			O.Id = S.Id;
			O.Name = S.Name;
			O.Type = S.Type;
			O.Centre = S.Centre;
			O.CentreCell = S.CentreCell;
			O.Cells = S.Cells;
			O.AreaKm2 = S.AreaKm2;
			O.RadiusM = S.RadiusM;
			O.bIsLargest = S.bIsLargest;
			O.Districts = S.Districts;
			Settlements.Add(MoveTemp(O));
		}
	}

	bool FRollCity::ChooseLibraryArchetypes(FString& OutError)
	{
		TSet<FString> Used;
		for (const FArchetypeDef& Def : ArchetypeDefs())
		{
			FString Want;
			bool bHasWant = false;
			if (Def.Key == TEXT("supermarket"))
			{
				Want = TEXT("supermarket");
				bHasWant = true;
			}
			else if (Def.Key == TEXT("hospital") || Def.Key == TEXT("school") || Def.Key == TEXT("police"))
			{
				Want = Def.Key;
				bHasWant = true;
			}
			else if (Def.Key == TEXT("military_hq") || Def.Key == TEXT("barracks") || Def.Key == TEXT("armory"))
			{
				Want = TEXT("military");
				bHasWant = true;
			}
			TArray<const FLibraryEntry*> Cand;
			for (const FLibraryEntry& E : Library.Entries)
			{
				if ((E.bHasProgram ? E.Program : FString()) == (bHasWant ? Want : FString()))
				{
					Cand.Add(&E);
				}
			}
			TArray<const FLibraryEntry*> Pool;
			for (const FLibraryEntry* E : Cand)
			{
				if (E->Style == Def.Sector && E->Use == Def.Use && E->Size == Def.Size)
				{
					Pool.Add(E);
				}
			}
			if (Pool.Num() == 0)
			{
				Pool = Cand;
			}
			TArray<const FLibraryEntry*> Fit;
			for (const FLibraryEntry* E : Pool)
			{
				bool bOk = true;
				if (!Def.FShape.IsEmpty() && E->Shape != Def.FShape) bOk = false;
				if (!Def.FRoof.IsEmpty() && E->Roof != Def.FRoof) bOk = false;
				if (Def.FpW >= 0.0 && (E->FpW > Def.FpW || E->FpD > Def.FpD)) bOk = false;
				if (Def.LotW >= 0.0 && (E->LotW > Def.LotW || E->LotD > Def.LotD)) bOk = false;
				if (bOk)
				{
					Fit.Add(E);
				}
			}
			if (Fit.Num() > 0)
			{
				Pool = Fit;
			}
			TArray<const FLibraryEntry*> Unused;
			for (const FLibraryEntry* E : Pool)
			{
				if (!Used.Contains(E->Id))
				{
					Unused.Add(E);
				}
			}
			const TArray<const FLibraryEntry*>& UsePool = Unused.Num() > 0 ? Unused : Pool;
			if (UsePool.Num() == 0)
			{
				OutError = FString::Printf(TEXT("library has no entry for role %s"), *Def.Key);
				return false;
			}
			const FLibraryEntry* Pick = UsePool[0];
			for (const FLibraryEntry* E : UsePool)
			{
				if (StrLess(E->Id, Pick->Id))
				{
					Pick = E;
				}
			}
			Used.Add(Pick->Id);
			RolePairs.Add(TPair<FString, FString>(Def.Key, Pick->Id));
			RoleToArch.Add(Def.Key, Pick->Id);
			bool bFound = false;
			for (const FSpec& A : Archetypes)
			{
				if (A.Id == Pick->Id)
				{
					bFound = true;
					break;
				}
			}
			if (!bFound)
			{
				ArchIndex.Add(Pick->Id, Archetypes.Num());
				Archetypes.Add(Pick->Spec);
			}
		}
		// role_of: {v: k for k, v in roles.items()} -> later roles overwrite duplicate ids
		for (const TPair<FString, FString>& P : RolePairs)
		{
			RoleOf.Add(P.Value, P.Key);
		}
		return true;
	}

	void FRollCity::CellOfLocal(const FVector2D& P, int32& C, int32& R) const
	{
		C = (int32)std::floor((P.X + Ox) / CellM);
		R = (int32)std::floor((P.Y + Oz) / CellM);
	}

	bool FRollCity::InCropCell(int32 C, int32 R) const
	{
		return CropC0 <= C && C <= CropC1 && CropR0 <= R && R <= CropR1;
	}

	FString FRollCity::WaterCharAt(const FVector2D& P) const
	{
		int32 C = 0, R = 0;
		CellOfLocal(P, C, R);
		if (!InCropCell(C, R))
		{
			return TEXT("X");
		}
		return WaterChar[R - CropR0].Mid(C - CropC0, 1);
	}

	bool FRollCity::ForestAt(const FVector2D& P) const
	{
		int32 C = 0, R = 0;
		CellOfLocal(P, C, R);
		if (!InCropCell(C, R))
		{
			return false;
		}
		return ForestMask[R - CropR0][C - CropC0] != 0;
	}

	bool FRollCity::IsWaterPoint(const FVector2D& P) const
	{
		const FString Ch = WaterCharAt(P);
		return Ch == TEXT("S") || Ch == TEXT("L") || Ch == TEXT("R");
	}

	FString FRollCity::DistrictAt(const FVector2D& P) const
	{
		int32 C = 0, R = 0;
		CellOfLocal(P, C, R);
		if (const FString* Found = CellDistrict.Find(CellKey(C, R)))
		{
			return *Found;
		}
		return FString();
	}

	FString FRollCity::SettlementAt(const FVector2D& P) const
	{
		int32 C = 0, R = 0;
		CellOfLocal(P, C, R);
		if (const FString* Found = CellOwner.Find(CellKey(C, R)))
		{
			return *Found;
		}
		return FString();
	}

	bool FRollCity::InUrbanCell(const FVector2D& P) const
	{
		int32 C = 0, R = 0;
		CellOfLocal(P, C, R);
		return CellOwner.Contains(CellKey(C, R));
	}

	void FRollCity::CropMask()
	{
		WaterChar.Reset();
		ForestMask.Reset();
		for (int32 R = CropR0; R <= CropR1; ++R)
		{
			FString WRow;
			TArray<uint8> FRow;
			for (int32 C = CropC0; C <= CropC1; ++C)
			{
				WRow.AppendChar(WaterRows[R][C]);
				FRow.Add(ForestRows[R][C] == TEXT('1') ? 1 : 0);
			}
			WaterChar.Add(MoveTemp(WRow));
			ForestMask.Add(MoveTemp(FRow));
		}
	}

	void FRollCity::InitCrop()
	{
		if (Settlements.Num() == 0)
		{
			return;
		}
		// select settlement: max by (area_km2, len(cells), -centre_cell)
		TargetIdx = 0;
		for (int32 I = 1; I < Settlements.Num(); ++I)
		{
			const FSettlementOut& S = Settlements[I];
			const FSettlementOut& B = Settlements[TargetIdx];
			bool bBetter = false;
			if (S.AreaKm2 != B.AreaKm2) bBetter = S.AreaKm2 > B.AreaKm2;
			else if (S.Cells.Num() != B.Cells.Num()) bBetter = S.Cells.Num() > B.Cells.Num();
			else bBetter = -S.CentreCell > -B.CentreCell;
			if (bBetter)
			{
				TargetIdx = I;
			}
		}
		const FSettlementOut& Target = Settlements[TargetIdx];
		TSet<int32> ColsSet, RowsSet;
		int32 MinC = 1000000, MaxC = -1000000, MinR = 1000000, MaxR = -1000000;
		for (int32 Cell : Target.Cells)
		{
			const int32 C = Cell % Cols;
			const int32 R = Cell / Cols;
			MinC = FMath::Min(MinC, C);
			MaxC = FMath::Max(MaxC, C);
			MinR = FMath::Min(MinR, R);
			MaxR = FMath::Max(MaxR, R);
		}
		if (Target.Cells.Num() == 0)
		{
			MinC = MaxC = 0;
			MinR = MaxR = 0;
		}
		double RadiusM = Target.RadiusM;
		if (RadiusM == 0.0)
		{
			const double Len = (double)FMath::Max(Target.Cells.Num(), 1);
			RadiusM = std::sqrt(Len * (double)CellM * (double)CellM / Pi);
		}
		const double MarginM = FMath::Max(260.0, FMath::Min(650.0, RadiusM * 0.42));
		const int32 MarginC = (int32)std::ceil(MarginM / (double)CellM);
		int32 C0 = FMath::Max(0, MinC - MarginC);
		int32 C1 = FMath::Min(Cols - 1, MaxC + MarginC);
		int32 R0 = FMath::Max(0, MinR - MarginC);
		int32 R1 = FMath::Min(Rows - 1, MaxR + MarginC);
		const int32 MinCells = (World.CropMinKm > 0.0)
			? FMath::Clamp(FMath::RoundToInt32(World.CropMinKm * 1000.0 / (double)CellM), 24, FMath::Min(Cols, Rows))
			: 24;
		while (C1 - C0 + 1 < MinCells)
		{
			if (C0 > 0) --C0;
			if (C1 < Cols - 1) ++C1;
		}
		while (R1 - R0 + 1 < MinCells)
		{
			if (R0 > 0) --R0;
			if (R1 < Rows - 1) ++R1;
		}
		CropC0 = C0;
		CropC1 = C1;
		CropR0 = R0;
		CropR1 = R1;
		CropCols = C1 - C0 + 1;
		CropRows = R1 - R0 + 1;
		Ox = ((C0 + C1 + 1) * CellM) / 2.0;
		Oz = ((R0 + R1 + 1) * CellM) / 2.0;
		MinX = C0 * CellM - Ox;
		MinZ = R0 * CellM - Oz;
		MaxX = (C1 + 1) * CellM - Ox;
		MaxZ = (R1 + 1) * CellM - Oz;
		GroundBounds = FBox{MinX, MinZ, MaxX, MaxZ};
		BaseMinX = R2(MinX);
		BaseMinZ = R2(MinZ);
		BaseMaxX = R2(MaxX);
		BaseMaxZ = R2(MaxZ);
		CropAreaKm2 = (double)(CropCols * CellM) * (double)(CropRows * CellM) / 1e6;
		for (int32 I = 0; I < Settlements.Num(); ++I)
		{
			const FSettlementOut& S = Settlements[I];
			const FVector2D L = WorldToLocal(S.Centre);
			if (I == TargetIdx || (MinX <= L.X && L.X <= MaxX && MinZ <= L.Y && L.Y <= MaxZ))
			{
				Included.Add(I);
				SettlementById.Add(I, I);
			}
		}
		for (int32 SI : Included)
		{
			const FSettlementOut& S = Settlements[SI];
			for (int32 Cell : S.Cells)
			{
				const int32 C = Cell % Cols;
				const int32 R = Cell / Cols;
				if (CropC0 <= C && C <= CropC1 && CropR0 <= R && R <= CropR1)
				{
					CellOwner.Add(CellKey(C, R), S.Id);
				}
			}
			for (const FMAWorldDistrictOut& D : S.Districts)
			{
				for (int32 Cell : D.Cells)
				{
					const int32 C = Cell % Cols;
					const int32 R = Cell / Cols;
					if (CropC0 <= C && C <= CropC1 && CropR0 <= R && R <= CropR1)
					{
						CellDistrict.Add(CellKey(C, R), D.Type);
					}
				}
			}
		}
		CropMask();
	}

	// ------------------------------------------------------------------ water / land

	void FRollCity::BuildLandWater()
	{
		const int32 CW = CropCols;
		const int32 CR = CropRows;
		const int32 CM = CellM;
		const double X0 = CropC0 * CM - Ox;
		const double Z0 = CropR0 * CM - Oz;
		TArray<TArray<uint8>> LandMask, SeaMask, LakeMask, RiverMask;
		for (int32 R = 0; R < CR; ++R)
		{
			TArray<uint8> LRow, SRow, LaRow, RiRow;
			LRow.SetNumZeroed(CW);
			SRow.SetNumZeroed(CW);
			LaRow.SetNumZeroed(CW);
			RiRow.SetNumZeroed(CW);
			for (int32 C = 0; C < CW; ++C)
			{
				const TCHAR Ch = WaterChar[R][C];
				LRow[C] = Ch == TEXT('.') ? 1 : 0;
				SRow[C] = Ch == TEXT('S') ? 1 : 0;
				LaRow[C] = Ch == TEXT('L') ? 1 : 0;
				RiRow[C] = Ch == TEXT('R') ? 1 : 0;
			}
			LandMask.Add(MoveTemp(LRow));
			SeaMask.Add(MoveTemp(SRow));
			LakeMask.Add(MoveTemp(LaRow));
			RiverMask.Add(MoveTemp(RiRow));
		}
		LandPolygons.Reset();
		for (const FRectRun& Run : RectPolys(LandMask))
		{
			const double Ax = X0 + Run.S * CM, Az = Z0 + Run.R0 * CM;
			const double Bx = X0 + (Run.E + 1) * CM, Bz = Z0 + (Run.R1 + 1) * CM;
			TArray<FVector2D> P;
			P.Add(FVector2D(Ax, Az));
			P.Add(FVector2D(Bx, Az));
			P.Add(FVector2D(Bx, Bz));
			P.Add(FVector2D(Ax, Bz));
			LandPolygons.Add(MoveTemp(P));
		}
		WaterPolys.Reset();
		Waters.Reset();
		WaterIndex.Reset(40.0);
		const TArray<TArray<uint8>>* Masks[3] = {&SeaMask, &LakeMask, &RiverMask};
		const TCHAR* Names[3] = {TEXT("sea"), TEXT("lake"), TEXT("river")};
		for (int32 K = 0; K < 3; ++K)
		{
			TArray<TArray<FVector2D>> Polys;
			for (const FRectRun& Run : RectPolys(*Masks[K]))
			{
				const double Ax = X0 + Run.S * CM, Az = Z0 + Run.R0 * CM;
				const double Bx = X0 + (Run.E + 1) * CM, Bz = Z0 + (Run.R1 + 1) * CM;
				TArray<FVector2D> P;
				P.Add(FVector2D(Ax, Az));
				P.Add(FVector2D(Bx, Az));
				P.Add(FVector2D(Bx, Bz));
				P.Add(FVector2D(Ax, Bz));
				Polys.Add(P);
				const int32 Idx = WaterPolys.Num();
				WaterPolys.Add(P);
				WaterIndex.Add(Idx, BBoxOf(P));
			}
			if (Polys.Num() > 0)
			{
				FMACityWaterGroup G;
				G.Id = Names[K];
				G.Kind = Names[K];
				G.YM = WaterY;
				G.Polygons = MoveTemp(Polys);
				Waters.Add(MoveTemp(G));
			}
		}
		if (WaterPolys.Num() > 0)
		{
			WaterLargestIdx = 0;
			double BestArea = -1.0;
			for (int32 I = 0; I < WaterPolys.Num(); ++I)
			{
				const double A = PolyAreaAbs(WaterPolys[I]);
				if (A > BestArea)
				{
					BestArea = A;
					WaterLargestIdx = I;
				}
			}
			double WMinX = 0.0, WMinZ = 0.0, WMaxX = 0.0, WMaxZ = 0.0;
			bool bFirst = true;
			for (const TArray<FVector2D>& Poly : WaterPolys)
			{
				for (const FVector2D& P : Poly)
				{
					if (bFirst)
					{
						WMinX = WMaxX = P.X;
						WMinZ = WMaxZ = P.Y;
						bFirst = false;
					}
					else
					{
						WMinX = FMath::Min(WMinX, P.X);
						WMaxX = FMath::Max(WMaxX, P.X);
						WMinZ = FMath::Min(WMinZ, P.Y);
						WMaxZ = FMath::Max(WMaxZ, P.Y);
					}
				}
			}
			WaterBox = FBox{WMinX, WMinZ, WMaxX, WMaxZ};
		}
		else
		{
			WaterLargestIdx = -1;
			WaterBox = FBox{MinX, MinZ, MinX, MinZ};
		}
	}

	bool FRollCity::HitsWaterPoints(const TArray<FVector2D>& Poly) const
	{
		for (const FVector2D& P : Poly)
		{
			if (IsWaterPoint(P))
			{
				return true;
			}
		}
		return false;
	}

	bool FRollCity::HitsWater(const TArray<FVector2D>& Poly, double Tol) const
	{
		if (WaterPolys.Num() == 0)
		{
			return HitsWaterPoints(Poly);
		}
		const FBox Box = BBoxOf(Poly, 2.0);
		for (int32 WI : WaterIndex.Near(Box))
		{
			if (PolyPolyDist(Poly, WaterPolys[WI]) < Tol)
			{
				return true;
			}
		}
		return HitsWaterPoints(Poly);
	}

	// ------------------------------------------------------------------ roads / plazas

	int32 FRollCity::AddRoad(const FString& Name, int32 Tier, FVector2D A, FVector2D B, bool bHasCurb, double Curb,
		const FString& Kind, bool bFarmTrack, bool bMainStreet, const FString& WorldRoad, const FString& WorldClass,
		const FString& Settlement, const FString& WorldDistrict, bool bMilAccess, bool bMilParade)
	{
		if (Dist(A, B) < 0.5)
		{
			return -1;
		}
		const int32 T = FMath::Clamp(Tier, 1, 5);
		const double RoadW = TierW[T];
		const double CurbW = bHasCurb ? Curb : TierCurb[T];
		++RoadSeq;
		FRoad R;
		R.Index = Roads.Num();
		R.Id = FString::Printf(TEXT("r_gen_%04d"), RoadSeq);
		R.Name = Name;
		R.Tier = Tier;
		R.A = FVector2D(R2(A.X), R2(A.Y));
		R.B = FVector2D(R2(B.X), R2(B.Y));
		R.RoadW = RoadW;
		R.CurbW = CurbW;
		R.Kind = Kind;
		R.bFarmTrack = bFarmTrack;
		R.bMainStreet = bMainStreet;
		R.WorldRoad = WorldRoad;
		R.WorldClass = WorldClass;
		R.Settlement = Settlement;
		R.WorldDistrict = WorldDistrict;
		R.bMilitaryAccess = bMilAccess;
		R.bMilitaryParade = bMilParade;
		const double Hw = RoadW / 2.0 + CurbW;
		const int32 Idx = Roads.Num();
		Roads.Add(R);
		RoadIndex.Add(Idx, BBoxOfTwo(R.A, R.B, Hw));
		return Idx;
	}

	int32 FRollCity::AddPlaza(const FString& Id, const FString& Kind, const TArray<FVector2D>& Poly, bool bBlock, double Y)
	{
		FPlaza P;
		P.Id = Id;
		P.Kind = Kind;
		P.Polygon.Reserve(Poly.Num());
		for (const FVector2D& Pt : Poly)
		{
			P.Polygon.Add(FVector2D(R2(Pt.X), R2(Pt.Y)));
		}
		P.Y = Y;
		const int32 Idx = Plazas.Num();
		Plazas.Add(P);
		if (bBlock)
		{
			PlazaIndex.Add(Idx, BBoxOf(Poly));
		}
		return Idx;
	}

	int32 FRollCity::InCorridor(const FVector2D& P, double Extra) const
	{
		const FBox Query = FBox{P.X - 1.0, P.Y - 1.0, P.X + 1.0, P.Y + 1.0};
		for (int32 RI : RoadIndex.Near(Query))
		{
			const FRoad& R = Roads[RI];
			if (PointSegment(P, R.A, R.B) <= R.RoadW / 2.0 + R.CurbW + Extra)
			{
				return RI;
			}
		}
		return -1;
	}

	// ------------------------------------------------------------------ farms
	// P326 v4: the organic Barkhead patchwork of the world roll (World.FarmParcels) kept as it is, with two rules on top:
	//  1. ONE agricultural region (the crop's farmland is a single wedge of the town, no 360 deg scatter), and
	//  2. roads run RIGHT ACROSS the farms: 1-2 rural spines and 2-4 lanes are routed through the patchwork, every parcel a
	//     road crosses is sliced along it, and a parcel survives only when it is born in a street (touches a road, or is
	//     within two parcel hops of one). Runs AFTER BuildStreets/PromoteMainStreet.

	// the part of a convex polygon with Normal . P <= C (bBelow) or >= C
	static TArray<FVector2D> FarmV4ClipHP(const TArray<FVector2D>& Poly, const FVector2D& Normal, double C, bool bBelow)
	{
		TArray<FVector2D> Out;
		const int32 Cnt = Poly.Num();
		const double Sign = bBelow ? 1.0 : -1.0;
		for (int32 I = 0; I < Cnt; ++I)
		{
			const FVector2D& A = Poly[I];
			const FVector2D& B = Poly[(I + 1) % Cnt];
			const double Da = (FVector2D::DotProduct(Normal, A) - C) * Sign;
			const double Db = (FVector2D::DotProduct(Normal, B) - C) * Sign;
			if (Da <= 0.0) Out.Add(A);
			if ((Da < 0.0 && Db > 0.0) || (Da > 0.0 && Db < 0.0))
			{
				Out.Add(A + (B - A) * (Da / (Da - Db)));
			}
		}
		return Out;
	}

	// Cut a convex piece along ONE chain of road segments that cross it: a chord split, then each crossing segment trims its
	// own side. Leaves HalfClear on both sides of the chain. A side that collapses or shrinks to a sliver is dropped.
	static void FarmV4CutByChain(const TArray<FVector2D>& Piece, const TArray<const FRoad*>& Cross, double HalfClear,
		TArray<TArray<FVector2D>>& OutSides)
	{
		// the chord of the chain: the two endpoints furthest apart (a curved road keeps its overall direction)
		FVector2D Pa = Cross[0]->A, Pb = Cross[0]->B;
		double BestSpan = -1.0;
		for (const FRoad* Ra : Cross)
		{
			const FVector2D Ends[2] = {Ra->A, Ra->B};
			for (const FRoad* Rb : Cross)
			{
				const FVector2D EndsB[2] = {Rb->A, Rb->B};
				for (const FVector2D& Ea : Ends)
				{
					for (const FVector2D& Eb : EndsB)
					{
						const double D = Dist(Ea, Eb);
						if (D > BestSpan) { BestSpan = D; Pa = Ea; Pb = Eb; }
					}
				}
			}
		}
		FVector2D Dir = Pb - Pa;
		if (Dir.SizeSquared() <= 1e-12) Dir = Cross[0]->B - Cross[0]->A;
		if (Dir.SizeSquared() > 1e-12) Dir *= 1.0 / std::sqrt(Dir.SizeSquared());
		else Dir = FVector2D(1.0, 0.0);
		const FVector2D Norm(-Dir.Y, Dir.X);
		FVector2D Ref = FVector2D::ZeroVector;
		for (const FRoad* Rc : Cross) Ref += (Rc->A + Rc->B) * 0.5;
		Ref *= 1.0 / (double)Cross.Num();
		const double RefN = FVector2D::DotProduct(Norm, Ref);
		TArray<FVector2D> Left = FarmV4ClipHP(Piece, Norm, RefN + HalfClear, false);
		TArray<FVector2D> Right = FarmV4ClipHP(Piece, Norm, RefN - HalfClear, true);
		for (const FRoad* Rd : Cross)
		{
			FVector2D DirS = Rd->B - Rd->A;
			if (DirS.SizeSquared() <= 1e-12) continue;
			DirS *= 1.0 / std::sqrt(DirS.SizeSquared());
			FVector2D Ns(-DirS.Y, DirS.X);
			if (FVector2D::DotProduct(Ns, Norm) < 0.0) Ns = -Ns;
			const double AN = FVector2D::DotProduct(Ns, Rd->A);
			if (Left.Num() >= 3) Left = FarmV4ClipHP(Left, Ns, AN + HalfClear, false);
			if (Right.Num() >= 3) Right = FarmV4ClipHP(Right, Ns, AN - HalfClear, true);
		}
		if (Left.Num() >= 3 && PolyAreaAbs(Left) >= 800.0) OutSides.Add(MoveTemp(Left));
		if (Right.Num() >= 3 && PolyAreaAbs(Right) >= 800.0) OutSides.Add(MoveTemp(Right));
	}

	void FRollCity::BuildFarms()
	{
		Farms.Reset();
		FarmSteads.Reset();
		FarmIndex.Reset(40.0);
		if (TargetIdx < 0 || TargetIdx >= Settlements.Num())
		{
			return;
		}

		// P326: Seeded 50/50 selection between approved farm patterns:
		//   #01 road_voronoi      — Barkhead-style road-sliced jittered Voronoi mosaic
		//   #09 farmstead_estates — Homestead estate clusters with mixed crops, pastures & dotted orchards
		FMAPyRandom RngPat(FString::Printf(TEXT("farmpat:%d"), Seed));
		const bool bEstates = (RngPat.Random() < 0.5);
		FMAPyRandom RngF(FString::Printf(TEXT("farmp326:%d:%d"), Seed, bEstates ? 9 : 1));
		const FString Settle = Settlements[TargetIdx].Id;

		auto InsetBox = [](const FBox& B, double D) -> FBox { return FBox{B.X0 + D, B.Z0 + D, B.X1 - D, B.Z1 - D}; };
		auto InBox = [](const FBox& B, const FVector2D& P) -> bool { return P.X >= B.X0 && P.X <= B.X1 && P.Y >= B.Z0 && P.Y <= B.Z1; };
		auto Heading2D = [](double Deg) -> FVector2D { const double Rad = Radians(Deg); return FVector2D(std::cos(Rad), std::sin(Rad)); };
		auto WrapDeg = [](double A) -> double
		{
			double V = std::fmod(A, 360.0);
			if (V > 180.0) V -= 360.0;
			if (V < -180.0) V += 360.0;
			return V;
		};
		auto AngDiff = [](double A, double B) -> double
		{
			double D = std::fmod(A - B, 360.0);
			if (D < 0.0) D += 360.0;
			return D > 180.0 ? 360.0 - D : D;
		};
		auto NormRow = [](double A) -> double
		{
			double V = std::fmod(A, 180.0);
			if (V < 0.0) V += 180.0;
			if (V > 90.0) V -= 180.0;
			return V;
		};
		auto IsUrbanRoad = [](const FRoad& Rd) -> bool { return Rd.Street >= 0 && !Rd.bFarmTrack; };
		auto PolyCentroidLocal = [](const TArray<FVector2D>& Poly) -> FVector2D
		{
			const int32 N = Poly.Num();
			if (N == 0) return FVector2D::ZeroVector;
			double A2 = 0.0;
			FVector2D C = FVector2D::ZeroVector;
			for (int32 I = 0; I < N; ++I)
			{
				const FVector2D& Pa = Poly[I];
				const FVector2D& Pb = Poly[(I + 1) % N];
				const double W = Pa.X * Pb.Y - Pb.X * Pa.Y;
				A2 += W;
				C += (Pa + Pb) * W;
			}
			if (std::fabs(A2) > 1e-6) return C / (3.0 * A2);
			FVector2D Avg = FVector2D::ZeroVector;
			for (const FVector2D& V : Poly) Avg += V;
			return Avg / (double)N;
		};
		auto BestAxisOfPoly = [](const TArray<FVector2D>& Poly) -> FVector2D
		{
			FVector2D Best(1.0, 0.0);
			double BestLenSq = -1.0;
			const int32 N = Poly.Num();
			for (int32 I = 0; I < N; ++I)
			{
				const FVector2D E = Poly[(I + 1) % N] - Poly[I];
				if (E.SizeSquared() > BestLenSq)
				{
					BestLenSq = E.SizeSquared();
					Best = E;
				}
			}
			const double L = Best.Size();
			return L > 1e-9 ? (Best / L) : FVector2D(1.0, 0.0);
		};
		auto SmoothCurve = [](const TArray<FVector2D>& Ctrl, int32 SegsPerSpan) -> TArray<FVector2D>
		{
			TArray<FVector2D> Out;
			const int32 N = Ctrl.Num();
			if (N < 2) return Ctrl;
			if (N == 2)
			{
				for (int32 K = 0; K <= SegsPerSpan; ++K)
				{
					const double T = (double)K / (double)SegsPerSpan;
					Out.Add(Ctrl[0] + (Ctrl[1] - Ctrl[0]) * T);
				}
				return Out;
			}
			for (int32 I = 0; I + 1 < N; ++I)
			{
				const FVector2D P0 = Ctrl[FMath::Max(0, I - 1)];
				const FVector2D P1 = Ctrl[I];
				const FVector2D P2 = Ctrl[I + 1];
				const FVector2D P3 = Ctrl[FMath::Min(N - 1, I + 2)];
				for (int32 K = 0; K < SegsPerSpan; ++K)
				{
					const double T = (double)K / (double)SegsPerSpan;
					const double T2 = T * T;
					const double T3 = T2 * T;
					const FVector2D Pt = 0.5 * (
						(2.0 * P1) +
						(-P0 + P2) * T +
						(2.0 * P0 - 5.0 * P1 + 4.0 * P2 - P3) * T2 +
						(-P0 + 3.0 * P1 - 3.0 * P2 + P3) * T3
					);
					Out.Add(Pt);
				}
			}
			Out.Add(Ctrl.Last());
			return Out;
		};

		// Localize rivers once for fast clearance checks against river channels
		struct FLocalRiver
		{
			TArray<FVector2D> Pts;
			double HalfW = 16.0;
			FBox Box;
		};
		TArray<FLocalRiver> LocalRivers;
		for (const FMAWorldRiverOut& Rv : World.Rivers)
		{
			if (Rv.Polyline.Num() < 2) continue;
			FLocalRiver Lr;
			Lr.HalfW = FMath::Max(10.0, FMath::Max(Rv.WidthM, Rv.WidthDownstreamM) * 0.5);
			for (const FVector2D& Wp : Rv.Polyline) Lr.Pts.Add(WorldToLocal(Wp));
			Lr.Box = BBoxOf(Lr.Pts, Lr.HalfW + 24.0);
			LocalRivers.Add(MoveTemp(Lr));
		}

		auto NearRiver = [&](const FVector2D& P, double ExtraClearM) -> bool
		{
			for (const FLocalRiver& Lr : LocalRivers)
			{
				const double Pad = Lr.HalfW + ExtraClearM;
				if (P.X < Lr.Box.X0 - Pad || P.X > Lr.Box.X1 + Pad || P.Y < Lr.Box.Z0 - Pad || P.Y > Lr.Box.Z1 + Pad)
				{
					continue;
				}
				for (int32 I = 0; I + 1 < Lr.Pts.Num(); ++I)
				{
					if (PointSegment(P, Lr.Pts[I], Lr.Pts[I + 1]) < Pad) return true;
				}
			}
			return false;
		};

		auto SampleSlope = [&](const FVector2D& P) -> double
		{
			if (World.CellM <= 0 || World.HeightRows.Num() < 3 || World.HeightRows[0].Num() < 3) return 0.0;
			const int32 HRows = World.HeightRows.Num();
			const int32 HCols = World.HeightRows[0].Num();
			const int32 C = FMath::Clamp(FMath::FloorToInt32((P.X + Ox) / World.CellM), 1, HCols - 2);
			const int32 R = FMath::Clamp(FMath::FloorToInt32((P.Y + Oz) / World.CellM), 1, HRows - 2);
			const double Dx = (World.HeightRows[R][C + 1] - World.HeightRows[R][C - 1]) / (2.0 * World.CellM);
			const double Dz = (World.HeightRows[R + 1][C] - World.HeightRows[R - 1][C]) / (2.0 * World.CellM);
			return std::hypot(Dx, Dz);
		};

		auto MakeSmallBox = [](const FVector2D& P, double R) -> TArray<FVector2D>
		{
			TArray<FVector2D> B;
			B.Add(FVector2D(P.X - R, P.Y - R));
			B.Add(FVector2D(P.X + R, P.Y - R));
			B.Add(FVector2D(P.X + R, P.Y + R));
			B.Add(FVector2D(P.X - R, P.Y + R));
			return B;
		};

		auto IsDryRuralPoint = [&](const FVector2D& P, double MarginM, double RiverClearM = 14.0) -> bool
		{
			if (!InBox(InsetBox(GroundBounds, MarginM), P)) return false;
			if (WaterCharAt(P) != TEXT(".")) return false;
			if (InUrbanCell(P)) return false;
			if (NearRiver(P, RiverClearM)) return false;
			if (HitsWater(MakeSmallBox(P, 6.0), 2.0)) return false;
			return true;
		};

		auto InsetPolySafe = [&](const TArray<FVector2D>& Poly, double InsetM) -> TArray<FVector2D>
		{
			if (Poly.Num() < 3) return TArray<FVector2D>();
			TArray<FVector2D> Out = InsetPoly(Poly, InsetM);
			if (Out.Num() >= 3 && PolyAreaAbs(Out) > 100.0 && PolyAreaAbs(Out) < PolyAreaAbs(Poly))
			{
				return Out;
			}
			// Fallback centroid shrink for sharp convex slivers
			const FVector2D Cen = PolyCentroidLocal(Poly);
			double AvgR = 0.0;
			for (const FVector2D& V : Poly) AvgR += Dist(V, Cen);
			AvgR /= FMath::Max(1, Poly.Num());
			if (AvgR <= InsetM + 2.0) return TArray<FVector2D>();
			const double Scale = ClampD((AvgR - InsetM) / AvgR, 0.5, 0.98);
			TArray<FVector2D> Sh;
			Sh.Reserve(Poly.Num());
			for (const FVector2D& V : Poly) Sh.Add(Cen + (V - Cen) * Scale);
			return Sh;
		};

		auto MakeVoronoiCell = [](int32 Idx, const TArray<FVector2D>& Sites, const TArray<FVector2D>& BoundsPoly, double NeighborRange = 540.0) -> TArray<FVector2D>
		{
			TArray<FVector2D> Cell = BoundsPoly;
			const FVector2D SiteI = Sites[Idx];
			for (int32 J = 0; J < Sites.Num() && Cell.Num() >= 3; ++J)
			{
				if (J == Idx) continue;
				const FVector2D SiteJ = Sites[J];
				const FVector2D Diff = SiteJ - SiteI;
				const double D = Diff.Size();
				if (D < 1e-4 || D > NeighborRange) continue;
				const FVector2D Mid = (SiteI + SiteJ) * 0.5;
				const FVector2D Nrm = Diff / D;
				const double C = FVector2D::DotProduct(Nrm, Mid);
				Cell = FarmV4ClipHP(Cell, Nrm, C, true);
			}
			return Cell;
		};

		auto SlicePolyByAllRoads = [&](const TArray<FVector2D>& Poly, double ExtraPad, double MinArea) -> TArray<TArray<FVector2D>>
		{
			TArray<const FRoad*> Near;
			{
				TSet<int32> Seen;
				for (int32 RI : RoadIndex.Near(BBoxOf(Poly, 18.0)))
				{
					if (Seen.Contains(RI)) continue;
					Seen.Add(RI);
					const FRoad& Rd = Roads[RI];
					const double Hc = Rd.RoadW * 0.5 + Rd.CurbW + ExtraPad;
					if (PolySegDist(Poly, Rd.A, Rd.B) < Hc) Near.Add(&Rd);
				}
			}
			if (Near.Num() == 0)
			{
				TArray<TArray<FVector2D>> Single;
				if (Poly.Num() >= 3 && PolyAreaAbs(Poly) >= MinArea) Single.Add(Poly);
				return Single;
			}
			TArray<int32> Parent;
			for (int32 I = 0; I < Near.Num(); ++I) Parent.Add(I);
			auto FindRoot = [&Parent](int32 X) -> int32
			{
				while (Parent[X] != X)
				{
					Parent[X] = Parent[Parent[X]];
					X = Parent[X];
				}
				return X;
			};
			for (int32 I = 0; I < Near.Num(); ++I)
			{
				for (int32 J = I + 1; J < Near.Num(); ++J)
				{
					if (Near[I]->Name != Near[J]->Name || Near[I]->Kind != Near[J]->Kind) continue;
					const double Gap = FMath::Min(
						FMath::Min(Dist(Near[I]->A, Near[J]->A), Dist(Near[I]->A, Near[J]->B)),
						FMath::Min(Dist(Near[I]->B, Near[J]->A), Dist(Near[I]->B, Near[J]->B)));
					if (Gap <= 3.0) Parent[FindRoot(I)] = FindRoot(J);
				}
			}
			TArray<int32> ChainRoots;
			for (int32 I = 0; I < Near.Num(); ++I) ChainRoots.AddUnique(FindRoot(I));

			TArray<TArray<FVector2D>> Pieces;
			Pieces.Add(Poly);
			for (int32 Ch : ChainRoots)
			{
				TArray<const FRoad*> Chain;
				double ChainHalf = 0.0;
				for (int32 I = 0; I < Near.Num(); ++I)
				{
					if (FindRoot(I) != Ch) continue;
					Chain.Add(Near[I]);
					ChainHalf = FMath::Max(ChainHalf, Near[I]->RoadW * 0.5 + Near[I]->CurbW + ExtraPad);
				}
				TArray<TArray<FVector2D>> Next;
				for (const TArray<FVector2D>& Pc : Pieces)
				{
					TArray<const FRoad*> Cross;
					for (const FRoad* Rd : Chain)
					{
						if (PolySegDist(Pc, Rd->A, Rd->B) < Rd->RoadW * 0.5 + Rd->CurbW + ExtraPad) Cross.Add(Rd);
					}
					if (Cross.Num() == 0)
					{
						Next.Add(Pc);
						continue;
					}
					TArray<TArray<FVector2D>> Sides;
					FarmV4CutByChain(Pc, Cross, ChainHalf, Sides);
					for (TArray<FVector2D>& Sd : Sides)
					{
						if (Sd.Num() >= 3 && PolyAreaAbs(Sd) >= MinArea) Next.Add(MoveTemp(Sd));
					}
				}
				Pieces = MoveTemp(Next);
			}
			return Pieces;
		};

		auto IsValidFarmPoly = [&](const TArray<FVector2D>& Pp, double MinAreaM2) -> bool
		{
			const int32 Vn = Pp.Num();
			if (Vn < 3 || PolyAreaAbs(Pp) < MinAreaM2) return false;
			const FVector2D Cen = PolyCentroidLocal(Pp);
			if (!IsDryRuralPoint(Cen, 18.0, 12.0)) return false;
			for (int32 I = 0; I < Vn; ++I)
			{
				const FVector2D& Va = Pp[I];
				const FVector2D& Vb = Pp[(I + 1) % Vn];
				if (!IsDryRuralPoint(Va, 16.0, 10.0)) return false;
				if (!IsDryRuralPoint((Va + Vb) * 0.5, 16.0, 10.0)) return false;
			}
			if (HitsWater(Pp, 4.0)) return false;
			for (const FPlaza& Pl : Plazas)
			{
				if (Inside(Cen, Pl.Polygon) || PolyPolyDist(Pp, Pl.Polygon) < 2.0) return false;
			}
			if (bHasMilitaryPad && PolyPolyDist(Pp, MilitaryPad) < 2.0) return false;
			for (int32 LI : LotIndex.Near(BBoxOf(Pp, 2.0)))
			{
				if (Inside(Cen, Lots[LI].LotPoly) || Overlaps(Pp, Lots[LI].LotPoly, 0.3)) return false;
			}
			// Hard post-check against ALL roads (new farm roads + highways + urban streets)
			for (int32 RI : RoadIndex.Near(BBoxOf(Pp, 14.0)))
			{
				const FRoad& Rd = Roads[RI];
				if (PolySegDist(Pp, Rd.A, Rd.B) < Rd.RoadW * 0.5 + Rd.CurbW + 0.6) return false;
				if (!Rd.bFarmTrack && Rd.Tier <= 3 && Rd.Name != TEXT("Highway") && PolySegDist(Pp, Rd.A, Rd.B) < 16.0)
				{
					return false;
				}
			}
			return true;
		};

		auto ComputeRowAngle = [&](const TArray<FVector2D>& Pp, double FlipChance) -> double
		{
			const FVector2D Ax = BestAxisOfPoly(Pp);
			const double Along = Degrees(std::atan2(Ax.Y, Ax.X));
			return NormRow(Along + (RngF.Random() < FlipChance ? 90.0 : 0.0));
		};

		auto NearestRoadPt = [&](const FVector2D& P, double Reach, const FVector2D& IgnoreAt, double IgnoreR, bool bOnlyFarmOrHwy, FVector2D& OutQ, double& OutDist) -> bool
		{
			bool bFound = false;
			double BestD = Reach;
			for (int32 RI : RoadIndex.Near(BBoxOfPoint(P, Reach + 2.0)))
			{
				const FRoad& Rd = Roads[RI];
				if (bOnlyFarmOrHwy && !Rd.bFarmTrack && Rd.Name != TEXT("Highway")) continue;
				if (IgnoreR > 0.0 && PointSegment(IgnoreAt, Rd.A, Rd.B) < IgnoreR) continue;
				const FVector2D Ab = Rd.B - Rd.A;
				const double L2 = Ab.SizeSquared();
				const double T = L2 > 1e-9 ? ClampD(FVector2D::DotProduct(P - Rd.A, Ab) / L2, 0.0, 1.0) : 0.0;
				const FVector2D Q = Rd.A + Ab * T;
				const double D = Dist(P, Q);
				if (D < BestD)
				{
					BestD = D;
					OutQ = Q;
					bFound = true;
				}
			}
			OutDist = BestD;
			return bFound;
		};

		// Urban center and urban reach estimate
		const FVector2D TownC = Heart();
		auto BearingOf = [&TownC](const FVector2D& P) -> double { return Degrees(std::atan2(P.Y - TownC.Y, P.X - TownC.X)); };
		double TownR = 280.0;
		{
			TArray<double> Ds;
			for (const FRoad& Rd : Roads)
			{
				if (!IsUrbanRoad(Rd) || Rd.bBridge) continue;
				if (!InUrbanCell((Rd.A + Rd.B) * 0.5)) continue;
				Ds.Add(Dist(Rd.A, TownC));
				Ds.Add(Dist(Rd.B, TownC));
			}
			if (Ds.Num() > 0)
			{
				Ds.Sort();
				TownR = Ds[(int32)std::floor(0.85 * (double)(Ds.Num() - 1))];
			}
			TownR = ClampD(TownR, 180.0, 520.0);
		}

		// Score 12 compass wedges (30 deg steps) to find the best dry, flat, non-urban agricultural basin
		struct FWedgeScore { double Angle = 0.0; double Score = -1.0; };
		TArray<FWedgeScore> Wedges;
		const double MaxReach = FMath::Min(
			FMath::Max(GroundBounds.X1 - TownC.X, TownC.X - GroundBounds.X0),
			FMath::Max(GroundBounds.Z1 - TownC.Y, TownC.Y - GroundBounds.Z0)) * 1.15;
		const double SampleRMax = ClampD(FMath::Min(MaxReach, TownR + 950.0), TownR + 250.0, 1450.0);
		const FBox Box40 = InsetBox(GroundBounds, 40.0);

		for (int32 K = 0; K < 12; ++K)
		{
			const double Ang = K * 30.0;
			double Sc = 0.0;
			for (double R = TownR + 80.0; R <= SampleRMax; R += 110.0)
			{
				for (double Off = -60.0; Off <= 60.0; Off += 20.0)
				{
					const FVector2D P = TownC + Heading2D(Ang + Off) * R;
					if (!InBox(Box40, P)) continue;
					if (!IsDryRuralPoint(P, 35.0, 14.0)) continue;
					const double Sl = SampleSlope(P);
					Sc += 1.0 - ClampD(Sl * 4.5, 0.0, 0.65);
				}
			}
			// Modest bonus for existing highways or rim roads facing this wedge
			for (const FRoad& Rd : Roads)
			{
				if (Rd.bBridge || Rd.bFarmTrack) continue;
				const FVector2D Mid = (Rd.A + Rd.B) * 0.5;
				if (AngDiff(BearingOf(Mid), Ang) > 62.0) continue;
				if (Rd.Name == TEXT("Highway") && !InUrbanCell(Mid)) Sc += 2.5;
				else if (IsUrbanRoad(Rd) && Rd.Tier <= 3 && Dist(Mid, TownC) >= TownR * 0.72) Sc += 0.35;
			}
			Wedges.Add(FWedgeScore{Ang, Sc});
		}
		Wedges.Sort([](const FWedgeScore& A, const FWedgeScore& B) { return A.Score > B.Score; });

		// Save road count so we can cleanly roll back if we need to try a runner-up wedge
		const int32 BaseRoadCount = Roads.Num();
		int32 BestFarmRoadsAdded = 0;
		double BestAngleDeg = Wedges.Num() > 0 ? Wedges[0].Angle : 0.0;

		auto RebuildRoadIndex = [&]()
		{
			RoadIndex.Reset(40.0);
			for (int32 I = 0; I < Roads.Num(); ++I)
			{
				const double Pad = Roads[I].RoadW * 0.5 + Roads[I].CurbW + 1.0;
				const FBox RdBox{
					FMath::Min(Roads[I].A.X, Roads[I].B.X) - Pad,
					FMath::Min(Roads[I].A.Y, Roads[I].B.Y) - Pad,
					FMath::Max(Roads[I].A.X, Roads[I].B.X) + Pad,
					FMath::Max(Roads[I].A.Y, Roads[I].B.Y) + Pad
				};
				RoadIndex.Add(I, RdBox);
			}
		};

		auto CommitRoadChain = [&](const TArray<FVector2D>& RawPts, double WidthM, const FString& Kind, const FString& Name, int32 Tier, bool bAllowSnapStop, int32& OutAddedSegs)
		{
			OutAddedSegs = 0;
			if (RawPts.Num() < 2) return;
			TArray<FVector2D> Clean;
			Clean.Add(RawPts[0]);
			double Travelled = 0.0;
			for (int32 I = 1; I < RawPts.Num(); ++I)
			{
				const FVector2D Prev = Clean.Last();
				FVector2D Next = RawPts[I];
				const double StepLen = Dist(Prev, Next);
				if (StepLen < 2.0) continue;
				if (!InBox(InsetBox(GroundBounds, 20.0), Next)) break;
				// Never cross water or re-enter urban core after leaving the rim exit
				if (WaterCharAt(Next) != TEXT(".") || WaterCharAt((Prev + Next) * 0.5) != TEXT(".")) break;
				if (NearRiver(Next, 10.0) || HitsWater(MakeSmallBox(Next, 3.0), 1.0)) break;
				if (Travelled > 55.0 && InUrbanCell(Next)) break;

				if (bAllowSnapStop && Travelled > 60.0)
				{
					FVector2D Meet = FVector2D::ZeroVector;
					double MeetD = 0.0;
					if (NearestRoadPt(Next, 14.0, Clean[0], Travelled < 120.0 ? 34.0 : 0.0, false, Meet, MeetD))
					{
						if (WaterCharAt(Meet) == TEXT(".") && !NearRiver(Meet, 8.0))
						{
							if (Dist(Prev, Meet) > 2.5) Clean.Add(Meet);
							else Clean.Last() = Meet;
						}
						break;
					}
				}
				Clean.Add(Next);
				Travelled += StepLen;
			}
			// Re-segment to ~22-30 m chunks for smooth clipping
			TArray<FVector2D> SegPts;
			if (Clean.Num() < 2) return;
			SegPts.Add(Clean[0]);
			for (int32 I = 1; I < Clean.Num(); ++I)
			{
				const FVector2D A = Clean[I - 1];
				const FVector2D B = Clean[I];
				const double L = Dist(A, B);
				const int32 Sub = FMath::Max(1, FMath::CeilToInt32(L / 28.0));
				for (int32 S = 1; S <= Sub; ++S)
				{
					SegPts.Add(A + (B - A) * ((double)S / (double)Sub));
				}
			}
			for (int32 I = 0; I + 1 < SegPts.Num(); ++I)
			{
				const int32 Idx = AddRoad(Name, Tier, SegPts[I], SegPts[I + 1], true, 0.0, Kind, true, false, FString(), FString(),
					Settle, FString(), false, false);
				if (Idx >= 0)
				{
					Roads[Idx].RoadW = WidthM;
					Roads[Idx].CurbW = 0.0;
					++OutAddedSegs;
				}
			}
		};

		// Gather real urban rim street exits facing WedgeAngle (+-HalfArcDeg)
		struct FRimExit
		{
			FVector2D At = FVector2D::ZeroVector;
			FVector2D OutDir = FVector2D(1.0, 0.0);
			double AngleDeg = 0.0;
		};
		auto GatherRimExits = [&](double WedgeAngle, double HalfArcDeg) -> TArray<FRimExit>
		{
			TArray<FRimExit> Raw;
			for (const FRoad& Rd : Roads)
			{
				if (Rd.bBridge || Rd.bFarmTrack || Rd.Kind != TEXT("asphalt") || Rd.Tier > 3 || Rd.Name == TEXT("Highway")) continue;
				for (int32 End = 0; End < 2; ++End)
				{
					const FVector2D V = End == 0 ? Rd.A : Rd.B;
					const FVector2D Inner = End == 0 ? Rd.B : Rd.A;
					const FVector2D Diff = V - Inner;
					if (Diff.SizeSquared() <= 1e-6) continue;
					const FVector2D OutTan = Diff / Diff.Size();
					if (Dist(V, TownC) < TownR * 0.45) continue;
					if (FVector2D::DotProduct(OutTan, V - TownC) <= 0.0) continue;
					const double Bg = BearingOf(V);
					if (AngDiff(Bg, WedgeAngle) > HalfArcDeg) continue;
					if (!InBox(InsetBox(GroundBounds, 35.0), V) || WaterCharAt(V) != TEXT(".")) continue;
					const FVector2D StepOut = V + OutTan * 35.0;
					if (!InBox(InsetBox(GroundBounds, 30.0), StepOut) || WaterCharAt(StepOut) != TEXT(".") || InUrbanCell(StepOut)) continue;
					FRimExit Ex;
					Ex.At = V;
					Ex.OutDir = OutTan;
					Ex.AngleDeg = Bg;
					Raw.Add(Ex);
				}
			}
			// Sort outward from town center so we keep the outermost exits first
			Raw.Sort([&](const FRimExit& A, const FRimExit& B) { return Dist(A.At, TownC) > Dist(B.At, TownC); });
			TArray<FRimExit> Kept;
			for (const FRimExit& Ex : Raw)
			{
				bool bTooClose = false;
				for (const FRimExit& K : Kept)
				{
					if (Dist(Ex.At, K.At) < 150.0) { bTooClose = true; break; }
				}
				if (!bTooClose) Kept.Add(Ex);
			}
			// Fallback: synthesize anchors on the nearest existing road segment facing the wedge
			if (Kept.Num() < 2)
			{
				for (double Bias : { -24.0, 24.0, 0.0 })
				{
					if (Kept.Num() >= 2) break;
					const double TargetAng = WedgeAngle + Bias;
					const FVector2D Probe = TownC + Heading2D(TargetAng) * (TownR + 60.0);
					double BestD = 1e9;
					FVector2D BestPt = FVector2D::ZeroVector;
					bool bHasBest = false;
					for (const FRoad& Rd : Roads)
					{
						if (Rd.bBridge || Rd.bFarmTrack) continue;
						const FVector2D Mid = (Rd.A + Rd.B) * 0.5;
						if (AngDiff(BearingOf(Mid), WedgeAngle) > HalfArcDeg + 20.0) continue;
						const FVector2D Ab = Rd.B - Rd.A;
						const double L2 = Ab.SizeSquared();
						const double T = L2 > 1e-9 ? ClampD(FVector2D::DotProduct(Probe - Rd.A, Ab) / L2, 0.0, 1.0) : 0.0;
						const FVector2D Q = Rd.A + Ab * T;
						const double D = Dist(Q, Probe);
						if (D < BestD && WaterCharAt(Q) == TEXT("."))
						{
							BestD = D;
							BestPt = Q;
							bHasBest = true;
						}
					}
					if (!bHasBest) continue;
					bool bDup = false;
					for (const FRimExit& K : Kept)
					{
						if (Dist(BestPt, K.At) < 130.0) { bDup = true; break; }
					}
					if (bDup) continue;
					FVector2D Dir = BestPt - TownC;
					Dir = Dir.SizeSquared() > 1e-6 ? Dir / Dir.Size() : Heading2D(TargetAng);
					Kept.Add(FRimExit{BestPt, Dir, TargetAng});
				}
			}
			// Sort angularly across the wedge for clean road ordering
			Kept.Sort([&](const FRimExit& A, const FRimExit& B)
			{
				return WrapDeg(A.AngleDeg - WedgeAngle) < WrapDeg(B.AngleDeg - WedgeAngle);
			});
			return Kept;
		};

		// Build convex organic wedge boundary polygon covering [TownR + 20 m .. OuterR] over +-HalfArcDeg
		auto MakeWedgePolygon = [&](double WedgeAngle, double HalfArcDeg, double InnerR, double OuterR) -> TArray<FVector2D>
		{
			TArray<FVector2D> Poly;
			const int32 ArcSteps = 10;
			const FBox ClipB = InsetBox(GroundBounds, 32.0);
			// Inner chord is omitted? A convex sector requires outer arc + 2 side lines + TownC clipped
			// Use a convex half-plane clipped inner box so Voronoi cells stay strictly convex!
			const double MinX = ClipB.X0, MinZ = ClipB.Z0, MaxX = ClipB.X1, MaxZ = ClipB.Z1;
			Poly.Add(FVector2D(MinX, MinZ));
			Poly.Add(FVector2D(MaxX, MinZ));
			Poly.Add(FVector2D(MaxX, MaxZ));
			Poly.Add(FVector2D(MinX, MaxZ));
			// Clip by two wedge side half-planes
			const FVector2D NLeft = Heading2D(WedgeAngle - HalfArcDeg - 90.0);
			const FVector2D NRight = Heading2D(WedgeAngle + HalfArcDeg + 90.0);
			Poly = FarmV4ClipHP(Poly, NLeft, FVector2D::DotProduct(NLeft, TownC), true);
			Poly = FarmV4ClipHP(Poly, NRight, FVector2D::DotProduct(NRight, TownC), true);
			// Clip inner town clearance plane along wedge axis
			const FVector2D Fwd = Heading2D(WedgeAngle);
			Poly = FarmV4ClipHP(Poly, Fwd, FVector2D::DotProduct(Fwd, TownC) + InnerR, false);
			// Clip outer reach plane
			Poly = FarmV4ClipHP(Poly, Fwd, FVector2D::DotProduct(Fwd, TownC) + OuterR, true);
			// Trim slightly off corners
			for (int32 S = 0; S < ArcSteps; ++S)
			{
				const double Ang = WedgeAngle - HalfArcDeg + (2.0 * HalfArcDeg) * ((double)S + 0.5) / (double)ArcSteps;
				const FVector2D An = Heading2D(Ang);
				Poly = FarmV4ClipHP(Poly, An, FVector2D::DotProduct(An, TownC) + OuterR, true);
			}
			return Poly;
		};

		// Attempt best wedge (with fallback to wider arc / runner-up wedge if a seed is very tight)
		const int32 MaxAttempts = FMath::Min(3, Wedges.Num());
		for (int32 Attempt = 0; Attempt < MaxAttempts; ++Attempt)
		{
			// Roll back prior failed attempt
			if (Roads.Num() > BaseRoadCount)
			{
				Roads.SetNum(BaseRoadCount);
				RebuildRoadIndex();
			}
			Farms.Reset();
			FarmSteads.Reset();
			FarmIndex.Reset(40.0);

			const double WedgeAngle = Wedges[Attempt].Angle;
			const double HalfArc = (Attempt == 0) ? 70.0 : (Attempt == 1 ? 85.0 : 105.0);
			BestAngleDeg = std::fmod(std::fmod(WedgeAngle, 360.0) + 360.0, 360.0);
			int32 FarmRoadsAdded = 0;
			int32 FarmRoadSegs = 0;

			TArray<FRimExit> Exits = GatherRimExits(WedgeAngle, HalfArc);
			if (Exits.Num() == 0) continue;

			if (!bEstates)
			{
				// ================================================================
				// PATTERN #01: ROAD-FIRST VORONOI MOSAIC (road_voronoi)
				// ================================================================
				const int32 NumSpines = FMath::Clamp(Exits.Num(), 1, 3);
				TArray<FRimExit> ChosenExits;
				if (Exits.Num() <= NumSpines)
				{
					ChosenExits = Exits;
				}
				else
				{
					ChosenExits.Add(Exits[0]);
					if (NumSpines == 3) ChosenExits.Add(Exits[Exits.Num() / 2]);
					ChosenExits.Add(Exits.Last());
				}

				TArray<TArray<FVector2D>> SpineMidPts;
				const double OuterReach = FMath::Min(SampleRMax + 180.0, 1450.0);
				for (int32 Si = 0; Si < ChosenExits.Num(); ++Si)
				{
					const FRimExit& Ex = ChosenExits[Si];
					const double BaseDeg = Degrees(std::atan2(Ex.OutDir.Y, Ex.OutDir.X));
					const double BlendDeg = BaseDeg + WrapDeg(WedgeAngle - BaseDeg) * 0.35;
					const double Freq = RngF.Uniform(0.0028, 0.0046);
					const double Phase = RngF.Uniform(0.0, 6.28318);
					const double AmpDeg = RngF.Uniform(10.0, 22.0);
					TArray<FVector2D> Ctrl;
					Ctrl.Add(Ex.At);
					FVector2D Cur = Ex.At;
					double CurLen = 0.0;
					const double StepM = 175.0;
					for (int32 St = 0; St < 6 && CurLen < OuterReach; ++St)
					{
						const double Sway = std::sin(CurLen * Freq + Phase) * AmpDeg;
						const FVector2D Cand = Cur + Heading2D(BlendDeg + Sway) * StepM;
						if (!InBox(InsetBox(GroundBounds, 32.0), Cand)) break;
						if (WaterCharAt(Cand) != TEXT(".") || NearRiver(Cand, 12.0)) break;
						Ctrl.Add(Cand);
						Cur = Cand;
						CurLen += StepM;
					}
					if (Ctrl.Num() < 2) continue;
					const TArray<FVector2D> Sm = SmoothCurve(Ctrl, 5);
					int32 Added = 0;
					CommitRoadChain(Sm, Si == 0 ? 7.0 : 6.5, TEXT("asphalt"), TEXT("Farm Road"), 3, false, Added);
					if (Added > 0)
					{
						++FarmRoadsAdded;
						FarmRoadSegs += Added;
						SpineMidPts.Add(Sm);
					}
				}

				// 1-2 gentle curving dirt cross-links between adjacent spines (T-junction stop)
				for (int32 Li = 0; Li + 1 < SpineMidPts.Num(); ++Li)
				{
					const TArray<FVector2D>& SpA = SpineMidPts[Li];
					const TArray<FVector2D>& SpB = SpineMidPts[Li + 1];
					const int32 CrossCount = (SpineMidPts.Num() == 2) ? 2 : 1;
					for (int32 Ci = 0; Ci < CrossCount; ++Ci)
					{
						const double Frac = (CrossCount == 2) ? (Ci == 0 ? 0.36 : 0.68) : (Li == 0 ? 0.38 : 0.62);
						const FVector2D Pa = SpA[FMath::Clamp((int32)(SpA.Num() * Frac), 1, SpA.Num() - 1)];
						const FVector2D Pb = SpB[FMath::Clamp((int32)(SpB.Num() * Frac), 1, SpB.Num() - 1)];
						if (Dist(Pa, Pb) < 110.0) continue;
						const FVector2D Mid = (Pa + Pb) * 0.5;
						const FVector2D Diff = Pb - Pa;
						const FVector2D Nrm(-Diff.Y / Diff.Size(), Diff.X / Diff.Size());
						const FVector2D Bow = Mid + Nrm * RngF.Uniform(-45.0, 45.0);
						if (!IsDryRuralPoint(Bow, 32.0, 10.0)) continue;
						TArray<FVector2D> Ctrl;
						Ctrl.Add(Pa);
						Ctrl.Add(Bow);
						Ctrl.Add(Pb);
						int32 Added = 0;
						CommitRoadChain(SmoothCurve(Ctrl, 5), 5.2, TEXT("dirt"), TEXT("Farm Lane"), 4, true, Added);
						if (Added > 0)
						{
							++FarmRoadsAdded;
							FarmRoadSegs += Added;
						}
					}
				}

				// Build jittered Voronoi sites clustered along the farm road network inside the wedge
				const TArray<FVector2D> BasinPoly = MakeWedgePolygon(WedgeAngle, HalfArc + 4.0, TownR * 0.65, OuterReach + 80.0);
				if (BasinPoly.Num() < 3) continue;
				const FBox BasinBox = BBoxOf(BasinPoly);
				TArray<FVector2D> Sites;
				const double GridStep = 145.0;
				const double Jitter = 46.0;
				for (double Gz = BasinBox.Z0 + 30.0; Gz <= BasinBox.Z1 - 30.0 && Sites.Num() < 135; Gz += GridStep)
				{
					for (double Gx = BasinBox.X0 + 30.0; Gx <= BasinBox.X1 - 30.0 && Sites.Num() < 135; Gx += GridStep)
					{
						const FVector2D S(Gx + RngF.Uniform(-Jitter, Jitter), Gz + RngF.Uniform(-Jitter, Jitter));
						if (!InBox(InsetBox(GroundBounds, 42.0), S)) continue;
						if (!Inside(S, BasinPoly)) continue;
						if (!IsDryRuralPoint(S, 38.0, 14.0)) continue;
						FVector2D RdQ = FVector2D::ZeroVector;
						double RdDist = 0.0;
						if (!NearestRoadPt(S, 280.0, S, 0.0, true, RdQ, RdDist)) continue;
						Sites.Add(S);
					}
				}

				const FBox CropInner = InsetBox(GroundBounds, 34.0);
				auto DistToWedgeFarmRoad = [&](const FVector2D& P) -> double
				{
					double BestD = 1e9;
					for (int32 RI = BaseRoadCount; RI < Roads.Num(); ++RI)
					{
						const FRoad& Rd = Roads[RI];
						BestD = FMath::Min(BestD, PointSegment(P, Rd.A, Rd.B));
					}
					return BestD;
				};

				int32 Fid = 0;
				for (int32 I = 0; I < Sites.Num(); ++I)
				{
					const FVector2D SiteI = Sites[I];
					TArray<FVector2D> LocalBox = BasinPoly;
					const FBox SiteClip{SiteI.X - 280.0, SiteI.Y - 280.0, SiteI.X + 280.0, SiteI.Y + 280.0};
					LocalBox = ClipPoly(LocalBox, SiteClip);
					LocalBox = ClipPoly(LocalBox, CropInner);
					TArray<FVector2D> Cell = MakeVoronoiCell(I, Sites, LocalBox, 480.0);
					if (Cell.Num() < 3 || PolyAreaAbs(Cell) < 3400.0) continue;

					TArray<TArray<FVector2D>> Sliced = SlicePolyByAllRoads(Cell, 2.2, 2400.0);
					for (const TArray<FVector2D>& Sc : Sliced)
					{
						// Keep #01 road_voronoi anchored to this wedge's farm roads (no stranded slivers across rivers)
						const FVector2D ScCen = PolyCentroidLocal(Sc);
						const double FarmRdD = DistToWedgeFarmRoad(ScCen);
						if (FarmRdD > 220.0) continue;

						// Organic feathered perimeter: skip ~30% of far outer cells
						const FBox ScBox = BBoxOf(Sc);
						const bool bOuterRim = (FarmRdD > 160.0)
							|| ScBox.X0 < CropInner.X0 + 35.0 || ScBox.X1 > CropInner.X1 - 35.0
							|| ScBox.Z0 < CropInner.Z0 + 35.0 || ScBox.Z1 > CropInner.Z1 - 35.0;
						if (bOuterRim && RngF.Random() < 0.30) continue;

						// Sub-split large cells (> 22,000 m2) once along dominant axis
						TArray<TArray<FVector2D>> Pieces;
						if (PolyAreaAbs(Sc) > 22000.0)
						{
							const FVector2D Ax = BestAxisOfPoly(Sc);
							double UMin = 1e18, UMax = -1e18;
							for (const FVector2D& V : Sc)
							{
								const double U = FVector2D::DotProduct(V, Ax);
								UMin = FMath::Min(UMin, U);
								UMax = FMath::Max(UMax, U);
							}
							const double Cut = UMin + (UMax - UMin) * RngF.Uniform(0.42, 0.58);
							TArray<FVector2D> Left = FarmV4ClipHP(Sc, Ax, Cut, true);
							TArray<FVector2D> Right = FarmV4ClipHP(Sc, Ax, Cut, false);
							if (Left.Num() >= 3) Pieces.Add(MoveTemp(Left));
							if (Right.Num() >= 3) Pieces.Add(MoveTemp(Right));
						}
						else
						{
							Pieces.Add(Sc);
						}

						for (const TArray<FVector2D>& Piece : Pieces)
						{
							TArray<FVector2D> Ins = InsetPolySafe(Piece, 2.0);
							if (!IsValidFarmPoly(Ins, 2400.0)) continue;
							FFarm Rec;
							Rec.Id = FString::Printf(TEXT("farm_%03d"), ++Fid);
							Rec.Region = TEXT("farm_voronoi");
							Rec.Kind = (RngF.Random() < 0.78) ? TEXT("crop") : TEXT("pasture");
							Rec.Y = FarmY;
							Rec.RowAngle = R2(ComputeRowAngle(Ins, 0.30));
							for (const FVector2D& V : Ins) Rec.Polygon.Add(FVector2D(R2(V.X), R2(V.Y)));
							const int32 FIdx = Farms.Num();
							Farms.Add(MoveTemp(Rec));
							FarmIndex.Add(FIdx, BBoxOf(Farms[FIdx].Polygon));
						}
					}
				}

				// Attach 4-8 roadside FarmSteads on Tier-0 road-adjacent plots
				for (int32 Fi = 0; Fi < Farms.Num() && FarmSteads.Num() < 8; ++Fi)
				{
					const TArray<FVector2D>& Poly = Farms[Fi].Polygon;
					const FVector2D Cen = PolyCentroidLocal(Poly);
					FVector2D RdQ = FVector2D::ZeroVector;
					double RdD = 999.0;
					if (!NearestRoadPt(Cen, 90.0, Cen, 0.0, true, RdQ, RdD)) continue;
					if (PolySegDist(Poly, RdQ, RdQ) > 28.0) continue;
					FVector2D ToCen = Cen - RdQ;
					const double Td = ToCen.Size();
					if (Td < 14.0) continue;
					const FVector2D Spot = RdQ + (ToCen / Td) * FMath::Min(Td, 18.0);
					if (!Inside(Spot, Poly) || !IsDryRuralPoint(Spot, 25.0, 12.0)) continue;
					bool bNearOther = false;
					for (const FFarmStead& ExS : FarmSteads)
					{
						if (Dist(Spot, ExS.At) < 140.0) { bNearOther = true; break; }
					}
					if (bNearOther) continue;
					FFarmStead Fs;
					Fs.Id = Farms[Fi].Id;
					Fs.At = FVector2D(R2(Spot.X), R2(Spot.Y));
					Fs.WorldFarm = Farms[Fi].Region;
					Fs.FarmIndex = Fi;
					FarmSteads.Add(MoveTemp(Fs));
				}
			}
			else
			{
				// ================================================================
				// PATTERN #09: FARMSTEAD ESTATES & ORCHARDS (farmstead_estates)
				// ================================================================
				struct FEstate
				{
					FVector2D Center = FVector2D::ZeroVector;
					double Radius = 250.0;
					double AngBase = 0.0;
				};
				TArray<FEstate> Estates;
				const int32 WantEstates = RngF.RandInt(5, 7);
				for (int32 Pass = 0; Pass < 2 && Estates.Num() < 5; ++Pass)
				{
					const double MinSep = (Pass == 0) ? 250.0 : 210.0;
					const double RadMin = (Pass == 0) ? 215.0 : 185.0;
					const double RadMax = (Pass == 0) ? 285.0 : 240.0;
					const double UrbanMin = (Pass == 0) ? (TownR + 140.0) : (TownR + 95.0);
					for (int32 Try = 0; Try < 260 && Estates.Num() < WantEstates; ++Try)
					{
						const double Ang = WedgeAngle + RngF.Uniform(-HalfArc * 0.90, HalfArc * 0.90);
						const double DistR = RngF.Uniform(UrbanMin, FMath::Max(UrbanMin + 120.0, SampleRMax + 60.0));
						const FVector2D P = TownC + Heading2D(Ang) * DistR;
						if (!IsDryRuralPoint(P, 95.0, 22.0)) continue;
						// Ensure ample dry ground around estate center
						int32 DryChecks = 0;
						for (int32 Dc = 0; Dc < 8; ++Dc)
						{
							if (IsDryRuralPoint(P + Heading2D(Dc * 45.0) * 110.0, 35.0, 10.0)) ++DryChecks;
						}
						if (DryChecks < 6) continue;
						bool bTooClose = false;
						for (const FEstate& Other : Estates)
						{
							if (Dist(P, Other.Center) < MinSep) { bTooClose = true; break; }
						}
						if (bTooClose) continue;
						FEstate E;
						E.Center = P;
						E.Radius = RngF.Uniform(RadMin, RadMax);
						E.AngBase = RngF.Uniform(-35.0, 35.0);
						Estates.Add(E);
					}
				}
				if (Estates.Num() == 0) continue;

				// Sort estates outward from TownC
				Estates.Sort([&](const FEstate& A, const FEstate& B)
				{
					return Dist(A.Center, TownC) < Dist(B.Center, TownC);
				});

				// Build primary asphalt spine chaining nearest 3-4 estates from exit #0, plus secondary dirt branch
				TArray<int32> SpineA, SpineB;
				const int32 SplitN = FMath::Max(2, (Estates.Num() + 1) / 2);
				for (int32 Ei = 0; Ei < Estates.Num(); ++Ei)
				{
					if (Estates.Num() <= 3 || Ei < SplitN) SpineA.Add(Ei);
					else SpineB.Add(Ei);
				}

				if (SpineA.Num() > 0)
				{
					TArray<FVector2D> Ctrl;
					Ctrl.Add(Exits[0].At);
					for (int32 Ei : SpineA) Ctrl.Add(Estates[Ei].Center);
					// Slight onward tail to last estate edge
					const FVector2D LastDir = (Ctrl.Last() - Ctrl[Ctrl.Num() - 2]);
					if (LastDir.SizeSquared() > 1e-6)
					{
						const FVector2D Tail = Ctrl.Last() + (LastDir / LastDir.Size()) * 90.0;
						if (IsDryRuralPoint(Tail, 35.0, 12.0)) Ctrl.Add(Tail);
					}
					int32 Added = 0;
					CommitRoadChain(SmoothCurve(Ctrl, 6), 6.2, TEXT("asphalt"), TEXT("Farm Road"), 3, false, Added);
					if (Added > 0) { ++FarmRoadsAdded; FarmRoadSegs += Added; }
				}
				if (SpineB.Num() > 0)
				{
					const FVector2D StartPt = (Exits.Num() >= 2) ? Exits.Last().At : Estates[SpineA[0]].Center;
					TArray<FVector2D> Ctrl;
					Ctrl.Add(StartPt);
					for (int32 Ei : SpineB) Ctrl.Add(Estates[Ei].Center);
					int32 Added = 0;
					CommitRoadChain(SmoothCurve(Ctrl, 6), 5.6, TEXT("dirt"), TEXT("Farm Lane"), 4, Exits.Num() < 2, Added);
					if (Added > 0) { ++FarmRoadsAdded; FarmRoadSegs += Added; }

					// Cross-link connecting cluster A and cluster B
					const FVector2D CrossA = Estates[SpineA[FMath::Min(1, SpineA.Num() - 1)]].Center;
					const FVector2D CrossB = Estates[SpineB[0]].Center;
					if (Dist(CrossA, CrossB) >= 160.0)
					{
						const FVector2D Mid = (CrossA + CrossB) * 0.5;
						const FVector2D Diff = CrossB - CrossA;
						const FVector2D Nrm(-Diff.Y / Diff.Size(), Diff.X / Diff.Size());
						const FVector2D Bow = Mid + Nrm * RngF.Uniform(-35.0, 35.0);
						TArray<FVector2D> CrossCtrl;
						CrossCtrl.Add(CrossA);
						CrossCtrl.Add(Bow);
						CrossCtrl.Add(CrossB);
						int32 AddedX = 0;
						CommitRoadChain(SmoothCurve(CrossCtrl, 5), 5.2, TEXT("dirt"), TEXT("Farm Lane"), 4, true, AddedX);
						if (AddedX > 0) { ++FarmRoadsAdded; FarmRoadSegs += AddedX; }
					}
				}

				int32 Fid = 0;
				const FBox CropInner = InsetBox(GroundBounds, 32.0);
				for (int32 Ei = 0; Ei < Estates.Num(); ++Ei)
				{
					const FEstate& Est = Estates[Ei];
					// Organic 8-gon estate hull
					TArray<FVector2D> Hull;
					for (int32 K = 0; K < 8; ++K)
					{
						const double Ang = Radians(K * 45.0 + Est.AngBase);
						const double R = Est.Radius * RngF.Uniform(0.86, 1.08);
						Hull.Add(FVector2D(Est.Center.X + std::cos(Ang) * R, Est.Center.Y + std::sin(Ang) * R));
					}
					Hull = ClipPoly(Hull, CropInner);
					// Clip against perpendicular bisectors (-4 m margin) of neighboring estates so zero estate overlaps!
					for (int32 Ej = 0; Ej < Estates.Num() && Hull.Num() >= 3; ++Ej)
					{
						if (Ej == Ei) continue;
						const FVector2D Diff = Estates[Ej].Center - Est.Center;
						const double D = Diff.Size();
						if (D < 1e-4) continue;
						const FVector2D Nrm = Diff / D;
						const FVector2D Mid = (Est.Center + Estates[Ej].Center) * 0.5 - Nrm * 4.0;
						Hull = FarmV4ClipHP(Hull, Nrm, FVector2D::DotProduct(Nrm, Mid), true);
					}
					if (Hull.Num() < 3 || PolyAreaAbs(Hull) < 12000.0) continue;

					// Generate 6-8 jittered interior Voronoi sites
					const int32 WantSites = RngF.RandInt(6, 8);
					TArray<FVector2D> SubSites;
					for (int32 Try = 0; Try < 120 && SubSites.Num() < WantSites; ++Try)
					{
						const FVector2D Cand(
							Est.Center.X + RngF.Uniform(-Est.Radius * 0.65, Est.Radius * 0.65),
							Est.Center.Y + RngF.Uniform(-Est.Radius * 0.65, Est.Radius * 0.65));
						if (!Inside(Cand, Hull)) continue;
						bool bClose = false;
						for (const FVector2D& Os : SubSites)
						{
							if (Dist(Cand, Os) < 55.0) { bClose = true; break; }
						}
						if (!bClose) SubSites.Add(Cand);
					}
					if (SubSites.Num() < 3) continue;

					TArray<int32> EstateFarmIndices;
					for (int32 Si = 0; Si < SubSites.Num(); ++Si)
					{
						TArray<FVector2D> Cell = MakeVoronoiCell(Si, SubSites, Hull, Est.Radius * 2.5);
						if (Cell.Num() < 3 || PolyAreaAbs(Cell) < 3200.0) continue;
						TArray<TArray<FVector2D>> Sliced = SlicePolyByAllRoads(Cell, 2.2, 2600.0);
						for (const TArray<FVector2D>& Piece : Sliced)
						{
							TArray<FVector2D> Ins = InsetPolySafe(Piece, 2.3);
							if (!IsValidFarmPoly(Ins, 2600.0)) continue;
							FFarm Rec;
							Rec.Id = FString::Printf(TEXT("farm_%03d"), ++Fid);
							Rec.Region = FString::Printf(TEXT("estate_%02d"), Ei);
							Rec.Kind = (RngF.Random() < 0.62) ? TEXT("crop") : TEXT("pasture");
							Rec.Y = FarmY;
							Rec.RowAngle = R2(ComputeRowAngle(Ins, 0.25));
							for (const FVector2D& V : Ins) Rec.Polygon.Add(FVector2D(R2(V.X), R2(V.Y)));
							const int32 FIdx = Farms.Num();
							Farms.Add(MoveTemp(Rec));
							FarmIndex.Add(FIdx, BBoxOf(Farms[FIdx].Polygon));
							EstateFarmIndices.Add(FIdx);
						}
					}

					// Mark 1 medium-sized plot per estate (preferring 4,000-16,000 m2) as an orchard!
					if (EstateFarmIndices.Num() > 0)
					{
						int32 BestOrch = EstateFarmIndices[0];
						double BestScore = 1e18;
						for (int32 FIdx : EstateFarmIndices)
						{
							const double Area = PolyAreaAbs(Farms[FIdx].Polygon);
							const double Target = (Area >= 4000.0 && Area <= 16000.0) ? 0.0 : std::fabs(Area - 9500.0);
							if (Target < BestScore)
							{
								BestScore = Target;
								BestOrch = FIdx;
							}
						}
						Farms[BestOrch].Kind = TEXT("orchard");
					}

					// Place 1 roadside FarmStead per estate inside a road-adjacent plot near estate center
					if (EstateFarmIndices.Num() > 0)
					{
						FVector2D RdQ = FVector2D::ZeroVector;
						double RdD = 999.0;
						NearestRoadPt(Est.Center, 120.0, Est.Center, 0.0, true, RdQ, RdD);
						bool bPlaced = false;
						for (int32 FIdx : EstateFarmIndices)
						{
							const TArray<FVector2D>& Poly = Farms[FIdx].Polygon;
							if (Farms[FIdx].Kind == TEXT("orchard")) continue;
							const FVector2D Cen = PolyCentroidLocal(Poly);
							if (RdD < 120.0)
							{
								const FVector2D Dir = (Cen - RdQ);
								const double Dl = Dir.Size();
								const FVector2D Cand = (Dl > 14.0) ? (RdQ + (Dir / Dl) * FMath::Min(Dl, 22.0)) : Cen;
								if (Inside(Cand, Poly) && IsDryRuralPoint(Cand, 25.0, 12.0))
								{
									FFarmStead Fs;
									Fs.Id = Farms[FIdx].Id;
									Fs.At = FVector2D(R2(Cand.X), R2(Cand.Y));
									Fs.WorldFarm = Farms[FIdx].Region;
									Fs.FarmIndex = FIdx;
									FarmSteads.Add(MoveTemp(Fs));
									bPlaced = true;
									break;
								}
							}
						}
						if (!bPlaced)
						{
							const int32 FIdx = EstateFarmIndices[0];
							const FVector2D Cen = PolyCentroidLocal(Farms[FIdx].Polygon);
							if (Inside(Cen, Farms[FIdx].Polygon) && IsDryRuralPoint(Cen, 25.0, 12.0))
							{
								FFarmStead Fs;
								Fs.Id = Farms[FIdx].Id;
								Fs.At = FVector2D(R2(Cen.X), R2(Cen.Y));
								Fs.WorldFarm = Farms[FIdx].Region;
								Fs.FarmIndex = FIdx;
								FarmSteads.Add(MoveTemp(Fs));
							}
						}
					}
				}
			}

			BestFarmRoadsAdded = FarmRoadsAdded;
			if (Farms.Num() >= 10)
			{
				break;
			}
			// Keep best non-empty attempt if final try is still < 10
			(void)FarmRoadSegs;
		}

		int32 CropCount = 0, PastureCount = 0, OrchardCount = 0;
		for (const FFarm& Fm : Farms)
		{
			if (Fm.Kind == TEXT("orchard")) ++OrchardCount;
			else if (Fm.Kind == TEXT("pasture")) ++PastureCount;
			else ++CropCount;
		}
		const TCHAR* PatName = bEstates ? TEXT("farmstead_estates") : TEXT("road_voronoi");
		Notes.Add(FString::Printf(TEXT("farm valley: pattern=%s wedge=%.0f deg, town reach=%.0f m, %d farm roads, %d plots (crop=%d pasture=%d orchard=%d), %d farmsteads"),
			PatName, BestAngleDeg, TownR, BestFarmRoadsAdded, Farms.Num(), CropCount, PastureCount, OrchardCount, FarmSteads.Num()));
		UE_LOG(LogTemp, Display, TEXT("CITYGEN farms: pattern=%s seed=%d angle=%.0f roads=%d plots=%d crop=%d pasture=%d orchard=%d steads=%d"),
			PatName, Seed, BestAngleDeg, BestFarmRoadsAdded, Farms.Num(), CropCount, PastureCount, OrchardCount, FarmSteads.Num());
	}

	void FRollCity::BuildFarmTracks()
	{
		// P326 v4: a dirt stub is cut only for a farmstead that sits 35-120 m from the nearest road
		for (const FFarmStead& Fs : FarmSteads)
		{
			const FVector2D P = Fs.At;
			const TArray<int32> Near = RoadIndex.Near(BBoxOfPoint(P, 120.0));
			bool bHasBest = false;
			double BestD = 0.0;
			FVector2D BestQ = FVector2D::ZeroVector;
			for (int32 RI : Near)
			{
				const FRoad& R = Roads[RI];
				if (R.Tier > 4)
				{
					continue;
				}
				const double L2 = Dist(R.A, R.B) * Dist(R.A, R.B);
				if (L2 < 1e-6)
				{
					continue;
				}
				const double T = FMath::Clamp(((P.X - R.A.X) * (R.B.X - R.A.X) + (P.Y - R.A.Y) * (R.B.Y - R.A.Y)) / L2, 0.0, 1.0);
				const FVector2D Q(R.A.X + (R.B.X - R.A.X) * T, R.A.Y + (R.B.Y - R.A.Y) * T);
				const double D = Dist(P, Q);
				if (!bHasBest || D < BestD)
				{
					bHasBest = true;
					BestD = D;
					BestQ = Q;
				}
			}
			if (!bHasBest || BestD <= 35.0 || BestD > 120.0)
			{
				continue;
			}
			// samples every 4 m, endpoints included, must be dry and clear of buildings
			bool bClear = true;
			const int32 Steps = FMath::Max(1, (int32)FMath::CeilToDouble(BestD / 4.0));
			for (int32 K = 0; K <= Steps && bClear; ++K)
			{
				const double T = (double)K / Steps;
				const FVector2D Sp(P.X + (BestQ.X - P.X) * T, P.Y + (BestQ.Y - P.Y) * T);
				if (IsWaterPoint(Sp)) bClear = false;
				for (int32 LI : LotIndex.Near(BBoxOfPoint(Sp, 3.0)))
				{
					if (Inside(Sp, Lots[LI].FpPoly) || Inside(Sp, Lots[LI].LotPoly)) bClear = false;
				}
			}
			if (bClear)
			{
				AddRoad(TEXT("Farm Track"), 5, P, BestQ, false, 0.0, TEXT("dirt"), true, false, FString(), FString(),
					Settlements[TargetIdx].Id, FString(), false, false);
			}
		}
	}

	// ------------------------------------------------------------------ zones / districts

	FString FRollCity::ZoneOf(const FVector2D& C) const
	{
		const FString Sid = SettlementAt(C);
		const FSettlementOut* S = nullptr;
		if (!Sid.IsEmpty())
		{
			for (int32 SI : Included)
			{
				if (Settlements[SI].Id == Sid)
				{
					S = &Settlements[SI];
					break;
				}
			}
		}
		if (!S)
		{
			bool bHas = false;
			double BestD = 0.0;
			for (int32 SI : Included)
			{
				const FVector2D Cc = WorldToLocal(Settlements[SI].Centre);
				const double D = Dist(C, Cc);
				if (!bHas || D < BestD)
				{
					bHas = true;
					BestD = D;
					S = &Settlements[SI];
				}
			}
			if (!S)
			{
				return TEXT("border");
			}
		}
		const FVector2D Center = WorldToLocal(S->Centre);
		const double Radius = FMath::Max(80.0, S->RadiusM != 0.0 ? S->RadiusM : 300.0);
		const double D = Dist(C, Center);
		const FString Dist = DistrictAt(C);
		if (Dist == TEXT("downtown") || D <= 0.25 * Radius)
		{
			return TEXT("core");
		}
		if ((Dist == TEXT("civic") || Dist == TEXT("commercial_strip")) && D <= 0.50 * Radius)
		{
			return TEXT("core");
		}
		if (Dist == TEXT("old_town") || Dist == TEXT("residential") || Dist == TEXT("industrial") || Dist == TEXT("harbour")
			|| Dist == TEXT("commercial_strip") || Dist == TEXT("civic") || Dist == TEXT("park") || D <= 0.72 * Radius)
		{
			return TEXT("mid");
		}
		return TEXT("border");
	}

	FString FRollCity::DistrictLegacy(const FVector2D& C) const
	{
		if (bHasMilitaryPad && Inside(C, MilitaryPad))
		{
			return TEXT("military_outpost");
		}
		for (int32 FI : FarmIndex.Near(FBox{C.X - 1.0, C.Y - 1.0, C.X + 1.0, C.Y + 1.0}))
		{
			if (Inside(C, Farms[FI].Polygon))
			{
				return TEXT("farm_belt");
			}
		}
		const FString D = DistrictAt(C);
		if (!D.IsEmpty())
		{
			return WorldToLegacyDistrict(D);
		}
		if (ForestAt(C))
		{
			return TEXT("forest");
		}
		const FString Sid = SettlementAt(C);
		return Sid.IsEmpty() ? FString(TEXT("west_district")) : FString(TEXT("centre"));
	}

	// ------------------------------------------------------------------ placement helpers

	const FSidecar& FRollCity::SidecarOf(const FString& ArchId) const
	{
		const FSidecar* Sc = Library.GetSidecar(ArchId);
		return *Sc;
	}

	const FTemplates& FRollCity::TemplatesFor(const FString& ArchId)
	{
		if (const FTemplates* Found = TemplateCache.Find(ArchId))
		{
			return *Found;
		}
		const FSpec& Sp = Arch(ArchId);
		FTemplates T = BuildTemplates(Sp, SidecarOf(ArchId));
		return TemplateCache.Add(ArchId, MoveTemp(T));
	}

	FString FRollCity::RoleOfArch(const FString& ArchId) const
	{
		if (const FString* Found = RoleOf.Find(ArchId))
		{
			return *Found;
		}
		return FString();
	}

	TArray<FVector2D> ComputeLimitBox(const FSpec& Sp, const FPlacement& Pl, const FString& District, double& OutPadM)
	{
		double MinXl = 0.0, MaxXl = 0.0, MinYl = 0.0, MaxYl = 0.0;
		if (Sp.Footprint.Num() > 0)
		{
			MinXl = MaxXl = Sp.Footprint[0].X;
			MinYl = MaxYl = Sp.Footprint[0].Y;
			for (const FVector2D& P : Sp.Footprint)
			{
				MinXl = FMath::Min(MinXl, P.X);
				MaxXl = FMath::Max(MaxXl, P.X);
				MinYl = FMath::Min(MinYl, P.Y);
				MaxYl = FMath::Max(MaxYl, P.Y);
			}
		}
		double SidePad = 1.35, RearPad = 1.45, FrontPad = 0.45, OverhangPad = 1.35;
		if (District == TEXT("downtown") || District == TEXT("old_town") || District == TEXT("commercial_strip"))
		{
			SidePad = 0.60; RearPad = 0.75; FrontPad = 0.25; OverhangPad = 1.00;
		}
		else if (District == TEXT("residential") || District == TEXT("harbour") || District == TEXT("civic"))
		{
			SidePad = 0.85; RearPad = 1.00; FrontPad = 0.35;
		}
		// side overhangs (fire escape, side door) must not clip the neighbour
		for (int32 E = 0; E < Sp.EdgeClear.Num(); ++E)
		{
			if (!Sp.StreetEdges.Contains(E) && Sp.EdgeClear[E] > SidePad)
			{
				SidePad = FMath::Max(SidePad, OverhangPad);
				break;
			}
		}
		// a blank side meant to touch its neighbour (a terrace), or nearly (a shop in a row), keeps no yard there
		double Left = SidePad, Right = SidePad;
		const TArray<FEdge> Edges = EdgesOf(Sp.Footprint);
		if (Sp.EdgeClear.Num() == Edges.Num())
		{
			double ClearL = 1.0e9, ClearR = 1.0e9;
			for (int32 E = 0; E < Edges.Num(); ++E)
			{
				const double Nx = Outward(Edges[E].A, Edges[E].B).X;
				if (Nx < -0.7) ClearL = FMath::Min(ClearL, Sp.EdgeClear[E]);
				if (Nx > 0.7) ClearR = FMath::Min(ClearR, Sp.EdgeClear[E]);
			}
			if (ClearL <= 0.65) Left = ClearL <= 0.1 ? 0.02 : 0.48;
			if (ClearR <= 0.65) Right = ClearR <= 0.1 ? 0.02 : 0.48;
		}
		OutPadM = FMath::Min(Left, Right);
		TArray<FVector2D> Box;
		Box.Add(LocalXZ(Pl.X, Pl.Y, Pl.Rot, MinXl - Left, MinYl - FrontPad));
		Box.Add(LocalXZ(Pl.X, Pl.Y, Pl.Rot, MaxXl + Right, MinYl - FrontPad));
		Box.Add(LocalXZ(Pl.X, Pl.Y, Pl.Rot, MaxXl + Right, MaxYl + RearPad));
		Box.Add(LocalXZ(Pl.X, Pl.Y, Pl.Rot, MinXl - Left, MaxYl + RearPad));
		return Box;
	}

	bool FRollCity::Geometry(const FString& ArchId, const FPlacement& Pl, int32 RoadIdx, FLot& Out) const
	{
		const FSpec& Sp = Arch(ArchId);
		TArray<FVector2D> Lot;
		for (const FVector2D& P : RectPoints(0.0, 0.0, Sp.LotW, Sp.LotD))
		{
			Lot.Add(LocalXZ(Pl.X, Pl.Y, Pl.Rot, P.X, P.Y));
		}
		TArray<FVector2D> Fp;
		for (const FVector2D& P : Sp.Footprint)
		{
			Fp.Add(LocalXZ(Pl.X, Pl.Y, Pl.Rot, P.X, P.Y));
		}
		FSpec Spc = Sp;
		Spc.PlX = Pl.X;
		Spc.PlY = Pl.Y;
		Spc.PlRot = Pl.Rot;
		FFrFronts Fronts = StreetFronts(Spc, SidecarOf(ArchId).Openings);
		Out = FLot();
		Out.Arch = ArchId;
		Out.Pl = Pl;
		Out.LotPoly = MoveTemp(Lot);
		Out.FpPoly = MoveTemp(Fp);
		Out.LimitBox = ComputeLimitBox(Sp, Pl, Sp.Sector.ToLower(), Out.LimitPadM);
		Out.Fronts = MoveTemp(Fronts);
		Out.RoadIndex = RoadIdx;
		double Cx = 0.0, Cz = 0.0;
		for (const FVector2D& P : Out.LotPoly)
		{
			Cx += P.X;
			Cz += P.Y;
		}
		Out.Centre = FVector2D(Cx / (double)FMath::Max(Out.LotPoly.Num(), 1), Cz / (double)FMath::Max(Out.LotPoly.Num(), 1));
		return true;
	}

	bool FRollCity::Candidate(const FString& ArchId, const FRoad& Road, double T, int32 Side, FLot& Out) const
	{
		const FSpec& Sp = Arch(ArchId);
		const double W = Sp.LotW;
		const double A = Road.A.X, Az = Road.A.Y, Bx = Road.B.X, Bz = Road.B.Y;
		const double L = Dist(Road.A, Road.B);
		const FVector2D U((Bx - A) / L, (Bz - Az) / L);
		const FVector2D M(-U.Y * Side, U.X * Side);
		const FVector2D N(-M.X, -M.Y);
		double Rot = R2(Degrees(std::atan2(N.X, N.Y)));
		if (Rot <= -180.0)
		{
			Rot = R2(Rot + 360.0);
		}
		const double Hw = Road.RoadW / 2.0 + Road.CurbW;
		const double Rr = Radians(Rot);
		const FVector2D Tl(std::cos(Rr), -std::sin(Rr));
		const FVector2D F(A + U.X * T + M.X * Hw, Az + U.Y * T + M.Y * Hw);
		const FVector2D O(F.X - Tl.X * W / 2.0, F.Y - Tl.Y * W / 2.0);
		FPlacement Pl;
		Pl.X = R2(O.X);
		Pl.Y = R2(-O.Y);
		Pl.Rot = Rot;
		return Geometry(ArchId, Pl, Road.Index, Out);
	}

	bool FRollCity::YardFor(const FLot& G, TArray<FVector2D>& Out) const
	{
		const TArray<FVector2D>& Lot = G.LotPoly;
		FVector2D Tl(Lot[1].X - Lot[0].X, Lot[1].Y - Lot[0].Y);
		const double W = std::hypot(Tl.X, Tl.Y);
		if (W < 1e-6)
		{
			return false;
		}
		Tl.X /= W;
		Tl.Y /= W;
		const FVector2D Dv(Lot[3].X - Lot[0].X, Lot[3].Y - Lot[0].Y);
		for (int32 Sgn = 1; Sgn >= -1; Sgn -= 2)
		{
			const double Yw = 26.0;
			const FVector2D Base = Sgn > 0 ? Lot[1] : FVector2D(Lot[0].X - Tl.X * Yw, Lot[0].Y - Tl.Y * Yw);
			TArray<FVector2D> Poly;
			Poly.Add(Base);
			Poly.Add(FVector2D(Base.X + Tl.X * Yw, Base.Y + Tl.Y * Yw));
			Poly.Add(FVector2D(Base.X + Tl.X * Yw + Dv.X, Base.Y + Tl.Y * Yw + Dv.Y));
			Poly.Add(FVector2D(Base.X + Dv.X, Base.Y + Dv.Y));
			Poly = ShrinkPoly(Poly, 0.3);
			if (!AreaFree(Poly))
			{
				continue;
			}
			Out = MoveTemp(Poly);
			return true;
		}
		return false;
	}

	bool FRollCity::AreaFree(const TArray<FVector2D>& Poly, double RoadExtra) const
	{
		const FBox Box = BBoxOf(Poly);
		for (int32 RI : RoadIndex.Near(BBoxOf(Poly, 10.0)))
		{
			const FRoad& R = Roads[RI];
			if (PolySegDist(Poly, R.A, R.B) < R.RoadW / 2.0 + R.CurbW - 0.03 + RoadExtra)
			{
				return false;
			}
		}
		if (HitsWater(Poly, 1.0))
		{
			return false;
		}
		for (int32 WI : BlockIndex.Near(BBoxOf(Poly, 2.0)))
		{
			const FWall& W = Walls[WI];
			if (PolySegDist(Poly, W.A, W.B) < 1.2)
			{
				return false;
			}
		}
		for (int32 PIdx : PlazaIndex.Near(Box))
		{
			if (Overlaps(Poly, Plazas[PIdx].Polygon))
			{
				return false;
			}
		}
		for (int32 LI : LotIndex.Near(BBoxOf(Poly, 1.0)))
		{
			if (Overlaps(Poly, Lots[LI].LotPoly))
			{
				return false;
			}
		}
		if (bHasMilitaryPad && PolyPolyDist(Poly, MilitaryPad) < 1.0)
		{
			return false;
		}
		for (int32 FI : FarmIndex.Near(BBoxOf(Poly, 1.0)))
		{
			if (PolyPolyDist(Poly, Farms[FI].Polygon) <= 0.0)
			{
				return false;
			}
		}
		return true;
	}

	bool FRollCity::DoorClear(const FLot& G, const TArray<int32>& Others) const
	{
		TArray<const TArray<FVector2D>*> Fps;
		Fps.Add(&G.FpPoly);
		for (int32 OI : Others)
		{
			Fps.Add(&Lots[OI].FpPoly);
		}
		bool bAnyFront = false;
		for (const FMACityDoor& D : G.Fronts.Doors)
		{
			if (!D.bFront)
			{
				continue;
			}
			bAnyFront = true;
			const FVector2D P(D.AtM.X, D.AtM.Z);
			const FVector2D N = D.Normal;
			bool bHasReach = false;
			double Reach = 0.0;
			double S = 0.25;
			while (S <= 14.0)
			{
				const FVector2D Q(P.X + N.X * S, P.Y + N.Y * S);
				bool bOk = InCorridor(Q) >= 0;
				if (!bOk)
				{
					for (int32 PIdx : PlazaIndex.Near(FBox{Q.X, Q.Y, Q.X, Q.Y}))
					{
						if (Inside(Q, Plazas[PIdx].Polygon))
						{
							bOk = true;
							break;
						}
					}
				}
				if (bOk)
				{
					bHasReach = true;
					Reach = S;
					break;
				}
				S += 0.25;
			}
			if (!bHasReach)
			{
				return false;
			}
			const FVector2D Q0(P.X + N.X * 0.05, P.Y + N.Y * 0.05);
			const double R1 = FMath::Max(Reach + 0.3, 2.0);
			const FVector2D Q1(P.X + N.X * R1, P.Y + N.Y * R1);
			for (const TArray<FVector2D>* Poly : Fps)
			{
				if (Inside(Q0, *Poly))
				{
					return false;
				}
				for (const FEdge& E : EdgesOf(*Poly))
				{
					if (SegmentsCross(Q0, Q1, E.A, E.B))
					{
						return false;
					}
				}
			}
			for (int32 WI : BlockIndex.Near(BBoxOfTwo(Q0, Q1, 0.5)))
			{
				const FWall& W = Walls[WI];
				if (SegmentDistance(Q0, Q1, W.A, W.B) < 0.3)
				{
					return false;
				}
			}
		}
		return bAnyFront;
	}

	bool FRollCity::Fits(const FLot& G, bool bMilitary, const TArray<FVector2D>* Within, const FString* Zone,
		const TArray<TArray<FVector2D>>* ExtraLots) const
	{
		const TArray<FVector2D>& Lot = G.LotPoly;
		const TArray<FVector2D>& Fp = G.FpPoly;
		const FBox Box = BBoxOf(Lot);
		if (Box.X0 < MinX + 5.0 || Box.Z0 < MinZ + 5.0 || Box.X1 > MaxX - 5.0 || Box.Z1 > MaxZ - 5.0)
		{
			return false;
		}
		if (Zone && ZoneOf(G.Centre) != *Zone)
		{
			return false;
		}
		if (Within)
		{
			for (const FVector2D& P : Lot)
			{
				if (!Inside(P, *Within))
				{
					return false;
				}
			}
		}
		for (int32 RI : RoadIndex.Near(BBoxOf(Lot, 10.0)))
		{
			const FRoad& R = Roads[RI];
			if (PolySegDist(Lot, R.A, R.B) < R.RoadW / 2.0 + R.CurbW - 0.03)
			{
				return false;
			}
		}
		if (HitsWater(Lot, 1.0))
		{
			return false;
		}
		for (int32 WI : BlockIndex.Near(BBoxOf(Lot, 2.0)))
		{
			const FWall& W = Walls[WI];
			if (PolySegDist(Lot, W.A, W.B) < 1.2)
			{
				return false;
			}
		}
		for (int32 PIdx : PlazaIndex.Near(Box))
		{
			if (Overlaps(Lot, Plazas[PIdx].Polygon))
			{
				return false;
			}
		}
		if (bHasMilitaryPad)
		{
			bool bInsidePad = true;
			for (const FVector2D& P : Lot)
			{
				if (!Inside(P, MilitaryPad))
				{
					bInsidePad = false;
					break;
				}
			}
			if (bMilitary != bInsidePad)
			{
				return false;
			}
			if (!bMilitary && PolyPolyDist(Lot, MilitaryPad) < 1.0)
			{
				return false;
			}
		}
		else if (bMilitary)
		{
			return false;
		}
		if (!Within)
		{
			for (int32 FI : FarmIndex.Near(BBoxOf(Lot, 1.0)))
			{
				if (PolyPolyDist(Lot, Farms[FI].Polygon) <= 0.0)
				{
					return false;
				}
			}
		}
		const TArray<int32> Others = LotIndex.Near(BBoxOf(Lot, 4.0));
		for (int32 OI : Others)
		{
			const FLot& O = Lots[OI];
			if (Overlaps(G.LimitBox, O.LimitBox, 0.02) || PolyPolyDist(Fp, O.FpPoly) < 1.0)
			{
				return false;
			}
		}
		if (ExtraLots)
		{
			for (const TArray<FVector2D>& E : *ExtraLots)
			{
				for (int32 OI : Others)
				{
					if (Overlaps(E, Lots[OI].LotPoly))
					{
						return false;
					}
				}
			}
		}
		return DoorClear(G, Others);
	}

	void FRollCity::ProvisionExtra(const FString& Role, const FString& Label, TArray<FString>& OutNeeds) const
	{
		OutNeeds.Reset();
		const TMap<FString, TArray<FString>>& Map = ProvisionNeedsMap();
		if (const TArray<FString>* Found = Map.Find(Role))
		{
			OutNeeds = *Found;
		}
	}

	bool FRollCity::Search(const FString& ArchId, const FVector2D& Target, const TArray<int32>& RoadIdxs,
		const FString& LotId, bool bHasProvision, const FString& ProvRole, const FString& ProvLabel,
		const TArray<FString>& ProvNeeds, bool bMainStreet, bool bMilitary, const TArray<FVector2D>* Within,
		bool bYard, double MaxOff, bool bStrict, const FString* Zone, FString& OutError)
	{
		TArray<int32> Ranked = RoadIdxs;
		Ranked.StableSort([this, &Target](int32 IA, int32 IB)
		{
			return PointSegment(Target, Roads[IA].A, Roads[IA].B) < PointSegment(Target, Roads[IB].A, Roads[IB].B);
		});
		if (Ranked.Num() > 6)
		{
			Ranked.SetNum(6);
		}
		bool bHasBest = false;
		double BestDist = 0.0;
		FLot BestG;
		bool bBestHasYard = false;
		TArray<FVector2D> BestYard;
		for (int32 RI : Ranked)
		{
			const FRoad& R = Roads[RI];
			const FVector2D A = R.A, B = R.B;
			const double L = Dist(A, B);
			if (L < 1e-6)
			{
				continue;
			}
			const FVector2D U((B.X - A.X) / L, (B.Y - A.Y) / L);
			const double T0 = (Target.X - A.X) * U.X + (Target.Y - A.Y) * U.Y;
			const double Cross = U.X * (Target.Y - A.Y) - U.Y * (Target.X - A.X);
			int32 Sides[2];
			int32 SideCount = 2;
			if (Cross >= 0.0)
			{
				Sides[0] = 1;
				Sides[1] = -1;
			}
			else
			{
				Sides[0] = -1;
				Sides[1] = 1;
			}
			if (bStrict)
			{
				SideCount = 1;
			}
			double Off = 0.0;
			bool bHit = false;
			double HitDist = 0.0;
			FLot HitG;
			bool bHitYard = false;
			TArray<FVector2D> HitYard;
			while (Off <= MaxOff && !bHit)
			{
				const double Dts[2] = {Off, -Off};
				const int32 DtCount = Off == 0.0 ? 1 : 2;
				for (int32 Dti = 0; Dti < DtCount; ++Dti)
				{
					const double T = T0 + Dts[Dti];
					if (T < -10.0 || T > L + 10.0)
					{
						continue;
					}
					for (int32 Si = 0; Si < SideCount; ++Si)
					{
						FLot G;
						Candidate(ArchId, R, T, Sides[Si], G);
						G.RoadIndex = RI;
						TArray<FVector2D> YLot;
						bool bHasYLot = false;
						if (bYard)
						{
							if (!YardFor(G, YLot))
							{
								continue;
							}
							bHasYLot = true;
						}
						TArray<TArray<FVector2D>> Extra;
						if (bHasYLot)
						{
							Extra.Add(YLot);
						}
						bool bFit = Fits(G, bMilitary, Within, Zone, bHasYLot ? &Extra : nullptr);
						if (bFit)
						{
							bHit = true;
							HitDist = Dist(G.Centre, Target);
							HitG = MoveTemp(G);
							bHitYard = bHasYLot;
							HitYard = MoveTemp(YLot);
							break;
						}
					}
					if (bHit)
					{
						break;
					}
				}
				Off += 2.0;
			}
			if (bHit && (!bHasBest || HitDist < BestDist))
			{
				bHasBest = true;
				BestDist = HitDist;
				BestG = MoveTemp(HitG);
				bBestHasYard = bHitYard;
				BestYard = MoveTemp(HitYard);
			}
		}
		if (!bHasBest)
		{
			OutError = FString::Printf(TEXT("city %d: no room for %s near (%g, %g)"), Seed, *LotId, Target.X, Target.Y);
			return false;
		}
		BestG.Id = LotId;
		BestG.bMainStreet = bMainStreet;
		BestG.bHasProvision = bHasProvision;
		if (bHasProvision)
		{
			BestG.ProvisionRole = ProvRole;
			BestG.ProvisionLabel = ProvLabel;
			BestG.ProvisionNeeds = ProvNeeds;
		}
		BestG.Settlement = FString();
		const int32 LI = Lots.Num();
		Lots.Add(BestG);
		LotIndex.Add(LI, BBoxOf(Lots[LI].LotPoly));
		if (bYard && bBestHasYard)
		{
			AddPlaza(FString::Printf(TEXT("yard_%s"), *LotId), TEXT("school_yard"), BestYard, true, PavementY);
		}
		return true;
	}

	void FRollCity::PlaceLot(const FLot& G, const FString& Id, bool bMainStreet, bool bHasProvision,
		const FString& ProvRole, const FString& ProvLabel, const TArray<FString>& ProvNeeds, const FString& Settlement)
	{
		FLot Copy = G;
		Copy.Id = Id;
		Copy.bMainStreet = bMainStreet;
		Copy.bHasProvision = bHasProvision;
		Copy.ProvisionRole = ProvRole;
		Copy.ProvisionLabel = ProvLabel;
		Copy.ProvisionNeeds = ProvNeeds;
		Copy.Settlement = Settlement;
		const int32 LI = Lots.Num();
		Lots.Add(MoveTemp(Copy));
		LotIndex.Add(LI, BBoxOf(Lots[LI].LotPoly));
	}

	// ------------------------------------------------------------------ military compound / town square

	void FRollCity::BuildMilitary()
	{
		const FMAWorldPoiOut* FoundPoi = nullptr;
		for (const FMAWorldPoiOut& P : World.Pois)
		{
			if (P.Type == TEXT("military_outpost"))
			{
				const FVector2D L = WorldToLocal(P.At);
				if (MinX + 60.0 < L.X && L.X < MaxX - 60.0 && MinZ + 60.0 < L.Y && L.Y < MaxZ - 60.0)
				{
					FoundPoi = &P;
					break;
				}
			}
		}
		if (!FoundPoi)
		{
			return;
		}
		const FVector2D T = WorldToLocal(FoundPoi->At);
		const double Hw = 47.5, Hd = 40.0;
		const int32 Offsets[15][2] = {{0, 0}, {12, 0}, {-12, 0}, {0, 12}, {0, -12}, {24, 0}, {-24, 0}, {0, 24}, {0, -24},
			{20, 20}, {-20, 20}, {20, -20}, {-20, -20}, {40, 0}, {0, 40}};
		bool bFound = false;
		double BestCx = 0.0, BestCz = 0.0;
		TArray<FVector2D> BestPad;
		for (const auto& Off : Offsets)
		{
			const double Cx = T.X + Off[0];
			const double Cz = T.Y + Off[1];
			TArray<FVector2D> Pad;
			Pad.Add(FVector2D(Cx - Hw, Cz - Hd));
			Pad.Add(FVector2D(Cx + Hw, Cz - Hd));
			Pad.Add(FVector2D(Cx + Hw, Cz + Hd));
			Pad.Add(FVector2D(Cx - Hw, Cz + Hd));
			if (Pad[0].X < MinX + 8.0 || Pad[1].X > MaxX - 8.0 || Pad[1].Y < MinZ + 8.0 || Pad[2].Y > MaxZ - 8.0)
			{
				continue;
			}
			if (HitsWater(Pad, 3.0))
			{
				continue;
			}
			bool bWetCell = false;
			for (int32 X = (int32)(Cx - Hw - 2.0); X < (int32)(Cx + Hw + 2.0); X += 10)
			{
				for (int32 Z = (int32)(Cz - Hd - 2.0); Z < (int32)(Cz + Hd + 2.0); Z += 10)
				{
					if (IsWaterPoint(FVector2D((double)X, (double)Z)))
					{
						bWetCell = true;
						break;
					}
				}
				if (bWetCell)
				{
					break;
				}
			}
			if (bWetCell)
			{
				continue;
			}
			bool bBad = false;
			for (int32 FI : FarmIndex.Near(BBoxOf(Pad, 3.0)))
			{
				if (PolyPolyDist(Pad, Farms[FI].Polygon) < 1.5)
				{
					bBad = true;
					break;
				}
			}
			if (bBad) continue;
			for (int32 RI : RoadIndex.Near(BBoxOf(Pad, 6.0)))
			{
				const FRoad& R = Roads[RI];
				if (PolySegDist(Pad, R.A, R.B) < R.RoadW / 2.0 + R.CurbW + 2.0)
				{
					bBad = true;
					break;
				}
			}
			if (bBad) continue;
			for (int32 PIdx : PlazaIndex.Near(BBoxOf(Pad, 2.0)))
			{
				if (Overlaps(Pad, Plazas[PIdx].Polygon))
				{
					bBad = true;
					break;
				}
			}
			if (bBad) continue;
			bFound = true;
			BestCx = Cx;
			BestCz = Cz;
			BestPad = MoveTemp(Pad);
			break;
		}
		if (!bFound)
		{
			Gaps.Add(TEXT("military outpost POI present but no free 95x80 m compound site in the crop"));
			return;
		}
		const double Cx = BestCx, Cz = BestCz;
		MilitaryPad = BestPad;
		bHasMilitaryPad = true;
		AddPlaza(TEXT("military_pad"), TEXT("military_pad"), MilitaryPad, false, PavementY);
		const double X0 = Cx - Hw, X1 = Cx + Hw, Z0 = Cz - Hd, Z1 = Cz + Hd;
		struct FSideDef { FString Name; FVector2D P; FVector2D Fac; };
		TArray<FSideDef> SidesDef;
		SidesDef.Add({TEXT("west"), FVector2D(X0, Cz), FVector2D(-1.0, 0.0)});
		SidesDef.Add({TEXT("east"), FVector2D(X1, Cz), FVector2D(1.0, 0.0)});
		SidesDef.Add({TEXT("north"), FVector2D(Cx, Z0), FVector2D(0.0, -1.0)});
		SidesDef.Add({TEXT("south"), FVector2D(Cx, Z1), FVector2D(0.0, 1.0)});
		bool bHasSide = false;
		double BestSideD = 0.0;
		FString GateSide;
		FVector2D GatePos(0.0, 0.0), GateFac(1.0, 0.0);
		for (const FSideDef& Sd : SidesDef)
		{
			const TArray<int32> Near = RoadIndex.Near(BBoxOfPoint(Sd.P, 400.0));
			if (Near.Num() == 0)
			{
				continue;
			}
			double D = 1e9;
			for (int32 RI : Near)
			{
				D = FMath::Min(D, PointSegment(Sd.P, Roads[RI].A, Roads[RI].B));
			}
			if (Sd.Name != TEXT("west"))
			{
				D += 15.0;
			}
			if (!bHasSide || D < BestSideD)
			{
				bHasSide = true;
				BestSideD = D;
				GateSide = Sd.Name;
				GatePos = Sd.P;
				GateFac = Sd.Fac;
			}
		}
		if (!bHasSide)
		{
			Gaps.Add(TEXT("military compound has no nearby road to join"));
			return;
		}
		const double Gx = GatePos.X, Gz = GatePos.Y;
		const double Fx = GateFac.X, Fz = GateFac.Y;
		const double GHalf = 6.0;
		TArray<TPair<FVector2D, FVector2D>> Segs;
		if (GateSide == TEXT("west"))
		{
			Segs.Add({FVector2D(X0, Z0), FVector2D(X1, Z0)});
			Segs.Add({FVector2D(X1, Z0), FVector2D(X1, Z1)});
			Segs.Add({FVector2D(X1, Z1), FVector2D(X0, Z1)});
			Segs.Add({FVector2D(X0, Z1), FVector2D(X0, Cz + GHalf)});
			Segs.Add({FVector2D(X0, Cz - GHalf), FVector2D(X0, Z0)});
		}
		else if (GateSide == TEXT("east"))
		{
			Segs.Add({FVector2D(X0, Z0), FVector2D(X1, Z0)});
			Segs.Add({FVector2D(X1, Z0), FVector2D(X1, Cz - GHalf)});
			Segs.Add({FVector2D(X1, Cz + GHalf), FVector2D(X1, Z1)});
			Segs.Add({FVector2D(X1, Z1), FVector2D(X0, Z1)});
			Segs.Add({FVector2D(X0, Z1), FVector2D(X0, Z0)});
		}
		else if (GateSide == TEXT("north"))
		{
			Segs.Add({FVector2D(X0, Z0), FVector2D(Cx - GHalf, Z0)});
			Segs.Add({FVector2D(Cx + GHalf, Z0), FVector2D(X1, Z0)});
			Segs.Add({FVector2D(X1, Z0), FVector2D(X1, Z1)});
			Segs.Add({FVector2D(X1, Z1), FVector2D(X0, Z1)});
			Segs.Add({FVector2D(X0, Z1), FVector2D(X0, Z0)});
		}
		else
		{
			Segs.Add({FVector2D(X0, Z0), FVector2D(X1, Z0)});
			Segs.Add({FVector2D(X1, Z0), FVector2D(X1, Z1)});
			Segs.Add({FVector2D(X1, Z1), FVector2D(Cx + GHalf, Z1)});
			Segs.Add({FVector2D(Cx - GHalf, Z1), FVector2D(X0, Z1)});
			Segs.Add({FVector2D(X0, Z1), FVector2D(X0, Z0)});
		}
		for (int32 K = 0; K < Segs.Num(); ++K)
		{
			const FVector2D A = Segs[K].Key, B = Segs[K].Value;
			FWall W;
			W.Id = FString::Printf(TEXT("mw_%d"), K);
			W.A = FVector2D(R2(A.X), R2(A.Y));
			W.B = FVector2D(R2(B.X), R2(B.Y));
			W.H = 3.2;
			W.T = 0.4;
			const int32 WI = Walls.Num();
			Walls.Add(W);
			BlockIndex.Add(WI, BBoxOfTwo(A, B, 0.2));
		}
		Gate.At = FVector2D(R2(Gx), R2(Gz));
		Gate.W = 12.0;
		Gate.Facing = FVector2D(R2(Fx), R2(Fz));
		TArray<int32> Near = RoadIndex.Near(BBoxOfPoint(FVector2D(Gx, Gz), 500.0));
		Near.StableSort([this, Gx, Gz](int32 IA, int32 IB)
		{
			return PointSegment(FVector2D(Gx, Gz), Roads[IA].A, Roads[IA].B) < PointSegment(FVector2D(Gx, Gz), Roads[IB].A, Roads[IB].B);
		});
		if (Near.Num() > 0)
		{
			const FRoad& R = Roads[Near[0]];
			const FVector2D A = R.A, B = R.B;
			const double Ux = B.X - A.X, Uz = B.Y - A.Y;
			const double L2 = Ux * Ux + Uz * Uz != 0.0 ? Ux * Ux + Uz * Uz : 1.0;
			const double ProjT = FMath::Clamp(((Gx - A.X) * Ux + (Gz - A.Y) * Uz) / L2, 0.0, 1.0);
			const FVector2D Q(A.X + Ux * ProjT, A.Y + Uz * ProjT);
			const FVector2D OutPt(Gx + Fx * 8.0, Gz + Fz * 8.0);
			AddRoad(TEXT("Military Access"), 5, Q, OutPt, false, 0.0, TEXT("asphalt"), false, false, FString(), FString(),
				Settlements[TargetIdx].Id, FString(), true, false);
			const FVector2D Inward(-Fx, -Fz);
			const FVector2D P0(Gx + Fx * 3.0, Gz + Fz * 3.0);
			FVector2D P1;
			if (GateSide == TEXT("west") || GateSide == TEXT("east"))
			{
				P1 = FVector2D(Cx - Inward.X * (Hw - 14.0), Cz);
			}
			else
			{
				P1 = FVector2D(Cx, Cz - Inward.Y * (Hd - 14.0));
			}
			AddRoad(TEXT("Military Parade"), 5, P0, P1, false, 0.0, TEXT("asphalt"), false, false, FString(), FString(),
				Settlements[TargetIdx].Id, FString(), false, true);
			MilitaryCandidates.Reset();
			MilitaryCandidates.Add(FVector2D(Cx - 17.0, Cz - 22.0));
			MilitaryCandidates.Add(FVector2D(Cx + 27.0, Cz - 22.0));
			MilitaryCandidates.Add(FVector2D(Cx - 20.0, Cz + 20.0));
			MilitaryCandidates.Add(FVector2D(Cx + 23.0, Cz + 20.0));
		}
	}

	void FRollCity::BuildSquare()
	{
		const FVector2D Center = WorldToLocal(Settlements[TargetIdx].Centre);
		struct FCand { double Half; double Radius; double Manhattan; FVector2D P; TArray<FVector2D> Poly; };
		TArray<FCand> Cands;
		const double Halves[3] = {12.0, 9.0, 7.0};
		const double Radii[7] = {0.0, 25.0, 45.0, 65.0, 85.0, 120.0, 160.0};
		for (double Half : Halves)
		{
			for (double Radius : Radii)
			{
				const double Offs[8][2] = {{Radius, 0.0}, {-Radius, 0.0}, {0.0, Radius}, {0.0, -Radius},
					{Radius * 0.71, Radius * 0.71}, {-Radius * 0.71, Radius * 0.71},
					{Radius * 0.71, -Radius * 0.71}, {-Radius * 0.71, -Radius * 0.71}};
				for (const auto& Off : Offs)
				{
					const double Dx = Off[0], Dz = Off[1];
					const FVector2D P(Center.X + Dx, Center.Y + Dz);
					if (bHasMilitaryPad && Inside(P, MilitaryPad))
					{
						continue;
					}
					if (IsWaterPoint(P) || !InUrbanCell(P))
					{
						continue;
					}
					TArray<FVector2D> Poly;
					Poly.Add(FVector2D(P.X - Half, P.Y - Half));
					Poly.Add(FVector2D(P.X + Half, P.Y - Half));
					Poly.Add(FVector2D(P.X + Half, P.Y + Half));
					Poly.Add(FVector2D(P.X - Half, P.Y + Half));
					if (AreaFree(Poly))
					{
						FCand Cand;
						Cand.Half = Half;
						Cand.Radius = Radius;
						Cand.Manhattan = std::abs(Dx) + std::abs(Dz);
						Cand.P = P;
						Cand.Poly = MoveTemp(Poly);
						Cands.Add(MoveTemp(Cand));
					}
				}
			}
		}
		if (Cands.Num() > 0)
		{
			Cands.StableSort([](const FCand& A, const FCand& B)
			{
				if (A.Half != B.Half) return A.Half > B.Half;
				if (A.Radius != B.Radius) return A.Radius < B.Radius;
				if (A.Manhattan != B.Manhattan) return A.Manhattan < B.Manhattan;
				if (A.P.X != B.P.X) return A.P.X < B.P.X;
				return A.P.Y < B.P.Y;
			});
			AddPlaza(TEXT("town_square"), TEXT("greensward"), Cands[0].Poly, true, PavementY);
		}
		else
		{
			Gaps.Add(TEXT("town square: no free site found near the settlement centre"));
		}
	}
}
