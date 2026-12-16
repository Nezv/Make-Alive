// The pieces both halves of the runtime city spawner are built from (MACityRuntime.cpp, MACityRuntimeWater.cpp).
#pragma once

#include "CoreMinimal.h"

class AActor;
class UHierarchicalInstancedStaticMeshComponent;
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
	/** A unit cube as a strip from A to B (city metres), its top at TopM. */
	FTransform SlabTransform(const FVector2D& A, const FVector2D& B, double WidthM, double TopM, double ThickM);
	FTransform RectSlabTransform(double X0, double Z0, double X1, double Z1, double TopM, double ThickM);
}
