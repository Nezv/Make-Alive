#pragma once

#include "CoreMinimal.h"
#include "Engine/StaticMeshActor.h"
#include "Loot.generated.h"

class ALootContainer;
class UMALootTableData;

/** A container was searched, and by whom (null: nobody, as from the console). Told where the search is decided: on
 *  the server only. */
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnLootSearched, ALootContainer*, AActor*);

/** A piece of storage (S115): placed shut and full; searched, it shows its open, empty model, so it is seen to be
 *  looted. tools/unreal/rooms.py places them. Nothing is taken yet: there is no inventory.
 *  The server decides that it is searched; every player sees it (S122). */
UCLASS()
class MAKEALIVE_API ALootContainer : public AStaticMeshActor
{
	GENERATED_BODY()

public:
	ALootContainer();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** The same piece, looted. */
	UPROPERTY(EditAnywhere, Category = "Loot") TObjectPtr<UStaticMesh> LootedMesh;

	/** Which table says what is in it (resolved via MAData::FindLootTable when LootTable is unset). */
	UPROPERTY(EditAnywhere, Category = "Loot") FName LootTableId = FName(TEXT("Default"));

	/** Optional direct reference to a loot table asset; overrides LootTableId when set. */
	UPROPERTY(EditAnywhere, Category = "Loot")
	TSoftObjectPtr<UMALootTableData> LootTable;

	/** P241: searchable with no LootedMesh to swap to (a vehicle spot has nothing to show open): searching only
	 *  marks it looted. Off for placed furniture, whose searched state must stay visible. */
	UPROPERTY(EditAnywhere, Category = "Loot")
	bool bAllowSearchWithoutLootedMesh = false;

	/** P241: Reached does not stop at a shell between the searcher and this container (the hull and glass of the
	 *  vehicle a spot sits in, inside arm's length). Off for placed furniture. */
	UPROPERTY(EditAnywhere, Category = "Loot")
	bool bReachableThroughShell = false;

	/** Resolves LootTable, then LootTableId via MAData, then "Default". Null if no authored tables exist yet. */
	const UMALootTableData* ResolveLootTable() const;

	/** The box Reached measures to: this mesh's bounds, unless a subclass carries its own reach box. */
	virtual FBox GetReachBox() const;

	FOnLootSearched OnLootSearched;

	bool IsLooted() const { return bLooted; }
	/** Searches it for Interactor. True if that was done now: false on a client, or if there was nothing to search. */
	bool TrySearch(AActor* Interactor);
	void Search();
	/** The unsearched container reached from From looking along Forward: the nearest within arm's length, in front,
	 *  with no wall between. Null if there is none. */
	static ALootContainer* Reached(const UWorld* World, const FVector& From, const FVector& Forward, const AActor* Self);

private:
	UPROPERTY(ReplicatedUsing = OnRep_Looted)
	bool bLooted = false;

	/** Shows the looted model. */
	UFUNCTION()
	void OnRep_Looted();
};
