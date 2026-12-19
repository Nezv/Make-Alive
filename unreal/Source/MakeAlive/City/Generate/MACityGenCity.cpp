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
		}
		return L;
	}

	const TArray<double>& TreeWeightFringe()
	{
		static TArray<double> W = {1.0, 1.0, 1.0, 3.0, 3.0, 2.0};
		return W;
	}

	const TArray<double>& TreeWeightInner()
	{
		static TArray<double> W = {3.0, 3.0, 3.0, 0.6, 0.6, 1.0};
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
		while (C1 - C0 + 1 < 24)
		{
			if (C0 > 0) --C0;
			if (C1 < Cols - 1) ++C1;
		}
		while (R1 - R0 + 1 < 24)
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
	// P326 v3: ONE agricultural valley. The farms sit in a ~116 deg wedge round the town (the rest stays wild),
	// served by a branching rural road tree (spine -> branch lanes -> forks) with contiguous, road-hugging,
	// edge-tessellated trapezoid plots on both sides of every road. Runs AFTER BuildStreets/PromoteMainStreet.

	void FRollCity::BuildFarms()
	{
		struct FFarmRoadPoly
		{
			TArray<FVector2D> Pts;
			double W = 0.0;
			int32 Class = 0; // 0 spine, 1 secondary branch, 2 tertiary fork
			double Len = 0.0;
		};

		Farms.Reset();
		FarmSteads.Reset();
		FarmIndex.Reset(40.0);
		if (TargetIdx < 0 || TargetIdx >= Settlements.Num())
		{
			return;
		}
		FMAPyRandom RngF(FString::Printf(TEXT("farmreg:%d"), Seed));
		const FString Settle = Settlements[TargetIdx].Id;
		const FString RegionId = TEXT("valley");
		const int32 MaxPlots = 260;

		auto InsetBox = [](const FBox& B, double D) -> FBox { return FBox{B.X0 + D, B.Z0 + D, B.X1 - D, B.Z1 - D}; };
		const FBox Box18 = InsetBox(GroundBounds, 18.0);
		const FBox Box50 = InsetBox(GroundBounds, 50.0);
		const FBox Box60 = InsetBox(GroundBounds, 60.0);
		auto InBox = [](const FBox& B, const FVector2D& P) -> bool { return P.X >= B.X0 && P.X <= B.X1 && P.Y >= B.Z0 && P.Y <= B.Z1; };
		auto Heading2D = [](double Deg) -> FVector2D { const double R = Radians(Deg); return FVector2D(std::cos(R), std::sin(R)); };
		auto AngDiff = [](double A, double B) -> double
		{
			double D = std::fmod(A - B, 360.0);
			if (D < 0.0) D += 360.0;
			return D > 180.0 ? 360.0 - D : D;
		};
		auto Land = [&](const FVector2D& P) -> bool { return WaterCharAt(P) == TEXT("."); };
		auto IsUrbanRoad = [](const FRoad& R) -> bool { return R.Street >= 0 && !R.bFarmTrack; };
		auto HeightAt = [&](int32 C, int32 R, double& Out) -> bool
		{
			if (R < 0 || R >= World.HeightRows.Num()) return false;
			const TArray<int32>& Row = World.HeightRows[R];
			if (C < 0 || C >= Row.Num()) return false;
			Out = (double)Row[C];
			return true;
		};
		auto SlopeAt = [&](const FVector2D& P) -> double
		{
			int32 C = 0, R = 0;
			CellOfLocal(P, C, R);
			double H0 = 0.0;
			if (!HeightAt(C, R, H0)) return 0.0;
			const int32 Dc[4] = {1, -1, 0, 0};
			const int32 Dr[4] = {0, 0, 1, -1};
			double Worst = 0.0;
			for (int32 K = 0; K < 4; ++K)
			{
				double H1 = 0.0;
				if (HeightAt(C + Dc[K], R + Dr[K], H1)) Worst = FMath::Max(Worst, std::abs(H1 - H0) / (double)CellM);
			}
			return Worst;
		};

		// ---- stage 1: the town's reach and the best wedge for the valley
		const FVector2D TownC = Heart();
		double TownR = 300.0;
		{
			TArray<double> Ds;
			for (const FRoad& R : Roads)
			{
				if (!IsUrbanRoad(R) || R.bBridge) continue;
				if (!InUrbanCell((R.A + R.B) * 0.5)) continue;
				Ds.Add(Dist(R.A, TownC));
				Ds.Add(Dist(R.B, TownC));
			}
			if (Ds.Num() > 0)
			{
				Ds.Sort();
				TownR = Ds[(int32)std::floor(0.85 * (double)(Ds.Num() - 1))];
			}
			TownR = ClampD(TownR, 180.0, 550.0);
		}

		int32 ExitCount[12] = {};
		for (const FRoad& R : Roads)
		{
			if (!IsUrbanRoad(R) || R.bBridge || R.Tier > 3) continue;
			const FVector2D M = (R.A + R.B) * 0.5;
			if (Dist(M, TownC) < TownR * 0.7) continue;
			const double Ang = Degrees(std::atan2(M.Y - TownC.Y, M.X - TownC.X));
			for (int32 K = 0; K < 12; ++K)
			{
				if (AngDiff(Ang, K * 30.0) <= 58.0) ++ExitCount[K];
			}
		}
		int32 BestWedge = 0;
		double BestScore = -1e30;
		for (int32 K = 0; K < 12; ++K)
		{
			double Score = (double)FMath::Min(ExitCount[K], 4) * 6.0;
			for (int32 Ri = 0; Ri < 11; ++Ri)
			{
				const double Rad = TownR + 20.0 + Ri * 60.0;
				for (int32 Ai = -4; Ai <= 4; ++Ai)
				{
					const FVector2D P = TownC + Heading2D(K * 30.0 + Ai * 14.5) * Rad;
					if (!InBox(Box60, P)) { Score -= 0.3; continue; }
					if (!Land(P)) { Score -= 1.0; continue; }
					if (InUrbanCell(P)) { Score -= 0.2; continue; }
					const double Slope = SlopeAt(P);
					if (Slope > 0.15) { Score -= 0.6; continue; }
					Score += (ForestAt(P) ? 0.3 : 1.0) - Slope * 3.0;
				}
			}
			if (Score > BestScore)
			{
				BestScore = Score;
				BestWedge = K;
			}
		}
		const double BestAngle = BestWedge * 30.0 + RngF.Uniform(-8.0, 8.0);
		const double LogAngle = std::fmod(std::fmod(BestAngle, 360.0) + 360.0, 360.0);

		// ---- stage 2: the branching rural road tree
		TArray<FFarmRoadPoly> FarmRoads;
		auto PolyLength = [](const TArray<FVector2D>& P) -> double
		{
			double L = 0.0;
			for (int32 I = 0; I + 1 < P.Num(); ++I) L += Dist(P[I], P[I + 1]);
			return L;
		};
		auto PointAlong = [](const TArray<FVector2D>& P, double S, FVector2D& OutP, FVector2D& OutT)
		{
			double Acc = 0.0;
			for (int32 I = 0; I + 1 < P.Num(); ++I)
			{
				const double L = Dist(P[I], P[I + 1]);
				if (L < 1e-6) continue;
				if (S <= Acc + L || I + 2 >= P.Num())
				{
					const double T = ClampD((S - Acc) / L, 0.0, 1.0);
					OutP = P[I] + (P[I + 1] - P[I]) * T;
					OutT = (P[I + 1] - P[I]) / L;
					return;
				}
				Acc += L;
			}
		};

		auto TraceCountryRoad = [&](const FVector2D& Start, double InitAngle, double MaxLenM, double CurvAmp, double WidthM,
			const FString& Kind, const FString& Name, TArray<FVector2D>& OutPts) -> double
		{
			(void)WidthM; (void)Kind; (void)Name;
			OutPts.Reset();
			OutPts.Add(Start);
			const double Phase = RngF.Uniform(0.0, 2.0 * Pi);
			const double Freq = RngF.Uniform(0.0045, 0.0085);
			const double Sin0 = std::sin(Phase);
			FVector2D Cur = Start;
			double S = 0.0;
			while (S + 28.0 <= MaxLenM + 0.01)
			{
				const double Heading = InitAngle + CurvAmp * (std::sin((S + 14.0) * Freq + Phase) - Sin0);
				const FVector2D Next = Cur + Heading2D(Heading) * 28.0;
				if (!InBox(Box50, Next) || !Land(Next) || !Land((Cur + Next) * 0.5)) break;
				if (S + 28.0 > 40.0)
				{
					bool bStop = false;
					for (int32 RI : RoadIndex.Near(BBoxOfPoint(Next, 50.0)))
					{
						const FRoad& R = Roads[RI];
						const double D = PointSegment(Next, R.A, R.B);
						if ((IsUrbanRoad(R) && D < 45.0) || (R.bFarmTrack && D < 18.0)) { bStop = true; break; }
					}
					if (bStop) break;
				}
				Cur = Next;
				OutPts.Add(Cur);
				S += 28.0;
			}
			return S;
		};

		auto CommitRoad = [&](const TArray<FVector2D>& Pts, double W, const FString& Kind, const FString& Name, int32 Class)
		{
			FFarmRoadPoly Rp;
			Rp.Pts = Pts;
			Rp.W = W;
			Rp.Class = Class;
			Rp.Len = PolyLength(Pts);
			for (int32 I = 0; I + 1 < Pts.Num(); ++I)
			{
				const int32 Idx = AddRoad(Name, 3, Pts[I], Pts[I + 1], true, 0.0, Kind, true, false, FString(), FString(),
					Settle, FString(), false, false);
				if (Idx >= 0)
				{
					Roads[Idx].RoadW = W;
					Roads[Idx].CurbW = 0.0;
				}
			}
			FarmRoads.Add(MoveTemp(Rp));
		};

		// the root: a Tier 1-3 asphalt street near the town rim, facing the wedge
		FVector2D RootPt = TownC + Heading2D(BestAngle) * TownR;
		{
			double BestRoot = 1e30;
			for (const FRoad& R : Roads)
			{
				if (!IsUrbanRoad(R) || R.bBridge || R.Tier > 3 || R.Kind != TEXT("asphalt")) continue;
				for (int32 K = 0; K <= 4; ++K)
				{
					const FVector2D P = R.A + (R.B - R.A) * (K / 4.0);
					const double D = Dist(P, TownC);
					if (D < TownR * 0.5) continue;
					const double AD = AngDiff(Degrees(std::atan2(P.Y - TownC.Y, P.X - TownC.X)), BestAngle);
					if (AD > 70.0 || !InBox(Box60, P) || !Land(P)) continue;
					const double Sc = AD + 0.08 * std::abs(D - TownR);
					if (Sc < BestRoot)
					{
						BestRoot = Sc;
						RootPt = P;
					}
				}
			}
		}

		// 1 primary spine (several tries at bent angles; keep the first long one, else the longest)
		{
			const double Offs[7] = {0.0, 14.0, -14.0, 28.0, -28.0, 42.0, -42.0};
			TArray<FVector2D> SpinePts;
			double SpineLen = -1.0;
			for (double Off : Offs)
			{
				TArray<FVector2D> Tmp;
				const double L = TraceCountryRoad(RootPt, BestAngle + Off, 900.0, 18.0, 6.0, TEXT("asphalt"), TEXT("Farm Road"), Tmp);
				if (L > SpineLen)
				{
					SpineLen = L;
					SpinePts = Tmp;
				}
				if (L >= 420.0) break;
			}
			if (SpineLen >= 80.0)
			{
				CommitRoad(SpinePts, 6.0, TEXT("asphalt"), TEXT("Farm Road"), 0);
			}
		}
		if (FarmRoads.Num() == 0)
		{
			Gaps.Add(TEXT("farm valley: no room for a rural road spine; no farms"));
			Notes.Add(FString::Printf(TEXT("farm valley: angle %.0f deg, no rural road fits"), LogAngle));
			UE_LOG(LogTemp, Display, TEXT("CITYGEN farms: angle=%.0f deg roads=%d plots=%d"), LogAngle, 0, 0);
			return;
		}

		// 3-5 secondary branch lanes forking off the spine, alternating left and right
		{
			const int32 NB = (int32)RngF.RandInt(3, 5);
			const double Fr3[3] = {0.25, 0.55, 0.82};
			const double Fr4[4] = {0.22, 0.44, 0.64, 0.82};
			const double Fr5[5] = {0.16, 0.34, 0.52, 0.70, 0.88};
			const double* Fracs = NB == 3 ? Fr3 : (NB == 4 ? Fr4 : Fr5);
			double Side = RngF.Random() < 0.5 ? 1.0 : -1.0;
			const TArray<FVector2D> SpinePts = FarmRoads[0].Pts;
			const double SpineLen = FarmRoads[0].Len;
			for (int32 K = 0; K < NB; ++K)
			{
				FVector2D Fork, Tan;
				PointAlong(SpinePts, Fracs[K] * SpineLen, Fork, Tan);
				const double TH = Degrees(std::atan2(Tan.Y, Tan.X));
				const double Spread = RngF.Uniform(60.0, 82.0);
				TArray<FVector2D> Best;
				double BestL = -1.0;
				for (int32 Try = 0; Try < 2; ++Try)
				{
					TArray<FVector2D> Tmp;
					const double L = TraceCountryRoad(Fork, TH + (Try == 0 ? Side : -Side) * Spread, 450.0, 22.0, 4.8,
						TEXT("dirt"), TEXT("Farm Lane"), Tmp);
					if (L > BestL)
					{
						BestL = L;
						Best = Tmp;
					}
					if (L >= 80.0) break;
				}
				if (BestL >= 80.0)
				{
					CommitRoad(Best, 4.8, TEXT("dirt"), TEXT("Farm Lane"), 1);
				}
				Side = -Side;
			}
		}

		// 1-3 tertiary forks off the longest branches, inside the wedge
		{
			TArray<int32> Sec;
			for (int32 I = 0; I < FarmRoads.Num(); ++I)
			{
				if (FarmRoads[I].Class == 1) Sec.Add(I);
			}
			Sec.StableSort([&FarmRoads](int32 A, int32 B) { return FarmRoads[A].Len > FarmRoads[B].Len; });
			const int32 NT = (int32)RngF.RandInt(1, 3);
			double Side = RngF.Random() < 0.5 ? 1.0 : -1.0;
			for (int32 K = 0; K < NT && Sec.Num() > 0; ++K)
			{
				const TArray<FVector2D> ParentPts = FarmRoads[Sec[K % Sec.Num()]].Pts;
				const double ParentLen = FarmRoads[Sec[K % Sec.Num()]].Len;
				FVector2D Fork, Tan;
				PointAlong(ParentPts, RngF.Uniform(0.45, 0.75) * ParentLen, Fork, Tan);
				if (AngDiff(Degrees(std::atan2(Fork.Y - TownC.Y, Fork.X - TownC.X)), BestAngle) > 58.0)
				{
					Side = -Side;
					continue;
				}
				const double TH = Degrees(std::atan2(Tan.Y, Tan.X));
				TArray<FVector2D> Tmp;
				const double L = TraceCountryRoad(Fork, TH + Side * RngF.Uniform(50.0, 75.0), 260.0, 16.0, 4.4,
					TEXT("dirt"), TEXT("Farm Track"), Tmp);
				if (L >= 70.0)
				{
					CommitRoad(Tmp, 4.4, TEXT("dirt"), TEXT("Farm Track"), 2);
				}
				Side = -Side;
			}
		}

		// ---- stage 3: tessellated road-hugging field plots
		int32 Fid = 0;
		auto ClipHalf = [](const TArray<FVector2D>& In, const FVector2D& O, const FVector2D& Nn) -> TArray<FVector2D>
		{
			TArray<FVector2D> Out;
			const int32 Cnt = In.Num();
			for (int32 I = 0; I < Cnt; ++I)
			{
				const FVector2D& Cu = In[I];
				const FVector2D& Pr = In[(I + Cnt - 1) % Cnt];
				const double Dc = FVector2D::DotProduct(Cu - O, Nn);
				const double Dp = FVector2D::DotProduct(Pr - O, Nn);
				if (Dc >= 0.0)
				{
					if (Dp < 0.0) Out.Add(Pr + (Cu - Pr) * (Dp / (Dp - Dc)));
					Out.Add(Cu);
				}
				else if (Dp >= 0.0)
				{
					Out.Add(Pr + (Cu - Pr) * (Dp / (Dp - Dc)));
				}
			}
			return Out;
		};
		auto AddFarmRec = [&](const TArray<FVector2D>& P, const FVector2D& FrontDir, bool bCrop) -> int32
		{
			FFarm Rec;
			Rec.Id = FString::Printf(TEXT("farm_%02d"), ++Fid);
			Rec.Region = RegionId;
			for (const FVector2D& V : P) Rec.Polygon.Add(FVector2D(R2(V.X), R2(V.Y)));
			Rec.Kind = bCrop ? FString(TEXT("crop")) : FString(TEXT("pasture"));
			Rec.Y = FarmY;
			double Angle = Degrees(std::atan2(FrontDir.Y, FrontDir.X));
			if (RngF.Random() < 0.38) Angle += 90.0;
			Angle = std::fmod(Angle, 180.0);
			if (Angle < 0.0) Angle += 180.0;
			if (Angle > 90.0) Angle -= 180.0;
			Rec.RowAngle = R2(Angle);
			const int32 Idx = Farms.Num();
			Farms.Add(Rec);
			FarmIndex.Add(Idx, BBoxOf(Rec.Polygon));
			return Idx;
		};

		// returns the number of plots added (0 = rejected); OutFirst = index of the first one
		auto TryAddPlot = [&](const TArray<FVector2D>& RawPoly, const FVector2D& FrontDir, bool bCrop, int32* OutFirst) -> int32
		{
			TArray<FVector2D> Clipped = ClipPoly(RawPoly, Box18);
			if (Clipped.Num() < 3 || PolyAreaAbs(Clipped) < 450.0) return 0;
			if (HitsWater(Clipped, 1.0)) return 0;
			const FBox Fb = BBoxOf(Clipped);
			FVector2D Cen = FVector2D::ZeroVector;
			for (const FVector2D& V : Clipped) Cen += V / (double)Clipped.Num();
			if (InUrbanCell(Cen)) return 0;
			for (const FVector2D& V : Clipped)
			{
				if (InUrbanCell(V)) return 0;
			}
			for (double X = Fb.X0 + 6.0; X < Fb.X1; X += 14.0)
			{
				for (double Z = Fb.Z0 + 6.0; Z < Fb.Z1; Z += 14.0)
				{
					const FVector2D Sp(X, Z);
					if (Inside(Sp, Clipped) && !Land(Sp)) return 0;
				}
			}
			for (int32 RI : RoadIndex.Near(BBoxOf(Clipped, 16.0)))
			{
				const FRoad& R = Roads[RI];
				const double Lim = R.RoadW * 0.5 + (R.bFarmTrack ? 0.0 : R.CurbW) + 1.2;
				if (PolySegDist(Clipped, R.A, R.B) < Lim) return 0;
			}
			for (const FPlaza& Pl : Plazas)
			{
				if (PolyPolyDist(Clipped, Pl.Polygon) < 1.0) return 0;
			}
			if (bHasMilitaryPad && PolyPolyDist(Clipped, MilitaryPad) < 2.0) return 0;
			for (int32 LI : LotIndex.Near(BBoxOf(Clipped, 2.0)))
			{
				if (Overlaps(Clipped, Lots[LI].LotPoly, 0.3)) return 0;
			}
			// crisp ~2.8 m shared fence lanes
			const TArray<FVector2D> Poly = InsetPoly(Clipped, 1.4);
			if (Poly.Num() < 3 || AreaSigned(Poly) * AreaSigned(Clipped) <= 0.0 || PolyAreaAbs(Poly) < 350.0) return 0;
			for (int32 FI : FarmIndex.Near(BBoxOf(Poly, 1.0)))
			{
				if (Overlaps(Poly, Farms[FI].Polygon, 0.3)) return 0;
			}
			TArray<TArray<FVector2D>> Parts;
			if (PolyAreaAbs(Poly) > 6800.0)
			{
				FVector2D Fd = FrontDir.GetSafeNormal();
				if (Fd.IsNearlyZero()) Fd = FVector2D(1.0, 0.0);
				const FVector2D Nd(-Fd.Y, Fd.X);
				double MinF = 1e30, MaxF = -1e30, MinN = 1e30, MaxN = -1e30;
				for (const FVector2D& V : Poly)
				{
					const double Df = FVector2D::DotProduct(V, Fd);
					const double Dn = FVector2D::DotProduct(V, Nd);
					MinF = FMath::Min(MinF, Df); MaxF = FMath::Max(MaxF, Df);
					MinN = FMath::Min(MinN, Dn); MaxN = FMath::Max(MaxN, Dn);
				}
				const bool bAlongF = (MaxF - MinF) >= (MaxN - MinN);
				const FVector2D CutN = bAlongF ? Fd : Nd;
				const FVector2D O = CutN * (bAlongF ? (MinF + MaxF) * 0.5 : (MinN + MaxN) * 0.5);
				const TArray<FVector2D> HalfA = ClipHalf(Poly, O, CutN);
				const TArray<FVector2D> HalfB = ClipHalf(Poly, O, -CutN);
				if (HalfA.Num() >= 3 && HalfB.Num() >= 3 && PolyAreaAbs(HalfA) >= 450.0 && PolyAreaAbs(HalfB) >= 450.0)
				{
					Parts.Add(HalfA);
					Parts.Add(HalfB);
				}
			}
			if (Parts.Num() == 0) Parts.Add(Poly);
			int32 First = -1;
			for (const TArray<FVector2D>& Pt : Parts)
			{
				const int32 Idx = AddFarmRec(Pt, FrontDir, bCrop);
				if (First < 0) First = Idx;
			}
			if (OutFirst) *OutFirst = First;
			return Parts.Num();
		};

		const double Trims[4] = {1.0, 0.80, 0.62, 0.46};
		int32 NumSteads = 0;
		auto GenPlotsAlong = [&](const FFarmRoadPoly& Rd)
		{
			const TArray<FVector2D>& P = Rd.Pts;
			const int32 N = P.Num();
			if (N < 2) return;
			TArray<double> Cum;
			Cum.SetNumUninitialized(N);
			Cum[0] = 0.0;
			for (int32 I = 1; I < N; ++I) Cum[I] = Cum[I - 1] + Dist(P[I - 1], P[I]);
			const double L = Cum.Last();
			TArray<FVector2D> VN;
			VN.SetNum(N);
			for (int32 I = 0; I < N; ++I)
			{
				FVector2D T = FVector2D::ZeroVector;
				if (I > 0) T += (P[I] - P[I - 1]).GetSafeNormal();
				if (I < N - 1) T += (P[I + 1] - P[I]).GetSafeNormal();
				T = T.GetSafeNormal();
				VN[I] = FVector2D(-T.Y, T.X);
			}
			auto Frame = [&](double S, FVector2D& OutC, FVector2D& OutN)
			{
				int32 Seg = 0;
				while (Seg + 2 < N && S > Cum[Seg + 1]) ++Seg;
				const double SegL = FMath::Max(1e-6, Cum[Seg + 1] - Cum[Seg]);
				const double T = ClampD((S - Cum[Seg]) / SegL, 0.0, 1.0);
				OutC = P[Seg] + (P[Seg + 1] - P[Seg]) * T;
				OutN = (VN[Seg] * (1.0 - T) + VN[Seg + 1] * T).GetSafeNormal();
			};
			const double Off = Rd.W * 0.5 + 1.6;
			for (int32 SideI = 0; SideI < 2; ++SideI)
			{
				const double Side = SideI == 0 ? -1.0 : 1.0;
				auto Front = [&](double S) -> FVector2D
				{
					FVector2D C, Nn;
					Frame(S, C, Nn);
					return C + Nn * (Side * Off);
				};
				auto DivDir = [&](double S, double AngleDeg) -> FVector2D
				{
					FVector2D C, Nn;
					Frame(S, C, Nn);
					const FVector2D B = Nn * Side;
					const double R = Radians(AngleDeg);
					const double Cs = std::cos(R), Sn = std::sin(R);
					return FVector2D(B.X * Cs - B.Y * Sn, B.X * Sn + B.Y * Cs);
				};
				double S0 = Rd.Class == 0 ? 30.0 : 16.0;
				FVector2D PrevFront = Front(S0);
				FVector2D PrevDiv = DivDir(S0, RngF.Uniform(-10.0, 10.0));
				while (S0 + 34.0 <= L && Farms.Num() < MaxPlots)
				{
					double S1 = FMath::Min(S0 + RngF.Uniform(52.0, 92.0), L);
					if (L - S1 < 34.0) S1 = L;
					const FVector2D NewFront = Front(S1);
					const FVector2D NewDiv = DivDir(S1, RngF.Uniform(-10.0, 10.0));
					TArray<FVector2D> FrontPts;
					FrontPts.Add(PrevFront);
					for (int32 K = 0; K < N; ++K)
					{
						if (Cum[K] > S0 + 6.0 && Cum[K] < S1 - 6.0)
						{
							FVector2D C, Nn;
							Frame(Cum[K], C, Nn);
							FrontPts.Add(C + Nn * (Side * Off));
						}
					}
					FrontPts.Add(NewFront);
					const FVector2D Tangent = (NewFront - PrevFront).GetSafeNormal();
					const double D1 = RngF.Uniform(75.0, 125.0);
					const bool bCrop = RngF.Random() < 0.70;

					// tier 1: the front edge follows the road shoulder
					FVector2D BackP = FVector2D::ZeroVector, BackN = FVector2D::ZeroVector;
					int32 First1 = -1;
					bool bTier1 = false;
					for (double F : Trims)
					{
						const FVector2D BN = NewFront + NewDiv * (D1 * F);
						const FVector2D BP = PrevFront + PrevDiv * (D1 * F);
						if (Dist(BN, BP) < 14.0) continue;
						TArray<FVector2D> Raw = FrontPts;
						Raw.Add(BN);
						Raw.Add(BP);
						if (TryAddPlot(Raw, Tangent, bCrop, &First1) > 0)
						{
							bTier1 = true;
							BackP = BP;
							BackN = BN;
							break;
						}
					}
					if (bTier1)
					{
						// a few roadside farmsteads, one per road class at most every so often
						if (NumSteads < 8 && Rd.Class <= 1 && First1 >= 0 && RngF.Random() < 0.10)
						{
							const FVector2D At = (PrevFront + NewFront) * 0.5 + ((PrevDiv + NewDiv) * 0.5).GetSafeNormal() * 18.0;
							for (int32 Fi = First1; Fi < FMath::Min(First1 + 2, Farms.Num()); ++Fi)
							{
								if (Inside(At, Farms[Fi].Polygon) && PointPolyDist(At, Farms[Fi].Polygon) > 6.0)
								{
									FFarmStead Fs;
									Fs.Id = Farms[Fi].Id;
									Fs.At = FVector2D(R2(At.X), R2(At.Y));
									Fs.WorldFarm = RegionId;
									Fs.FarmIndex = Fi;
									FarmSteads.Add(Fs);
									++NumSteads;
									break;
								}
							}
						}
						// tier 2 extrudes off tier 1's back edge, tier 3 (55%) off tier 2's
						const double D2 = RngF.Uniform(70.0, 120.0);
						const bool bTier3 = RngF.Random() < 0.55;
						const double D3 = RngF.Uniform(65.0, 110.0);
						const bool bCrop2 = RngF.Random() < 0.75 ? bCrop : !bCrop;
						bool bTier2 = false;
						FVector2D Back2P = FVector2D::ZeroVector, Back2N = FVector2D::ZeroVector;
						for (double F : Trims)
						{
							const FVector2D BN = BackN + NewDiv * (D2 * F);
							const FVector2D BP = BackP + PrevDiv * (D2 * F);
							if (Dist(BN, BP) < 14.0) continue;
							TArray<FVector2D> Raw;
							Raw.Add(BackP);
							Raw.Add(BackN);
							Raw.Add(BN);
							Raw.Add(BP);
							if (TryAddPlot(Raw, Tangent, bCrop2, nullptr) > 0)
							{
								bTier2 = true;
								Back2P = BP;
								Back2N = BN;
								break;
							}
						}
						if (bTier2 && bTier3)
						{
							for (double F : Trims)
							{
								const FVector2D BN = Back2N + NewDiv * (D3 * F);
								const FVector2D BP = Back2P + PrevDiv * (D3 * F);
								if (Dist(BN, BP) < 14.0) continue;
								TArray<FVector2D> Raw;
								Raw.Add(Back2P);
								Raw.Add(Back2N);
								Raw.Add(BN);
								Raw.Add(BP);
								if (TryAddPlot(Raw, Tangent, bCrop, nullptr) > 0) break;
							}
						}
					}
					PrevFront = NewFront;
					PrevDiv = NewDiv;
					S0 = S1;
				}
			}
		};

		// primary spine first, then the branch lanes, then the forks
		for (int32 Cls = 0; Cls <= 2; ++Cls)
		{
			for (int32 I = 0; I < FarmRoads.Num(); ++I)
			{
				if (FarmRoads[I].Class == Cls) GenPlotsAlong(FarmRoads[I]);
			}
		}

		int32 NumLanes = 0;
		for (const FFarmRoadPoly& Rp : FarmRoads) NumLanes += FMath::Max(0, Rp.Pts.Num() - 1);
		Notes.Add(FString::Printf(TEXT("farm valley: wedge %.0f deg, town reach %.0f m, %d rural roads (%d segments), %d plots, %d farmsteads"),
			LogAngle, TownR, FarmRoads.Num(), NumLanes, Farms.Num(), FarmSteads.Num()));
		if (Farms.Num() < 40)
		{
			Gaps.Add(FString::Printf(TEXT("farm valley: only %d plots fit"), Farms.Num()));
		}
		UE_LOG(LogTemp, Display, TEXT("CITYGEN farms: angle=%.0f deg roads=%d plots=%d"), LogAngle, FarmRoads.Num(), Farms.Num());
	}

	void FRollCity::BuildFarmTracks()
	{
		// P326 v3: every farmstead sits at its plot's road shoulder; a dirt stub is cut only for one that ended up detached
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
		OutPadM = SidePad;
		TArray<FVector2D> Box;
		Box.Add(LocalXZ(Pl.X, Pl.Y, Pl.Rot, MinXl - SidePad, MinYl - FrontPad));
		Box.Add(LocalXZ(Pl.X, Pl.Y, Pl.Rot, MaxXl + SidePad, MinYl - FrontPad));
		Box.Add(LocalXZ(Pl.X, Pl.Y, Pl.Rot, MaxXl + SidePad, MaxYl + RearPad));
		Box.Add(LocalXZ(Pl.X, Pl.Y, Pl.Rot, MinXl - SidePad, MaxYl + RearPad));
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
