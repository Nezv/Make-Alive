// Generated-city runtime metadata (tools/P242_City_WaveFour/world/city_gen.py -> models/city/city.json).
//
// The Unreal map is still built offline by tools/unreal/build_street.py; this world subsystem does not
// generate geometry. It loads the metadata the generator writes beside the layout (seed, name, spawn,
// settlements, districts, POIs) so game code can query a generated city instead of the old hard-coded
// Barkhead anchors. Missing or unreadable city.json is not an error: the subsystem stays empty and logs one
// line, so the legacy Barkhead build keeps working unchanged.
//
// Console: MA.City.Info, MA.City.Reload.
#pragma once

#include "CoreMinimal.h"
#include "Engine/World.h"
#include "Subsystems/WorldSubsystem.h"
#include "MACitySubsystem.generated.h"

class UWorld;
struct FMACityLayout;

USTRUCT(BlueprintType)
struct FMACityDistrict
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	FName Type;

	/** city_layout-compatible district id (centre, old_town, northway, charforge, pear_harbour, west_district, the_star). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	FName LegacyId;

	/** District cell centre in the city's local metres (x east, z south); Unreal cm = (x, z) * 100 on the ground. */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	FVector2D CentreM = FVector2D::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	int32 Cells = 0;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	float SharePct = 0.f;
};

USTRUCT(BlueprintType)
struct FMACitySettlement
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	FString Id;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	FString Name;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	FString Type;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	FVector2D CentreM = FVector2D::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	float AreaKm2 = 0.f;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	float RadiusM = 0.f;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	bool bLargest = false;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	TArray<FMACityDistrict> Districts;
};

USTRUCT(BlueprintType)
struct FMACityPoi
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	FString Id;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	FString Type;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	FString Label;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	FString Name;

	/** Point in local metres (x east, z south). */
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	FVector2D AtM = FVector2D::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|City")
	FString SettlementId;
};

UCLASS()
class MAKEALIVE_API UMACitySubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMACitySubsystem* Get(const UWorld* World)
	{
		return World ? World->GetSubsystem<UMACitySubsystem>() : nullptr;
	}

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	/** True when city.json was written by tools/P242_City_WaveFour/world/city_gen.py (has "generated_by"). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|City")
	bool IsGeneratedCity() const { return bGenerated; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|City")
	bool IsLoaded() const { return bLoaded; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|City")
	int32 GetCitySeed() const { return CitySeed; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|City")
	FString GetCityName() const { return CityName; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|City")
	FString GetSourceRegion() const { return SourceRegion; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|City")
	FString GetTargetSettlementId() const { return TargetSettlementId; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|City")
	FVector GetSpawnLocation() const { return SpawnLocation; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|City")
	TArray<FMACitySettlement> GetSettlements() const { return Settlements; }

	UFUNCTION(BlueprintPure, Category = "MakeAlive|City")
	TArray<FMACityPoi> GetPois() const { return Pois; }

	/** Every district of every settlement in the crop, flattened and sorted by settlement then type. */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|City")
	TArray<FMACityDistrict> GetAllDistricts() const;

	/** Legacy district id nearest to a world location (cm), for persona/zombie district lookups. */
	UFUNCTION(BlueprintCallable, Category = "MakeAlive|City")
	FName GetDistrictIdAtWorld(const FVector& WorldLocation) const;

	/** Point in the city's local ground metres (x east, z south) for a world location (cm). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|City")
	FVector2D WorldToCityMetres(const FVector& WorldLocation) const;

	UFUNCTION(BlueprintCallable, Category = "MakeAlive|City")
	bool Reload();

	/** P291: feed this subsystem from a runtime city layout instead of city.json. Seed, name, region,
	 *  target settlement and spawn come from the layout; settlements and POIs come from its metadata
	 *  when it carries any (layout metadata is otherwise left as loaded). True when fed. Plain C++:
	 *  FMACityLayout is not a UStruct. */
	bool SetFromRuntimeLayout(const FMACityLayout& Layout);

	/** True while the loaded city came from SetFromRuntimeLayout (a Reload takes it back to city.json). */
	UFUNCTION(BlueprintPure, Category = "MakeAlive|City")
	bool IsRuntimeCity() const { return bRuntimeCity; }

	void LogSummary() const;

private:
	bool LoadCityJson();
	FString FindCityJsonPath() const;

	int32 CitySeed = 0;
	bool bGenerated = false;
	bool bLoaded = false;
	FString CityName;
	FString SourceRegion;
	FString TargetSettlementId;
	FString LoadedPath;
	bool bRuntimeCity = false;
	FVector SpawnLocation = FVector::ZeroVector;
	TArray<FMACitySettlement> Settlements;
	TArray<FMACityPoi> Pois;
};
