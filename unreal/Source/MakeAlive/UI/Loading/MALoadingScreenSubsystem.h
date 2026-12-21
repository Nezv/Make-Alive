// P327: holds the loading screen (SMALoadingScreen) over a street/city world until it is really ready, then fades
// into the game. Ready means, all at once:
//
//   world       the runtime city's staged build is done (UMACityLoaderSubsystem) and the buildings near the player
//               have streamed their doors, windows and furniture (UMACityGameplaySubsystem::IsStreaming)
//   streaming   every streaming level that should be loaded is loaded, and visible if it should be; no visibility
//               request pending; a World Partition world reports its streaming complete
//   navigation  the navmesh is there under the player and the companions, and complete paths exist around the player
//               out to MA.Loading.NavReadyRadiusM (30 m: the CITYPROBE spawn check); P348: the rest of the invoker
//               region keeps building behind the screen on a capped backlog, not all ~300 tiles at 95 m
//   shaders     no shader compile jobs, no PSO precache requests, no distance fields queued
//   survivors   the community is spawned, the player possesses a survivor, and no wardrobe is still building
//
// and then MA.Loading.StableFrames frames in a row with all of that still true and no hitch: no frame longer than
// both MA.Loading.StableMaxMs and MA.Loading.HitchFactor times the median of the last 30 frames. While the city
// builds and streams, the world is not drawn under the opaque screen (MA.Loading.SkipWorldDraw) and the near
// buildings stream with a bigger budget (MA.Loading.StreamBudgetMs); it draws again before the shader and
// stable-frame checks, so the frames counted are frames of the real view. Each condition logs the moment it is first met ("LOADING ready <what> t=..."), a lost
// one logs "LOADING lost"; the frame the fade starts logs "LOADING first gameplay frame". Every 5 s of waiting
// logs what is blocking; after MA.Loading.Timeout seconds from the world being built (or 900 s in all) the
// screen goes anyway and "LOADING TIMEOUT" names what was still blocking.
//
// Only worlds whose game mode is AStreetMode (the street, and AMACityRuntimeMode for the runtime city): the menu
// and the dice screen never get it. The player's survivor takes no input while the screen is up, and every pawn's
// clock stands still (MA.Loading.FreezePawns): no zombie bites a survivor the player cannot see yet.
// It sits above the street mode's black gate (z 100) and the city loader's progress line (z 200).
//
// Pictures for reports: MA_LOADING_SHOTS=<folder> in the environment (or -MALoadingShots=<folder>) saves a UI
// screenshot every few frames while the screen is up, through the fade and a second after it.
// Off: -MANoLoadingScreen, or MA.Loading.Enable 0.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MALoadingScreenSubsystem.generated.h"

class APawn;
class SMALoadingScreen;

/** What the loading screen waits for (see the file header). */
enum class EMALoadCondition : uint8
{
	World,
	Streaming,
	Navigation,
	Shaders,
	Survivors,
	Count
};

UCLASS()
class MAKEALIVE_API UMALoadingScreenSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	static UMALoadingScreenSubsystem* Get(const UWorld* World)
	{
		return World ? World->GetSubsystem<UMALoadingScreenSubsystem>() : nullptr;
	}

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickable() const override { return bActive; }
	virtual bool IsTickableWhenPaused() const override { return true; }

	/** True while the loading screen covers the game (including its fade). */
	bool IsShowing() const { return bActive && Screen.IsValid(); }
	/** True once every condition held for the stable frames (or the timeout let the game in). */
	bool IsWorldReady() const { return bReleased; }

private:
	void Begin();
	void Release(bool bTimedOut);
	void Finish();
	bool Evaluate(EMALoadCondition What, FString& OutDetail);
	void HoldInput();
	void LetInput();
	FString Blocking() const;
	double Now() const;
	void TakeShot();
	/** Raises MA.City.GameplayBudgetMs to MA.Loading.StreamBudgetMs while the screen is up; false puts it back. */
	void BoostStreaming(bool bOn);
	/** Stops drawing the world under the opaque screen (true) or restores it (false). */
	void SkipWorldDraw(bool bSkip);
	/** Stops every pawn's clock while the screen is up (true; new pawns too), or gives each its own back (false). */
	void FreezePawns(bool bFreeze);

	TSharedPtr<SMALoadingScreen> Screen;
	bool bActive = false;
	bool bReleased = false;     // conditions met (or timed out): the fade runs
	bool bFirstGameplayLogged = false;
	bool bReadyAll = false;
	double BeginSeconds = 0.0;
	double WorldReadySeconds = -1.0;
	double WaitClock = 0.0;    // timeout clock: frame time after the build, capped per frame
	double LastWaitLog = 0.0;
	uint64 LastShotFrame = 0;  // frame of the last test picture (MA_LOADING_SHOTS)
	double FadeElapsed = 0.0; // seconds of fade shown (capped per frame)
	int32 StableFrames = 0;
	TArray<float> RecentFrameMs; // the last 30 frame times, for the hitch limit
	int32 AfterFrames = 0;      // frames since the screen went (for the pictures)
	uint64 LastFrame = 0;

	static constexpr int32 NumConditions = (int32)EMALoadCondition::Count;
	bool bReady[NumConditions] = {};
	double FirstReady[NumConditions] = { -1.0, -1.0, -1.0, -1.0, -1.0 };
	double ReadySince[NumConditions] = { -1.0, -1.0, -1.0, -1.0, -1.0 }; // start of the current ready streak
	FString Detail[NumConditions];

	TWeakObjectPtr<APawn> HeldPawn;
	TMap<TWeakObjectPtr<APawn>, float> Frozen; // pawn -> its own CustomTimeDilation

	// P348: nav load boost (MACityRuntime's SetNavLoadBoost): on while the screen waits, off once navigation is ready.
	bool bNavLoadBoosted = false;
	bool bNavBoostDone = false;
	double NavLocalReadySeconds = -1.0; // when the spawn area first had complete paths (caps the backlog wait)

	float SavedStreamBudgetMs = -1.f;
	bool bSavedScreenMessages = true;
	bool bSkippingWorldDraw = false;
	bool bSavedDisableWorldRendering = false;

	FString ShotDir;
	int32 ShotIndex = 0;
	int32 ShotFrameCounter = 0;
};
