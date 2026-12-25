// P369: the farm plots as real fields. Each crop field gets one crop from the city's seed and the plot's id (maize,
// wheat, sunflowers, sorghum, soy, cabbages, pumpkins, stubble or freshly ploughed earth; neighbours differ), bare
// soil with furrows along the plot's row angle, a headland and weeds at its edges. Orchards get rows of fruit trees,
// pastures bales. The plants are streamed round the camera: whole plants near, picture cards of the same tiles further
// out, one textured canopy per field beyond; each pixel is handed from one level to the next by distance, so nothing
// pops. MA.City.Crops 0 hides the plants (not the soil). The meshes are /Game/CityKit/Farms
// (tools/P369_Fields_WaveOne), whose spacings and sizes this file's table repeats.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "City/Generate/MACityLayout.h"
#include "Subsystems/WorldSubsystem.h"
#include "MACityCrops.generated.h"

class UHierarchicalInstancedStaticMeshComponent;
class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UProceduralMeshComponent;
class UStaticMesh;

/** The first eight have plants, in the order of the meshes. */
enum class EMACrop : uint8 { Corn, Wheat, Sunflower, Sorghum, Soy, Cabbage, Pumpkin, Stubble, Ploughed, Orchard, Pasture };

/** One farm plot and what grows in it. Metres in the city's ground plane (x east, y here is the city's z). */
struct FMACityField
{
	FString Id;
	EMACrop Crop = EMACrop::Ploughed;
	TArray<FVector2D> Polygon;
	FBox2D Box = FBox2D(ForceInit);
	/** Unit vectors along the rows and across them; a point is (u, v) = (P . Along, P . Perp). */
	FVector2D Along = FVector2D(1.0, 0.0);
	FVector2D Perp = FVector2D(0.0, 1.0);
	double YM = 0.0;
	double YawDeg = 0.0;
	int32 Seed = 0;
	/** Lanes trampled through the crop: v = X + Y * u. */
	TArray<FVector2D> Lanes;
	/** The footprints of the buildings that stand in the plot (a farmstead's house and barn): nothing grows in them. */
	TArray<TArray<FVector2D>> Houses;

	/** Metres to the nearest edge; negative outside the polygon. Margin: how wide the headland is along that edge. */
	double EdgeDistance(const FVector2D& P, double* Margin = nullptr) const;
	/** Inside where the crop stands: clear of the headland (wide where the rows end, narrow along them) and of the
	 *  buildings. */
	bool Planted(const FVector2D& P) const;
	/** In a building of the plot, or nearer than this to one. */
	bool ByHouse(const FVector2D& P, double ClearM) const;
};

class AMACityCrops;

/** Where a world's fields are found. */
UCLASS()
class MAKEALIVE_API UMACityCropsSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	TWeakObjectPtr<AMACityCrops> Crops;
};

UCLASS(Config = Game)
class MAKEALIVE_API AMACityCrops : public AActor
{
	GENERATED_BODY()

public:
	AMACityCrops();

	/** The fields of the city, planted. Null (one Error logged) when the kit's farm meshes are not there. */
	static AMACityCrops* Spawn(UWorld* World, const FMACityLayout& Layout);

	/** The world's fields, or null. */
	static AMACityCrops* Of(const UWorld* World);

	/** How much of a zombie's sight reaches somebody standing here: 1 in the open, little inside a tall crop, and in a
	 *  low one only when crouched. Bullets are not stopped. */
	static float StealthScale(const UWorld* World, const FVector& Location, bool bCrouched);

	virtual void Tick(float DeltaTime) override;

private:
	/** Near: whole plants. Mid: the same tiles as picture cards. */
	enum ETier { Near, Mid, Tiers };

	struct FCell
	{
		TArray<TPair<int32, UInstancedStaticMeshComponent*>> Comps;
		int32 Count = 0;
	};

	bool Load();
	void Plan(const FMACityLayout& Layout);
	void BuildGround();
	void BuildCanopies();
	void BuildStanding();
	void Stream(int32 Tier, const FVector2D& Eye);
	void Fill(int32 Tier, const FIntPoint& At, FCell& Cell);
	void Release(int32 Tier, FCell& Cell);
	UInstancedStaticMeshComponent* Component(int32 Tier, int32 Mesh);
	UHierarchicalInstancedStaticMeshComponent* Standing(const TCHAR* Name, UStaticMesh* Mesh, bool bCollides, bool bShadow);

	TArray<FMACityField> Fields;

	/** The content folder of the farm meshes and materials (DefaultGame.ini). */
	UPROPERTY(Config)
	FString KitFolder;

	/** By the mesh indices of MACityCrops.cpp. */
	UPROPERTY()
	TArray<TObjectPtr<UStaticMesh>> Meshes;

	UPROPERTY()
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Made;

	/** The far canopies, hidden with the plants. */
	UPROPERTY()
	TArray<TObjectPtr<UProceduralMeshComponent>> Canopies;

	TMap<FIntPoint, FCell> Cells[Tiers];
	TMap<int32, TArray<UInstancedStaticMeshComponent*>> Spare[Tiers];
	TArray<FIntPoint> Pending[Tiers];
	FVector2D SeenFrom[Tiers] = { FVector2D(1e12, 1e12), FVector2D(1e12, 1e12) };
	bool bSaid[Tiers] = {};
	bool bShown = true;
};
