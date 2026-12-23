// P367: what lies on the floor of a looted building: paper, cans, bottles, packets, clothes, books, dishes, rubble.
//
// Litter is only looked at: no collision, no part in navigation, made on each machine from the city's seed (the same
// litter everywhere), and only for the buildings near the view; it is taken away again when the view leaves. It stays
// inside its room's polygon, clear of doorways, stairs and furniture. The items and how much of them are in
// [/Script/MakeAlive.MACityLitterSettings] of DefaultGame.ini (meshes by tools/P367_Interiors_WaveOne).
#pragma once

#include "CoreMinimal.h"
#include "City/Generate/MACityLayout.h"
#include "Engine/DeveloperSettings.h"
#include "Subsystems/WorldSubsystem.h"
#include "MACityLootedLitter.generated.h"

class AActor;
class UMACityLibrary;
class UStaticMesh;
struct FMACityLibraryEntry;

/** One litter mesh and where it is found. */
USTRUCT()
struct MAKEALIVE_API FMACityLitterItem
{
	GENERATED_BODY()

	UPROPERTY(Config) TSoftObjectPtr<UStaticMesh> Mesh;
	/** Comma list: home, kitchen, bath, office, market, store, hospital, school, passage, eatery, guard. */
	UPROPERTY(Config) FString Places;
	/** How often against the others of the same place. */
	UPROPERTY(Config) float Weight = 1.f;
	/** Only from this looted level (1..4): rubble and broken things. */
	UPROPERTY(Config) int32 MinLevel = 1;
};

UCLASS(Config = Game, DefaultConfig)
class MAKEALIVE_API UMACityLitterSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	UPROPERTY(Config, EditAnywhere, Category = "Litter") TArray<FMACityLitterItem> Items;
	/** Things per square metre at level 0..4. */
	UPROPERTY(Config, EditAnywhere, Category = "Litter") TArray<float> Density;
	/** Where the furniture's meshes are: <PropFolder>/<model>/<model>, to keep litter out from under them. */
	UPROPERTY(Config, EditAnywhere, Category = "Litter") FString PropFolder;
	/** A building's litter is made when the view is this near, metres, and dropped 15 m farther. */
	UPROPERTY(Config, EditAnywhere, Category = "Litter") float NearM = 40.f;
	UPROPERTY(Config, EditAnywhere, Category = "Litter") int32 MaxPerBuilding = 1200;
	/** The most one room gets: a hall of 300 m2 is still littered all over. */
	UPROPERTY(Config, EditAnywhere, Category = "Litter") int32 MaxPerRoom = 250;
};

UCLASS()
class MAKEALIVE_API UMACityLitterSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickable() const override { return Buildings.Num() > 0; }

	/** The new city (its looted levels set); drops the old one's litter. */
	void SetCity(const FMACityLayout& Layout);

private:
	AActor* Make(const FMACityBuilding& B, const FMACityLibraryEntry& Entry, int32& OutCount);
	void Drop();
	UStaticMesh* Load(const TSoftObjectPtr<UStaticMesh>& Ref);
	UStaticMesh* Prop(const FString& Model);

	int32 Seed = 0;
	/** The looted buildings only. */
	TArray<FMACityBuilding> Buildings;
	/** Half the footprint's diagonal, cm, one per building. */
	TArray<float> Radius;
	float Since = 0.f;

	UPROPERTY() TObjectPtr<UMACityLibrary> Library;
	/** By index into Buildings; null where the building has none. */
	UPROPERTY() TMap<int32, TObjectPtr<AActor>> Made;
	UPROPERTY() TMap<FString, TObjectPtr<UStaticMesh>> Meshes;
};
