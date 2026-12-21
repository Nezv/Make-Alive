#include "UI/Loading/MALoadingScreenSubsystem.h"

#include "UI/Loading/MALoadingScreenWidget.h"

#include "City/Runtime/MACityGameplay.h"
#include "City/Runtime/MACityLoader.h"
#include "City/Runtime/MACityRuntime.h"
#include "DistanceFieldAtlas.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LevelStreaming.h"
#include "EngineUtils.h"
#include "Engine/World.h"
#include "Game/MAGameState.h"
#include "Game/Modes.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "NavigationSystem.h"
#include "PipelineStateCache.h"
#include "ShaderCompiler.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Creation/MutableWardrobe.h"
#include "UnrealClient.h"
#include "WorldPartition/WorldPartitionSubsystem.h"

DEFINE_LOG_CATEGORY_STATIC(LogMALoading, Log, All);

namespace
{
	TAutoConsoleVariable<int32> CVarEnable(TEXT("MA.Loading.Enable"), 1,
		TEXT("P327: 1 holds the loading screen over a street/city world until it is ready; 0 never shows it."));
	TAutoConsoleVariable<int32> CVarStableFrames(TEXT("MA.Loading.StableFrames"), 30,
		TEXT("P327: frames in a row with every condition met and no long frame, before the fade."));
	TAutoConsoleVariable<float> CVarStableMaxMs(TEXT("MA.Loading.StableMaxMs"), 100.f,
		TEXT("P327: a frame longer than this (ms) and than MA.Loading.HitchFactor times the recent median restarts the stable count."));
	TAutoConsoleVariable<float> CVarHitchFactor(TEXT("MA.Loading.HitchFactor"), 2.5f,
		TEXT("P327: a frame is a hitch when longer than this times the median of the last frames (and than MA.Loading.StableMaxMs): a slow machine is steady too."));
	TAutoConsoleVariable<float> CVarTimeout(TEXT("MA.Loading.Timeout"), 120.f,
		TEXT("P327: seconds after the world is built before the screen goes anyway, each frame counting at most 0.5 s (900 s of real time in all is the hard cap)."));
	TAutoConsoleVariable<float> CVarStreamBudgetMs(TEXT("MA.Loading.StreamBudgetMs"), 150.f,
		TEXT("P327: MA.City.GameplayBudgetMs while the screen is up (nobody plays: stream the near buildings faster); 0 leaves it."));
	TAutoConsoleVariable<int32> CVarNavSlack(TEXT("MA.Loading.NavSlackTasks"), 8,
		TEXT("P327: navmesh tasks still allowed at the fade when MA.Loading.NavReadyRadiusM 0 (old whole-queue gate). Invoker navigation keeps rebuilding the tiles around moving survivors and zombies, so the queue is never empty for long."));
	TAutoConsoleVariable<float> CVarNavReadyRadiusM(TEXT("MA.Loading.NavReadyRadiusM"), 30.f,
		TEXT("P348: metres round the player that must have navmesh points and complete paths before the navigation condition is met (0 = wait for the whole build queue, MA.Loading.NavSlackTasks)."));
	TAutoConsoleVariable<int32> CVarNavMinPaths(TEXT("MA.Loading.NavMinPaths"), 4,
		TEXT("P348: complete paths needed round the player (16 points at NavReadyRadiusM); directions without a navmesh point (a building, water) are skipped, and when the build queue empties the condition passes anyway."));
	TAutoConsoleVariable<int32> CVarNavBacklogTasks(TEXT("MA.Loading.NavBacklogTasks"), 96,
		TEXT("P348: when the spawn area is ready, navmesh tasks still allowed while the loading-screen nav boost is on (they drain in the background afterwards). 0 = release with the whole region still building."));
	TAutoConsoleVariable<int32> CVarSkipWorldDraw(TEXT("MA.Loading.SkipWorldDraw"), 1,
		TEXT("P327: 1 does not draw the world under the opaque screen until the city is built and its near buildings streamed (the frames go to the build); it draws again for the shader and stable-frame checks before the fade."));
	TAutoConsoleVariable<int32> CVarFreezePawns(TEXT("MA.Loading.FreezePawns"), 1,
		TEXT("P327: 1 stops every pawn's clock (survivors, zombies: CustomTimeDilation 0) while the screen is up, so nobody is bitten before the player sees the street. The world's own clock runs on: the navmesh and the streaming need it."));
	TAutoConsoleVariable<float> CVarFade(TEXT("MA.Loading.FadeSeconds"), 0.6f,
		TEXT("P327: the fade from the loading screen into the game."));

	constexpr double HardCapSeconds = 900.0; // the city loader itself gives up after 600 s
	constexpr double WaitLogEvery = 5.0;
	constexpr int32 ShotEvery = 4;           // frames between pictures (MA_LOADING_SHOTS)
	constexpr int32 ShotsAfter = 45;         // frames of game still pictured after the screen went
	constexpr int32 LoadingZOrder = 1000;    // above the gate (100), the loader line (200), the options page

	const TCHAR* NameOf(int32 Index)
	{
		static const TCHAR* Names[] = { TEXT("world"), TEXT("streaming"), TEXT("navigation"), TEXT("shaders"), TEXT("survivors") };
		return Names[Index];
	}
}

bool UMALoadingScreenSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && (World->WorldType == EWorldType::Game || World->WorldType == EWorldType::PIE)
		&& Super::ShouldCreateSubsystem(Outer);
}

TStatId UMALoadingScreenSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMALoadingScreenSubsystem, STATGROUP_Tickables);
}

double UMALoadingScreenSubsystem::Now() const
{
	return FPlatformTime::Seconds() - BeginSeconds;
}

void UMALoadingScreenSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	// Streets and the runtime city only (AMACityRuntimeMode is an AStreetMode); never the menu or the dice screen.
	if (!InWorld.GetAuthGameMode<AStreetMode>() || CVarEnable.GetValueOnGameThread() == 0
		|| FParse::Param(FCommandLine::Get(), TEXT("MANoLoadingScreen")) || !FApp::CanEverRender())
	{
		return;
	}
	Begin();
}

void UMALoadingScreenSubsystem::Begin()
{
	if (!GEngine || !GEngine->GameViewport)
	{
		return;
	}
	BeginSeconds = FPlatformTime::Seconds();
	LastWaitLog = 0.0;
	bActive = true;
	SAssignNew(Screen, SMALoadingScreen).Visibility(EVisibility::HitTestInvisible);
	GEngine->GameViewport->AddViewportWidgetContent(Screen.ToSharedRef(), LoadingZOrder);
	PipelineStateCache::PrecachePSOsBoostToHighestPriority(true); // nobody plays yet: compile as fast as it can
	// The engine's on-screen debug lines draw above every game widget: none over the loading screen.
	bSavedScreenMessages = GEngine->bEnableOnScreenDebugMessagesDisplay;
	GEngine->bEnableOnScreenDebugMessagesDisplay = false;

	ShotDir = FPlatformMisc::GetEnvironmentVariable(TEXT("MA_LOADING_SHOTS"));
	FParse::Value(FCommandLine::Get(), TEXT("MALoadingShots="), ShotDir);
	if (!ShotDir.IsEmpty())
	{
		ShotDir = FPaths::ConvertRelativePathToFull(ShotDir);
	}
	UE_LOG(LogMALoading, Display, TEXT("LOADING begin map=%s frame=%llu (stable %d frames under %.0f ms, timeout %.0f s)%s%s"),
		*GetWorld()->GetMapName(), (unsigned long long)GFrameCounter, CVarStableFrames.GetValueOnGameThread(),
		CVarStableMaxMs.GetValueOnGameThread(), CVarTimeout.GetValueOnGameThread(),
		ShotDir.IsEmpty() ? TEXT("") : TEXT(", pictures to "), *ShotDir);
}

bool UMALoadingScreenSubsystem::Evaluate(EMALoadCondition What, FString& Out)
{
	UWorld* World = GetWorld();
	Out.Reset();
	switch (What)
	{
	case EMALoadCondition::World:
	{
		const UMACityLoaderSubsystem* Loader = UMACityLoaderSubsystem::Get(World);
		if (Loader && Loader->IsBusy())
		{
			Out = FString::Printf(TEXT("city build running (seed %d)"), Loader->GetSeed());
			return false;
		}
		if (Loader && Loader->IsDone())
		{
			if (Loader->HasFailed())
			{
				Out = TEXT("city build failed (the game mode goes back to the menu)");
				return true;
			}
			const UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(World);
			if (!Runtime || !Runtime->IsSpawned())
			{
				Out = TEXT("runtime city not spawned");
				return false;
			}
		}
		if (const UMACityGameplaySubsystem* Gameplay = UMACityGameplaySubsystem::Get(World); Gameplay && Gameplay->IsStreaming())
		{
			Out = FString::Printf(TEXT("near buildings streaming (%d queued)"), Gameplay->StreamPending());
			return false;
		}
		Out = Loader && Loader->IsDone() ? FString::Printf(TEXT("city seed %d built"), Loader->GetSeed()) : TEXT("fixed map");
		return true;
	}
	case EMALoadCondition::Streaming:
	{
		int32 Want = 0, Loaded = 0, WantVisible = 0, Visible = 0;
		for (const ULevelStreaming* Level : World->GetStreamingLevels())
		{
			if (!Level || !Level->ShouldBeLoaded())
			{
				continue;
			}
			++Want;
			Loaded += Level->IsLevelLoaded() ? 1 : 0;
			if (Level->ShouldBeVisible())
			{
				++WantVisible;
				Visible += Level->IsLevelVisible() ? 1 : 0;
			}
		}
		const bool bPending = World->IsVisibilityRequestPending();
		bool bPartition = true;
		if (World->IsPartitionedWorld())
		{
			if (UWorldPartitionSubsystem* WP = World->GetSubsystem<UWorldPartitionSubsystem>())
			{
				bPartition = WP->IsStreamingCompleted();
			}
		}
		Out = FString::Printf(TEXT("levels loaded %d/%d, visible %d/%d%s%s"), Loaded, Want, Visible, WantVisible,
			bPending ? TEXT(", visibility request pending") : TEXT(""),
			World->IsPartitionedWorld() ? (bPartition ? TEXT(", partition complete") : TEXT(", partition streaming")) : TEXT(""));
		return Loaded == Want && Visible == WantVisible && !bPending && bPartition;
	}
	case EMALoadCondition::Navigation:
	{
		UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
		if (!Nav)
		{
			Out = TEXT("no navigation system");
			return true;
		}
		ANavigationData* Data = Nav->GetDefaultNavDataInstance(FNavigationSystem::DontCreate);
		if (!Data)
		{
			// The runtime city adds its navmesh in its build: until that is done, there is nothing to wait for yet.
			const UMACityLoaderSubsystem* Loader = UMACityLoaderSubsystem::Get(World);
			Out = TEXT("no navmesh in this world");
			return !(Loader && Loader->IsBusy());
		}
		const int32 Tasks = Nav->IsNavigationBuildInProgress() ? Nav->GetNumRemainingBuildTasks() : 0;
		const float ReadyRadiusM = CVarNavReadyRadiusM.GetValueOnGameThread();
		if (ReadyRadiusM <= 0.f && Tasks > FMath::Max(0, CVarNavSlack.GetValueOnGameThread()))
		{
			// P327's gate: wait for the whole queue (all ~300 tiles of the 95 m invoker region).
			Out = FString::Printf(TEXT("navmesh building (%d tasks)"), Tasks);
			return false;
		}
		APlayerController* Player = World->GetFirstPlayerController();
		APawn* Pawn = Player ? Player->GetPawn() : nullptr;
		if (!Pawn)
		{
			Out = FString::Printf(TEXT("%d navmesh tasks; no player to test under yet"), Tasks);
			return false;
		}
		const FVector Centre = Pawn->GetActorLocation();
		FNavLocation Here;
		if (!Nav->ProjectPointToNavigation(Centre, Here, FVector(200.0, 200.0, 400.0)))
		{
			Out = FString::Printf(TEXT("no navmesh under the player yet (%d tasks left)"), Tasks);
			return false;
		}
		// And under the companions: they path to their follow slots from the first frame.
		int32 Off = 0;
		if (const AMAGameState* GS = World->GetGameState<AMAGameState>())
		{
			FNavLocation Hit;
			for (const ASurvivorCharacter* One : GS->GetCommunity())
			{
				if (One && !Nav->ProjectPointToNavigation(One->GetActorLocation(), Hit, FVector(200.0, 200.0, 400.0)))
				{
					++Off;
				}
			}
		}
		if (Off > 0)
		{
			Out = FString::Printf(TEXT("no navmesh under %d companion(s) yet (%d tasks left)"), Off, Tasks);
			return false;
		}
		if (ReadyRadiusM <= 0.f)
		{
			Out = FString::Printf(TEXT("built under the survivors (%d upkeep tasks)"), Tasks);
			return true;
		}
		// P348: mirror CITYPROBE's spawn check (points round the survivor, complete non-partial paths) at
		// ReadyRadiusM, skipping directions with no navmesh point (a building, water). Once the whole queue is
		// empty the check passes anyway, so a spawn with fewer navigable directions cannot hold the screen.
		const FVector From = Centre - FVector(0.0, 0.0, Pawn->GetSimpleCollisionHalfHeight());
		const double RadiusCm = double(ReadyRadiusM) * 100.0;
		int32 Joined = 0, Tried = 0, Partial = 0;
		for (int32 I = 0; I < 16; ++I)
		{
			const double Angle = I * PI / 8.0;
			const FVector To = From + FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.0) * RadiusCm;
			FNavLocation Proj;
			if (!Nav->ProjectPointToNavigation(To, Proj, FVector(300.0, 300.0, 400.0)))
			{
				continue;
			}
			++Tried;
			FPathFindingQuery Query(nullptr, *Data, Here.Location, Proj.Location, Data->GetDefaultQueryFilter());
			const FPathFindingResult R = Nav->FindPathSync(Query, EPathFindingMode::Regular);
			if (R.IsSuccessful() && R.Path.IsValid())
			{
				if (R.IsPartial())
				{
					++Partial;
				}
				else
				{
					++Joined;
				}
			}
		}
		const int32 MinPaths = FMath::Max(1, CVarNavMinPaths.GetValueOnGameThread());
		if (Tasks > 0 && Joined < MinPaths)
		{
			Out = FString::Printf(TEXT("spawn area paths %d/%d complete within %.0f m (%d partial, %d tasks left)"),
				Joined, Tried, ReadyRadiusM, Partial, Tasks);
			return false;
		}
		if (NavLocalReadySeconds < 0.0)
		{
			NavLocalReadySeconds = Now();
		}
		// P348: with the loading-screen nav boost on (all workers, game-thread gather), let the parallel build drain
		// to a small backlog before switching async gather back on for gameplay; without the boost, release at once.
		// The 12 s cap releases even if the parallel drain does not happen (the rest keeps building in the background).
		const int32 Backlog = FMath::Max(0, CVarNavBacklogTasks.GetValueOnGameThread());
		if (Tasks > 0 && bNavLoadBoosted && Tasks > Backlog && Now() - NavLocalReadySeconds < 12.0)
		{
			Out = FString::Printf(TEXT("spawn area ready (%d/%d paths in %.0f m); parallel build draining (%d tasks left, backlog %d)"),
				Joined, Tried, ReadyRadiusM, Tasks, Backlog);
			return false;
		}
		Out = FString::Printf(TEXT("%.0f m round the survivors ready (%d/%d complete paths, %d partial; %d tasks left)"),
			ReadyRadiusM, Joined, Tried, Partial, Tasks);
		return true;
	}
	case EMALoadCondition::Shaders:
	{
		const int32 Jobs = GShaderCompilingManager ? GShaderCompilingManager->GetNumRemainingJobs() : 0;
		const uint32 Psos = PipelineStateCache::NumActivePrecacheRequests();
		const int32 Fields = GDistanceFieldAsyncQueue ? GDistanceFieldAsyncQueue->GetNumOutstandingTasks() : 0;
		Out = FString::Printf(TEXT("shader jobs %d, PSO precache %u, distance fields %d"), Jobs, Psos, Fields);
		return Jobs == 0 && Psos == 0 && Fields == 0;
	}
	case EMALoadCondition::Survivors:
	{
		const APlayerController* Player = World->GetFirstPlayerController();
		const APawn* Pawn = Player ? Player->GetPawn() : nullptr;
		if (MACityLoader::IsWorldOnly())
		{
			Out = Pawn ? TEXT("world routine: fly camera") : TEXT("world routine: no camera yet");
			return Pawn != nullptr;
		}
		const AMAGameState* GS = World->GetGameState<AMAGameState>();
		const int32 Community = GS ? GS->GetCommunity().Num() : 0;
		int32 Building = 0;
		if (GS)
		{
			for (const ASurvivorCharacter* One : GS->GetCommunity())
			{
				const UMutableWardrobeComponent* Wardrobe = One ? One->FindComponentByClass<UMutableWardrobeComponent>() : nullptr;
				Building += Wardrobe && Wardrobe->IsUpdating() ? 1 : 0;
			}
		}
		const bool bPlayer = Cast<ASurvivorCharacter>(Pawn) != nullptr;
		Out = FString::Printf(TEXT("community %d, player %s, wardrobes building %d"), Community, bPlayer ? TEXT("in a survivor") : TEXT("not yet"), Building);
		return Community > 0 && bPlayer && Building == 0;
	}
	default:
		return true;
	}
}

FString UMALoadingScreenSubsystem::Blocking() const
{
	FString Out;
	for (int32 I = 0; I < NumConditions; ++I)
	{
		if (!bReady[I])
		{
			Out += FString::Printf(TEXT("%s%s (%s)"), Out.IsEmpty() ? TEXT("") : TEXT("; "), NameOf(I), *Detail[I]);
		}
	}
	if (Out.IsEmpty())
	{
		Out = FString::Printf(TEXT("stable frames %d/%d"), StableFrames, CVarStableFrames.GetValueOnGameThread());
	}
	return Out;
}

void UMALoadingScreenSubsystem::HoldInput()
{
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	APawn* Pawn = Player ? Player->GetPawn() : nullptr;
	if (Pawn == HeldPawn.Get())
	{
		return;
	}
	LetInput();
	if (Pawn && Player)
	{
		Pawn->DisableInput(const_cast<APlayerController*>(Player)); // pawn input off: no walking or looking under the screen
		HeldPawn = Pawn;
	}
}

void UMALoadingScreenSubsystem::LetInput()
{
	if (APawn* Pawn = HeldPawn.Get())
	{
		if (APlayerController* Player = Cast<APlayerController>(Pawn->GetController()))
		{
			Pawn->EnableInput(Player);
		}
	}
	HeldPawn.Reset();
}

void UMALoadingScreenSubsystem::TakeShot()
{
	if (ShotDir.IsEmpty() || ++ShotFrameCounter % ShotEvery != 0)
	{
		return;
	}
	const FString File = ShotDir / FString::Printf(TEXT("loading_%04d.png"), ShotIndex++);
	FScreenshotRequest::RequestScreenshot(File, true, false); // with the UI: the screen is Slate
	LastShotFrame = GFrameCounter;
}

void UMALoadingScreenSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (!bActive || GFrameCounter == LastFrame)
	{
		return;
	}
	LastFrame = GFrameCounter;
	const double T = Now();

	if (!Screen)
	{
		// The screen is gone; keep picturing the game for a moment, then stop ticking.
		TakeShot();
		if (++AfterFrames >= (ShotDir.IsEmpty() ? 0 : ShotsAfter))
		{
			bActive = false;
		}
		return;
	}
	TakeShot();

	if (bReleased)
	{
		const float Fade = FMath::Max(0.05f, CVarFade.GetValueOnGameThread());
		// Each frame moves the fade on by at most 1/30 s: on a slow machine it is still seen, not one jump.
		FadeElapsed += FMath::Min(FApp::GetDeltaTime(), 1.0 / 30.0);
		const float Alpha = 1.f - float(FadeElapsed / Fade);
		if (!bFirstGameplayLogged)
		{
			bFirstGameplayLogged = true;
			UE_LOG(LogMALoading, Display, TEXT("LOADING first gameplay frame t=%.2f s frame=%llu (fade starts, the game shows through)"),
				T, (unsigned long long)GFrameCounter);
		}
		if (Alpha <= 0.f)
		{
			Finish();
			return;
		}
		Screen->SetRenderOpacity(Alpha);
		return;
	}

	HoldInput();
	FreezePawns(CVarFreezePawns.GetValueOnGameThread() != 0);

	// P348: while the screen is up, build navmesh tiles on all workers (the async gather alone allows only one task at
	// a time); the Navigation condition turns this off as soon as the spawn area is ready, before the fade.
	if (!bNavBoostDone && !bNavLoadBoosted)
	{
		if (UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(GetWorld()))
		{
			bNavLoadBoosted = Runtime->SetNavLoadBoost(true);
		}
	}

	bool bAll = true;
	for (int32 I = 0; I < NumConditions; ++I)
	{
		const bool bNow = Evaluate((EMALoadCondition)I, Detail[I]);
		if (bNow && FirstReady[I] < 0.0)
		{
			FirstReady[I] = T;
			UE_LOG(LogMALoading, Display, TEXT("LOADING ready %s t=%.2f s frame=%llu (%s)"), NameOf(I), T, (unsigned long long)GFrameCounter, *Detail[I]);
		}
		else if (!bNow && bReady[I])
		{
			UE_LOG(LogMALoading, Display, TEXT("LOADING lost %s t=%.2f s frame=%llu (%s)"), NameOf(I), T, (unsigned long long)GFrameCounter, *Detail[I]);
		}
		else if (bNow && !bReady[I] && FirstReady[I] >= 0.0)
		{
			UE_LOG(LogMALoading, Display, TEXT("LOADING ready again %s t=%.2f s frame=%llu (%s)"), NameOf(I), T, (unsigned long long)GFrameCounter, *Detail[I]);
		}
		if (bNow && !bReady[I])
		{
			ReadySince[I] = T;
		}
		bReady[I] = bNow;
		bAll &= bNow;
	}
	if (bReady[(int32)EMALoadCondition::Navigation] && !bNavBoostDone)
	{
		// P348: back to async gathering for gameplay (hitches off the game thread) with only the backlog left to build.
		if (bNavLoadBoosted)
		{
			if (UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(GetWorld()))
			{
				Runtime->SetNavLoadBoost(false);
			}
			bNavLoadBoosted = false;
		}
		bNavBoostDone = true;
	}
	if (WorldReadySeconds < 0.0)
	{
		// The timeout counts from the city build's end (its own wait is 600 s), not from the near-building stream.
		const UMACityLoaderSubsystem* Loader = UMACityLoaderSubsystem::Get(GetWorld());
		if (!Loader || !Loader->IsBusy())
		{
			WorldReadySeconds = T;
			UE_LOG(LogMALoading, Display, TEXT("LOADING city build over t=%.2f s frame=%llu (timeout clock starts)"), T, (unsigned long long)GFrameCounter);
			BoostStreaming(true);
		}
	}

	SkipWorldDraw(!bReady[(int32)EMALoadCondition::World] && CVarSkipWorldDraw.GetValueOnGameThread() != 0);

	if (bAll && !bReadyAll)
	{
		UE_LOG(LogMALoading, Display, TEXT("LOADING all conditions met t=%.2f s frame=%llu"), T, (unsigned long long)GFrameCounter);
	}
	bReadyAll = bAll;

	// Stable: no hitch. The limit follows the median of the recent frames, so a machine that is slow but steady passes.
	const float FrameMs = float(FApp::GetDeltaTime() * 1000.0); // the real frame, whatever the world's dilation
	float MedianMs = FrameMs;
	if (RecentFrameMs.Num() > 0)
	{
		TArray<float> Sorted = RecentFrameMs;
		Sorted.Sort();
		MedianMs = Sorted[Sorted.Num() / 2];
	}
	const float LimitMs = FMath::Max(CVarStableMaxMs.GetValueOnGameThread(), MedianMs * CVarHitchFactor.GetValueOnGameThread());
	const bool bSmooth = FrameMs <= LimitMs;
	// The test pictures (MA_LOADING_SHOTS) cost a frame or two each: those frames neither count nor break the run.
	const bool bShotFrame = !ShotDir.IsEmpty() && GFrameCounter - LastShotFrame <= 2;
	if (!bShotFrame)
	{
		RecentFrameMs.Add(FrameMs);
		if (RecentFrameMs.Num() > 30)
		{
			RecentFrameMs.RemoveAt(0);
		}
		if (bAll && !bSmooth && StableFrames >= 5)
		{
			UE_LOG(LogMALoading, Display, TEXT("LOADING hitch t=%.2f s frame=%llu: %.1f ms over the %.1f ms limit, stable run %d restarts"),
				T, (unsigned long long)GFrameCounter, FrameMs, LimitMs, StableFrames);
		}
		StableFrames = bAll && bSmooth ? StableFrames + 1 : 0;
	}
	else if (!bAll)
	{
		StableFrames = 0;
	}
	if (StableFrames >= FMath::Max(1, CVarStableFrames.GetValueOnGameThread()))
	{
		UE_LOG(LogMALoading, Display, TEXT("LOADING ready stable-frames t=%.2f s frame=%llu (%d frames in a row, last %.1f ms, median %.1f ms, hitch limit %.1f ms)"),
			T, (unsigned long long)GFrameCounter, StableFrames, FrameMs, MedianMs, LimitMs);
		Release(false);
		return;
	}

	// The timeout runs on frames, each worth at most half a second: one long stall in the game's own start (a 70 s
	// frame was seen while the survivors spawned on a busy machine) does not use it up before anything could stream.
	if (WorldReadySeconds >= 0.0)
	{
		WaitClock += FMath::Min(FApp::GetDeltaTime(), 0.5);
	}
	const bool bTimedOut = WaitClock > CVarTimeout.GetValueOnGameThread() || T > HardCapSeconds;
	if (bTimedOut)
	{
		UE_LOG(LogMALoading, Warning, TEXT("LOADING TIMEOUT t=%.2f s: letting the player in; still blocking: %s"), T, *Blocking());
		Release(true);
		return;
	}
	if (T - LastWaitLog >= WaitLogEvery)
	{
		LastWaitLog = T;
		UE_LOG(LogMALoading, Display, TEXT("LOADING waiting t=%.1f s: %s"), T, *Blocking());
	}
}

void UMALoadingScreenSubsystem::SkipWorldDraw(bool bSkip)
{
	UGameViewportClient* Viewport = GEngine ? GEngine->GameViewport.Get() : nullptr;
	if (!Viewport || bSkip == bSkippingWorldDraw)
	{
		return;
	}
	if (bSkip)
	{
		bSavedDisableWorldRendering = Viewport->bDisableWorldRendering;
		Viewport->bDisableWorldRendering = true;
	}
	else
	{
		Viewport->bDisableWorldRendering = bSavedDisableWorldRendering;
	}
	bSkippingWorldDraw = bSkip;
	UE_LOG(LogMALoading, Display, TEXT("LOADING world drawing %s t=%.2f s frame=%llu"), bSkip ? TEXT("off (under the screen)") : TEXT("on"),
		Now(), (unsigned long long)GFrameCounter);
}

void UMALoadingScreenSubsystem::FreezePawns(bool bFreeze)
{
	if (!bFreeze)
	{
		int32 Thawed = 0;
		for (const TPair<TWeakObjectPtr<APawn>, float>& One : Frozen)
		{
			if (APawn* Pawn = One.Key.Get())
			{
				Pawn->CustomTimeDilation = One.Value;
				++Thawed;
			}
		}
		if (Frozen.Num() > 0)
		{
			UE_LOG(LogMALoading, Display, TEXT("LOADING pawns' clocks running again: %d t=%.2f s"), Thawed, Now());
		}
		Frozen.Reset();
		return;
	}
	const int32 Before = Frozen.Num();
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		APawn* Pawn = *It;
		if (Pawn && !Frozen.Contains(Pawn))
		{
			Frozen.Add(Pawn, Pawn->CustomTimeDilation);
			Pawn->CustomTimeDilation = 0.f;
		}
	}
	if (Frozen.Num() != Before)
	{
		UE_LOG(LogMALoading, Display, TEXT("LOADING pawns held still: %d (+%d) t=%.2f s"), Frozen.Num(), Frozen.Num() - Before, Now());
	}
}

void UMALoadingScreenSubsystem::BoostStreaming(bool bOn)
{
	IConsoleVariable* Budget = IConsoleManager::Get().FindConsoleVariable(TEXT("MA.City.GameplayBudgetMs"));
	if (!Budget)
	{
		return;
	}
	if (bOn && SavedStreamBudgetMs < 0.f && CVarStreamBudgetMs.GetValueOnGameThread() > 0.f)
	{
		SavedStreamBudgetMs = Budget->GetFloat();
		Budget->Set(FMath::Max(SavedStreamBudgetMs, CVarStreamBudgetMs.GetValueOnGameThread()), ECVF_SetByCode);
	}
	else if (!bOn && SavedStreamBudgetMs >= 0.f)
	{
		Budget->Set(SavedStreamBudgetMs, ECVF_SetByCode);
		SavedStreamBudgetMs = -1.f;
	}
}

void UMALoadingScreenSubsystem::Release(bool bTimedOut)
{
	bReleased = true;
	FadeElapsed = 0.0;
	if (bNavLoadBoosted && !bNavBoostDone)
	{
		if (UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(GetWorld()))
		{
			Runtime->SetNavLoadBoost(false);
		}
		bNavLoadBoosted = false;
		bNavBoostDone = true;
	}
	LetInput();
	FreezePawns(false);
	BoostStreaming(false);
	SkipWorldDraw(false);
	PipelineStateCache::PrecachePSOsBoostToHighestPriority(false);
	FString Times;
	for (int32 I = 0; I < NumConditions; ++I)
	{
		Times += FString::Printf(TEXT(" %s=%.2f"), NameOf(I), bReady[I] ? ReadySince[I] : -1.0);
	}
	UE_LOG(LogMALoading, Display, TEXT("LOADING release t=%.2f s frame=%llu%s; ready since (final streak, -1 = not ready):%s"), Now(),
		(unsigned long long)GFrameCounter, bTimedOut ? TEXT(" (TIMEOUT)") : TEXT(""), *Times);
}

void UMALoadingScreenSubsystem::Finish()
{
	if (Screen && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(Screen.ToSharedRef());
	}
	Screen.Reset();
	AfterFrames = 0;
	if (GEngine)
	{
		GEngine->bEnableOnScreenDebugMessagesDisplay = bSavedScreenMessages;
	}
	UE_LOG(LogMALoading, Display, TEXT("LOADING done t=%.2f s frame=%llu (screen removed)"), Now(), (unsigned long long)GFrameCounter);
}

void UMALoadingScreenSubsystem::Deinitialize()
{
	LetInput();
	FreezePawns(false);
	if (bNavLoadBoosted)
	{
		if (UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(GetWorld()))
		{
			Runtime->SetNavLoadBoost(false);
		}
		bNavLoadBoosted = false;
		bNavBoostDone = true;
	}
	if (Screen && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(Screen.ToSharedRef());
	}
	if (bActive && !bReleased)
	{
		PipelineStateCache::PrecachePSOsBoostToHighestPriority(false);
	}
	BoostStreaming(false);
	SkipWorldDraw(false);
	if (Screen && GEngine)
	{
		GEngine->bEnableOnScreenDebugMessagesDisplay = bSavedScreenMessages;
	}
	Screen.Reset();
	bActive = false;
	Super::Deinitialize();
}
