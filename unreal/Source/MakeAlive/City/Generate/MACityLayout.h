// P286: the parts of models/city/city.json the runtime city needs, plain C++ (no UObject).
//
// One struct per json block: buildings (with their doors), roads, ground, plazas, farms (field polygons
// and their row angle), forest trees, lamps, barricades and the player spawn. Coordinates stay in the
// city's local metres (x east, y up, z south) exactly as city_gen.py / city_layout.py write them; the
// runtime spawner maps them to Unreal centimetres: (x, z, y) * 100 and yaw = -rot_y.
//
// FMACityLayout::LoadFromJson(path) fills every array from a city.json (legacy Barkhead or generated).
// Missing optional blocks stay empty; a missing or unparseable file returns false and logs one line.
// The layout generator port (P289) will fill the same structs; keep this header plain and documented.
#pragma once

#include "CoreMinimal.h"

/** One door, shopfront or inner doorway of a building. */
struct MAKEALIVE_API FMACityDoor
{
	FString Id;
	/** "door" or "shopfront" (city_layout) / "front", "side", "inner" (world_physics). */
	FString Kind;
	int32 Edge = -1;
	/** Size in metres (width along the wall, height). */
	double WidthM = 0.0;
	double HeightM = 0.0;
	/** Door centre in city metres: x east, y up (floor height), z south. */
	FVector AtM = FVector::ZeroVector;
	/** Outward normal on the ground (x, z). */
	FVector2D Normal = FVector2D::ZeroVector;
	bool bFront = false;
};

/** A sign blank above a shopfront or door (city json building.sign_blanks). */
struct MAKEALIVE_API FMACitySignBlank
{
	FString Id;
	double WidthM = 0.0;
	double HeightM = 0.0;
	FVector AtM = FVector::ZeroVector;
	FVector2D Normal = FVector2D::ZeroVector;
	bool bFront = false;
	FString Over;
	/** P293: a civic or business building's blank also names what it is: kind, shape (rect, disc, cross), mount
	 *  (wall, canopy, roof, pole) and the UV rect a later texture fills. Empty Kind = a plain shopfront blank. */
	FString Kind;
	FString Shape;
	FString Mount;
	double Uv[4] = {0.0, 0.0, 1.0, 1.0};
};

/** A placed door slot from world_physics.doors (P031). */
struct MAKEALIVE_API FMACityPhysicsDoor
{
	/** "front", "side" or "inner". */
	FString Kind;
	FVector AtM = FVector::ZeroVector;
	/** Unit direction along the doorway on the ground (x, z). */
	FVector2D Tan = FVector2D::ZeroVector;
	double WidthM = 0.0;
	double HeightM = 0.0;
	bool bFront = false;
};

/** A ground-floor window slot from world_physics.windows (P031). */
struct MAKEALIVE_API FMACityPhysicsWindow
{
	FVector AtM = FVector::ZeroVector;
	/** Outward normal on the ground (x, z). */
	FVector2D Normal = FVector2D::ZeroVector;
	double WidthM = 0.0;
	double HeightM = 0.0;
};

/** One building lot: a placed copy of an archetype/library building. */
struct MAKEALIVE_API FMACityBuilding
{
	FString Id;
	/** Model / library id: the archetype id (c<seed>_aNN) or a library building id. */
	FString Archetype;
	/** Optional explicit library id (P285 library mode); empty means use Archetype. */
	FString LibraryId;
	FString Role;
	FString Zone;
	FString District;
	FString Glb;
	/** Lot polygon corners in city metres (x, z). */
	TArray<FVector2D> Lot;
	/** Building footprint polygon corners in city metres (x, z), already placed and rotated. */
	TArray<FVector2D> Footprint;
	/** Oriented 2D limit box corners in city metres (x, z): footprint OBB + per-district clearance pad. */
	TArray<FVector2D> LimitBox;
	double LimitPadM = 0.0;
	/** Placement: world position of the building's origin in city metres (x east, y up, z south). */
	FVector OriginM = FVector::ZeroVector;
	/** Rotation about the up axis in degrees (city json placed.rot_y). */
	double RotationYDeg = 0.0;
	/** Wall height from the floor (metres) and absolute top (floor + height + parapet, metres). */
	double HeightM = 0.0;
	double TopM = 0.0;
	bool bMainStreet = false;
	TArray<FMACityDoor> Doors;

	// P289 additions: the rest of the city_gen building record and its P031 physics slots.
	int32 Seed = 0;
	FString WorldDistrict;
	FString SettlementId;
	FString RoadId;
	FString Sector;
	FString Use;
	int32 Size = 0;
	int32 Floors = 0;
	FString Corner;
	FString Shape;
	FString Roof;
	/** Lot-space placement (city json building.placement): x, y and rot in degrees. */
	FVector Placement = FVector::ZeroVector;
	/** Core rectangle corners in city metres (x, z). */
	TArray<FVector2D> Core;
	/** Street-front shopfronts and sign blanks (city json building.shopfronts / sign_blanks). */
	TArray<FMACityDoor> Shopfronts;
	TArray<FMACitySignBlank> SignBlanks;
	/** Civic / farmstead provision block (empty role when the building has none). */
	FString ProvisionRole;
	FString ProvisionLabel;
	TArray<FString> ProvisionNeeds;
	bool bHasProvision = false;
	bool bCheckDoor = false;
	/** The building's world_physics doors and ground-floor windows (P031). */
	TArray<FMACityPhysicsDoor> PhysicsDoors;
	TArray<FMACityPhysicsWindow> Windows;

	/** P370: its look, an index into MACityFacade::Looks(); -1 when the layout does not say. */
	int32 Facade = -1;

	/** P367: how looted, 0..4 (0, 25, 50, 75, 100 %). Set by MACityLooted::Assign from the seed, not saved. */
	int32 Looted = 0;

	/** The mesh id the spawner looks up under /Game/CityLib/<id>/<id>. */
	const FString& MeshId() const { return LibraryId.IsEmpty() ? Archetype : LibraryId; }
};

/** One road segment (the five-city-gen/legacy tiers, asphalt or dirt). */
struct MAKEALIVE_API FMACityRoad
{
	FString Id;
	FString Name;
	int32 Tier = 1;
	/** Segment end points in city metres (x, z). */
	FVector2D A = FVector2D::ZeroVector;
	FVector2D B = FVector2D::ZeroVector;
	/** Carriageway width and curb/verge width each side, metres. */
	double RoadWidthM = 0.0;
	double CurbWidthM = 0.0;
	/** "asphalt" or "dirt". */
	FString Kind;
	/** A street the generator carries across a river. */
	bool bBridge = false;
	bool bFarmTrack = false;
	bool bMainStreet = false;
	FString WorldClass;
	// P289 additions: world road id, settlement / district it was laid for, military flags.
	FString WorldRoad;
	FString Settlement;
	FString WorldDistrict;
	bool bMilitaryAccess = false;
	bool bMilitaryParade = false;
};

/** The base ground rectangle (surfaces.base). */
struct MAKEALIVE_API FMACityGround
{
	FVector2D MinM = FVector2D::ZeroVector;
	FVector2D MaxM = FVector2D::ZeroVector;
	double YM = -0.05;
};

/** A plaza (surfaces.plazas): a flat paved polygon at Y. */
struct MAKEALIVE_API FMACityPlaza
{
	FString Id;
	FString Kind;
	TArray<FVector2D> Polygon;
	double YM = 0.0;
};

/** One farm field (surfaces.farms): polygon, height and the crop-row angle. */
struct MAKEALIVE_API FMACityFarm
{
	FString Id;
	FString Region;
	/** "crop" or "pasture". */
	FString Kind;
	double YM = -0.02;
	/** Crop rows run along this angle in degrees in the city's (x, z) plane. */
	double RowAngleDeg = 0.0;
	TArray<FVector2D> Polygon;
};

/** One forest tree. */
struct MAKEALIVE_API FMACityTree
{
	/** Species id: spruce_tall, pine_tall, fir_dense, oak_broad, birch_slender, pine_sapling. */
	FString Species;
	/** Position in city metres (x east, y up, z south). */
	FVector AtM = FVector::ZeroVector;
	double YawDeg = 0.0;
	double Scale = 1.0;
	/** Id of the park the tree stands in, or empty for the forest. */
	FString Park;
};

/** One street lamp post. */
struct MAKEALIVE_API FMACityLamp
{
	/** Foot of the post in city metres (x east, y up, z south); its arm reaches along +X turned by yaw. */
	FVector AtM = FVector::ZeroVector;
	double YawDeg = 0.0;
};

/** One barricade piece (tools/P242_City_WaveFour/buildings/barricades.py -> city.json barricades.items). */
struct MAKEALIVE_API FMACityBarricade
{
	FString Id;
	FString Cluster;
	/** vehicle, jersey_block, sandbag_wall, fallen_tree, razor_wire, crate, furniture, checkpoint_gate, checkpoint_booth. */
	FString Kind;
	/** Model id (e.g. sedan_crashed, jersey_barrier, furniture_sofa). */
	FString Model;
	/** Position in city metres (x east, y up, z south). */
	FVector AtM = FVector::ZeroVector;
	/** Long axis direction on the ground (x, z). */
	FVector2D Dir = FVector2D(1.0, 0.0);
	double YawDeg = 0.0;
	/** width across dir, length along dir, height, metres. */
	FVector SizeM = FVector::ZeroVector;
	FString Road;
	FString Species;
	FString State;
};

/** The player spawn point. */
struct MAKEALIVE_API FMACitySpawn
{
	/** Position in city metres (x east, y up, z south). */
	FVector AtM = FVector::ZeroVector;
	/** Facing direction on the ground (x, z). */
	FVector2D Facing = FVector2D(0.0, -1.0);
};

/** One wave-3 parcel kept free in a block (city json wave3_lots). P289 addition. */
struct MAKEALIVE_API FMACityWave3Lot
{
	FString Id;
	FVector2D Center = FVector2D::ZeroVector;
	double WidthM = 0.0;
	double DepthM = 0.0;
	double RotYDeg = 0.0;
	FString District;
	FString WorldDistrict;
	FString SettlementId;
	int32 TargetSize = 1;
	FString Sector;
	FString RoadId;
	TArray<FVector2D> Polygon;
};

/** One piece of street cover (city json world_physics.cover). P289 addition. */
struct MAKEALIVE_API FMACityCover
{
	FString Model;
	FVector AtM = FVector::ZeroVector;
	FVector2D Dir = FVector2D(1.0, 0.0);
	FString Site;
};

/** One loose clutter item (city json world_physics.clutter). P289 addition. */
struct MAKEALIVE_API FMACityClutter
{
	FString Kind;
	FVector AtM = FVector::ZeroVector;
	double YawDeg = 0.0;
	FString Where;
	FString Building;
};

/** One seed-wired exterior prop placed by category (alley, sidewalk, road, farm, plaza, industrial, forest). */
struct MAKEALIVE_API FMACityProp
{
	FString Category;
	FString Subtype;
	FVector AtM = FVector::ZeroVector;
	FVector EndM = FVector::ZeroVector; // optional second point (alley_wire, wood_fence)
	double YawDeg = 0.0;
	double Scale = 1.0;
	FString Zone;
	FString OwnerId;
};

/** One district of an included settlement in the city metadata. P289 addition. */
struct MAKEALIVE_API FMACityDistrictMeta
{
	FString Type;
	FString LegacyId;
	FVector2D Centre = FVector2D::ZeroVector;
	int32 Cells = 0;
	double SharePct = 0.0;
};

/** One included settlement in the city metadata. P289 addition. */
struct MAKEALIVE_API FMACitySettlementMeta
{
	FString Id;
	FString Name;
	FString Type;
	FVector2D Centre = FVector2D::ZeroVector;
	bool bHasArea = false;
	double AreaKm2 = 0.0;
	bool bHasRadius = false;
	double RadiusM = 0.0;
	bool bIsLargest = false;
	TArray<FMACityDistrictMeta> Districts;
};

/** One rolled POI in the crop in the city metadata. P289 addition. */
struct MAKEALIVE_API FMACityPoiMeta
{
	FString Id;
	FString Type;
	FString Label;
	FString Name;
	FVector2D AtM = FVector2D::ZeroVector;
	bool bHasSettlementId = false;
	FString SettlementId;
};

/** A water polygon group (surfaces.water.waters). P289 addition. */
struct MAKEALIVE_API FMACityWaterGroup
{
	FString Id;
	FString Kind;
	double YM = -1.60;
	TArray<TArray<FVector2D>> Polygons;
};

/** A river's centreline in city metres, with the water's width at each point (surfaces.rivers). */
struct MAKEALIVE_API FMACityRiver
{
	FString Id;
	TArray<FVector2D> Points;
	TArray<double> WidthsM;
};

/** Labeled riverfront / coast zone (Coast Dictionary: promenade, park_bank, quay, bridge_abutment, wild_bank). */
struct MAKEALIVE_API FMACityCoastSegment
{
	FString Id;
	/** Dictionary type: "promenade", "park_bank", "quay", "bridge_abutment", "wild_bank". */
	FString CoastType;
	/** Nearby urban district name, or empty outside town. */
	FString District;
	/** Side of the river (+1 or -1) relative to polyline flow direction. */
	int32 Side = 1;
	/** Bank edge polyline points in city metres (x, z), ordered along flow. */
	TArray<FVector2D> BankLine;
	/** Outward unit normals (pointing away from water, onto land) per bank point. */
	TArray<FVector2D> LandNormals;
	/** Promenade / embankment width in metres (0 for wild_bank). */
	double WidthM = 0.0;
};

/** One military wall segment (surfaces.military_walls). P289 addition. */
struct MAKEALIVE_API FMACityWall
{
	FString Id;
	FVector2D A = FVector2D::ZeroVector;
	FVector2D B = FVector2D::ZeroVector;
	double HeightM = 3.2;
	double ThicknessM = 0.4;
};

/** One farm region polygon (farm_regions / farm_region_polygons). P289 addition. */
struct MAKEALIVE_API FMACityFarmRegion
{
	FString Id;
	TArray<FVector2D> Polygon;
};

/** The world's own heights under the city, metres above sea level: one per world cell, row by row from MinM. It is
 *  what the hills grow towards where nothing is built (City/Generate/MACityTerrain). Empty: flat ground. */
struct MAKEALIVE_API FMACityRelief
{
	FVector2D MinM = FVector2D::ZeroVector;
	double CellM = 50.0;
	int32 Cols = 0;
	int32 Rows = 0;
	TArray<float> HeightM;
};

/** The whole runtime city layout: one field group per city.json block. */
struct MAKEALIVE_API FMACityLayout
{
	FString LayoutType;
	FString Name;
	FString GeneratedBy;
	FString SourceRegion;
	FString TargetSettlement;
	int32 Seed = 0;

	/** Ground heights and street constants, metres. */
	double FloorY = 0.42;
	double PavementY = 0.12;
	double RoadY = 0.0;
	double RoadHalf = 5.0;
	double FrontX = 8.5;

	FMACitySpawn Spawn;
	TArray<FMACityBuilding> Buildings;
	TArray<FMACityRoad> Roads;
	FMACityGround Ground;
	FMACityRelief Relief;
	TArray<FMACityPlaza> Plazas;
	TArray<FMACityFarm> Farms;
	TArray<FMACityTree> Forest;
	TArray<FMACityLamp> Lamps;
	TArray<FMACityBarricade> Barricades;

	// P289 additions: the rest of the city_gen library-mode layout (all filled by MACityGen).
	bool bLibraryMode = false;
	int32 SourceWorldSeed = 0;
	FString RegionName;
	FString TargetName;
	FString TargetType;
	FString Scope;
	FVector2D CropWorldMinM = FVector2D::ZeroVector;
	FVector2D CropWorldMaxM = FVector2D::ZeroVector;
	FVector2D LocalOriginWorldM = FVector2D::ZeroVector;
	int32 MaxHeightM = 0;
	FString Generator;
	/** Selected archetype ids in city json order (role picks, then reconciled business entries). */
	TArray<FString> ArchetypeIds;
	/** role -> archetype (library) id, in city json insertion order. */
	TArray<TPair<FString, FString>> ArchetypeRoles;
	FVector2D GroundWaterMinM = FVector2D::ZeroVector;
	FVector2D GroundWaterMaxM = FVector2D::ZeroVector;
	double GroundWaterCellCm = 50.0;
	FVector2D RainCoverMinM = FVector2D::ZeroVector;
	FVector2D RainCoverMaxM = FVector2D::ZeroVector;
	TArray<FMACityWave3Lot> Wave3Lots;
	TArray<FMACityCover> Cover;
	TArray<FMACityClutter> Clutter;
	TArray<FMACityProp> Props;
	TArray<FMACitySettlementMeta> Settlements;
	TArray<FMACityPoiMeta> Pois;
	TArray<FString> Gaps;
	TArray<FString> Notes;
	/** surfaces.water: largest water polygon, all water polygons, then the grouped waters. */
	TArray<FVector2D> WaterPolygon;
	TArray<TArray<FVector2D>> WaterPolygons;
	TArray<FMACityWaterGroup> Waters;
	TArray<FMACityRiver> Rivers;
	TArray<FMACityCoastSegment> CoastSegments;
	TArray<TArray<FVector2D>> LandPolygons;
	TArray<TArray<FVector2D>> UrbanPolygons;
	TArray<FVector2D> UrbanOutline;
	TArray<FMACityWall> MilitaryWalls;
	FVector2D GateAtM = FVector2D::ZeroVector;
	double GateWidthM = 12.0;
	FVector2D GateFacing = FVector2D(1.0, 0.0);
	TArray<FMACityFarmRegion> FarmRegions;

	/** Reads a city.json (UTF-8). Returns false (and logs one warning) on a missing or unreadable file. */
	bool LoadFromJson(const FString& Path);

	/** Counts for logs and checks: buildings, doors, roads, plazas, farms, trees, lamps, barricades. */
	FString Summary() const;
};
