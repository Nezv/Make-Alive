#pragma once

#include "CoreMinimal.h"
#include "Engine/StaticMeshActor.h"
#include "Loot.generated.h"

/** A piece of storage (S115): placed shut and full; searched, it shows its open, empty model, so it is seen to be
 *  looted. tools/unreal/rooms.py places them. Nothing is taken yet: there is no inventory. */
UCLASS()
class ALootContainer : public AStaticMeshActor
{
	GENERATED_BODY()

public:
	ALootContainer();

	/** The same piece, looted. */
	UPROPERTY(EditAnywhere, Category = "Loot") TObjectPtr<UStaticMesh> LootedMesh;

	bool IsLooted() const { return bLooted; }
	void Search();
	/** The unsearched container reached from From looking along Forward: the nearest within arm's length, in front,
	 *  with no wall between. Null if there is none. */
	static ALootContainer* Reached(const UWorld* World, const FVector& From, const FVector& Forward, const AActor* Self);

private:
	bool bLooted = false;
};
