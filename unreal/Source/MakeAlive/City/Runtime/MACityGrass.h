// The grass round the camera (P320): modelled blade clumps (P141's kits in /Game/CityKit/Grass) stood on the ground
// cell by cell as the camera moves, full ones near, thinner low ones further out, none beyond. Where and what comes
// from FMACityGroundMap. MA.City.Grass 0 off, 1 low, 2 high (the options page's Grass).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "City/Generate/MACityGroundMap.h"
#include "MACityGrass.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMesh;

UCLASS()
class MAKEALIVE_API AMACityGrass : public AActor
{
	GENERATED_BODY()

public:
	AMACityGrass();

	/** The map must outlive the actor. */
	void Init(const FMACityGroundMap* InMap);

	virtual void Tick(float DeltaTime) override;

private:
	static constexpr int32 Kinds = 4;

	struct FCell
	{
		/** One per kind and detail level, made when first needed. */
		UInstancedStaticMeshComponent* Comps[Kinds * 2] = {};
		int32 Count = 0;
		bool bNear = false;
	};

	void Fill(const FIntPoint& At, FCell& Cell);
	void Release(FCell& Cell);
	UInstancedStaticMeshComponent* Component(FCell& Cell, int32 Kind, bool bNear);

	const FMACityGroundMap* Map = nullptr;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMesh>> Meshes;

	UPROPERTY()
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Made;

	/** The clump materials (MI_CityBlade_*) with their tints moved to muted olive and straw at run time. */
	UPROPERTY()
	TMap<TObjectPtr<UMaterialInterface>, TObjectPtr<UMaterialInstanceDynamic>> Muted;

	UMaterialInterface* Mute(UMaterialInterface* Base);

	TMap<FIntPoint, FCell> Cells;
	/** Components of cells that dropped out, for the next ones. */
	TArray<UInstancedStaticMeshComponent*> Spare[Kinds * 2];
	TArray<FIntPoint> Pending;
	FVector2D SeenFrom = FVector2D(1e12, 1e12);
	int32 Level = -1;
	bool bSaid = false;
};
