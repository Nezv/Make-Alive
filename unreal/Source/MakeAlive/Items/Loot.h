#pragma once

#include "CoreMinimal.h"
#include "Engine/StaticMeshActor.h"
#include "Interaction/MAInteractable.h"
#include "Items/MALootSettings.h"
#include "Loot.generated.h"

class ALootContainer;
class UMALootTableData;
class UStaticMeshComponent;
class UTextRenderComponent;
struct FMALootStack;

/** A container was searched, and by whom (null: nobody, as from the console). Told where the search is decided: on
 *  the server only. */
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnLootSearched, ALootContainer*, AActor*);

/** P325: the scavenging of a container made a noise (the hook; what hears it comes later). Range in metres,
 *  loudness 0..1. Told on the server, once at the start and then every NoiseIntervalSeconds. */
DECLARE_MULTICAST_DELEGATE_FourParams(FOnScavengeNoise, ALootContainer*, AActor*, float, float);

/** P325: one item lying in an opened prop, to be taken. Location/Rotation in the prop's own frame. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMALootItemSlot
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Loot") FName ItemId;
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Loot") FText DisplayName;
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Loot") int32 Quantity = 0;
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Loot") FMALootSpot Spot;
	UPROPERTY(BlueprintReadOnly, Category = "MakeAlive|Loot") bool bTaken = false;
};

/** A piece of storage (S115): placed shut and full; searched, it shows its open, empty model, so it is seen to be
 *  looted. tools/unreal/rooms.py places them. The server decides that it is searched; every player sees it (S122).
 *
 *  P325, scavenging: a survivor's E starts a timed scavenge (ScavengeSeconds, a small countdown over the prop, a
 *  noise hook every NoiseIntervalSeconds); walking away stops it. Done, the prop opens and its items lie in it,
 *  each its own model, highlighted (bShowItems): PlacedLoot at its spots, then the loot table's roll at ItemSpots.
 *  E on an item takes it into the pack and it is gone from the prop. SearchIntoPack is the instant search
 *  (vehicle spots, the NPC leader): everything goes to the pack at once. */
UCLASS()
class MAKEALIVE_API ALootContainer : public AStaticMeshActor, public IMAInteractable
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

	/** P241: the search does not stop at a shell between the searcher and this container (the hull and glass of the
	 *  vehicle a spot sits in, inside arm's length). Off for placed furniture. */
	UPROPERTY(EditAnywhere, Category = "Loot")
	bool bReachableThroughShell = false;

	/** P325: seconds of scavenging before it opens; 0 opens at once. */
	UPROPERTY(EditAnywhere, Replicated, Category = "Loot|Scavenge", meta = (ClampMin = "0"))
	float ScavengeSeconds = 3.f;

	/** P325: how far the scavenging is heard, metres (handed to the noise hook). */
	UPROPERTY(EditAnywhere, Category = "Loot|Scavenge", meta = (ClampMin = "0"))
	float NoiseRangeMeters = 8.f;

	/** P325: 0..1, handed to the noise hook. */
	UPROPERTY(EditAnywhere, Category = "Loot|Scavenge", meta = (ClampMin = "0", ClampMax = "1"))
	float NoiseLoudness = 0.4f;

	/** P325: a noise at the start, then one every this many seconds; 0 only the first. */
	UPROPERTY(EditAnywhere, Category = "Loot|Scavenge", meta = (ClampMin = "0"))
	float NoiseIntervalSeconds = 1.f;

	/** P325: opened, its items lie in it to be taken one by one. Off: the old search, the loot goes straight to
	 *  the searcher's pack (vehicle spots). */
	UPROPERTY(EditAnywhere, Category = "Loot|Items")
	bool bShowItems = true;

	/** P325: rolls the loot table into ItemSpots when opened. */
	UPROPERTY(EditAnywhere, Category = "Loot|Items")
	bool bRollLootTable = true;

	/** P325: where rolled items lie, in order (prop frame, cm). Empty: on the top of the prop. */
	UPROPERTY(EditAnywhere, Category = "Loot|Items")
	TArray<FMALootSpot> ItemSpots;

	/** P325: always in it (the test loot). */
	UPROPERTY(EditAnywhere, Category = "Loot|Items")
	TArray<FMAPlacedLoot> PlacedLoot;

	/** P325: the scavenge and item values of a prop model (UMALootSettings). Before it is opened. */
	void ApplyProfile(const FMAPropLootProfile& Profile);
	/** P325: ApplyProfile with the settings' profile for this prop model, if there is one. True if found. */
	bool ApplyProfileFor(const FString& PropModel);

	/** P325: any container's scavenge noise, for whatever listens later. */
	static FOnScavengeNoise& OnAnyScavengeNoise();
	/** P325: any container opened by a scavenge (server), and by whom. */
	static FOnLootSearched& OnAnyScavengeDone();
	FOnScavengeNoise OnScavengeNoise;

	/** P325: starts the scavenge for Interactor (server). False when it is open, already being scavenged, or cannot
	 *  be opened. A zero ScavengeSeconds opens it now. */
	bool TryBeginScavenge(AActor* Interactor);
	void CancelScavenge();
	bool IsScavenging() const { return ScavengeStart >= 0.f && !bLooted; }
	/** 0..1, on every machine. */
	float ScavengeProgress() const;
	AActor* GetScavenger() const { return Scavenger; }

	const TArray<FMALootItemSlot>& GetItems() const { return Items; }
	int32 ItemsLeft() const;
	/** P325: takes item Index out (server). False if there is none or it was taken. */
	bool TakeItem(int32 Index, FMALootItemSlot& Out);
	/** P325: the item's world box: its model's, or a small one at its spot where nothing is drawn. */
	FBox ItemBox(int32 Index) const;
	/** P325: brightens one item's highlight (this machine only); INDEX_NONE for none. */
	void SetFocusedItem(int32 Index);
	/** P325: is Who still near enough for the scavenge to go on. */
	bool IsWithinReach(const AActor* Who) const;

	virtual void Tick(float DeltaSeconds) override;

	// P351: E, for every survivor: search or scavenge it shut, take its items open
	virtual void GetInteractions(const APawn& User, TArray<FMAInteractionOption>& Out) const override;
	virtual bool ExecuteInteraction(APawn& User, FName Verb, int32 Index) override;
	virtual void SetInteractionFocus(FName Verb, int32 Index) override { SetFocusedItem(Index); }

	/** Resolves LootTable, then LootTableId via MAData, then "Default". Null if no authored tables exist yet. */
	const UMALootTableData* ResolveLootTable() const;

	/** The box a search is measured to: this mesh's bounds, unless a subclass carries its own reach box. */
	virtual FBox GetReachBox() const;

	FOnLootSearched OnLootSearched;

	bool IsLooted() const { return bLooted; }

	/** P119, server: opened as a saved game left it, with what was still in it and what was taken, without a sound. */
	void Restore(const TArray<FMALootItemSlot>& Saved);

	/** P367: found already searched: the open model from the start, empty, no sound (server). */
	void SetAlreadyLooted();

	/** P367: the chance that each rolled stack is still there (1 = all of them). */
	float LootKeep = 1.f;
	/** Searches it for Interactor. True if that was done now: false on a client, or if there was nothing to search. */
	bool TrySearch(AActor* Interactor);
	void Search();
	/** Server: TrySearch, and all that is in it goes to Who's pack. False if it could not be searched, or Who has no pack. */
	bool SearchIntoPack(AActor* Who);

	/** The roll's stream: the same container in the same place rolls the same loot, in every run. */
	FRandomStream LootStream() const;

protected:
	/** P325: the noise hook: tells OnScavengeNoise and OnAnyScavengeNoise. Server. More on that later. */
	virtual void MakeScavengeNoise(AActor* Interactor);

private:
	UPROPERTY(ReplicatedUsing = OnRep_Looted)
	bool bLooted = false;

	/** Shows the looted model. */
	UFUNCTION()
	void OnRep_Looted();

	/** P325: server world time the scavenge began, -1 when none. */
	UPROPERTY(ReplicatedUsing = OnRep_Scavenge)
	float ScavengeStart = -1.f;
	UPROPERTY(Replicated)
	TObjectPtr<AActor> Scavenger;
	float LastNoise = -1.f;
	bool bRummaging = false; // this machine plays the scavenging

	UFUNCTION()
	void OnRep_Scavenge();
	void CompleteScavenge();
	void FillItems();
	float Now() const;

	UPROPERTY(ReplicatedUsing = OnRep_Items)
	TArray<FMALootItemSlot> Items;

	UFUNCTION()
	void OnRep_Items();

	/** One per item slot (null once taken); never replicated, made on each machine. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> ItemComps;
	UPROPERTY(Transient)
	TObjectPtr<UTextRenderComponent> TimerText;
	int32 FocusedItem = INDEX_NONE;
};
