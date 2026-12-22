// P367: how looted each building of the seeded city is (five levels: 0, 25, 50, 75, 100 %), and what that does.
//
// The level is data of the city (FMACityBuilding::Looted, 0..4), made from the city's seed and the building's id, so
// it is the same on every machine and in every save. The weights by building type and district are in the ini
// ([/Script/MakeAlive.MACityLootedSettings] in DefaultGame.ini). What it decides:
//   containers  a share is already searched (their _open / _empty model); the others hold less (server)
//   furniture   from 75 % some light pieces are shoved and tipped over
//   surfaces    wear and dirt in the interior shader (City/Runtime/MACityInteriorLook)
//   litter      things on the floor, on this machine only (City/Runtime/MACityLootedLitter)
//
// -MALootedForce=N (or MA.City.LootedForce) gives every building level N (0..4), for pictures and checks.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "MACityLooted.generated.h"

class AActor;
class ALootContainer;
class UStaticMesh;
class UWorld;
struct FMACityBuilding;
struct FMACityLayout;
struct FMACityLibraryEntry;

/** Weights of the five levels for one type of building. */
USTRUCT()
struct MAKEALIVE_API FMACityLootedWeights
{
	GENERATED_BODY()

	/** The library entry's program (supermarket, police...), else its use (residential, commercial...), or "default". */
	UPROPERTY(Config) FString Type;
	UPROPERTY(Config) float L0 = 1.f;
	UPROPERTY(Config) float L25 = 1.f;
	UPROPERTY(Config) float L50 = 1.f;
	UPROPERTY(Config) float L75 = 1.f;
	UPROPERTY(Config) float L100 = 1.f;
};

/** Tilts the weights of one district: weight[i] *= Tilt^(i - 2), so above 1 leans to looted. */
USTRUCT()
struct MAKEALIVE_API FMACityLootedDistrict
{
	GENERATED_BODY()

	/** FMACityBuilding::WorldDistrict; "" is the countryside. */
	UPROPERTY(Config) FString District;
	UPROPERTY(Config) float Tilt = 1.f;
};

UCLASS(Config = Game, DefaultConfig)
class MAKEALIVE_API UMACityLootedSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	UPROPERTY(Config, EditAnywhere, Category = "Looted") TArray<FMACityLootedWeights> Weights;
	UPROPERTY(Config, EditAnywhere, Category = "Looted") TArray<FMACityLootedDistrict> Districts;

	/** Per level 0..4: the share of containers found already searched. */
	UPROPERTY(Config, EditAnywhere, Category = "Looted") TArray<float> SearchedShare;
	/** Per level 0..4: the chance a rolled stack is still in an unsearched container. */
	UPROPERTY(Config, EditAnywhere, Category = "Looted") TArray<float> KeepShare;

	/** Furniture that may be shoved and tipped: a piece whose model name contains one of these. */
	UPROPERTY(Config, EditAnywhere, Category = "Looted") TArray<FString> Tippable;
	/** Per level 0..4: the chance a tippable piece lies on its side. */
	UPROPERTY(Config, EditAnywhere, Category = "Looted") TArray<float> TipShare;
};

namespace MACityLooted
{
	constexpr int32 Levels = 5;

	/** Sets FMACityBuilding::Looted on every building and logs one CITYLOOTED line. */
	MAKEALIVE_API void Assign(FMACityLayout& Layout);

	/** Assign, then dress the spawned city: interior surfaces and litter. MACityRuntime calls this once. */
	MAKEALIVE_API void Apply(UWorld* World, FMACityLayout& Layout, const TArray<TObjectPtr<AActor>>& Spawned);

	/** Buildings per level. */
	MAKEALIVE_API void Count(const FMACityLayout& Layout, int32 (&Out)[Levels]);

	/** A stable hash of one thing in one building: the same on every machine. */
	MAKEALIVE_API uint32 Hash(int32 CitySeed, const FString& BuildingId, uint32 Salt);

	/** The building's seed for its rooms (0..65535), and one room's level: the building's, now and then one more or
	 *  less. MACityInteriorLook's shader computes the same numbers. */
	MAKEALIVE_API uint32 RoomSeed(int32 CitySeed, const FString& BuildingId);
	MAKEALIVE_API int32 RoomLevel(int32 BuildingLevel, uint32 Seed, int32 RoomIndex);

	/** Shoves or tips one furniture piece of a looted building. World is its transform as placed. */
	MAKEALIVE_API void Disturb(FTransform& World, int32 CitySeed, const FMACityBuilding& B,
		const FMACityLibraryEntry& Entry, int32 ItemIndex, const UStaticMesh* Mesh);

	/** A container just placed (server only): already searched, or with less left in it. */
	MAKEALIVE_API void ApplyToContainer(ALootContainer& Container, int32 CitySeed, const FMACityBuilding& B, int32 ItemIndex);
}
