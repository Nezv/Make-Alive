// P292: New Game rolls the city. The dice screen (Modes.cpp) rolls a city seed beside the survivors
// (Dice::RollCitySeed, a Dev-page typed seed wins: MADevSpace::CitySeedOverride), shows it, and Start
// loads /Game/Maps/RuntimeCity instead of the baked Street map while [MACity] bRuntimeCity is on in
// DefaultGame.ini (default false: the baked street stays the default until Nez switches it).
//
// In the RuntimeCity world (an empty map: sky and the lighting rig, no buildings) this loader runs
// the runtime-city pipeline behind a progress screen, one stage per tick so the line can update:
//
//   Generate    MACityGen::Generate(seed) into FMACityLayout (P289)
//   Barricades  MABarricadeGen::Build fills Layout.Barricades (P290); the runtime spawner's own
//               barricade stage blockouts them and the gameplay stage places the real vehicles, so
//               MACityBarricades::Spawn is not called here (it would place a second set; wiring it
//               in place of the runtime blockouts is a one-line change in MACityRuntime.cpp, outside
//               the P292 claim)
//   Runtime     UMACityRuntimeSubsystem::SpawnFromLayout: ground, roads, pavements, buildings,
//               forest, lamps, barricade blockouts, navmesh (P286)
//   Gameplay    UMACityGameplaySubsystem::SpawnGameplayForRuntimeCity: doors, windows, climbs,
//               furniture/loot, vehicles, the PlayerStart (P291); also feeds UMACitySubsystem
//
// The map's game mode is AMACityRuntimeMode (below), which holds AStreetMode's BeginPlay - the
// survivor spawn - until the loader is done or failed, then begins the street mode as usual.
//
// Seed resolution for a load: the seed New Game carried over (USurvivorGroup.CitySeed), else
// -MACitySeed=, else the Dev-page typed seed, else 2611. Generation inputs resolve cmdline
// -MACityRules=/-MACityLibrary=, else Content/Authored/CityGen (world_rules.json, library.json and
// the sidecars, staged as UFS for the package), else the repository defaults in MACityGen.
//
// Console: MA.City.Load <seed> (start the staged build in this world).
// Commandlet: -run=MACityLoadCheck [-seed=N] runs the whole pipeline synchronously in a transient
// world (navmesh off) and logs CITYLOADCHECK with the stage times and the total.
#pragma once

#include "CoreMinimal.h"
#include "Commandlets/Commandlet.h"
#include "Game/Modes.h"
#include "Subsystems/WorldSubsystem.h"
#include "City/Generate/MACityLayout.h"
#include "MACityLoader.generated.h"

class APlayerController;
class STextBlock;
class SWidget;

namespace MACityLoader
{
	/** [MACity] bRuntimeCity in DefaultGame.ini (default false: the baked Street map stays). */
	MAKEALIVE_API bool IsRuntimeCityEnabled();

	/**
	 * P292: the city seed one dice roll shows: the Dev-page typed seed (MADevSpace), else -MACitySeed=,
	 * else the survivor seed itself (so -MASeed=2611 rolls city 2611 too), else a fresh Dice::RollCitySeed.
	 */
	MAKEALIVE_API int32 CitySeedForRoll(const UWorld* World, int32 SurvivorSeed);

	/**
	 * P315: the world routine for terrain work (-MAWorld; verify.py --world, play.ps1 -World): no dice screen,
	 * no survivors, no zombies; a fly camera over the city.
	 */
	MAKEALIVE_API bool IsWorldOnly();

	/**
	 * P315: false leaves out the buildings and everything in them. Always true in the normal game; the world
	 * routine reads [MAWorld] bBuildings (DefaultGame.ini). -MABuildings=0|1 wins over both.
	 */
	MAKEALIVE_API bool AreBuildingsDrawn();
}

/** The staged runtime-city build of one world (see the file header). Ticks only while a build runs. */
UCLASS()
class MAKEALIVE_API UMACityLoaderSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMACityLoaderSubsystem* Get(const UWorld* World)
	{
		return World ? World->GetSubsystem<UMACityLoaderSubsystem>() : nullptr;
	}

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickable() const override { return (bWantsRun && !bDone) || bRunning; }

	/** Starts (or restarts) the staged build for WithSeed in this world: MA.City.Load, and the RuntimeCity map. */
	void StartLoad(int32 WithSeed);

	bool IsRunning() const { return bRunning; }
	/** True once a build this loader owns finished or failed (the game mode may begin the survivors). */
	bool IsDone() const { return bDone; }
	bool HasFailed() const { return bFailed; }
	/** True while a build is wanted or running and not done yet: the game mode waits on this. */
	bool IsBusy() const { return (bWantsRun || bRunning) && !bDone; }
	int32 GetSeed() const { return Seed; }

private:
	enum class EStage : uint8
	{
		Generate,
		Barricades,
		Runtime,
		Gameplay,
		Done,
		Failed,
	};

	void RunGenerate();
	void RunBarricades();
	void RunRuntime();
	void RunGameplay();
	void Finish();
	void Fail(const FString& Error);
	FString StageLine() const;
	void EnsureProgressWidget();
	void SetProgressText(const FString& Text);
	void DropProgressWidget();

	EStage Stage = EStage::Generate;
	bool bWantsRun = false; // this world's map is /Game/Maps/RuntimeCity
	bool bRunning = false;
	bool bDone = false;
	bool bFailed = false;
	bool bStageAnnounced = false; // the progress line for Stage is up; run it next tick
	int32 Seed = 0;
	double StartSeconds = 0.0;
	double GenMs = 0.0, BarricadeMs = 0.0, RuntimeMs = 0.0, GameplayMs = 0.0;
	FString RulesPath, LibraryPath; // resolved generation inputs (empty = MACityGen repository defaults)
	FMACityLayout Layout;

	TSharedPtr<SWidget> ProgressWidget;
	TSharedPtr<STextBlock> ProgressText;
};

/**
 * RuntimeCity's game mode: AStreetMode with its BeginPlay held until the loader is done (or failed,
 * or after a long wait, so a broken build cannot soft-lock the player on the progress screen).
 * The survivors therefore spawn only once the city - and its PlayerStart - exist.
 */
UCLASS()
class MAKEALIVE_API AMACityRuntimeMode : public AStreetMode
{
	GENERATED_BODY()

public:
	AMACityRuntimeMode();

	virtual void InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage) override;
	virtual void BeginPlay() override;
	virtual void PostLogin(APlayerController* NewPlayer) override;
	virtual void Tick(float DeltaSeconds) override;

private:
	void BeginStreetIfReady();
	/** World routine: every player gets the fly camera over the spawn, and no street begins. */
	void BeginWorldView();
	void TickWorldView();

	bool bStreetBegun = false;
	float WaitedSeconds = 0.f;
};

/** -run=MACityLoadCheck [-seed=N]: the whole pipeline (gen to gameplay, navmesh off) in a transient world. */
UCLASS()
class MAKEALIVE_API UMACityLoadCheckCommandlet : public UCommandlet
{
	GENERATED_BODY()

public:
	UMACityLoadCheckCommandlet(const FObjectInitializer& ObjectInitializer);

	virtual int32 Main(const FString& Params) override;
};
