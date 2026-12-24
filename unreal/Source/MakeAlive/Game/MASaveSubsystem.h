// P119: saving and Load Game. The city is made again from its seed, so a save holds the seed and only what changed:
// time of day; each survivor (MASaveSurvivor) with their place, orders, guns and car; doors, panes, searched
// containers and dropped packs (FMASaveWorld); cars that were driven or pushed. Zombies are not saved: the director
// fills the streets round the survivors again, as in a new game (none nearer than 12 m).
//
// A game is saved only when it came through the menu (New Game or Load Game), so probes and test maps write nothing:
// every MA.Save.IntervalSeconds, when a survivor dies, and on leaving the city (main menu, quit, closing the window).
// Never while nobody who still stands is alive; the group's death deletes the save.
//
// Console: MA.Save.Now, MA.Save.IntervalSeconds.
#pragma once

#include "CoreMinimal.h"
#include "Async/Future.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Tickable.h"
#include "MASaveSubsystem.generated.h"

class AMADrivableVehicle;
class AMAGameState;
class AMAZombieCharacter;
class ASurvivorCharacter;
class FJsonObject;
class FMASaveWorld;
struct FMAPlagueTurnedInfo;

UCLASS()
class MAKEALIVE_API UMASaveSubsystem : public UGameInstanceSubsystem, public FTickableGameObject
{
	GENERATED_BODY()

public:
	UMASaveSubsystem();
	virtual ~UMASaveSubsystem() override;

	static UMASaveSubsystem* Get(const UWorld* World);

	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickableWhenPaused() const override { return true; }
	virtual ETickableTickType GetTickableTickType() const override { return IsTemplate() ? ETickableTickType::Never : ETickableTickType::Always; }
	virtual UWorld* GetTickableGameObjectWorld() const override;

	// ---- the menu --------------------------------------------------------------------------------------------------

	/** New Game: a slot of its own. */
	void BeginNewGame();
	/** Load Game: reads the slot and hands its seed to the city build. False when it cannot be read; the caller opens
	 *  the city map when true. */
	bool BeginLoad(FName Slot);

	// ---- the street mode -------------------------------------------------------------------------------------------

	bool HasSavedCommunity(const UWorld* In) const { return Loading.IsValid() && In == City.Get(); }
	/** Spawns and registers the saved survivors: the living with their AI and orders, the dead as dead. */
	void SpawnSavedCommunity(AMAGameState& GameState);
	/** The survivor who was controlled when the game was saved, for the first player. */
	ASurvivorCharacter* PreferredSurvivor() const { return Preferred.Get(); }

	// ---- state ----------------------------------------------------------------------------------------------------

	/** The city stands, the survivors are in it and, after a load, all of it is restored: from here on it is saved. */
	bool IsRunInPlay() const { return bInPlay; }
	FName GetSlot() const { return Slot; }
	/** Writes the game to its slot. bWait: on the disk when this returns. False when there is nothing to save. */
	bool SaveNow(const TCHAR* Why, bool bWait);
	/** The game as SaveNow would write it; empty outside a run. */
	FString GameAsText();

private:
	void HandleWorldMade(UWorld* World, const UWorld::InitializationValues Values);
	void HandleWorldTearDown(UWorld* World);
	void LeaveWorld();
	void TryBegin(UWorld& World);
	void FinishPending(UWorld& World);
	void ReportRestore(UWorld& World);
	/** No survivor who stands has health left: a save now would be of the group's death. */
	bool IsGroupDying(const AMAGameState& GameState) const;
	TSharedPtr<FJsonObject> Gather(UWorld& World);
	TSharedRef<FJsonObject> GatherSurvivor(AMAGameState& GameState, ASurvivorCharacter& Survivor);
	void WaitForWrite();

	void HandleFallen(ASurvivorCharacter* Survivor, uint8 Cause);
	void HandleWiped();
	void HandleTurnedDown(AMAZombieCharacter* Zombie, const FMAPlagueTurnedInfo& Info);

	FName Slot;
	TSharedPtr<FJsonObject> Loading; // the saved game, from BeginLoad until the city has all of it
	TSharedPtr<FMASaveWorld> World_;
	TWeakObjectPtr<UWorld> City;
	FDelegateHandle SpawnedHandle, MadeHandle, TearDownHandle;
	TFuture<bool> Writing;

	bool bInPlay = false;
	bool bSpawned = false;     // the saved survivors are in the world
	bool bReported = false;
	float SinceSave = 0.f;
	float SaveSoon = -1.f;     // seconds until an extra save (a new game's first, a death); below 0: none
	float ReportWait = 0.f;

	TWeakObjectPtr<ASurvivorCharacter> Preferred;
	TArray<TWeakObjectPtr<ASurvivorCharacter>> Restored; // in the saved order
	TArray<TSharedPtr<FJsonObject>> RestoredData;        // beside Restored
	TMap<TWeakObjectPtr<ASurvivorCharacter>, TSharedPtr<FJsonObject>> PendingGuns;
	TArray<TPair<TWeakObjectPtr<ASurvivorCharacter>, TWeakObjectPtr<AMADrivableVehicle>>> PendingDrivers; // to be seated
	TArray<TSharedPtr<FJsonObject>> PendingCars; // the city has no such car (yet): carried into the next save
	TSet<FString> GearDropped;                   // turned survivors who were put down: their pack is on the ground
	float PendingSeconds = 0.f;
};
