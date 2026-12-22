// P289: internal types and helpers for the C++ port of city_gen.py + city_layout.py (library mode).
#pragma once

#include "CoreMinimal.h"
#include "City/Generate/MACityLayout.h"
#include "City/Generate/MACityStreets.h"
#include "City/Generate/MAWorldRoll.h"
#include "City/Generate/MAPyRandom.h"

#include <cmath>

namespace MACityGenDetail
{
	const double Pi = 3.141592653589793238462643383279502884;

	// ---------------------------------------------------------------- Python numeric helpers
	double RoundDec(double V, int32 Digits);
	inline double R2(double V) { return RoundDec(V, 2) + 0.0; }
	inline double R1(double V) { return RoundDec(V, 1) + 0.0; }
	inline double R6(double V) { return RoundDec(V, 6) + 0.0; }
	int32 RoundInt(double V);
	inline double ClampD(double V, double Lo, double Hi) { return V < Lo ? Lo : (V > Hi ? Hi : V); }
	inline int32 ClampI(int32 V, int32 Lo, int32 Hi) { return V < Lo ? Lo : (V > Hi ? Hi : V); }
	double Degrees(double Rad);
	double Radians(double Deg);

	// ---------------------------------------------------------------- shared surface heights / names
	extern const double FloorY;
	extern const double PavementY;
	extern const double RoadY;
	extern const double FarmY;
	extern const double ForestY;
	extern const double WaterY;

	FString DistrictSector(const FString& District);
	FString WorldToLegacyDistrict(const FString& D);
	const TArray<FString>& ClutterNames();
	const TArray<double>& ClutterWeights();
	const TMap<FString, FVector2D>& CoverSizes();

	// ---------------------------------------------------------------- geometry (spec.py / city_layout.py)
	struct FEdge
	{
		FVector2D A = FVector2D::ZeroVector;
		FVector2D B = FVector2D::ZeroVector;
	};

	inline double Dist(const FVector2D& A, const FVector2D& B) { return std::hypot(A.X - B.X, A.Y - B.Y); }
	TArray<FEdge> EdgesOf(const TArray<FVector2D>& Poly);
	FVector2D Outward(const FVector2D& A, const FVector2D& B);
	double AreaSigned(const TArray<FVector2D>& Poly);
	double PolyAreaAbs(const TArray<FVector2D>& Poly);
	double PointSegment(const FVector2D& P, const FVector2D& A, const FVector2D& B);
	bool SegmentsCross(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FVector2D& D);
	double SegmentDistance(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FVector2D& D);
	bool Inside(const FVector2D& P, const TArray<FVector2D>& Poly);
	TArray<FVector2D> RectPoints(double X, double Y, double W, double D);

	struct FBox
	{
		double X0 = 0.0;
		double Z0 = 0.0;
		double X1 = 0.0;
		double Z1 = 0.0;
	};

	FBox BBoxOf(const TArray<FVector2D>& Pts, double Pad = 0.0);
	FBox BBoxOfTwo(const FVector2D& A, const FVector2D& B, double Pad = 0.0);
	FBox BBoxOfPoint(const FVector2D& P, double Pad = 0.0);
	FBox GrowBox(const FBox& B, double Pad);
	inline bool BoxesMeet(const FBox& A, const FBox& B)
	{
		return A.X0 <= B.X1 && B.X0 <= A.X1 && A.Z0 <= B.Z1 && B.Z0 <= A.Z1;
	}
	bool PolySegDistZero(const TArray<FVector2D>& Poly, const FVector2D& A, const FVector2D& B);
	double PolySegDist(const TArray<FVector2D>& Poly, const FVector2D& A, const FVector2D& B);
	double PolyPolyDist(const TArray<FVector2D>& PA, const TArray<FVector2D>& PB);
	double PointPolyDist(const FVector2D& P, const TArray<FVector2D>& Poly);
	TArray<FVector2D> ShrinkPoly(const TArray<FVector2D>& Poly, double By);
	TArray<FVector2D> InsetPoly(const TArray<FVector2D>& Poly, double D);
	bool Overlaps(const TArray<FVector2D>& PA, const TArray<FVector2D>& PB, double Tol = 0.05);
	TArray<FVector2D> RectPoly(const FVector2D& C, const FVector2D& U, double W, double D);
	FVector2D LocalXZ(double X, double Y, double Rot, double Lx, double Ly);

	bool ClipSegment(const FVector2D& A, const FVector2D& B, const FBox& Bounds, FVector2D& OutA, FVector2D& OutB);
	TArray<FVector2D> ClipPoly(const TArray<FVector2D>& Poly, const FBox& Bounds);

	struct FRectRun
	{
		int32 S = 0;
		int32 R0 = 0;
		int32 E = 0;
		int32 R1 = 0;
	};
	TArray<FRectRun> RectPolys(const TArray<TArray<uint8>>& Mask);

	// ---------------------------------------------------------------- uniform grid index (city_layout.Index)
	struct FIndex
	{
		double Cell = 40.0;
		TArray<FBox> Boxes;
		TArray<int32> Items;
		TMap<int64, TArray<int32>> Grid;

		void Reset(double InCell = 40.0);
		void Add(int32 Item, const FBox& Box);
		TArray<int32> Near(const FBox& Query) const;
	};

	// ---------------------------------------------------------------- library.json + sidecars (models/library)
	struct FSpec
	{
		FString Id;
		int32 Seed = 0;
		double PlX = 0.0;
		double PlY = 0.0;
		double PlRot = 0.0;
		int32 Floors = 0;
		double GroundH = 0.0;
		double FloorH = 0.0;
		double WallT = 0.0;
		double LotW = 0.0;
		double LotD = 0.0;
		TArray<FVector2D> Footprint;
		TArray<int32> StreetEdges;
		double CoreX = 0.0;
		double CoreY = 0.0;
		double CoreW = 0.0;
		double CoreD = 0.0;
		FString RoofKind;
		double ParapetH = 0.0;
		double RoofPitch = 0.0;
		double RoofTopExtra = 0.0;
		FString Sector;
		FString Use;
		int32 Size = 0;
		FString Shape;
		FString Corner;
		FString Program;
		bool bHasProgram = false;
		/** style.edge_clear (free metres in front of each edge); empty = 2.5 everywhere (civic plan). */
		TArray<double> EdgeClear;
		FString Wall;       // style.wall: brick, stone, render, siding, corrugated, curtain, panel
		double Apron = 0.0; // how deep the paving in front of the building is
		bool bLawn = false; // it stands in a garden, not on paving
	};

	struct FOpening
	{
		FString Id;
		FString Kind;
		int32 Edge = 0;
		int32 Floor = 0;
		double U = 0.0;
		double Sill = 0.0;
		double W = 0.0;
		double H = 0.0;
	};

	struct FRoomDoor
	{
		FString Axis;
		double C = 0.0;
		double U = 0.0;
		double HoleW = 0.0;
		double HoleH = 0.0;
		int32 Floor = 0;
	};

	struct FRectD
	{
		double X0 = 0.0;
		double Y0 = 0.0;
		double X1 = 0.0;
		double Y1 = 0.0;
	};

	struct FRoomRec
	{
		FString Id;
		FString Kind;
		int32 Floor = 0;
		TArray<FRectD> Rects;
	};

	struct FSidecar
	{
		TArray<FOpening> Openings;
		TArray<FRoomDoor> Doors;
		TArray<FRoomRec> Rooms;
	};

	struct FLibraryEntry
	{
		FString Id;
		FString Role;
		FString Style;
		FString Use;
		int32 Size = 0;
		FString Shape;
		FString Roof;
		FString Program;
		bool bHasProgram = false;
		int32 Floors = 0;
		double Height = 0.0;
		double FpW = 0.0;
		double FpD = 0.0;
		double LotW = 0.0;
		double LotD = 0.0;
		FSpec Spec;
	};

	struct FLibrary
	{
		FString Dir;
		TArray<FLibraryEntry> Entries;
		TMap<FString, int32> ById;
		mutable TMap<FString, TSharedPtr<FSidecar>> Sidecars;

		const FSidecar* GetSidecar(const FString& Id) const;
	};

	bool LoadLibrary(const FString& Path, FLibrary& Out, FString& OutError);

	// ---------------------------------------------------------------- spec helpers (street fronts, templates)
	double SpecHeight(const FSpec& S);
	double SpecTopHeight(const FSpec& S);
	double FloorBase(const FSpec& S, int32 Floor);
	FVector2D WorldPoint(const FSpec& S, double X, double Y);
	FVector StreetPoint(const FSpec& S, double X, double Y, double Z);
	FVector2D StreetDir(const FSpec& S, double Nx, double Ny);

	struct FFrFronts
	{
		TArray<FMACityDoor> Doors;
		TArray<FMACityDoor> Shopfronts;
		TArray<FMACitySignBlank> SignBlanks;
	};

	FFrFronts StreetFronts(const FSpec& S, const TArray<FOpening>& Openings);

	struct FWindowSlot
	{
		FVector2D C = FVector2D::ZeroVector;
		FVector2D N = FVector2D::ZeroVector;
		double Z = 0.0;
		double W = 0.0;
		double H = 0.0;
	};

	struct FSideSlot
	{
		FVector2D C = FVector2D::ZeroVector;
		FVector2D Along = FVector2D::ZeroVector;
		double W = 0.0;
		double H = 0.0;
	};

	struct FInnerSlot
	{
		FVector2D C = FVector2D::ZeroVector;
		FVector2D Along = FVector2D::ZeroVector;
		double W = 0.0;
		double H = 0.0;
	};

	struct FRoomSlot
	{
		FString Id;
		FString Kind;
		double X0 = 0.0;
		double Y0 = 0.0;
		double X1 = 0.0;
		double Y1 = 0.0;
	};

	struct FTemplates
	{
		TArray<FWindowSlot> Windows;
		TArray<FSideSlot> Side;
		TArray<FInnerSlot> Inner;
		TArray<FRoomSlot> Rooms;
	};

	FTemplates BuildTemplates(const FSpec& S, const FSidecar& Sidecar);
	void FillWorldSlots(const FSpec& S, const TArray<FMACityDoor>& Doors,
		const FTemplates& Tpl, TArray<FMACityPhysicsDoor>& OutDoors, TArray<FMACityPhysicsWindow>& OutWindows);

	// ---------------------------------------------------------------- city_gen constants
	struct FArchetypeDef
	{
		FString Key;
		FString Zone;
		FString Sector;
		FString Use;
		int32 Size;
		TArray<FString> FilterKeys;
		FString FShape;
		FString FRoof;
		double FpW = -1.0;
		double FpD = -1.0;
		double LotW = -1.0;
		double LotD = -1.0;
	};

	const TArray<FArchetypeDef>& ArchetypeDefs();
	const TArray<FString>& SpeciesList();
	const TArray<double>& TreeWeightFringe();
	const TArray<double>& TreeWeightInner();

	struct FProvisionDef
	{
		FString Role;
		FString Needs[8];
		int32 NeedCount = 0;
	};
	const FProvisionDef* FindProvisionByRole(const FString& Role);
	const TArray<FString>& FarmNeeds();

	// ---------------------------------------------------------------- the generator
	struct FRoad
	{
		int32 Index = -1;
		FString Id;
		FString Name;
		int32 Tier = 1;
		FVector2D A = FVector2D::ZeroVector;
		FVector2D B = FVector2D::ZeroVector;
		double RoadW = 0.0;
		double CurbW = 0.0;
		FString Kind;
		bool bFarmTrack = false;
		bool bMainStreet = false;
		FString WorldRoad;
		FString WorldClass;
		FString Settlement;
		FString WorldDistrict;
		bool bMilitaryAccess = false;
		bool bMilitaryParade = false;
		bool bBridge = false;
		int32 Street = -1;  // index into Town.Streets
		double Along = 0.0; // metres from the street's start to A
	};

	struct FPlacement
	{
		double X = 0.0;
		double Y = 0.0;
		double Rot = 0.0;
	};

	struct FPlaza
	{
		FString Id;
		FString Kind;
		TArray<FVector2D> Polygon;
		double Y = 0.0;
	};

	struct FFarm
	{
		FString Id;
		FString Region;
		TArray<FVector2D> Polygon;
		FString Kind;
		double Y = 0.0;
		double RowAngle = 0.0;
	};

	struct FFarmStead
	{
		FString Id;
		FVector2D At = FVector2D::ZeroVector;
		FString WorldFarm;
		int32 FarmIndex = -1;
	};

	struct FWall
	{
		FString Id;
		FVector2D A = FVector2D::ZeroVector;
		FVector2D B = FVector2D::ZeroVector;
		double H = 3.2;
		double T = 0.4;
	};

	/** Oriented per-building limit box in city metres; OutPadM = side half-gap. */
	TArray<FVector2D> ComputeLimitBox(const FSpec& Sp, const FPlacement& Pl, const FString& District, double& OutPadM);
	/** Blank side walls, meant to touch the next house's. */
	bool IsPartyWalled(const FSpec& S);

	struct FLot
	{
		FString Id;
		FString Arch;
		FPlacement Pl;
		TArray<FVector2D> LotPoly;
		TArray<FVector2D> FpPoly;
		TArray<FVector2D> LimitBox;
		double LimitPadM = 0.0;
		FFrFronts Fronts;
		int32 RoadIndex = -1;
		FVector2D Centre = FVector2D::ZeroVector;
		bool bMainStreet = false;
		bool bHasProvision = false;
		FString ProvisionRole;
		FString ProvisionLabel;
		TArray<FString> ProvisionNeeds;
		FString Settlement;
		int32 Facade = -1; // index into MACityFacade::Looks()
	};

	struct FWave3
	{
		FString Id;
		FVector2D Center = FVector2D::ZeroVector;
		double W = 0.0;
		double D = 0.0;
		double RotY = 0.0;
		FString District;
		FString WorldDistrict;
		FString SettlementId;
		int32 TargetSize = 1;
		FString Sector;
		FString RoadId;
		TArray<FVector2D> Polygon;
	};

	struct FTree
	{
		FString Species;
		FVector At = FVector::ZeroVector;
		double Yaw = 0.0;
		double Scale = 1.0;
		FString Park;
		bool bHasPark = false;
	};

	struct FLamp
	{
		FVector At = FVector::ZeroVector;
		double Yaw = 0.0;
	};

	struct FCover
	{
		FString Model;
		FVector At = FVector::ZeroVector;
		FVector2D Dir = FVector2D(1.0, 0.0);
		FString Site;
	};

	struct FClutter
	{
		FString Kind;
		FVector At = FVector::ZeroVector;
		double Yaw = 0.0;
		FString Where;
		FString Building;
	};

	struct FGate
	{
		FVector2D At = FVector2D::ZeroVector;
		double W = 12.0;
		FVector2D Facing = FVector2D(1.0, 0.0);
	};

	struct FSettlementOut
	{
		FString Id;
		FString Name;
		FString Type;
		FVector2D Centre = FVector2D::ZeroVector;
		int32 CentreCell = 0;
		TArray<int32> Cells;
		double AreaKm2 = 0.0;
		double RadiusM = 0.0;
		bool bIsLargest = false;
		TArray<FMAWorldDistrictOut> Districts;
	};

	class FRollCity
	{
		friend struct FCityPlacer; // MACityGenPlace.cpp

	public:
		FRollCity(const FMAWorldRollResult& InWorld, int32 InSeed, const FLibrary& InLibrary);
		bool Build(FMACityLayout& OutLayout, FString& OutError);
		double LastGenMs = 0.0;

	private:
		const FMAWorldRollResult& World;
		int32 Seed = 0;
		const FLibrary& Library;
		FMAPyRandom Rng;

		TArray<FString> Gaps;
		TArray<FString> Notes;

		int32 Cols = 160;
		int32 Rows = 160;
		int32 CellM = 50;
		TArray<FString> WaterRows;
		TArray<FString> ForestRows;

		// library archetypes
		TArray<FSpec> Archetypes;
		TArray<TPair<FString, FString>> RolePairs;
		TMap<FString, FString> RoleToArch;
		TMap<FString, FString> RoleOf;
		TMap<FString, int32> ArchIndex;
		TMap<FString, FTemplates> TemplateCache;

		// selected settlement / crop
		TArray<FSettlementOut> Settlements;
		int32 TargetIdx = -1;
		int32 CropC0 = 0;
		int32 CropC1 = 0;
		int32 CropR0 = 0;
		int32 CropR1 = 0;
		int32 CropCols = 0;
		int32 CropRows = 0;
		double Ox = 0.0;
		double Oz = 0.0;
		double MinX = 0.0;
		double MinZ = 0.0;
		double MaxX = 0.0;
		double MaxZ = 0.0;
		FBox GroundBounds;
		double BaseMinX = 0.0;
		double BaseMinZ = 0.0;
		double BaseMaxX = 0.0;
		double BaseMaxZ = 0.0;
		double CropAreaKm2 = 0.0;
		TArray<int32> Included; // indices into Settlements
		TMap<int32, int32> SettlementById;
		TMap<int64, FString> CellOwner;
		TMap<int64, FString> CellDistrict;
		TArray<FString> WaterChar; // crop rows
		TArray<TArray<uint8>> ForestMask;

		// surfaces
		TArray<TArray<FVector2D>> LandPolygons;
		TArray<TArray<FVector2D>> WaterPolys;
		TArray<FMACityWaterGroup> Waters;
		FIndex WaterIndex;
		int32 WaterLargestIdx = -1;
		FBox WaterBox;

		TArray<FRoad> Roads;
		FIndex RoadIndex;
		MACityStreets::FTown Town;
		TArray<TArray<int32>> StreetRoads; // the road segments of each street, inside the crop

		TArray<FPlaza> Plazas;
		FIndex PlazaIndex;

		TArray<FWall> Walls;
		FIndex BlockIndex;
		TArray<TArray<FVector2D>> Piers;

		TArray<FFarm> Farms;
		FIndex FarmIndex;
		TArray<FFarmStead> FarmSteads;

		bool bHasMilitaryPad = false;
		TArray<FVector2D> MilitaryPad;
		FGate Gate;
		TArray<FVector2D> MilitaryCandidates;

		TArray<FLot> Lots;
		FIndex LotIndex;

		TArray<FWave3> Wave3Lots;
		FIndex Wave3Index;

		TArray<FTree> Forest;
		TArray<FLamp> Lamps;

		TArray<FCover> Cover;
		TArray<FClutter> Clutter;

		FVector SpawnAt = FVector(0.0, 0.0, 0.0);
		FVector2D SpawnFacing = FVector2D(0.0, -1.0);
		int32 RoadSeq = 0;
		int32 LotSeq = 0;
		TSet<FString> UsedIds;
		TMap<FString, FVector2D> SitePlacedPos;
		TArray<FVector2D> SitePlacedPosList;
		TArray<double> SitePlacedRadii;

		// helpers
		FVector2D WorldToLocal(const FVector2D& P) const { return FVector2D(P.X - Ox, P.Y - Oz); }
		FVector2D LocalToWorld(const FVector2D& P) const { return FVector2D(P.X + Ox, P.Y + Oz); }
		void CellOfLocal(const FVector2D& P, int32& C, int32& R) const;
		bool InCropCell(int32 C, int32 R) const;
		static int64 CellKey(int32 C, int32 R) { return ((int64)C << 32) ^ (int64)(uint32)R; }
		FString WaterCharAt(const FVector2D& P) const;
		bool ForestAt(const FVector2D& P) const;
		bool IsWaterPoint(const FVector2D& P) const;
		FString DistrictAt(const FVector2D& P) const;
		FString SettlementAt(const FVector2D& P) const;
		bool InUrbanCell(const FVector2D& P) const;

		void InitCrop();
		void CropMask();
		void BuildLandWater();
		bool HitsWater(const TArray<FVector2D>& Poly, double Tol = 1.0) const;
		bool HitsWaterPoints(const TArray<FVector2D>& Poly) const;
		void BuildFarms();
		void BuildStreets();
		FVector2D Heart() const;
		bool PromoteMainStreet();
		void BuildFarmTracks();
		FString ZoneOf(const FVector2D& C) const;
		FString DistrictLegacy(const FVector2D& C) const;
		bool Candidate(const FString& ArchId, const FRoad& Road, double T, int32 Side, FLot& Out) const;
		bool Geometry(const FString& ArchId, const FPlacement& Pl, int32 RoadIdx, FLot& Out) const;
		bool Fits(const FLot& G, bool bMilitary = false, const TArray<FVector2D>* Within = nullptr,
			const FString* Zone = nullptr, const TArray<TArray<FVector2D>>* ExtraLots = nullptr) const;
		bool YardFor(const FLot& G, TArray<FVector2D>& Out) const;
		bool AreaFree(const TArray<FVector2D>& Poly, double RoadExtra = 0.0) const;
		int32 InCorridor(const FVector2D& P, double Extra = 0.0) const;
		bool DoorClear(const FLot& G, const TArray<int32>& Others) const;
		bool Search(const FString& ArchId, const FVector2D& Target, const TArray<int32>& RoadIdxs,
			const FString& LotId, bool bHasProvision, const FString& ProvRole, const FString& ProvLabel,
			const TArray<FString>& ProvNeeds, bool bMainStreet, bool bMilitary, const TArray<FVector2D>* Within,
			bool bYard, double MaxOff, bool bStrict, const FString* Zone, FString& OutError);
		void BuildMilitary();
		void BuildSquare();
		void ProvisionExtra(const FString& Role, const FString& Label, TArray<FString>& OutNeeds) const;
		FString UniqueId(const FString& Base);
		bool BuildLots(FString& OutError);
		void FillSlots(const TArray<int32>& Order);
		void BuildWave3();
		bool TreeFree(const FVector2D& P) const;
		void BuildForest();
		void BuildLamps();
		bool SitesFree(const FVector2D& P, double Radius, const FVector2D& Spawn2D, const FRoad* Road) const;
		void AddSite(FVector2D P, const FString& Model, FVector2D Dir, double Y, double Radius, const FString& Site);
		void BuildWorldCover(const TArray<FMACityBuilding>& Buildings);
		bool Make(FMACityLayout& OutLayout, FString& OutError);

		// spec access
		const FSpec& Arch(const FString& Id) const { return Archetypes[ArchIndex[Id]]; }
		FSpec& ArchMut(const FString& Id) { return Archetypes[ArchIndex[Id]]; }
		const FTemplates& TemplatesFor(const FString& ArchId);
		const FSidecar& SidecarOf(const FString& ArchId) const;
		bool ChooseLibraryArchetypes(FString& OutError);
		FString RoleOfArch(const FString& ArchId) const;
		int32 AddRoad(const FString& Name, int32 Tier, FVector2D A, FVector2D B, bool bHasCurb, double Curb,
			const FString& Kind, bool bFarmTrack, bool bMainStreet, const FString& WorldRoad, const FString& WorldClass,
			const FString& Settlement, const FString& WorldDistrict, bool bMilAccess, bool bMilParade);
		int32 AddPlaza(const FString& Id, const FString& Kind, const TArray<FVector2D>& Poly, bool bBlock, double Y);
		void PlaceLot(const FLot& G, const FString& Id, bool bMainStreet, bool bHasProvision,
			const FString& ProvRole, const FString& ProvLabel, const TArray<FString>& ProvNeeds, const FString& Settlement);
	};
}
