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
	/** Placement: world position of the building's origin in city metres (x east, y up, z south). */
	FVector OriginM = FVector::ZeroVector;
	/** Rotation about the up axis in degrees (city json placed.rot_y). */
	double RotationYDeg = 0.0;
	/** Wall height from the floor (metres) and absolute top (floor + height + parapet, metres). */
	double HeightM = 0.0;
	double TopM = 0.0;
	bool bMainStreet = false;
	TArray<FMACityDoor> Doors;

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
	bool bFarmTrack = false;
	bool bMainStreet = false;
	FString WorldClass;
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

/** One barricade piece (tools/buildings/barricades.py -> city.json barricades.items). */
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
	TArray<FMACityPlaza> Plazas;
	TArray<FMACityFarm> Farms;
	TArray<FMACityTree> Forest;
	TArray<FMACityLamp> Lamps;
	TArray<FMACityBarricade> Barricades;

	/** Reads a city.json (UTF-8). Returns false (and logs one warning) on a missing or unreadable file. */
	bool LoadFromJson(const FString& Path);

	/** Counts for logs and checks: buildings, doors, roads, plazas, farms, trees, lamps, barricades. */
	FString Summary() const;
};
