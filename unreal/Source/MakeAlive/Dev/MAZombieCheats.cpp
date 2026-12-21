// Zombie playtest cheats (Zombie.md, "Playtest & Packaging"). Console commands, no header: nothing else includes this file.
//
//   MA.SpawnZombies <n> [archetype|mix] [hunt]   n zombies (1..64) at the map's "ZombieSpawn" actors (a TargetPoint tagged
//                                                ZombieSpawn), else in a ring 20-35 m round the local pawn. archetype:
//                                                shambler | runner | crawler | bloated | armored | screamer | mix (default).
//                                                "hunt" sets their anger to Hunting and plays six rifle-loud noises
//                                                at the local pawn (0.7 s apart) so they come for you; without it they
//                                                start Dormant and wake to sight and sound, like the street's walkers.
//   MA.KillAllZombies                            every live zombie actor dies (Die(): the death ragdoll, OnDied)
//   MA.ZombieList                                how many zombie actors are alive, by archetype, and the pool's state
//   MA.ZombieNoise [metres]                      a loud noise at the local pawn (wakes the zombies that hear it); default 60 m
//
// Spawning goes through the game's own path (the plague reanimation's, P283): a Mass entity with the archetype's parameters,
// promoted by UMAZombieRepresentationProcessor onto a pooled actor (UMAZombiePoolSubsystem::AcquireZombie +
// AMAZombieCharacter::ActivateFromPool) and registered with the horde director. No zombie class is touched. The pool is warmed by
// AStreetMode::BeginPlay (Game/Modes.cpp), so these work in any map that runs the street mode, the test map included.
// Authority only (single player is the authority). Development and editor builds only.

#include "CoreMinimal.h"
#include "AIController.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Navigation/PathFollowingComponent.h"
#include "Containers/Ticker.h"
#include "Misc/CommandLine.h"
#include "Misc/CoreDelegates.h"
#include "Misc/Parse.h"
#include "NavigationSystem.h"
#include "NavMesh/NavMeshBoundsVolume.h"
#include "NavMesh/RecastNavMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "MassCommonFragments.h"
#include "MassEntityBuilder.h"
#include "MassEntityManager.h"
#include "MassEntityUtils.h"
#include "MassMovementFragments.h"
#include "Math/RandomStream.h"
#include "UObject/UObjectIterator.h"
#include "Zombies/AI/MAAcousticSubsystem.h"
#include "Zombies/AI/MAHordeDirectorSubsystem.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Zombies/Body/MAZombiePoolSubsystem.h"
#include "Zombies/Crowd/MAZombieMassFragments.h"
#include "Zombies/Crowd/MAZombieMassTrait.h"
#include "Zombies/Crowd/MAZombieRepresentationProcessor.h"

#if !UE_BUILD_SHIPPING

DEFINE_LOG_CATEGORY_STATIC(LogMAZombieCheats, Log, All);

namespace MAZombieCheats
{
	const FName SpawnTag(TEXT("ZombieSpawn"));
	int32 GNextZombieIndex = 100000; // pool indices of cheat-spawned zombies: apart from the horde's entity indices

	struct FNamed { const TCHAR* Name; EMAZombieClass Class; };
	const FNamed Names[] = {
		{ TEXT("shambler"), EMAZombieClass::Shambler },    { TEXT("walker"), EMAZombieClass::Shambler },
		{ TEXT("runner"), EMAZombieClass::FreshRunner },   { TEXT("freshrunner"), EMAZombieClass::FreshRunner },
		{ TEXT("crawler"), EMAZombieClass::Crawler },
		{ TEXT("bloated"), EMAZombieClass::HeavyBloated }, { TEXT("heavy"), EMAZombieClass::HeavyBloated },
		{ TEXT("armored"), EMAZombieClass::ArmoredSecurity }, { TEXT("armoured"), EMAZombieClass::ArmoredSecurity },
		{ TEXT("security"), EMAZombieClass::ArmoredSecurity },
		{ TEXT("screamer"), EMAZombieClass::Screamer },
	};

	bool ParseClass(const FString& Word, EMAZombieClass& Out)
	{
		for (const FNamed& N : Names)
		{
			if (Word.Equals(N.Name, ESearchCase::IgnoreCase))
			{
				Out = N.Class;
				return true;
			}
		}
		return false;
	}

	/** The playtest mix: mostly shamblers, every other class a few percent. */
	EMAZombieClass RollMix(FRandomStream& Dice)
	{
		static const struct { EMAZombieClass Class; int32 Weight; } Table[] = {
			{ EMAZombieClass::Shambler, 50 }, { EMAZombieClass::FreshRunner, 20 }, { EMAZombieClass::Crawler, 10 },
			{ EMAZombieClass::HeavyBloated, 8 }, { EMAZombieClass::ArmoredSecurity, 6 }, { EMAZombieClass::Screamer, 6 } };
		int32 Roll = Dice.RandRange(0, 99);
		for (const auto& Row : Table)
		{
			if ((Roll -= Row.Weight) < 0)
			{
				return Row.Class;
			}
		}
		return EMAZombieClass::Shambler;
	}

	UMAZombieRepresentationProcessor* FindRepresentation(UWorld* World)
	{
		for (TObjectIterator<UMAZombieRepresentationProcessor> It; It; ++It)
		{
			if (!It->HasAnyFlags(RF_ClassDefaultObject) && It->GetWorld() == World)
			{
				return *It;
			}
		}
		return nullptr;
	}

	/** Feet height under (X, Y): a downward trace from above Near, the floor the zombie stands on. */
	FVector GroundAt(UWorld* World, FVector Near)
	{
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(MAZombieCheatGround), false);
		if (World->LineTraceSingleByChannel(Hit, Near + FVector(0., 0., 3000.), Near - FVector(0., 0., 6000.), ECC_Visibility, Params))
		{
			return Hit.ImpactPoint;
		}
		return Near;
	}

	/** Where the n zombies stand: the tagged spawn points (round robin, 1.5 m scatter), else a ring round the pawn. */
	void PickSpots(UWorld* World, APawn* Player, int32 Count, FRandomStream& Dice, TArray<FVector>& OutFeet)
	{
		TArray<FVector> Points;
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			if (It->ActorHasTag(SpawnTag))
			{
				Points.Add(It->GetActorLocation());
			}
		}
		const FVector Centre = Player ? Player->GetActorLocation() : FVector::ZeroVector;
		for (int32 I = 0; I < Count; ++I)
		{
			FVector Spot;
			if (Points.Num() > 0)
			{
				Spot = Points[I % Points.Num()] + FVector(Dice.FRandRange(-150.f, 150.f), Dice.FRandRange(-150.f, 150.f), 0.f);
			}
			else
			{
				const float Yaw = Dice.FRandRange(0.f, 360.f);
				Spot = Centre + FRotator(0.f, Yaw, 0.f).RotateVector(FVector(Dice.FRandRange(2000.f, 3500.f), 0.f, 0.f));
			}
			OutFeet.Add(GroundAt(World, Spot));
		}
	}

	void SpawnZombies(const TArray<FString>& Args, UWorld* World)
	{
		if (!World || !World->IsGameWorld() || World->GetNetMode() == NM_Client)
		{
			UE_LOG(LogMAZombieCheats, Warning, TEXT("MA.SpawnZombies: needs a running game (authority)"));
			return;
		}
		const int32 Count = Args.Num() > 0 ? FMath::Clamp(FCString::Atoi(*Args[0]), 1, 64) : 1;
		bool bMix = true;
		bool bHunt = false;
		EMAZombieClass Fixed = EMAZombieClass::Shambler;
		for (int32 I = 1; I < Args.Num(); ++I)
		{
			if (Args[I].Equals(TEXT("hunt"), ESearchCase::IgnoreCase))
			{
				bHunt = true;
			}
			else if (Args[I].Equals(TEXT("mix"), ESearchCase::IgnoreCase))
			{
				bMix = true;
			}
			else if (ParseClass(Args[I], Fixed))
			{
				bMix = false;
			}
			else
			{
				UE_LOG(LogMAZombieCheats, Warning, TEXT("MA.SpawnZombies: unknown word '%s' (shambler runner crawler bloated armored screamer mix hunt)"), *Args[I]);
				return;
			}
		}

		UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(World);
		FMassEntityManager* Manager = UE::Mass::Utils::GetEntityManager(World);
		UMAZombieRepresentationProcessor* Rep = FindRepresentation(World);
		if (!Pool || !Pool->IsActorPoolReady() || !Manager || !Rep)
		{
			UE_LOG(LogMAZombieCheats, Warning, TEXT("MA.SpawnZombies: not ready (pool %s, actor pool %s, mass %s, representation %s): wait a few seconds after the map opens"),
				Pool ? TEXT("yes") : TEXT("NO"), Pool && Pool->IsActorPoolReady() ? TEXT("ready") : TEXT("warming"),
				Manager ? TEXT("yes") : TEXT("NO"), Rep ? TEXT("yes") : TEXT("NO"));
			return;
		}

		APawn* Player = UGameplayStatics::GetPlayerPawn(World, 0);
		FRandomStream Dice(FMath::Rand());
		TArray<FVector> Spots;
		PickSpots(World, Player, Count, Dice, Spots);
		UMAHordeDirectorSubsystem* Director = UMAHordeDirectorSubsystem::Get(World);

		int32 Made = 0;
		int32 PerClass[6] = {};
		for (int32 I = 0; I < Count; ++I)
		{
			const EMAZombieClass Class = bMix ? RollMix(Dice) : Fixed;
			const int32 Index = GNextZombieIndex++;
			const int32 VariantIndex = Pool->VariantIndexForZombie(Index);
			const FMAZombieVariant& Variant = Pool->GetVariant(VariantIndex);

			UMAZombieMassTrait* Trait = NewObject<UMAZombieMassTrait>(GetTransientPackage());
			Trait->ZombieClass = Class;
			const FMAZombieMassParameters Params = Trait->MakeParameters();

			FMAZombieCombatFragment Combat;
			Combat.Health = Params.MaxHealth;
			Combat.PoolVariantIdx = static_cast<uint16>(VariantIndex);
			Combat.ArchetypeIdx = static_cast<uint8>(Class);
			Combat.Occupation = static_cast<uint8>(Variant.Occupation);
			Combat.SeveredLimbsMask = 0;
			Combat.ArmorMask = 0;
			Combat.bIsCrawler = (Class == EMAZombieClass::Crawler);
			Combat.bDead = false;

			FMAZombieAngerFragment Anger; // Dormant, anger 0
			if (bHunt && Player)
			{
				Anger.AngerLevel = 55.f;
				Anger.State = EMAZombieAngerState::Hunting;
				Anger.LastStimulusLocation = Player->GetActorLocation();
				Anger.bHasStimulus = true;
				Anger.TargetActorWeak = Player;
			}

			const FVector Toward = Player ? (Player->GetActorLocation() - Spots[I]) : FVector::ForwardVector;
			const FRotator Facing(0.0, Toward.Rotation().Yaw, 0.0);
			const FMassEntityHandle Entity = Manager->MakeEntityBuilder()
				.Add<FTransformFragment>(FTransform(Facing, Spots[I]))
				.Add<FMassVelocityFragment>()
				.Add<FMAZombieMassTag>()
				.Add<FMAZombieCombatFragment>(Combat)
				.Add<FMAZombieAngerFragment>(Anger)
				.Add<FMAZombieMassParameters>(Params)
				.Commit();
			if (!Manager->IsEntityValid(Entity))
			{
				continue;
			}
			if (!Rep->PromoteEntity(*Manager, Entity, EMAZombieLod::High))
			{
				Manager->DestroyEntity(Entity); // the actor pool is empty (MA.Zombie.PoolSize)
				UE_LOG(LogMAZombieCheats, Warning, TEXT("MA.SpawnZombies: actor pool empty after %d (MA.KillAllZombies frees dead ones after ~3 min)"), Made);
				break;
			}
			if (Director)
			{
				Director->RegisterTurnedZombie(Entity);
			}
			++Made;
			++PerClass[static_cast<int32>(Class)];
		}
		if (bHunt && Player && Made > 0)
		{
			// A set anger alone gives the brain no place to go (the stimulus lives in the controller's snapshot): the survivors' own
			// noise does. Six rifle-loud events, 0.7 s apart, at wherever the local pawn stands then: they come for you.
			FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([WorldPtr = TWeakObjectPtr<UWorld>(World), PawnPtr = TWeakObjectPtr<APawn>(Player), Left = 6](float) mutable
			{
				if (!WorldPtr.IsValid() || !PawnPtr.IsValid())
				{
					return false;
				}
				UMAAcousticSubsystem::Emit(WorldPtr.Get(), EMAAcousticKind::GunAssaultRifle, PawnPtr->GetActorLocation(), PawnPtr.Get());
				return --Left > 0;
			}), 0.7f);
		}
		UE_LOG(LogMAZombieCheats, Display, TEXT("MA.SpawnZombies: %d of %d spawned (shambler %d, runner %d, crawler %d, bloated %d, armored %d, screamer %d)%s"),
			Made, Count, PerClass[0], PerClass[1], PerClass[2], PerClass[3], PerClass[4], PerClass[5], bHunt ? TEXT(", hunting") : TEXT(", dormant"));
	}

	void KillAll(UWorld* World)
	{
		if (!World || !World->IsGameWorld())
		{
			return;
		}
		int32 Killed = 0;
		for (TActorIterator<AMAZombieCharacter> It(World); It; ++It)
		{
			AMAZombieCharacter* Zombie = *It;
			if (Zombie && Zombie->IsActivated() && !Zombie->IsDead())
			{
				Zombie->Die();
				++Killed;
			}
		}
		UE_LOG(LogMAZombieCheats, Display, TEXT("MA.KillAllZombies: %d zombie actors killed (zombies far away without an actor stay: MA.Dev.ZombiesOff 1 removes every one)"), Killed);
	}

	void List(UWorld* World)
	{
		if (!World || !World->IsGameWorld())
		{
			return;
		}
		int32 Alive = 0, Dead = 0;
		int32 PerClass[6] = {};
		const APawn* Player = UGameplayStatics::GetPlayerPawn(World, 0);
		double Nearest = -1.0, SpeedSum = 0.0;
		for (TActorIterator<AMAZombieCharacter> It(World); It; ++It)
		{
			if (!It->IsActivated())
			{
				continue; // parked in the pool
			}
			if (It->IsDead())
			{
				++Dead;
				continue;
			}
			++Alive;
			++PerClass[static_cast<int32>(It->GetArchetypeClass())];
			SpeedSum += It->GetVelocity().Size();
			if (Alive <= 2)
			{
				const AAIController* AI = Cast<AAIController>(It->GetController());
				const UCharacterMovementComponent* Move = It->GetCharacterMovement();
				FNavLocation OnZ, OnP;
				bool bZ = false, bP = false, bPathOk = false;
				if (UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World))
				{
					bZ = Nav->ProjectPointToNavigation(It->GetActorLocation(), OnZ, FVector(150.f, 150.f, 300.f));
					bP = Player && Nav->ProjectPointToNavigation(Player->GetActorLocation(), OnP, FVector(150.f, 150.f, 300.f));
					if (bZ && bP)
					{
						FPathFindingQuery Query(*It, *Nav->GetDefaultNavDataInstance(FNavigationSystem::DontCreate), OnZ.Location, OnP.Location);
						bPathOk = Nav->TestPathSync(Query);
					}
				}
				UE_LOG(LogMAZombieCheats, Display, TEXT("  nav: zombie on mesh %d, player on mesh %d, path between %d"), bZ, bP, bPathOk);
				UE_LOG(LogMAZombieCheats, Display, TEXT("  %s: controller %s, path %s, movement mode %d, max speed %.0f, anger state, at %s"),
					*It->GetName(), AI ? TEXT("yes") : TEXT("NONE"),
					AI && AI->GetPathFollowingComponent() ? *UEnum::GetValueAsString(AI->GetPathFollowingComponent()->GetStatus()) : TEXT("-"),
					Move ? (int32)Move->MovementMode.GetValue() : -1, Move ? Move->MaxWalkSpeed : 0.f, *It->GetActorLocation().ToString());
			}
			if (Player)
			{
				const double D = FVector::Dist(Player->GetActorLocation(), It->GetActorLocation()) / 100.0;
				Nearest = Nearest < 0.0 ? D : FMath::Min(Nearest, D);
			}
		}
		int32 Tiles = -1;
		if (UNavigationSystemV1* NavSys = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World))
		{
			if (const ARecastNavMesh* Recast = Cast<ARecastNavMesh>(NavSys->GetDefaultNavDataInstance(FNavigationSystem::DontCreate)))
			{
				Tiles = Recast->GetNavMeshTilesCount();
			}
		}
		UE_LOG(LogMAZombieCheats, Display, TEXT("MA.ZombieList: nearest zombie %.1f m from you, mean speed %.0f cm/s, nav tiles %d"),
			Nearest, Alive ? SpeedSum / Alive : 0.0, Tiles);
		const UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(World);
		UE_LOG(LogMAZombieCheats, Display, TEXT("MA.ZombieList: %d alive (shambler %d, runner %d, crawler %d, bloated %d, armored %d, screamer %d), %d dead; pool free %d of %d, misses %d"),
			Alive, PerClass[0], PerClass[1], PerClass[2], PerClass[3], PerClass[4], PerClass[5], Dead,
			Pool ? Pool->GetActorPoolFree() : 0, Pool ? Pool->GetActorPoolSize() : 0, Pool ? Pool->GetActorPoolMisses() : 0);
	}

	void Noise(const TArray<FString>& Args, UWorld* World)
	{
		APawn* Player = World ? UGameplayStatics::GetPlayerPawn(World, 0) : nullptr;
		if (!Player)
		{
			UE_LOG(LogMAZombieCheats, Warning, TEXT("MA.ZombieNoise: no local pawn"));
			return;
		}
		const float Metres = Args.Num() > 0 ? FMath::Clamp(FCString::Atof(*Args[0]), 5.f, 200.f) : 60.f;
		UMAAcousticSubsystem::Emit(World, EMAAcousticKind::Custom, Player->GetActorLocation(), Player, false, 1.f, Metres);
		UE_LOG(LogMAZombieCheats, Display, TEXT("MA.ZombieNoise: %.0f m noise at the pawn"), Metres);
	}

	// ---- the test map's navigation, and the command line's own spawn (smoke tests) ------------------------------------------

	/** The arena's nav mesh: dynamic, made now (the project default, DynamicModifiersOnly, expects baked tiles the map does
	 *  not carry). The same steps as UMACityRuntimeSubsystem's Navmesh stage; the arena is small, so Build() is quick. */
	void SetUpArenaNav(UWorld* World)
	{
		UNavigationSystemV1* NavSys = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
		if (!NavSys)
		{
			UE_LOG(LogMAZombieCheats, Warning, TEXT("ARENA NAV: no navigation system"));
			return;
		}
		ANavigationData* NavData = NavSys->GetDefaultNavDataInstance(FNavigationSystem::DontCreate);
		bool bFresh = false;
		if (!NavData)
		{
			const TArray<FNavDataConfig>& Agents = NavSys->GetSupportedAgents();
			UClass* NavClass = Agents.Num() ? Agents[0].GetNavDataClass<ANavigationData>().Get() : nullptr;
			ANavigationData* Cdo = NavClass ? NavClass->GetDefaultObject<ANavigationData>() : nullptr;
			FEnumProperty* Gen = Cdo ? FindFProperty<FEnumProperty>(Cdo->GetClass(), TEXT("RuntimeGeneration")) : nullptr;
			int64 Old = 0;
			if (Gen)
			{
				Old = Gen->GetUnderlyingProperty()->GetSignedIntPropertyValue(Gen->ContainerPtrToValuePtr<void>(Cdo));
				Gen->GetUnderlyingProperty()->SetIntPropertyValue(Gen->ContainerPtrToValuePtr<void>(Cdo), (int64)ERuntimeGenerationType::Dynamic);
			}
			NavData = Agents.Num() ? NavSys->CreateNavigationDataInstanceInLevel(Agents[0], nullptr) : nullptr;
			if (Gen)
			{
				Gen->GetUnderlyingProperty()->SetIntPropertyValue(Gen->ContainerPtrToValuePtr<void>(Cdo), Old);
			}
			bFresh = NavData != nullptr;
		}
		if (!NavData)
		{
			UE_LOG(LogMAZombieCheats, Warning, TEXT("ARENA NAV: no navigation data could be made"));
			return;
		}
		if (FEnumProperty* Gen = FindFProperty<FEnumProperty>(NavData->GetClass(), TEXT("RuntimeGeneration")))
		{
			Gen->GetUnderlyingProperty()->SetIntPropertyValue(Gen->ContainerPtrToValuePtr<void>(NavData), (int64)ERuntimeGenerationType::Dynamic);
		}
		if (!bFresh)
		{
			NavData->ConditionalConstructGenerator(); // the map's own mesh was made DynamicModifiersOnly: a new generator reads the mode again
		}
		if (bFresh)
		{
			NavSys->RequestRegistrationDeferred(*NavData);
		}
		int32 Volumes = 0;
		for (TActorIterator<ANavMeshBoundsVolume> It(World); It; ++It)
		{
			// A brush made by a script has no model, so its bounds are empty (checked: IsValid=false): a box component gives it
			// the arena's size, 90 x 90 x 20 m round the volume, as the runtime city does for its volumes.
			if (!It->GetComponentsBoundingBox(false).IsValid)
			{
				UBoxComponent* Box = NewObject<UBoxComponent>(*It, TEXT("ArenaNavBox"));
				Box->SetupAttachment(It->GetRootComponent());
				Box->SetWorldScale3D(FVector::OneVector);
				Box->SetBoxExtent(FVector(4500.0, 4500.0, 1000.0));
				Box->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Box->SetHiddenInGame(true);
				Box->RegisterComponent();
			}
			NavSys->OnNavigationBoundsUpdated(*It);
			++Volumes;
			UE_LOG(LogMAZombieCheats, Display, TEXT("ARENA NAV: volume %s bounds %s"), *It->GetName(), *It->GetComponentsBoundingBox(false).ToString());
		}
		NavSys->Build();
		UE_LOG(LogMAZombieCheats, Display, TEXT("ARENA NAV: %s mesh, %d bounds volume(s), built"), bFresh ? TEXT("new") : TEXT("existing"), Volumes);
	}

	/** Command line: -MAZombieSpawn="10 crawler hunt" spawns once the pool is warm; -MAZombieListAfter=<s> logs MA.ZombieList
	 *  that many seconds later; -MAZombieQuitAfter=<s> quits the game (a smoke test). */
	struct FArenaRun
	{
		TWeakObjectPtr<UWorld> World;
		bool bNavDone = false;
		bool bSpawned = false;
		double SpawnedAt = 0.0;
		int32 Listed = 0;
		FString SpawnArgs;
		double ListAfter = -1.0;
		double QuitAfter = -1.0;
		double Started = 0.0;
	};

	int64 GOldRuntimeGeneration = -1;
	TWeakObjectPtr<UWorld> GArenaWorld;

	void OnArenaWorldCleanup(UWorld* World, bool, bool)
	{
		if (World && World == GArenaWorld.Get() && GOldRuntimeGeneration >= 0)
		{
			ANavigationData* Cdo = ARecastNavMesh::StaticClass()->GetDefaultObject<ANavigationData>();
			if (FEnumProperty* Gen = Cdo ? FindFProperty<FEnumProperty>(Cdo->GetClass(), TEXT("RuntimeGeneration")) : nullptr)
			{
				Gen->GetUnderlyingProperty()->SetIntPropertyValue(Gen->ContainerPtrToValuePtr<void>(Cdo), GOldRuntimeGeneration);
			}
			GOldRuntimeGeneration = -1;
		}
	}

	void OnWorldInitialised(UWorld* World, const UWorld::InitializationValues)
	{
		if (!World || !World->IsGameWorld() || !World->GetMapName().Contains(TEXT("ZombieTest")))
		{
			return;
		}
		// The nav octree decides at registration whether to keep geometry, by the nav data's mode: the project's default,
		// DynamicModifiersOnly, keeps none (it expects baked tiles). New nav data copies the class defaults, so they are made
		// dynamic before the map's actors register, and put back when this world goes.
		if (UClass* NavClass = ARecastNavMesh::StaticClass())
		{
			ANavigationData* Cdo = NavClass->GetDefaultObject<ANavigationData>();
			if (FEnumProperty* Gen = Cdo ? FindFProperty<FEnumProperty>(Cdo->GetClass(), TEXT("RuntimeGeneration")) : nullptr)
			{
				GOldRuntimeGeneration = Gen->GetUnderlyingProperty()->GetSignedIntPropertyValue(Gen->ContainerPtrToValuePtr<void>(Cdo));
				Gen->GetUnderlyingProperty()->SetIntPropertyValue(Gen->ContainerPtrToValuePtr<void>(Cdo), (int64)ERuntimeGenerationType::Dynamic);
				GArenaWorld = World;
			}
		}
		TSharedRef<FArenaRun> Run = MakeShared<FArenaRun>();
		Run->World = World;
		Run->Started = FPlatformTime::Seconds();
		FParse::Value(FCommandLine::Get(), TEXT("MAZombieSpawn="), Run->SpawnArgs);
		FParse::Value(FCommandLine::Get(), TEXT("MAZombieListAfter="), Run->ListAfter);
		FParse::Value(FCommandLine::Get(), TEXT("MAZombieQuitAfter="), Run->QuitAfter);
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Run](float)
		{
			UWorld* W = Run->World.Get();
			if (!W)
			{
				return false;
			}
			if (!W->HasBegunPlay())
			{
				return true;
			}
			const double Now = FPlatformTime::Seconds();
			if (!Run->bNavDone)
			{
				Run->bNavDone = true;
				SetUpArenaNav(W);
			}
			UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(W);
			if (!Run->bSpawned && !Run->SpawnArgs.IsEmpty() && Pool && Pool->IsActorPoolReady())
			{
				Run->bSpawned = true;
				Run->SpawnedAt = Now;
				TArray<FString> Words;
				Run->SpawnArgs.ParseIntoArrayWS(Words);
				SpawnZombies(Words, W);
			}
			if (Run->ListAfter > 0.0 && Run->SpawnedAt > 0.0 && Run->Listed < 2 && Now - Run->SpawnedAt >= Run->ListAfter * (Run->Listed + 1))
			{
				++Run->Listed; // twice: at ListAfter and at 2 x ListAfter (is anything moving?)
				List(W);
			}
			if (Run->QuitAfter > 0.0 && Now - Run->Started >= Run->QuitAfter)
			{
				UE_LOG(LogMAZombieCheats, Display, TEXT("ARENA: quit after %.0f s (-MAZombieQuitAfter)"), Run->QuitAfter);
				FPlatformMisc::RequestExit(false);
				return false;
			}
			return true;
		}), 0.5f);
	}

	FDelegateHandle GInitHandle = FWorldDelegates::OnPostWorldInitialization.AddStatic(&OnWorldInitialised);
	FDelegateHandle GCleanupHandle = FWorldDelegates::OnWorldCleanup.AddStatic(&OnArenaWorldCleanup);

	FAutoConsoleCommandWithWorldAndArgs SpawnCommand(TEXT("MA.SpawnZombies"),
		TEXT("MA.SpawnZombies <n> [shambler|runner|crawler|bloated|armored|screamer|mix] [hunt]: n zombies (1..64) at the ZombieSpawn points (else round you); hunt = they hear a burst of gunfire at you and come"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&SpawnZombies));
	FAutoConsoleCommandWithWorld KillCommand(TEXT("MA.KillAllZombies"), TEXT("Kills every live zombie actor"),
		FConsoleCommandWithWorldDelegate::CreateStatic(&KillAll));
	FAutoConsoleCommandWithWorld ListCommand(TEXT("MA.ZombieList"), TEXT("Counts the live zombie actors by archetype, and the pool's state"),
		FConsoleCommandWithWorldDelegate::CreateStatic(&List));
	FAutoConsoleCommandWithWorldAndArgs NoiseCommand(TEXT("MA.ZombieNoise"), TEXT("MA.ZombieNoise [metres]: a loud noise at you (default 60 m) that wakes the zombies hearing it"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&Noise));
}

#endif // !UE_BUILD_SHIPPING
