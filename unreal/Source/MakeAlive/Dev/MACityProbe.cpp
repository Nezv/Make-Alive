#include "Dev/MACityProbe.h"

#include "AI/NavigationSystemBase.h"
#include "Components/CapsuleComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "NavigationSystem.h"
#include "NavMesh/RecastNavMesh.h"
#include "UnrealClient.h"

#include "City/Interactables/ClimbRoute.h"
#include "Interaction/MAInteractionComponent.h"
#include "Items/Loot.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "City/Interactables/MADoorActor.h"
#include "Vehicles/MAVehicleLoot.h"
#include "City/Runtime/MACityGameplay.h"
#include "City/Runtime/MACityLibrary.h"
#include "City/Runtime/MACityLoader.h"

namespace
{
	FVector CityToCm(const FVector& M) { return FVector(M.X * 100.0, M.Z * 100.0, M.Y * 100.0); }
}

bool UMACityProbeSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	FString Dir;
	return World && World->WorldType != EWorldType::Editor && FParse::Value(FCommandLine::Get(), TEXT("MACityProbe="), Dir)
		&& Super::ShouldCreateSubsystem(Outer);
}

void UMACityProbeSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	FString Dir;
	if (FParse::Value(FCommandLine::Get(), TEXT("MACityProbe="), Dir))
	{
		OutDir = FPaths::ConvertRelativePathToFull(Dir.TrimQuotes());
		IFileManager::Get().MakeDirectory(*OutDir, true);
		bWanted = GetWorld() && GetWorld()->GetMapName().Contains(TEXT("RuntimeCity"));
	}
}

TStatId UMACityProbeSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMACityProbeSubsystem, STATGROUP_Tickables);
}

void UMACityProbeSubsystem::Shot(const TCHAR* Name)
{
	const FString File = OutDir / FString::Printf(TEXT("%s.png"), Name);
	FScreenshotRequest::RequestScreenshot(File, false, false);
	UE_LOG(LogTemp, Display, TEXT("CITYPROBE shot %s"), *File);
}

void UMACityProbeSubsystem::Teleport(ASurvivorCharacter* Pawn, const FVector& FeetCm, float YawDeg)
{
	const float Half = Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	Pawn->SetActorLocation(FeetCm + FVector(0, 0, Half + 4.f), false, nullptr, ETeleportType::TeleportPhysics);
	Pawn->GetCharacterMovement()->Velocity = FVector::ZeroVector;
	if (APlayerController* PC = Cast<APlayerController>(Pawn->GetController()))
	{
		PC->SetControlRotation(FRotator(-5.0, YawDeg, 0.0));
	}
}

void UMACityProbeSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	UWorld* World = GetWorld();
	APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	ASurvivorCharacter* Pawn = PC ? Cast<ASurvivorCharacter>(PC->GetPawn()) : nullptr;
	UMACityGameplaySubsystem* Gameplay = UMACityGameplaySubsystem::Get(World);
	const UMACityLoaderSubsystem* Loader = UMACityLoaderSubsystem::Get(World);
	if (!Pawn || !Gameplay || !Loader || !Loader->IsDone())
	{
		return;
	}
	// P332/P327: the loading screen holds the pawn at time dilation 0 until the world is ready. Walking
	// (a stair, a fire escape) before then does nothing, so the probe starts only once the pawn is free.
	if (Pawn->CustomTimeDilation <= 0.f)
	{
		return;
	}
	if (!bControlSeen)
	{
		bControlSeen = true;
		Clock = -3.f;
		UE_LOG(LogTemp, Display, TEXT("CITYPROBE control: a survivor stands in the city %.1f s after the process started (seed %d, gameplay streaming %s, %d buildings left)"),
			FPlatformTime::Seconds() - GStartTime, Loader->GetSeed(), Gameplay->IsStreaming() ? TEXT("on") : TEXT("done"), Gameplay->StreamPending());
	}
	Clock += DeltaTime;
	SinceControl += DeltaTime;
	if (Clock < 0.f)
	{
		return;
	}
	const float HalfH = Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();

	switch (Phase)
	{
	case 0: // standing on the street
	{
		const FVector Feet = Pawn->GetActorLocation() - FVector(0, 0, HalfH);
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(CityProbe), false, Pawn);
		const bool bHit = World->LineTraceSingleByChannel(Hit, Pawn->GetActorLocation(), Pawn->GetActorLocation() - FVector(0, 0, 400), ECC_Visibility, Q);
		int32 Doors = 0, Panes = 0, Routes = 0, Containers = 0, Vehicles = 0, Zombies = 0;
		if (UNavigationSystemV1* NavSys = UNavigationSystemV1::GetCurrent(World))
		{
			ANavigationData* D = NavSys->GetDefaultNavDataInstance(FNavigationSystem::DontCreate);
			const ARecastNavMesh* R = Cast<ARecastNavMesh>(D);
			UE_LOG(LogTemp, Display, TEXT("CITYPROBE navmesh at spawn: navdata=%s generation=%d tiles=%d building=%s"), D ? *D->GetName() : TEXT("NONE"),
				D ? (int32)D->GetRuntimeGenerationMode() : -1, R ? R->GetNavMeshTilesCount() : -1,
				UNavigationSystemV1::IsNavigationBeingBuilt(World) ? TEXT("yes") : TEXT("no"));
		}
		for (TActorIterator<AMADoorActor> It(World); It; ++It) { ++Doors; }
		for (TActorIterator<AClimbRoute> It(World); It; ++It) { ++Routes; }
		for (TActorIterator<ALootContainer> It(World); It; ++It) { ++Containers; }
		for (TActorIterator<AMAZombieCharacter> It(World); It; ++It) { ++Zombies; }
		UE_LOG(LogTemp, Display, TEXT("CITYPROBE spawn: feet=(%.0f,%.0f,%.0f) ground_hit=%s on=%s dist=%.0f doors=%d climb_routes=%d loot_containers=%d zombies=%d"),
			Feet.X, Feet.Y, Feet.Z, bHit ? TEXT("yes") : TEXT("NO"), bHit && Hit.GetActor() ? *Hit.GetActor()->GetName() : TEXT("-"),
			bHit ? Hit.Distance - HalfH : -1.f, Doors, Routes, Containers, Zombies);
		Shot(TEXT("1_spawn"));
		Next(2.f);
		break;
	}
	case 1: // a door: stand in front of the nearest closed one and use it
	{
		AMADoorActor* Best = nullptr;
		double BestD = 1e18;
		for (TActorIterator<AMADoorActor> It(World); It; ++It)
		{
			const double D = FVector::DistSquared2D(It->GetActorLocation(), Pawn->GetActorLocation());
			// a ground-floor door: near the street level
			if (D < BestD && FMath::Abs(It->GetActorLocation().Z - (Pawn->GetActorLocation().Z - HalfH)) < 60.f && It->IsClosed())
			{
				BestD = D;
				Best = *It;
			}
		}
		if (!Best)
		{
			UE_LOG(LogTemp, Warning, TEXT("CITYPROBE door: none found near the street level"));
			Next();
			break;
		}
		const FTransform T = Best->GetActorTransform();
		// Beside the doorway and a step back, looking at it: the third-person camera then sees the leaf, not the survivor's back.
		const FVector Front = T.TransformPosition(FVector(Best->DoorWidth * 0.5f + 90.f, -160.f, 0.f));
		const FVector Door = T.TransformPosition(FVector(Best->DoorWidth * 0.5f, 0.f, 0.f));
		const float Yaw = (Door - Front).Rotation().Yaw;
		Teleport(Pawn, Front, Yaw);
		const bool bOk = Best->Interact(Pawn);
		UE_LOG(LogTemp, Display, TEXT("CITYPROBE door: %s at (%.0f,%.0f) width=%.0f interact=%s state=%d (0=Closed, 1/2=Open)"),
			*Best->GetName(), Door.X, Door.Y, Best->DoorWidth, bOk ? TEXT("accepted") : TEXT("REFUSED"), (int32)Best->GetDoorState());
		Clock = -1.2f;
		++Phase;
		break;
	}
	case 2:
		Shot(TEXT("2_door_open"));
		Next(1.f);
		break;
	case 3: // the stair of the nearest building with one: walk it with movement input
	{
		// -MACityProbeStair=lib_118+lib_126: the stairs of these models instead, one after the other
		if (!bStairListRead)
		{
			bStairListRead = true;
			FString List;
			FParse::Value(FCommandLine::Get(), TEXT("MACityProbeStair="), List);
			List.ParseIntoArray(StairModels, TEXT("+"), true);
		}
		FString Model;
		if (StairModels.Num() > 0)
		{
			Model = StairModels[0];
			StairModels.RemoveAt(0);
		}
		const UMACityLibrary* Lib = Gameplay->GetLibrary();
		const FMACityBuilding* Chosen = nullptr;
		const FMACityLibraryEntry* ChosenEntry = nullptr;
		double BestD = 1e18;
		for (const FMACityBuilding& B : Gameplay->GetLayout().Buildings)
		{
			const FMACityLibraryEntry* E = Lib ? Lib->Find(B.MeshId()) : nullptr;
			if (!E || !E->bHasStairRoute || E->StairRoute.Points.Num() < 2 || (!Model.IsEmpty() && B.MeshId() != Model))
			{
				continue;
			}
			const double D = FVector::DistSquared2D(CityToCm(B.OriginM), Pawn->GetActorLocation());
			if (D < BestD)
			{
				BestD = D;
				Chosen = &B;
				ChosenEntry = E;
			}
		}
		if (!Chosen)
		{
			UE_LOG(LogTemp, Warning, TEXT("CITYPROBE stair: no building with a stair route"));
			Phase = 5;
			Clock = 0.f;
			break;
		}
		const FTransform BT(FRotator(0.0, -Chosen->RotationYDeg, 0.0), CityToCm(Chosen->OriginM), FVector::OneVector);
		StairPoints.Reset();
		for (const FVector& P : ChosenEntry->StairRoute.Points)
		{
			StairPoints.Add(BT.TransformPosition(P));
		}
		StairLimit = 0.f;
		for (int32 I = 1; I < StairPoints.Num(); ++I)
		{
			StairLimit += FVector::Dist(StairPoints[I - 1], StairPoints[I]) / 100.f;
		}
		StairLimit = FMath::Max(40.f, StairLimit);
		StairTarget = 1;
		StairTime = 0.f;
		StairStartZ = StairPoints[0].Z;
		StairBestZ = StairStartZ;
		UE_LOG(LogTemp, Display, TEXT("CITYPROBE stair: building %s of %s, %d route points, from z=%.0f to z=%.0f"), *Chosen->Id, *Chosen->MeshId(), StairPoints.Num(), StairPoints[0].Z, StairPoints.Last().Z);
		Teleport(Pawn, StairPoints[0], (StairPoints[1] - StairPoints[0]).Rotation().Yaw);
		++Phase;
		Clock = -0.5f;
		break;
	}
	case 4: // walking
	{
		StairTime += DeltaTime;
		const FVector Feet = Pawn->GetActorLocation() - FVector(0, 0, HalfH);
		StairBestZ = FMath::Max(StairBestZ, Feet.Z);
		FVector Target = StairPoints[StairTarget];
		if (FVector::Dist2D(Feet, Target) < 70.f && StairTarget < StairPoints.Num() - 1)
		{
			++StairTarget;
			Target = StairPoints[StairTarget];
		}
		FVector Dir = (Target - Feet);
		Dir.Z = 0.f;
		Dir = Dir.GetSafeNormal();
		if (PC)
		{
			PC->SetControlRotation(FRotator(-10.0, Dir.Rotation().Yaw, 0.0));
		}
		Pawn->AddMovementInput(Dir, 1.f);
		const float Top = StairPoints.Last().Z;
		const bool bTop = StairTarget == StairPoints.Num() - 1 && FVector::Dist2D(Feet, Target) < 80.f;
		if (bTop || StairTime > StairLimit)
		{
			UE_LOG(LogTemp, Display, TEXT("CITYPROBE stair: walked %.1f s, best foot height %.0f of %.0f (started %.0f), reached point %d of %d => %s"),
				StairTime, StairBestZ, Top, StairStartZ, StairTarget, StairPoints.Num() - 1,
				(StairBestZ - StairStartZ > 0.7f * (Top - StairStartZ)) ? TEXT("CLIMBED") : TEXT("DID NOT CLIMB"));
			Shot(StairModels.Num() > 0 ? *FString::Printf(TEXT("3_stair_%d"), StairModels.Num()) : TEXT("3_stair"));
			Next(1.2f);
			if (StairModels.Num() > 0)
			{
				Phase = 3;
			}
		}
		break;
	}
	case 5: // a fire escape: stand at the foot, press E, climb
	{
		AClimbRoute* Best = nullptr;
		double BestD = 1e18;
		for (TActorIterator<AClimbRoute> It(World); It; ++It)
		{
			if (It->Points.Num() < 2) continue;
			const double D = FVector::DistSquared2D(It->At(0.f), Pawn->GetActorLocation());
			if (D < BestD) { BestD = D; Best = *It; }
		}
		if (!Best)
		{
			UE_LOG(LogTemp, Warning, TEXT("CITYPROBE climb: no climb route actor"));
			Phase = 7;
			Clock = 0.f;
			break;
		}
		ClimbRoute = Best;
		const FVector Foot = Best->At(0.f);
		ClimbRouteTopZ = Best->At(Best->Length()).Z;
		ClimbBestZ = Foot.Z;
		ClimbTime = 0.f;
		bClimbStarted = false;
		Teleport(Pawn, Foot + Best->Out * 60.f, (-Best->Out).Rotation().Yaw);
		Pawn->ConsumeMovementInputVector(); // no stair-walk input left over
		UE_LOG(LogTemp, Display, TEXT("CITYPROBE climb: route %s, %d points, foot z=%.0f top z=%.0f, length %.0f"), *Best->GetName(), Best->Points.Num(), Foot.Z, ClimbRouteTopZ, Best->Length());
		++Phase;
		Clock = -0.6f;
		break;
	}
	case 6:
	{
		ClimbTime += DeltaTime;
		const FVector Feet = Pawn->GetActorLocation() - FVector(0, 0, HalfH);
		ClimbBestZ = FMath::Max(ClimbBestZ, Feet.Z);
		// P355: E gets on (walking into the ladder does not), forward climbs. Look at it and press what the player would.
		if (ClimbRoute.IsValid() && !Pawn->IsClimbing() && !bClimbStarted)
		{
			if (FVector::Dist2D(Feet, ClimbRoute->At(0.f)) > 130.f)
			{
				// a slow frame (streaming, a busy PC) can carry the pawn off: stand it at the foot again
				Teleport(Pawn, ClimbRoute->At(0.f) + ClimbRoute->Out * 60.f, (-ClimbRoute->Out).Rotation().Yaw);
				Pawn->ConsumeMovementInputVector();
			}
			if (PC && PC->PlayerCameraManager)
			{
				PC->SetControlRotation((ClimbRoute->At(0.f) + FVector(0.f, 0.f, 90.f) - PC->PlayerCameraManager->GetCameraLocation()).Rotation());
			}
			if (ClimbTime > 2.f && Pawn->GetInteraction() && Pawn->GetInteraction()->GetFocusedActor() == ClimbRoute.Get())
			{
				Pawn->GetInteraction()->InteractFocused(); // what E does
				bClimbStarted = Pawn->IsClimbing();
				UE_LOG(LogTemp, Display, TEXT("CITYPROBE climb: E after %.1f s, %s"), ClimbTime, bClimbStarted ? TEXT("on the ladder") : TEXT("refused"));
			}
		}
		else if (Pawn->IsClimbing())
		{
			Pawn->Push(FVector2D(0.f, 1.f));
		}
		if (ClimbTime > 5.f && ClimbTime < 5.1f)
		{
			Shot(TEXT("4_climb"));
		}
		if (ClimbTime > 45.f || (!Pawn->IsClimbing() && (bClimbStarted || ClimbTime > 10.f)))
		{
			UE_LOG(LogTemp, Display, TEXT("CITYPROBE climb: %.1f s, best foot z=%.0f of route top %.0f => %s"), ClimbTime, ClimbBestZ, ClimbRouteTopZ,
				ClimbBestZ > ClimbRouteTopZ - 120.f ? TEXT("REACHED THE ROOF") : TEXT("STARTED/PARTIAL (see z)"));
			Next(1.f);
		}
		break;
	}
	case 7: // navmesh path from the survivor, and the zombies
	{
		UNavigationSystemV1* Nav = UNavigationSystemV1::GetCurrent(World);
		FString NavInfo = TEXT("no navigation system");
		if (Nav)
		{
			ANavigationData* Data = Nav->GetDefaultNavDataInstance(FNavigationSystem::DontCreate);
			const FVector From = Pawn->GetActorLocation() - FVector(0, 0, HalfH);
			int32 Ok = 0, Tried = 0;
			for (int32 i = 0; i < 8 && Data; ++i)
			{
				const FVector To = From + FVector(FMath::Cos(i * PI / 4.0), FMath::Sin(i * PI / 4.0), 0.0) * 3000.0;
				FNavLocation Proj;
				if (!Nav->ProjectPointToNavigation(To, Proj, FVector(300, 300, 400)))
				{
					continue;
				}
				++Tried;
				FPathFindingQuery Query(nullptr, *Data, From, Proj.Location, Data->GetDefaultQueryFilter());
				const FPathFindingResult R = Nav->FindPathSync(Query, EPathFindingMode::Regular);
				if (R.IsSuccessful() && R.Path.IsValid())
				{
					++Ok;
				}
			}
			if (const ARecastNavMesh* R = Cast<ARecastNavMesh>(Data))
			{
				UE_LOG(LogTemp, Display, TEXT("CITYPROBE navmesh now: tiles=%d building=%s"), R->GetNavMeshTilesCount(),
					UNavigationSystemV1::IsNavigationBeingBuilt(World) ? TEXT("yes") : TEXT("no"));
			}
			FNavLocation Here;
			const bool bOnNav = Data && Nav->ProjectPointToNavigation(From, Here, FVector(200, 200, 300));
			NavInfo = FString::Printf(TEXT("navdata=%s survivor_on_navmesh=%s paths_ok=%d/%d (30 m in 8 directions, those with a navmesh point)"),
				Data ? *Data->GetName() : TEXT("none"), bOnNav ? TEXT("yes") : TEXT("NO"), Ok, Tried);
		}
		int32 Zombies = 0;
		for (TActorIterator<AMAZombieCharacter> It(World); It; ++It) { ++Zombies; }
		UE_LOG(LogTemp, Display, TEXT("CITYPROBE nav: %s zombie_actors=%d"), *NavInfo, Zombies);
		Next(0.5f);
		break;
	}
	case 8: // a vehicle's glovebox
	{
		AMAVehicleLootContainer* Best = nullptr;
		double BestD = 1e18;
		for (TActorIterator<AMAVehicleLootContainer> It(World); It; ++It)
		{
			const double D = FVector::DistSquared2D(It->GetActorLocation(), Pawn->GetActorLocation());
			if (D < BestD && !It->IsLooted()) { BestD = D; Best = *It; }
		}
		if (!Best)
		{
			UE_LOG(LogTemp, Warning, TEXT("CITYPROBE loot: no vehicle loot spot"));
			Next();
			break;
		}
		const FVector Spot = Best->GetActorLocation();
		Teleport(Pawn, FVector(Spot.X, Spot.Y - 90.f, Spot.Z - 80.f), 90.f);
		const bool bDone = Best->TrySearch(Pawn);
		UE_LOG(LogTemp, Display, TEXT("CITYPROBE loot: %s at (%.0f,%.0f,%.0f) search=%s looted=%s"), *Best->GetName(), Spot.X, Spot.Y, Spot.Z,
			bDone ? TEXT("done") : TEXT("REFUSED"), Best->IsLooted() ? TEXT("yes") : TEXT("no"));
		Shot(TEXT("5_loot"));
		Next(2.f);
		NavWait = NavGap = 0.f;
		break;
	}
	case 9: // the navmesh finishing, then a path test around the survivor
	{
		NavWait += DeltaTime;
		const bool bBuilding = UNavigationSystemV1::IsNavigationBeingBuilt(World);
		if (bBuilding && NavWait < 240.f)
		{
			break;
		}
		UNavigationSystemV1* Nav = UNavigationSystemV1::GetCurrent(World);
		ANavigationData* Data = Nav ? Nav->GetDefaultNavDataInstance(FNavigationSystem::DontCreate) : nullptr;
		int32 Ok = 0, Tried = 0;
		const FVector From = Pawn->GetActorLocation() - FVector(0, 0, HalfH);
		float Longest = 0.f;
		for (int32 i = 0; i < 16 && Data; ++i)
		{
			const FVector To = From + FVector(FMath::Cos(i * PI / 8.0), FMath::Sin(i * PI / 8.0), 0.0) * 6000.0;
			FNavLocation Proj;
			if (!Nav->ProjectPointToNavigation(To, Proj, FVector(300, 300, 400)))
			{
				continue;
			}
			++Tried;
			FPathFindingQuery Query(nullptr, *Data, From, Proj.Location, Data->GetDefaultQueryFilter());
			const FPathFindingResult R = Nav->FindPathSync(Query, EPathFindingMode::Regular);
			if (R.IsSuccessful() && R.Path.IsValid() && !R.IsPartial())
			{
				++Ok;
				Longest = FMath::Max(Longest, R.Path->GetLength());
			}
		}
		// "Nothing being built" can be a gap between two batches of tiles (5.9, once in three runs: 0 of 9 paths, then 16 of 16):
		// only a hole that stays is a fault.
		const bool bWhole = Tried >= 12 && Ok * 4 >= Tried * 3;
		if (!bWhole && NavGap < 40.f)
		{
			UE_CLOG(NavGap == 0.f, LogTemp, Display, TEXT("CITYPROBE nav gap: %d/%d full paths after %.0f s of waiting, looking again"), Ok, Tried, NavWait);
			NavGap += FMath::Max(DeltaTime, 0.001f);
			break;
		}
		UE_CLOG(NavGap > 0.f, LogTemp, Display, TEXT("CITYPROBE nav gap: %s after %.1f s"), bWhole ? TEXT("closed") : TEXT("STILL OPEN"), NavGap);
		UE_LOG(LogTemp, Display, TEXT("CITYPROBE nav final: navmesh %s after %.0f s of waiting (%.0f s since control); full paths %d/%d to points 60 m out in 16 directions, longest %.0f cm"),
			bBuilding ? TEXT("STILL BUILDING") : TEXT("finished"), NavWait, SinceControl, Ok, Tried, Longest);
		Next(0.5f);
		break;
	}
	default:
	{
		// Navigation and interactive objects finish independently.
		if (Gameplay->IsStreaming() && SinceControl < 360.f)
		{
			return;
		}
		int32 Doors = 0;
		for (TActorIterator<AMADoorActor> It(World); It; ++It) { ++Doors; }
		UE_LOG(LogTemp, Display, TEXT("CITYPROBE end: doors now %d, gameplay streaming %s (%d buildings left), worst stream tick %.1f ms"),
			Doors, Gameplay->IsStreaming() ? TEXT("on") : TEXT("done"), Gameplay->StreamPending(), Gameplay->GetStats().StreamWorstTickMs);
		bFinished = true;
		if (FParse::Param(FCommandLine::Get(), TEXT("MACityProbeQuit")))
		{
			FPlatformMisc::RequestExit(false);
		}
		break;
	}
	}
}
