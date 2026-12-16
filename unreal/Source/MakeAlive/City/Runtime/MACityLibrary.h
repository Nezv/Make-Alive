// P287: the baked building library as a data asset (/Game/CityLib/CityLibrary), written by
// tools/unreal/city_library.py from models/library/<id>.glb + <id>.json.
//
// Every entry is one of the 66 library buildings (P285): its drawn static mesh /Game/CityLib/<id>/<id>,
// its hidden, unseen collision mesh /Game/CityLib/<id>/<id>_col (the two-sided triangle soup of the
// source glb's -colonly nodes), and the sidecar data the runtime city needs (doors, stair and fire
// escape routes, fire escape hulls, rooms, furniture placements).
//
// Space: all positions and directions are in the building's own Unreal space, centimetres, relative to
// the building's origin (the library placement (0, 0, 0)): X east, Y = -lot y (north/south), Z up.
// The sidecars' lot-space plan (x, y) maps to local (x * 100, -y * 100), and lot-space (x, y, z_up) to
// local (x, -y, z_up) * 100. Furniture yaw stays the sidecar's Unreal yaw in degrees. Hull vertices are
// already in that space in the sidecars (prep.py's ue_cm).
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "UObject/SoftObjectPtr.h"
#include "MACityLibrary.generated.h"

class UStaticMesh;

/** One convex hull in local cm: the sidecar's collision hulls or fire-escape platform/rail/stair hulls. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMACityLibraryHull
{
	GENERATED_BODY()

	/** "fire_escape" for the fire-escape hulls (Kind is platform, rail or stair). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Group;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Kind;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	int32 Level = 0;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	bool bWalk = false;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	TArray<FVector> Verts;
};

/** One door, shopfront or inner doorway of the sidecar's collision.doors list, in local cm. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMACityLibraryDoor
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Id;

	/** door, shopfront, doorway, roof_door, balcony_door, garage. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Kind;

	/** outer, inner or roof. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Where;

	/** Floor level; -1 for a roof door (sidecar level null). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	int32 Level = 0;

	/** Centre of the opening, local cm. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FVector Position = FVector::ZeroVector;

	/** Unit vector along the wall (local X, Y). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FVector2D Along = FVector2D(1.0, 0.0);

	/** Unit vector through the wall (local X, Y). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FVector2D Normal = FVector2D(0.0, 1.0);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float Width = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float Height = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float Depth = 0.f;
};

/** A waypoint line (stair route or one fire-escape climb), local cm. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMACityLibraryRoute
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	TArray<FVector> Points;

	/** Stair route only: the roof height the route reaches, local cm Z. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float RoofZ = 0.f;
};

/** One fire escape's plan numbers (sidecar fire_escape.plan), lot space in metres. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMACityLibraryFireEscape
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	int32 Edge = -1;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float U0 = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float U1 = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float Depth = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float StairWidth = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float Run = 0.f;

	/** Platform heights, metres above the building origin. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	TArray<float> Levels;
};

/** One room of the sidecar's room graph, its plan polygon in local XY cm. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMACityLibraryRoom
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Id;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	int32 Floor = 0;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Kind;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Unit;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float Area = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	TArray<FVector2D> Polygon;
};

/** One link between two rooms (doorway or stair). */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMACityLibraryRoomLink
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString A;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString B;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Kind;
};

/** One furniture placement (populate.py) in local cm. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMACityLibraryFurniture
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Model;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Room;

	/** Default, Living, Kitchen, Office, Bedroom; empty when the sidecar has none. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Loot;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FVector At = FVector::ZeroVector;

	/** Unreal yaw in degrees, as populate.py wrote it (model front +Z at 0). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float Yaw = 0.f;
};

/** One library building: its two meshes and everything its sidecar says about it. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMACityLibraryEntry
{
	GENERATED_BODY()

	/** lib_001 .. lib_076 (the ids of models/library/library.json). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString BuildingId;

	/** /Game/CityLib/<id>/<id>: the drawn mesh (Nanite off, grey M_Building / M_Glass). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	TSoftObjectPtr<UStaticMesh> Mesh;

	/** /Game/CityLib/<id>/<id>_col: the unseen, two-sided collision mesh (complex-as-simple). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	TSoftObjectPtr<UStaticMesh> CollisionMesh;

	/** Footprint polygon, local XY cm (building space, placement origin at 0). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	TArray<FVector2D> Footprint;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Use;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Sector;

	/** "", supermarket, police, military, school, hospital, burger, convenience, pizza. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Program;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Shape;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	int32 Floors = 0;

	/** Wall top above the origin, metres (library.json entry height). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float HeightM = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float FloorHeightM = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float GroundHeightM = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float FootprintWidthM = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	float FootprintDepthM = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	TArray<FMACityLibraryDoor> Doors;

	/** False when the building has no inner stair (sidecar stairs.route is null). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	bool bHasStairRoute = false;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FMACityLibraryRoute StairRoute;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	TArray<FMACityLibraryRoute> FireEscapeClimbs;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	TArray<FMACityLibraryFireEscape> FireEscapes;

	/** The fire escapes' platform/rail/stair hulls (the _col mesh has none: those nodes are drawn only). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	TArray<FMACityLibraryHull> FireEscapeHulls;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	TArray<FMACityLibraryRoom> Rooms;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	TArray<FMACityLibraryRoomLink> RoomLinks;

	/** The room entered from the street (sidecar rooms.entry). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString EntryRoom;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	TArray<FMACityLibraryFurniture> Furniture;

	const UStaticMesh* LoadMesh(bool bCollision) const;
};

/** /Game/CityLib/CityLibrary: every library building by id. */
UCLASS(BlueprintType)
class MAKEALIVE_API UMACityLibrary : public UDataAsset
{
	GENERATED_BODY()

public:
	/** The asset's package path. */
	static const TCHAR* AssetPath() { return TEXT("/Game/CityLib/CityLibrary"); }

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	int32 Version = 1;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	FString Generator;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "MakeAlive|CityLibrary")
	TArray<FMACityLibraryEntry> Entries;

	/** The entry with this id, or null. */
	const FMACityLibraryEntry* Find(const FString& BuildingId) const;
};
