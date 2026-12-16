#include "Dev/MACityNavProbe.h"

#include "AI/NavigationSystemBase.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "NavigationSystem.h"
#include "NavMesh/RecastNavMesh.h"
#include "UnrealClient.h"

#include "Survivor/Character/MASurvivorCharacter.h"
#include "City/Runtime/MACityLoader.h"
#include "City/Runtime/MACityRuntime.h"

bool UMACityNavProbeSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	FString Dir;
	return World && World->WorldType != EWorldType::Editor && FParse::Value(FCommandLine::Get(), TEXT("MACityNavProbe="), Dir)
		&& Super::ShouldCreateSubsystem(Outer);
}

void UMACityNavProbeSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	FString Dir;
	if (FParse::Value(FCommandLine::Get(), TEXT("MACityNavProbe="), Dir))
	{
		OutDir = FPaths::ConvertRelativePathToFull(Dir.TrimQuotes());
		IFileManager::Get().MakeDirectory(*OutDir, true);
		bWanted = GetWorld() && GetWorld()->GetMapName().Contains(TEXT("RuntimeCity"));
		FParse::Value(FCommandLine::Get(), TEXT("MACityNavProbeSecs="), Secs);
		FParse::Value(FCommandLine::Get(), TEXT("MACityNavProbeWalkAt="), WalkAt);
	}
}

TStatId UMACityNavProbeSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMACityNavProbeSubsystem, STATGROUP_Tickables);
}

void UMACityNavProbeSubsystem::StartRound(const FVector& CentreCm, double Now, const TCHAR* Tag)
{
	Round = FRound();
	Round.Tag = Tag;
	Round.Centre = CentreCm;
	Round.Start = Now;
	Round.bActive = true;
	NextProbe = Now;
}

void UMACityNavProbeSubsystem::ProbePaths(const FVector& CentreCm, double Now, const TCHAR* Tag)
{
	UWorld* World = GetWorld();
	UNavigationSystemV1* Nav = UNavigationSystemV1::GetCurrent(World);
	ANavigationData* Data = Nav ? Nav->GetDefaultNavDataInstance(FNavigationSystem::DontCreate) : nullptr;
	if (!Data)
	{
		return;
	}
	const double T0 = FPlatformTime::Seconds();
	FNavLocation Goal;
	int32 Ok = 0;
	int32 OkNear = 0;
	if (Nav->ProjectPointToNavigation(CentreCm, Goal, FVector(250, 250, 400)))
	{
		const FSharedConstNavQueryFilter Filter = Data->GetDefaultQueryFilter();
		static const double Radii[5] = { 2000.0, 3500.0, 5000.0, 9000.0, 14000.0 };
		for (int32 H = 0; H < 8; ++H)
		{
			const double Yaw = (H * 45.0) * (PI / 180.0);
			for (int32 R = 0; R < 5; ++R)
			{
				const FVector P = CentreCm + FVector(FMath::Cos(Yaw), FMath::Sin(Yaw), 0.0) * Radii[R];
				FNavLocation From;
				if (!Nav->ProjectPointToNavigation(P, From, FVector(250, 250, 400)))
				{
					continue;
				}
				FPathFindingQuery Query(nullptr, *Data, From.Location, Goal.Location, Filter);
				const FPathFindingResult Res = Nav->FindPathSync(Query, EPathFindingMode::Regular);
				if (Res.IsSuccessful() && !Res.IsPartial())
				{
					++Ok;
					if (R < 3)
					{
						++OkNear;
					}
					if (Round.FirstRing[R] < 0.0)
					{
						Round.FirstRing[R] = Now - Round.Start;
					}
				}
			}
		}
	}
	Round.BestOk = FMath::Max(Round.BestOk, Ok);
	const double Since = Now - Round.Start;
	if (OkNear >= 1 && Round.FirstPath < 0.0)
	{
		Round.FirstPath = Since;
		UE_LOG(LogTemp, Display, TEXT("CITYNAV %s: first complete path after %.2f s (%d of 40 proxies at 20-140 m, %d within 50 m)"), Tag, Since, Ok, OkNear);
	}
	if (OkNear >= 5 && Round.FivePaths < 0.0)
	{
		Round.FivePaths = Since;
		UE_LOG(LogTemp, Display, TEXT("CITYNAV %s: 5 proxies within 50 m have a complete path after %.2f s (%d of 40)"), Tag, Since, Ok);
	}
	LastProbeMs += (FPlatformTime::Seconds() - T0) * 1000.0;
	TotalProbeMs += (FPlatformTime::Seconds() - T0) * 1000.0;
	++ProbeCalls;
}

void UMACityNavProbeSubsystem::Finish(UWorld* World)
{
	UE_LOG(LogTemp, Display, TEXT("CITYNAV hitches (probe's own queries excluded): total %d frames, >33 ms %d, >50 ms %d, >100 ms %d, worst %.1f ms; first 30 s: %d frames, >33 ms %d, >50 ms %d, >100 ms %d, worst %.1f ms; probe queries %d calls %.0f ms total"),
		Frames, Over33, Over50, Over100, Worst, FramesEarly, Over33Early, Over50Early, Over100Early, WorstEarly, ProbeCalls, TotalProbeMs);
	for (const FString& S : RoundResults)
	{
		UE_LOG(LogTemp, Display, TEXT("CITYNAV result %s"), *S);
	}
	if (FParse::Param(FCommandLine::Get(), TEXT("MACityNavProbeShots")))
	{
		FScreenshotRequest::RequestScreenshot(OutDir / TEXT("nav_end.png"), false, false);
	}
	bFinished = true;
	if (FParse::Param(FCommandLine::Get(), TEXT("MACityNavProbeQuit")))
	{
		FPlatformMisc::RequestExit(false);
	}
}

void UMACityNavProbeSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	UWorld* World = GetWorld();
	APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	ASurvivorCharacter* Pawn = PC ? Cast<ASurvivorCharacter>(PC->GetPawn()) : nullptr;
	const UMACityLoaderSubsystem* Loader = UMACityLoaderSubsystem::Get(World);
	if (!Pawn || !Loader || !Loader->IsDone())
	{
		return;
	}
	const double Now = FPlatformTime::Seconds();
	if (!bControlSeen)
	{
		bControlSeen = true;
		ControlTime = Now;
		UE_LOG(LogTemp, Display, TEXT("CITYNAV control: seed %d, %.1f s after the process started"), Loader->GetSeed(), Now - GStartTime);
		StartRound(Pawn->GetActorLocation(), Now, TEXT("control"));
		NextReport = Now + 1.0;
		return;
	}
	const double Since = Now - ControlTime;

	// frame hitches, the probe's own queries of the previous frame taken out
	const double FrameMs = FMath::Max(0.0, DeltaTime * 1000.0 - LastProbeMs);
	LastProbeMs = 0.0;
	++Frames;
	Over33 += FrameMs > 33.3;
	Over50 += FrameMs > 50.0;
	Over100 += FrameMs > 100.0;
	Worst = FMath::Max(Worst, FrameMs);
	if (Since <= 30.0)
	{
		++FramesEarly;
		Over33Early += FrameMs > 33.3;
		Over50Early += FrameMs > 50.0;
		Over100Early += FrameMs > 100.0;
		WorstEarly = FMath::Max(WorstEarly, FrameMs);
	}
	if (FrameMs > 100.0 && HitchLogs < 25)
	{
		++HitchLogs;
		UE_LOG(LogTemp, Display, TEXT("CITYNAV hitch %.0f ms at %.1f s after control"), FrameMs, Since);
	}

	if (Round.bActive && Now >= NextProbe)
	{
		NextProbe = Now + 0.5;
		ProbePaths(Round.Centre, Now, *Round.Tag);
		if (Round.FivePaths >= 0.0 && Round.FirstRing[4] >= 0.0 && Round.FirstRing[3] >= 0.0)
		{
			RoundResults.Add(FString::Printf(TEXT("%s: first_path=%.2f s five_paths=%.2f s best=%d/40 ring_first(20,35,50,90,140 m)=%.1f/%.1f/%.1f/%.1f/%.1f"), *Round.Tag, Round.FirstPath, Round.FivePaths, Round.BestOk, Round.FirstRing[0], Round.FirstRing[1], Round.FirstRing[2], Round.FirstRing[3], Round.FirstRing[4]));
			Round.bActive = false;
		}
	}

	if (Now >= NextReport)
	{
		NextReport = Now + 5.0;
		UNavigationSystemV1* Nav = UNavigationSystemV1::GetCurrent(World);
		ANavigationData* D = Nav ? Nav->GetDefaultNavDataInstance(FNavigationSystem::DontCreate) : nullptr;
		const ARecastNavMesh* R = Cast<ARecastNavMesh>(D);
		UE_LOG(LogTemp, Display, TEXT("CITYNAV t=%.0f s: tiles=%d building=%s remaining_tasks=%d running_tasks=%d invokers=%d"), Since, R ? R->GetNavMeshTilesCount() : -1,
			UNavigationSystemV1::IsNavigationBeingBuilt(World) ? TEXT("yes") : TEXT("no"), Nav ? Nav->GetNumRemainingBuildTasks() : -1,
			Nav ? Nav->GetNumRunningBuildTasks() : -1, Nav ? Nav->GetInvokerLocations().Num() : -1);
	}

	// one short walk: forward 15 s along the spawn heading
	if (!bWalked && !bWalking && Since >= WalkAt)
	{
		if (Round.bActive)
		{
			RoundResults.Add(FString::Printf(TEXT("%s: first_path=%.2f s five_paths=%.2f s best=%d/40 ring_first(20,35,50,90,140 m)=%.1f/%.1f/%.1f/%.1f/%.1f (round ended unfinished)"), *Round.Tag, Round.FirstPath, Round.FivePaths, Round.BestOk, Round.FirstRing[0], Round.FirstRing[1], Round.FirstRing[2], Round.FirstRing[3], Round.FirstRing[4]));
			Round.bActive = false;
		}
		bWalking = true;
		WalkEnd = Now + 15.0;
		WalkStart = Pawn->GetActorLocation();
		UE_LOG(LogTemp, Display, TEXT("CITYNAV walk start at (%.0f,%.0f,%.0f)"), WalkStart.X, WalkStart.Y, WalkStart.Z);
	}
	if (bWalking)
	{
		const FRotator Yaw(0.0, PC->GetControlRotation().Yaw, 0.0);
		Pawn->AddMovementInput(Yaw.Vector(), 1.0f);
		if (Now >= WalkEnd)
		{
			bWalking = false;
			bWalked = true;
			UE_LOG(LogTemp, Display, TEXT("CITYNAV walk end at (%.0f,%.0f,%.0f), %.0f m walked"), Pawn->GetActorLocation().X, Pawn->GetActorLocation().Y, Pawn->GetActorLocation().Z,
				FVector::Dist2D(Pawn->GetActorLocation(), WalkStart) / 100.0);
			StartRound(Pawn->GetActorLocation(), Now, TEXT("after_walk"));
		}
	}

	if (Since >= Secs)
	{
		if (Round.bActive)
		{
			RoundResults.Add(FString::Printf(TEXT("%s: first_path=%.2f s five_paths=%.2f s best=%d/40 ring_first(20,35,50,90,140 m)=%.1f/%.1f/%.1f/%.1f/%.1f (round ended unfinished)"), *Round.Tag, Round.FirstPath, Round.FivePaths, Round.BestOk, Round.FirstRing[0], Round.FirstRing[1], Round.FirstRing[2], Round.FirstRing[3], Round.FirstRing[4]));
		}
		Finish(World);
	}
}
