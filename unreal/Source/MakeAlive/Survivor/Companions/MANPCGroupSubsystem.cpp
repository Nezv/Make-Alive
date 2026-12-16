#include "Survivor/Companions/MANPCGroupSubsystem.h" // same folder (the module root is not an include path: root files prefix AI/, files in AI\ do not)

#include "City/Runtime/MACityLoader.h"
#include "DrawDebugHelpers.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "NavigationSystem.h"
#include "Data/MALootTableData.h"            // P269: the loot roll the player's search makes (mirrored in TryLeaderSearch)
#include "Survivor/Creation/Dice.h"                            // P269: FRolledSurvivor + Dice::RollGroup (each stray rolled like a dice survivor)
#include "Items/Loot.h"                            // P269: ALootContainer::TrySearch/ResolveLootTable (the player's search path)
#include "Items/MAInventoryComponent.h"            // P269: searched loot goes to the leader's pack, as the player's does
#include "Survivor/Companions/MASurvivorAIController.h"          // P269: SetFollowTarget/SetRoamGoal/SetRoamPaused/SetBrainSuspended
#include "Survivor/Character/MASurvivorAttributes.h"            // P269: living-leader checks read Health
#include "Survivor/Character/MASurvivorCharacter.h"             // P269: the stray pawns themselves (SpawnActor + SetSurvivorProfile, as in Modes)
#include "Survivor/Creation/MAPersonaRoller.h"        // P269: district-weighted persona re-roll for strays
#include "Survivor/Condition/MASurvivorSkillsComponent.h" // P269: Wits XP for a leader's search, as the player's
#include "City/Interactables/MADoorActor.h"               // P269: door POIs (Interact opens quietly, making its creak noise)
#include "Zombies/AI/MAHordeDirectorSubsystem.h" // P269: placement waits for the horde to have seeded

DEFINE_LOG_CATEGORY_STATIC(LogMANPCGroups, Log, All);

namespace
{
	int32 GNPCGroups = 4;
	int32 GNPCDebug = 0;
	FAutoConsoleVariableRef CVarNPCGroups(TEXT("MA.NPC.Groups"), GNPCGroups,
		TEXT("P269: stray survivor groups placed at game start (default 4, clamped 0..6; 0 = none). Read once at placement; restart the level to apply."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarNPCDebug(TEXT("MA.NPC.Debug"), GNPCDebug,
		TEXT("1 = draw each stray group's leader, goal and state (P269)."), ECVF_Cheat);

	constexpr float SpawnKeepOutCm = 6000.f;        // >60 m from the player spawn (the brief's keep-out)
	constexpr float GroupHomeSeparationCm = 8000.f; // group homes at least 80 m apart at placement
	constexpr float HoldRadiusCm = 2000.f;          // 20 m: hold and face whoever came this close (player or stray group)
	constexpr float HoldReleaseCm = 2200.f;         // ... and stay held until 22 m (hysteresis, no flickering at the edge)
	constexpr float ArrivalAcceptCm = 200.f;        // subsystem-side arrival at a POI point (the brain's own radius is 70 cm)
	constexpr float NearStepSeconds = 0.25f;        // the near step cadence (the threat scan's pace)
	constexpr float FarStepSeconds = 1.0f;          // the far step cadence: a cheap 1 Hz timer
	constexpr float FarStepSpeedCmS = 450.f;        // far teleport-step speed (a walk, 500, with margin)
	constexpr float PlaceRetrySeconds = 1.0f;
	constexpr float HordeSeedWaitSeconds = 15.0f;   // placement waits this long for the horde, then places anyway
	constexpr int32 PoiPickAttempts = 24;
	constexpr float TravelTimeoutSeconds = 180.f;   // a POI the leader cannot reach is skipped after this
	constexpr float MaxLootDistanceCm = 250.f;      // ASurvivorCharacter.cpp's MaxLootDistance2DCm, mirrored for the reach check

	// Mirrored from MAHordeDirectorSubsystem.cpp's DistrictPlans (name, anchor, radius only; its zombie counts
	// do not concern groups). That table is file-private there and that file is outside this item's claim, so
	// the anchors are duplicated here -- keep in sync, and dedupe by exposing the table in the horde header.
	struct FDistrictPlan
	{
		const TCHAR* Name;
		FVector AnchorCm;
		float RadiusCm;
	};

	const FDistrictPlan DistrictPlans[] = {
		{ TEXT("main_street"),      FVector(0.0, -6000.0, 0.0),     5500.f },
		{ TEXT("centre_downtown"),  FVector(0.0, -12500.0, 0.0),    8500.f },
		{ TEXT("hospital"),         FVector(12500.0, -17500.0, 0.0), 4500.f },
		{ TEXT("military_outpost"), FVector(34500.0, -37000.0, 0.0), 5000.f },
		{ TEXT("police_central"),   FVector(2600.0, -2800.0, 0.0),   4000.f },
		{ TEXT("police_west"),      FVector(-23500.0, 1500.0, 0.0),  4000.f },
		{ TEXT("police_east"),      FVector(26500.0, -15500.0, 0.0), 4000.f },
		{ TEXT("old_town"),         FVector(-18000.0, -8000.0, 0.0), 9000.f },
		{ TEXT("glassfield"),       FVector(-19000.0, -24000.0, 0.0), 8000.f },
		{ TEXT("northway"),         FVector(14000.0, -21000.0, 0.0), 8000.f },
		{ TEXT("charforge"),        FVector(21000.0, -9500.0, 0.0),  7500.f },
		{ TEXT("pear_harbour"),     FVector(9000.0, 0.0, 0.0),      7000.f },
		{ TEXT("west_district"),    FVector(-31000.0, -1000.0, 0.0), 8500.f },
		{ TEXT("the_star"),         FVector(0.0, -29500.0, 0.0),    6500.f },
		{ TEXT("se_peninsula"),     FVector(30000.0, 11000.0, 0.0), 7000.f },
		{ TEXT("privlands"),        FVector(32000.0, -6000.0, 0.0), 8000.f },
		{ TEXT("farm_belt"),        FVector(-30000.0, -43000.0, 0.0), 15000.f },
		{ TEXT("forest"),           FVector(43000.0, 9000.0, 0.0),  12000.f },
	};

	const FVector PlayerSpawnCm(0.0, -200.0, 0.0); // city_layout SPAWN, as in MAHordeDirectorSubsystem.cpp

	float FlatDistanceCm(const FVector& A, const FVector& B)
	{
		return FMath::Sqrt(FMath::Square(A.X - B.X) + FMath::Square(A.Y - B.Y));
	}

	int32 NearestDistrictIndex(const FVector& PointCm)
	{
		int32 Best = 0;
		double BestDistSq = TNumericLimits<double>::Max();
		for (int32 i = 0; i < UE_ARRAY_COUNT(DistrictPlans); ++i)
		{
			const double DistSq = FMath::Square(PointCm.X - DistrictPlans[i].AnchorCm.X)
				+ FMath::Square(PointCm.Y - DistrictPlans[i].AnchorCm.Y);
			if (DistSq < BestDistSq)
			{
				BestDistSq = DistSq;
				Best = i;
			}
		}
		return Best;
	}

	bool IsPawnAlive(const ASurvivorCharacter* Pawn)
	{
		const UMASurvivorAttributeSet* Attributes = Pawn ? Pawn->GetAttributes() : nullptr;
		return Attributes && Attributes->GetHealth() > 0.f;
	}

	/** The leader pick (no Leadership stat exists): Ruler first, then Hero, then Wits, then Fighting. */
	int32 LeaderScore(const FRolledSurvivor& Who)
	{
		int32 Score = Who.Wits * 10 + Who.Fighting;
		if (Who.Persona.Archetype == EMAPersonaArchetype::Ruler)
		{
			Score += 1000;
		}
		else if (Who.Persona.Archetype == EMAPersonaArchetype::Hero)
		{
			Score += 400;
		}
		return Score;
	}

	const TCHAR* PoiKindWord(EMANPCPoiKind Kind)
	{
		switch (Kind)
		{
		case EMANPCPoiKind::Loot: return TEXT("loot");
		case EMANPCPoiKind::Door: return TEXT("door");
		default: return TEXT("point");
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Subsystem lifecycle

bool UMANPCGroupSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	// Game worlds that are not clients (the authority spawns and moves the strays, as the horde director does).
	return Super::ShouldCreateSubsystem(Outer) && World && World->IsGameWorld() && World->GetNetMode() != NM_Client
		&& !MACityLoader::IsWorldOnly();
}

void UMANPCGroupSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	// The street's own seed, as Modes reads it, on this subsystem's own stream: the same seed places the
	// same strangers (districts, group sizes, member rolls), on every machine of a game.
	int32 WorldSeed = 1;
	FParse::Value(FCommandLine::Get(), TEXT("MASeed="), WorldSeed);
	Dice.Initialize(static_cast<int32>(static_cast<uint32>(WorldSeed) * 7919u + 269269u));
	StartedAtSeconds = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
}

void UMANPCGroupSubsystem::Deinitialize()
{
	Groups.Reset();
	Pois.Reset();
	bPlaced = false;
	PlacedSurvivorCount = 0;
	Super::Deinitialize();
}

TStatId UMANPCGroupSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMANPCGroupSubsystem, STATGROUP_Tickables);
}

void UMANPCGroupSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	UWorld* World = GetWorld();
	if (!World || World->GetNetMode() == NM_Client)
	{
		return;
	}
	const double Now = World->GetTimeSeconds();

	if (!bPlaced)
	{
		if (Now >= NextPlaceAttemptSeconds)
		{
			NextPlaceAttemptSeconds = Now + PlaceRetrySeconds;
			if (TryPlaceGroups(World, Now))
			{
				bPlaced = true;
			}
		}
		if (!bPlaced)
		{
			return; // still waiting for the horde/navmesh: nothing else to do yet
		}
	}

	for (FGroup& Group : Groups)
	{
		if (Group.bDead || Now < Group.NextStepSeconds)
		{
			continue;
		}
		StepGroup(Group, World, Now);
	}

	if (GNPCDebug != 0)
	{
		DrawGroupDebug(World);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Placement

bool UMANPCGroupSubsystem::ProjectToNavigation(UWorld* World, const FVector& PointCm, FVector& OutCm) const
{
	UNavigationSystemV1* NavSys = World ? FNavigationSystem::GetCurrent<UNavigationSystemV1>(World) : nullptr;
	if (!NavSys)
	{
		return false;
	}
	FNavLocation NavLocation;
	if (!NavSys->ProjectPointToNavigation(PointCm, NavLocation, FVector(400.f, 400.f, 400.f)))
	{
		return false;
	}
	OutCm = NavLocation.Location;
	return true;
}

void UMANPCGroupSubsystem::CollectPois(UWorld* World)
{
	Pois.Reset();
	if (!World)
	{
		return;
	}
	// Loot containers, vehicle spots included (AMAVehicleLootContainer is an ALootContainer): the stand point
	// is the centre of the reach box, projected to the navmesh (a vehicle spot's box sits at its surface, so
	// the projection lands beside the vehicle, where the searcher stands).
	for (TActorIterator<ALootContainer> It(World); It; ++It)
	{
		ALootContainer* Container = *It;
		FVector PointCm;
		if (!Container || !ProjectToNavigation(World, Container->GetReachBox().GetCenter(), PointCm))
		{
			continue;
		}
		FPoi& Poi = Pois.AddDefaulted_GetRef();
		Poi.PointCm = PointCm;
		Poi.Actor = Container;
		Poi.Kind = EMANPCPoiKind::Loot;
		Poi.DistrictIndex = NearestDistrictIndex(PointCm);
	}
	// Building doors: stand 160 cm off the leaf's plane at its middle (inside the door's own 260 cm server
	// slack, so Interact reaches), the side that projects to the navmesh.
	for (TActorIterator<AMADoorActor> It(World); It; ++It)
	{
		AMADoorActor* Door = *It;
		if (!Door)
		{
			continue;
		}
		const FVector MidCm = Door->GetActorLocation() + Door->GetActorForwardVector() * (Door->DoorWidth * 0.5f);
		FVector PointCm;
		if (!ProjectToNavigation(World, MidCm + Door->GetActorRightVector() * 160.f, PointCm)
			&& !ProjectToNavigation(World, MidCm - Door->GetActorRightVector() * 160.f, PointCm))
		{
			continue;
		}
		FPoi& Poi = Pois.AddDefaulted_GetRef();
		Poi.PointCm = PointCm;
		Poi.Actor = Door;
		Poi.Kind = EMANPCPoiKind::Door;
		Poi.DistrictIndex = NearestDistrictIndex(PointCm);
	}
	// Deterministic order (kind, place, name), so the dice picks the same POIs whatever the iteration order was.
	Pois.Sort([](const FPoi& A, const FPoi& B)
	{
		if (A.Kind != B.Kind)
		{
			return A.Kind < B.Kind;
		}
		if (!FMath::IsNearlyEqual(A.PointCm.X, B.PointCm.X))
		{
			return A.PointCm.X < B.PointCm.X;
		}
		if (!FMath::IsNearlyEqual(A.PointCm.Y, B.PointCm.Y))
		{
			return A.PointCm.Y < B.PointCm.Y;
		}
		if (!FMath::IsNearlyEqual(A.PointCm.Z, B.PointCm.Z))
		{
			return A.PointCm.Z < B.PointCm.Z;
		}
		const FString NameA = A.Actor.IsValid() ? A.Actor->GetName() : FString();
		const FString NameB = B.Actor.IsValid() ? B.Actor->GetName() : FString();
		return NameA < NameB;
	});
}

bool UMANPCGroupSubsystem::TryPlaceGroups(UWorld* World, double NowSeconds)
{
	const int32 Wanted = FMath::Clamp(GNPCGroups, 0, 6);
	if (Wanted == 0)
	{
		UE_LOG(LogMANPCGroups, Display, TEXT("NPC GROUPS placed 0 groups (MA.NPC.Groups 0)"));
		return true;
	}
	// After the horde seeds (its 8 m spawn keep-out is already in force there); place anyway if it never can.
	if (UMAHordeDirectorSubsystem* Horde = UMAHordeDirectorSubsystem::Get(World))
	{
		if (!Horde->IsSeeded() && NowSeconds - StartedAtSeconds < HordeSeedWaitSeconds)
		{
			return false;
		}
	}
	UNavigationSystemV1* NavSys = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
	if (!NavSys || UNavigationSystemV1::IsNavigationBeingBuilt(World))
	{
		return false; // the navmesh is not usable yet: retry (silently, as the horde director does)
	}

	CollectPois(World);
	if (Pois.IsEmpty())
	{
		UE_LOG(LogMANPCGroups, Warning, TEXT("NPC GROUPS placed 0 groups: no loot container or door projected onto the navmesh in this world"));
		return true;
	}

	// The 60 m keep-out reads the city's spawn and any player pawn already standing.
	TArray<FVector> KeepOuts;
	KeepOuts.Add(PlayerSpawnCm);
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (const APawn* Pawn = It->IsValid() ? It->Get()->GetPawn() : nullptr)
		{
			KeepOuts.Add(Pawn->GetActorLocation());
		}
	}

	// Districts in a shuffled (seeded) order, one group per district, until MA.NPC.Groups is satisfied.
	TArray<int32> DistrictOrder;
	for (int32 i = 0; i < UE_ARRAY_COUNT(DistrictPlans); ++i)
	{
		DistrictOrder.Add(i);
	}
	for (int32 i = DistrictOrder.Num() - 1; i > 0; --i)
	{
		DistrictOrder.Swap(i, Dice.RandRange(0, i));
	}

	TArray<FVector> Homes;
	FString Summary;
	for (const int32 DistrictIndex : DistrictOrder)
	{
		if (Groups.Num() >= Wanted)
		{
			break;
		}
		const FDistrictPlan& Plan = DistrictPlans[DistrictIndex];
		TArray<const FPoi*> Candidates;
		for (const FPoi& Poi : Pois)
		{
			if (Poi.DistrictIndex == DistrictIndex)
			{
				Candidates.Add(&Poi);
			}
		}
		if (Candidates.IsEmpty())
		{
			continue;
		}

		bool bPlacedHere = false;
		for (int32 Try = 0; Try < PoiPickAttempts && !bPlacedHere; ++Try)
		{
			const FPoi* Home = Candidates[Dice.RandRange(0, Candidates.Num() - 1)];
			bool bTooClose = false;
			for (const FVector& KeepOut : KeepOuts)
			{
				bTooClose |= FlatDistanceCm(Home->PointCm, KeepOut) < SpawnKeepOutCm;
			}
			for (const FVector& PlacedHome : Homes)
			{
				bTooClose |= FlatDistanceCm(Home->PointCm, PlacedHome) < GroupHomeSeparationCm;
			}
			if (bTooClose)
			{
				continue;
			}
			if (Home->Kind == EMANPCPoiKind::Loot)
			{
				if (const ALootContainer* Container = Cast<ALootContainer>(Home->Actor.Get()))
				{
					if (Container->IsLooted())
					{
						continue; // a home worth arriving at holds something (or a door to open)
					}
				}
			}

			// Roll the group like dice survivors: one RollGroup per member seed (body, hair, traits, persona
			// and stars exactly as the New Game roll makes them), size 2 to 4 from this stream.
			const int32 Size = Dice.RandRange(2, 4);
			TArray<FRolledSurvivor> Profiles;
			for (int32 Member = 0; Member < Size; ++Member)
			{
				const int32 MemberSeed = Dice.RandRange(0, 1000000000);
				TArray<FRolledSurvivor> Rolled = ::Dice::RollGroup(MemberSeed); // ::Dice, not the Dice stream member
				FRolledSurvivor Who = Rolled.IsValidIndex(0) ? Rolled[0] : FRolledSurvivor();
				// Dice.h's stray hookup: the persona is re-rolled district-weighted for the district found in.
				// RollGroup already applied a persona's nudges to the stars, so this roll replaces the persona
				// only (its nudges are not applied again).
				Who.Persona = MAPersonaRoller::Roll(MemberSeed, PlacedSurvivorCount + Member, Who.bMale, FName(Plan.Name), Who.Traits);
				Profiles.Add(Who);
			}
			int32 LeaderIndex = 0;
			for (int32 Member = 1; Member < Profiles.Num(); ++Member)
			{
				if (LeaderScore(Profiles[Member]) > LeaderScore(Profiles[LeaderIndex]))
				{
					LeaderIndex = Member;
				}
			}

			// Spawn in profile order (Modes' pattern), never registered in the community: TAB cannot take them.
			TArray<ASurvivorCharacter*> Pawns;
			Pawns.SetNum(Profiles.Num());
			for (int32 Member = 0; Member < Profiles.Num(); ++Member)
			{
				FVector SpawnLoc = Home->PointCm;
				if (Member != LeaderIndex)
				{
					// A ring spot around the home POI, projected to the navmesh (first that lands).
					const float AngleRad = static_cast<float>(Member) * 2.399963f + static_cast<float>(Member) * 0.7f;
					for (int32 Attempt = 0; Attempt < 6; ++Attempt)
					{
						const float RadiusCm = 350.f + 150.f * static_cast<float>(Attempt);
						const FVector Candidate = Home->PointCm + FVector(FMath::Cos(AngleRad + static_cast<float>(Attempt) * 0.7f) * RadiusCm,
							FMath::Sin(AngleRad + static_cast<float>(Attempt) * 0.7f) * RadiusCm, 0.f);
						FVector ProjectedCm;
						if (ProjectToNavigation(World, Candidate, ProjectedCm))
						{
							SpawnLoc = ProjectedCm;
							break;
						}
					}
				}
				const FRotator SpawnRot(0.f, Dice.FRandRange(0.f, 360.f), 0.f);
				FActorSpawnParameters How;
				How.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
				ASurvivorCharacter* Pawn = World->SpawnActor<ASurvivorCharacter>(SpawnLoc + FVector(0.f, 0.f, 150.f), SpawnRot, How);
				if (!Pawn)
				{
					continue;
				}
				Pawn->SetSurvivorProfile(Profiles[Member]);
				Pawn->Tags.AddUnique(TEXT("MANPCStray")); // not in the community; this tag is all that marks them
				if (AMASurvivorAIController* AI = World->SpawnActor<AMASurvivorAIController>())
				{
					AI->Possess(Pawn); // possess first: OnPossess clears group state, the targets are set after
				}
				Pawns[Member] = Pawn;
			}
			ASurvivorCharacter* LeaderPawn = Pawns.IsValidIndex(LeaderIndex) ? Pawns[LeaderIndex] : nullptr;
			if (!LeaderPawn)
			{
				for (ASurvivorCharacter* Pawn : Pawns)
				{
					if (Pawn)
					{
						Pawn->Destroy();
					}
				}
				continue; // no leader, no group: try another home POI
			}

			FGroup Group;
			Group.Index = Groups.Num();
			Group.District = FName(Plan.Name);
			Group.DistrictIndex = DistrictIndex;
			Group.Leader = LeaderPawn;
			Group.GoalCm = Home->PointCm;
			Group.PoiActor = Home->Actor;
			Group.PoiKind = Home->Kind;
			Group.Phase = EMANPCGroupPhase::Traveling;
			Group.TravelStartSeconds = NowSeconds;
			Group.NextStepSeconds = NowSeconds;
			int32 SpawnedHere = 0;
			for (int32 Member = 0; Member < Pawns.Num(); ++Member)
			{
				if (!Pawns[Member])
				{
					continue;
				}
				++SpawnedHere;
				if (Member == LeaderIndex)
				{
					continue;
				}
				Group.Followers.Add(Pawns[Member]);
			}
			if (AMASurvivorAIController* LeaderAI = ControllerOf(LeaderPawn))
			{
				LeaderAI->SetRoamGoal(Home->PointCm);
			}
			for (int32 Follower = 0; Follower < Group.Followers.Num(); ++Follower)
			{
				if (AMASurvivorAIController* FollowerAI = ControllerOf(Group.Followers[Follower].Get()))
				{
					FollowerAI->SetFollowTarget(LeaderPawn, Follower + 1);
				}
			}
			PlacedSurvivorCount += SpawnedHere;
			Homes.Add(Home->PointCm);
			Groups.Add(MoveTemp(Group));
			Summary += FString::Printf(TEXT("%s %d; "), Plan.Name, SpawnedHere);
			bPlacedHere = true;
		}
	}

	UE_LOG(LogMANPCGroups, Display, TEXT("NPC GROUPS placed %d groups (%d survivors, wanted %d): %s"),
		Groups.Num(), PlacedSurvivorCount, Wanted, Groups.IsEmpty() ? TEXT("none (no district POI clear of the keep-outs)") : *Summary);
	return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// The group steps

AMASurvivorAIController* UMANPCGroupSubsystem::ControllerOf(const ASurvivorCharacter* Pawn)
{
	return Pawn ? Cast<AMASurvivorAIController>(Pawn->GetController()) : nullptr;
}

bool UMANPCGroupSubsystem::NearestPlayerLocation(const UWorld* World, const FVector& FromCm, FVector& OutCm) const
{
	bool bFound = false;
	float BestDistCm = TNumericLimits<float>::Max();
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		const APlayerController* Controller = It->IsValid() ? It->Get() : nullptr;
		const APawn* Pawn = Controller ? Controller->GetPawn() : nullptr;
		if (!Pawn)
		{
			continue;
		}
		const float DistCm = FlatDistanceCm(FromCm, Pawn->GetActorLocation());
		if (!bFound || DistCm < BestDistCm)
		{
			bFound = true;
			BestDistCm = DistCm;
			OutCm = Pawn->GetActorLocation();
		}
	}
	return bFound;
}

bool UMANPCGroupSubsystem::EnsureLivingLeader(FGroup& Group)
{
	// Prune the dead from the followers either way (a corpse stays in the world; the group stops tracking it).
	TArray<TWeakObjectPtr<ASurvivorCharacter>> AliveFollowers;
	for (const TWeakObjectPtr<ASurvivorCharacter>& Follower : Group.Followers)
	{
		if (IsPawnAlive(Follower.Get()))
		{
			AliveFollowers.Add(Follower);
		}
	}
	if (IsPawnAlive(Group.Leader.Get()))
	{
		Group.Followers = AliveFollowers;
		return true;
	}
	if (AliveFollowers.IsEmpty())
	{
		Group.Leader.Reset();
		Group.Followers.Reset();
		return false;
	}
	// The first living follower takes over: same goal, same POI, follow targets re-pointed at the new leader.
	ASurvivorCharacter* NewLeader = AliveFollowers[0].Get();
	Group.Leader = NewLeader;
	Group.Followers.Reset();
	for (int32 i = 1; i < AliveFollowers.Num(); ++i)
	{
		Group.Followers.Add(AliveFollowers[i]);
	}
	if (AMASurvivorAIController* LeaderAI = ControllerOf(NewLeader))
	{
		LeaderAI->ClearFollowTarget();
		LeaderAI->SetRoamGoal(Group.GoalCm);
		if (Group.bSuspended)
		{
			LeaderAI->SetBrainSuspended(true);
		}
	}
	for (int32 i = 0; i < Group.Followers.Num(); ++i)
	{
		if (AMASurvivorAIController* FollowerAI = ControllerOf(Group.Followers[i].Get()))
		{
			FollowerAI->SetFollowTarget(NewLeader, i + 1);
		}
	}
	Group.Phase = EMANPCGroupPhase::Traveling; // the new leader walks to the goal it inherited
	UE_LOG(LogMANPCGroups, Display, TEXT("NPC group %d (%s): leader lost, %s takes over"), Group.Index, *Group.District.ToString(), *NewLeader->GetName());
	return true;
}

void UMANPCGroupSubsystem::StepGroup(FGroup& Group, UWorld* World, double NowSeconds)
{
	if (!EnsureLivingLeader(Group))
	{
		Group.bDead = true;
		UE_LOG(LogMANPCGroups, Display, TEXT("NPC group %d (%s): nobody left alive"), Group.Index, *Group.District.ToString());
		return;
	}
	ASurvivorCharacter* Leader = Group.Leader.Get();
	if (!Leader)
	{
		Group.NextStepSeconds = NowSeconds + NearStepSeconds;
		return;
	}
	const FVector LeaderLocationCm = Leader->GetActorLocation();

	FVector PlayerLocationCm;
	const bool bHasPlayer = NearestPlayerLocation(World, LeaderLocationCm, PlayerLocationCm);
	const float DistToPlayerCm = bHasPlayer ? FlatDistanceCm(LeaderLocationCm, PlayerLocationCm) : TNumericLimits<float>::Max();
	const bool bNear = DistToPlayerCm <= NearRadiusCm;

	if (!bNear)
	{
		// Far: brains suspended, the group moves on this subsystem's 1 Hz timer (teleport-steps, brief-sanctioned).
		if (!Group.bSuspended)
		{
			Group.bSuspended = true;
			if (AMASurvivorAIController* LeaderAI = ControllerOf(Leader))
			{
				LeaderAI->SetBrainSuspended(true);
			}
			for (const TWeakObjectPtr<ASurvivorCharacter>& Follower : Group.Followers)
			{
				if (AMASurvivorAIController* FollowerAI = ControllerOf(Follower.Get()))
				{
					FollowerAI->SetBrainSuspended(true);
				}
			}
		}
		FarStepGroup(Group, World, NowSeconds);
		Group.NextStepSeconds = NowSeconds + FarStepSeconds;
		return;
	}
	if (Group.bSuspended)
	{
		Group.bSuspended = false;
		if (AMASurvivorAIController* LeaderAI = ControllerOf(Leader))
		{
			LeaderAI->SetBrainSuspended(false);
			LeaderAI->SetRoamGoal(Group.GoalCm); // re-drive to the goal the far steps were walking to
		}
		for (const TWeakObjectPtr<ASurvivorCharacter>& Follower : Group.Followers)
		{
			if (AMASurvivorAIController* FollowerAI = ControllerOf(Follower.Get()))
			{
				FollowerAI->SetBrainSuspended(false);
			}
		}
		Group.Phase = (Group.Phase == EMANPCGroupPhase::Resting && NowSeconds < Group.PhaseEndSeconds) ? Group.Phase : EMANPCGroupPhase::Traveling;
		Group.TravelStartSeconds = NowSeconds; // a fresh travel clock from the teleported place
	}

	// Keep 20 m from the player's group: inside it the leader holds and faces the player (talking is P187);
	// the lower-indexed of two stray groups likewise holds for the other (no faction fights yet, no deadlock).
	if (Group.bPausedForPlayer)
	{
		if (!bHasPlayer || DistToPlayerCm >= HoldReleaseCm)
		{
			Group.bPausedForPlayer = false;
		}
	}
	else if (bHasPlayer && DistToPlayerCm < HoldRadiusCm)
	{
		Group.bPausedForPlayer = true;
	}
	FVector OtherLeaderCm;
	bool bOtherClose = false;
	for (const FGroup& Other : Groups)
	{
		if (&Other == &Group || Other.bDead || Other.Index >= Group.Index)
		{
			continue; // only the higher index holds; the lower one proceeds, so the pair never deadlocks
		}
		const ASurvivorCharacter* OtherLeader = Other.Leader.Get();
		if (!OtherLeader)
		{
			continue;
		}
		if (FlatDistanceCm(LeaderLocationCm, OtherLeader->GetActorLocation()) < HoldRadiusCm)
		{
			bOtherClose = true;
			OtherLeaderCm = OtherLeader->GetActorLocation();
			break;
		}
	}
	Group.bPausedForGroup = bOtherClose;

	const bool bPaused = Group.bPausedForPlayer || Group.bPausedForGroup;
	AMASurvivorAIController* LeaderAI = ControllerOf(Leader);
	const FVector FaceCm = Group.bPausedForPlayer ? PlayerLocationCm : OtherLeaderCm;
	if (LeaderAI)
	{
		LeaderAI->SetRoamPaused(bPaused, FaceCm);
	}
	if (bPaused)
	{
		Group.TravelStartSeconds = NowSeconds; // held: the travel timeout does not burn while standing
		Group.NextStepSeconds = NowSeconds + NearStepSeconds;
		return;
	}

	if (Group.Phase == EMANPCGroupPhase::Traveling)
	{
		// Arrived when the brain says so (its Roaming state at the goal) and the pawn really is at the goal:
		// a Fighting/Rescuing leader near the goal point must not "arrive" through its fight.
		const bool bArrived = LeaderAI && LeaderAI->GetOrder() == EMACompanionOrder::Roam
			&& LeaderAI->GetBrainState() == EMACompanionBrainState::Roaming && LeaderAI->IsAtTarget()
			&& FlatDistanceCm(LeaderLocationCm, Group.GoalCm) <= ArrivalAcceptCm;
		if (bArrived)
		{
			ArriveAtPoi(Group, Leader, NowSeconds);
		}
		else if (NowSeconds - Group.TravelStartSeconds > TravelTimeoutSeconds)
		{
			UE_LOG(LogMANPCGroups, Display, TEXT("NPC group %d (%s): POI unreachable in %.0f s, moving on"), Group.Index, *Group.District.ToString(), TravelTimeoutSeconds);
			PickNextPoi(Group, World, NowSeconds);
		}
	}
	else if (NowSeconds >= Group.PhaseEndSeconds)
	{
		PickNextPoi(Group, World, NowSeconds);
	}
	Group.NextStepSeconds = NowSeconds + NearStepSeconds;
}

void UMANPCGroupSubsystem::FarStepGroup(FGroup& Group, UWorld* World, double NowSeconds)
{
	ASurvivorCharacter* Leader = Group.Leader.Get();
	if (!Leader)
	{
		return;
	}
	if (Group.Phase == EMANPCGroupPhase::Resting)
	{
		if (NowSeconds < Group.PhaseEndSeconds)
		{
			return; // resting far away: nothing moves this tick
		}
		PickNextPoi(Group, World, NowSeconds); // sets Traveling and a fresh goal; fall through and step to it
	}

	const FVector LeaderLocationCm = Leader->GetActorLocation();
	FVector ToGoalCm = Group.GoalCm - LeaderLocationCm;
	ToGoalCm.Z = 0.f;
	const float DistCm = ToGoalCm.Size();
	if (DistCm <= ArrivalAcceptCm)
	{
		ArriveAtPoi(Group, Leader, NowSeconds);
		return;
	}
	if (NowSeconds - Group.TravelStartSeconds > TravelTimeoutSeconds)
	{
		UE_LOG(LogMANPCGroups, Display, TEXT("NPC group %d (%s): far POI unreachable in %.0f s, moving on"), Group.Index, *Group.District.ToString(), TravelTimeoutSeconds);
		PickNextPoi(Group, World, NowSeconds);
		return;
	}

	const FVector DirectionCm = ToGoalCm.GetSafeNormal();
	FVector CandidateCm = LeaderLocationCm + DirectionCm * FMath::Min(FarStepSpeedCmS * FarStepSeconds, DistCm);
	CandidateCm.Z = LeaderLocationCm.Z;
	FVector ProjectedCm;
	if (!ProjectToNavigation(World, CandidateCm, ProjectedCm))
	{
		return; // straight into a wall off-navmesh: stand this tick (the travel timeout eventually moves on)
	}
	FRotator Facing(0.f, DirectionCm.Rotation().Yaw, 0.f);
	Leader->SetActorLocationAndRotation(ProjectedCm + FVector(0.f, 0.f, 100.f), Facing, false, nullptr, ETeleportType::TeleportPhysics);
	if (UCharacterMovementComponent* Movement = Leader->GetCharacterMovement())
	{
		Movement->Velocity = FVector::ZeroVector;
	}
	// Followers step with the leader (a ring at walkable offsets): out of view is fine, brief-sanctioned.
	for (int32 i = 0; i < Group.Followers.Num(); ++i)
	{
		ASurvivorCharacter* Follower = Group.Followers[i].Get();
		if (!Follower)
		{
			continue;
		}
		const float AngleRad = static_cast<float>(i) * 2.399963f;
		const FVector SpotCm = ProjectedCm + FVector(FMath::Cos(AngleRad) * 350.f, FMath::Sin(AngleRad) * 350.f, 0.f);
		FVector FollowerCm;
		if (ProjectToNavigation(World, SpotCm, FollowerCm))
		{
			Follower->SetActorLocationAndRotation(FollowerCm + FVector(0.f, 0.f, 100.f), Facing, false, nullptr, ETeleportType::TeleportPhysics);
			if (UCharacterMovementComponent* Movement = Follower->GetCharacterMovement())
			{
				Movement->Velocity = FVector::ZeroVector;
			}
		}
	}
}

void UMANPCGroupSubsystem::ArriveAtPoi(FGroup& Group, ASurvivorCharacter* Leader, double NowSeconds)
{
	float RestSeconds = Dice.FRandRange(4.f, 8.f);
	if (Group.PoiKind == EMANPCPoiKind::Loot)
	{
		if (ALootContainer* Container = Cast<ALootContainer>(Group.PoiActor.Get()))
		{
			// Face the container, then search it through the player's path (noise and all).
			const FVector ToContainerCm = Container->GetActorLocation() - Leader->GetActorLocation();
			if (!ToContainerCm.IsNearlyZero())
			{
				Leader->SetActorRotation(FRotator(0.f, ToContainerCm.Rotation().Yaw, 0.f));
			}
			if (TryLeaderSearch(Leader, Container))
			{
				RestSeconds = Dice.FRandRange(6.f, 14.f);
			}
		}
	}
	else if (Group.PoiKind == EMANPCPoiKind::Door)
	{
		if (AMADoorActor* Door = Cast<AMADoorActor>(Group.PoiActor.Get()))
		{
			// The leader stands at the door point: open it quietly (its creak is the noise), never toggle it shut.
			Door->Interact(Leader);
			RestSeconds = Dice.FRandRange(3.f, 6.f);
		}
	}
	Group.Phase = EMANPCGroupPhase::Resting;
	Group.PhaseEndSeconds = NowSeconds + RestSeconds;
	UE_LOG(LogMANPCGroups, Verbose, TEXT("NPC group %d (%s): at %s (%s), resting %.0f s"),
		Group.Index, *Group.District.ToString(), PoiKindWord(Group.PoiKind),
		Group.PoiActor.IsValid() ? *Group.PoiActor->GetName() : TEXT("point"), RestSeconds);
}

bool UMANPCGroupSubsystem::TryLeaderSearch(ASurvivorCharacter* Leader, ALootContainer* Container) const
{
	// The player's search path (ASurvivorCharacter::Search -> Server_SearchContainer, which gates on local
	// control and is a private RPC, so an AI leader cannot call it): TrySearch does the searched state, the
	// looted-mesh swap and the OnLootSearched broadcast (vehicle spots emit their search noise from there);
	// the loot roll below mirrors the pawn's own (same seed from the container's place).
	if (!Leader || !Container || Container->IsLooted())
	{
		return false;
	}
	const FVector MyLoc = Leader->GetActorLocation();
	const FVector ContainerLoc = Container->GetActorLocation();
	const FBox Box = Container->GetReachBox();
	const bool bWithinReach = FVector::Dist2D(MyLoc, ContainerLoc) <= MaxLootDistanceCm
		|| FVector2D(Box.GetClosestPointTo(MyLoc) - MyLoc).Size() <= MaxLootDistanceCm;
	if (!bWithinReach || FMath::Abs(MyLoc.Z - ContainerLoc.Z) > MaxLootDistanceCm)
	{
		return false;
	}
	if (!Container->TrySearch(Leader))
	{
		return false;
	}
	const uint32 LocHash = GetTypeHash(FIntVector(
		FMath::RoundToInt(ContainerLoc.X),
		FMath::RoundToInt(ContainerLoc.Y),
		FMath::RoundToInt(ContainerLoc.Z)));
	const int32 Seed = static_cast<int32>(HashCombine(LocHash, Container->GetUniqueID()));
	FRandomStream Stream(Seed);
	if (UMAInventoryComponent* Inventory = Leader->GetInventory())
	{
		if (const UMALootTableData* Table = Container->ResolveLootTable())
		{
			TArray<FMALootStack> Stacks;
			Table->RollLoot(Stream, Stacks);
			for (const FMALootStack& Stack : Stacks)
			{
				Inventory->AddItem(Stack.ItemId, Stack.DisplayName, Stack.Quantity);
			}
		}
		else
		{
			UE_LOG(LogMANPCGroups, Warning, TEXT("NPC GROUPS leader %s searched %s with no loot table (LootTableId=%s); fallback Bandage"),
				*Leader->GetName(), *Container->GetName(), *Container->LootTableId.ToString());
			Inventory->AddItem(FName(TEXT("Bandage")), FText::FromString(TEXT("Bandage")), 1);
		}
	}
	if (UMASurvivorSkillsComponent* Skills = Leader->GetSkills())
	{
		Skills->AwardSearchCompleted(false);
	}
	UE_LOG(LogMANPCGroups, Display, TEXT("NPC leader %s searched %s"), *Leader->GetName(), *Container->GetName());
	return true;
}

void UMANPCGroupSubsystem::PickNextPoi(FGroup& Group, UWorld* World, double NowSeconds)
{
	ASurvivorCharacter* Leader = Group.Leader.Get();
	const FVector LeaderLocationCm = Leader ? Leader->GetActorLocation() : Group.GoalCm;

	// In-district POIs worth walking to: not the current one, not looted (loot), at least 12 m away (no
	// stepping to the next shelf). Doors count open or closed (arriving opens a closed one).
	TArray<const FPoi*> Candidates;
	for (const FPoi& Poi : Pois)
	{
		if (Poi.DistrictIndex != Group.DistrictIndex || Poi.Actor.Get() == Group.PoiActor.Get())
		{
			continue;
		}
		if (Poi.Kind == EMANPCPoiKind::Loot)
		{
			if (const ALootContainer* Container = Cast<ALootContainer>(Poi.Actor.Get()))
			{
				if (Container->IsLooted())
				{
					continue;
				}
			}
		}
		if (FlatDistanceCm(Poi.PointCm, LeaderLocationCm) < 1200.f)
		{
			continue;
		}
		Candidates.Add(&Poi);
	}

	const FPoi* Chosen = nullptr;
	if (!Candidates.IsEmpty())
	{
		Chosen = Candidates[Dice.RandRange(0, Candidates.Num() - 1)];
	}
	if (Chosen)
	{
		Group.GoalCm = Chosen->PointCm;
		Group.PoiActor = Chosen->Actor;
		Group.PoiKind = Chosen->Kind;
	}
	else
	{
		// The district's POIs are looted (or none project): walk to a fresh point in the district instead.
		const FDistrictPlan& Plan = DistrictPlans[Group.DistrictIndex];
		FVector PointCm = Plan.AnchorCm;
		for (int32 Try = 0; Try < PoiPickAttempts; ++Try)
		{
			const double Angle = Dice.FRandRange(0.f, static_cast<float>(UE_DOUBLE_PI));
			const double Reach = Plan.RadiusCm * FMath::Sqrt(static_cast<double>(Dice.FRand()));
			const FVector Candidate(Plan.AnchorCm.X + Reach * FMath::Cos(Angle), Plan.AnchorCm.Y + Reach * FMath::Sin(Angle), Plan.AnchorCm.Z);
			if (FlatDistanceCm(Candidate, LeaderLocationCm) < 1200.f)
			{
				continue;
			}
			FVector ProjectedCm;
			if (ProjectToNavigation(World, Candidate, ProjectedCm))
			{
				PointCm = ProjectedCm;
				break;
			}
		}
		Group.GoalCm = PointCm;
		Group.PoiActor.Reset();
		Group.PoiKind = EMANPCPoiKind::Point;
	}
	Group.Phase = EMANPCGroupPhase::Traveling;
	Group.TravelStartSeconds = NowSeconds;
	if (AMASurvivorAIController* LeaderAI = ControllerOf(Leader))
	{
		LeaderAI->SetRoamGoal(Group.GoalCm); // a suspended leader ignores it until resumed; the goal is kept here too
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// MA.NPC.Debug 1

void UMANPCGroupSubsystem::DrawGroupDebug(UWorld* World) const
{
	if (!World)
	{
		return;
	}
	for (const FGroup& Group : Groups)
	{
		const ASurvivorCharacter* Leader = Group.Leader.Get();
		if (Group.bDead || !Leader)
		{
			continue;
		}
		const TCHAR* PhaseWord = Group.Phase == EMANPCGroupPhase::Resting ? TEXT("Resting") : TEXT("Traveling");
		const TCHAR* ExtraWord = Group.bSuspended ? TEXT(" SUSPENDED")
			: Group.bPausedForPlayer ? TEXT(" PAUSED-PLAYER")
			: Group.bPausedForGroup ? TEXT(" PAUSED-GROUP") : TEXT("");
		const FString GoalWord = Group.PoiActor.IsValid()
			? FString::Printf(TEXT("%s %s"), PoiKindWord(Group.PoiKind), *Group.PoiActor->GetName())
			: FString(TEXT("point"));
		const FVector LeaderCm = Leader->GetActorLocation();
		const FString Text = FString::Printf(TEXT("P269 %s %s%s leader %s goal %s"),
			*Group.District.ToString(), PhaseWord, ExtraWord, *Leader->GetName(), *GoalWord);
		DrawDebugString(World, LeaderCm + FVector(0.f, 0.f, 260.f), Text, nullptr, FColor::Yellow, 0.f, true, 13.f);
		DrawDebugSphere(World, Group.GoalCm + FVector(0.f, 0.f, 60.f), 30.f, 10, FColor::Yellow, false, 0.f);
		DrawDebugLine(World, LeaderCm + FVector(0.f, 0.f, 90.f), Group.GoalCm + FVector(0.f, 0.f, 60.f), FColor::Yellow, false, 0.f, 0, 2.f);
	}
}
