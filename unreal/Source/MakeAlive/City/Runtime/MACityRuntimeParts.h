// The pieces both halves of the runtime city spawner are built from (MACityRuntime.cpp, MACityRuntimeWater.cpp).
#pragma once

#include "CoreMinimal.h"

class AActor;
class UHierarchicalInstancedStaticMeshComponent;
class UMaterialInterface;
class UMeshComponent;
class UObject;
class UStaticMesh;
class UWorld;

namespace MACityParts
{
	/** An engine basic shape (Cube, Cylinder): 100 cm on each side. */
	UStaticMesh* LoadBasicShape(const TCHAR* Name);
	/** An empty actor with a movable root, tagged MACityRuntime, to hang one stage's components on. */
	AActor* SpawnStageActor(UWorld* World);
	UHierarchicalInstancedStaticMeshComponent* MakeHism(AActor* Actor, const FString& Name, UStaticMesh* Mesh,
		const TCHAR* Profile, bool bVisible, bool bCastShadow);
	/** One of the city kit's ground surfaces (tools\unreal\city_kit.py: "Grass", "Asphalt", ...) on the component. */
	void Dress(UMeshComponent* Comp, const TCHAR* Surface);
	/** The kit material for a surface, with its parameters moved at run time to the weathered look (dark urban asphalt,
	 *  jointed and cracked concrete slabs) without rebuilding the kit's assets. A dynamic instance owned by Outer; Base
	 *  back if Surface has no override (Grass, Lawn, Pasture and Dirt keep M_CityLand's own tints). */
	UMaterialInterface* Weather(UMaterialInterface* Base, UObject* Outer, const TCHAR* Surface);
	/** A grass clump material (MI_CityBlade_*) with its tint moved from saturated green to cool olive and straw; Base
	 *  back if it is not one. A dynamic instance owned by Outer. */
	UMaterialInterface* MutedBlade(UMaterialInterface* Base, UObject* Outer);
	/** A unit cube as a strip from A to B (city metres), its top at TopM. */
	FTransform SlabTransform(const FVector2D& A, const FVector2D& B, double WidthM, double TopM, double ThickM);
	FTransform RectSlabTransform(double X0, double Z0, double X1, double Z1, double TopM, double ThickM);
}
