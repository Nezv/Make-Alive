#include "Zombies/AI/MAHordeDirectorSubsystem.h"
#include "City/Runtime/MACityLoader.h"
#include "City/Runtime/MACityRuntime.h"

#include "AI/Navigation/NavigationTypes.h"
#include "AbilitySystemComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "DrawDebugHelpers.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerStart.h"
#include "HAL/IConsoleManager.h"
#include "MassCommonFragments.h"
#include "MassEntityBuilder.h"
#include "MassEntityManager.h"
#include "MassEntityUtils.h"
#include "MassMovementFragments.h"
#include "NavigationSystem.h"
#include "UObject/UObjectIterator.h"
#include "Data/MADataRegistry.h"
#include "Zombies/Body/MAZombieAttributeSet.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Zombies/Body/MAZombiePoolSubsystem.h"
#include "Zombies/Crowd/MAZombieMassTrait.h"
#include "Zombies/Crowd/MAZombieRepresentationProcessor.h"
#include "Zombies/AI/MAAcousticSubsystem.h"

#include UE_INLINE_GENERATED_CPP_BY_NAME(MAHordeDirectorSubsystem)

DEFINE_LOG_CATEGORY_STATIC(LogMAHordeDirector, Log, All);

namespace
{
	int32 GActiveCap = 20;
	int32 GHordeDebug = 0;
	float GHeatHalfLife = 20.f;
	float GHeatPull = 3.f;
	float GHeatReinforce = 6.f;

	FAutoConsoleVariableRef CVarActiveCap(TEXT("MA.Zombie.ActiveCap"), GActiveCap,
		TEXT("Horde director (P057): most zombies the director keeps active at once (pulled in or trickled), and the High-LOD cap it sets on the representation processor. 0 = the director wakes nobody."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarHordeDebug(TEXT("MA.Zombie.HordeDebug"), GHordeDebug,
		TEXT("1 = draw the acoustic heat grid, the last loud origins, the seeded district rings and the dormant/active/reinforcement points (P057)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarHeatHalfLife(TEXT("MA.Zombie.HeatHalfLife"), GHeatHalfLife,
		TEXT("Seconds for a region's acoustic heat to halve (P057, default 20)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarHeatPull(TEXT("MA.Zombie.HeatPull"), GHeatPull,
		TEXT("Heat at which dormant zombies near the hot cell start walking to the shooting (P057, default 3: about 3 rifle shots)."), ECVF_Cheat);
	FAutoConsoleVariableRef CVarHeatReinforce(TEXT("MA.Zombie.HeatReinforce"), GHeatReinforce,
		TEXT("Heat at which angry reinforcements start trickling in from 35..90 m outside the camera view (P057, default 6: about 6 rifle shots)."), ECVF_Cheat);

	constexpr float DirectorStepSeconds = 0.5f;     // 2 Hz: prune, pull, trickle, refresh
	constexpr float TrickleIntervalSeconds = 1.5f;  // one angry reinforcement per interval while the heat holds
	constexpr float PullAnger = 30.f;               // floored anger of a pulled zombie (Suspicious: 15 in P056, 20 in the fragment thresholds)
	constexpr float ReinforceAnger = 55.f;          // floored anger of a trickled reinforcement (Hunting: 45 in P056, 50 in the fragments)
	constexpr float SeedMinSeparationCm = 120.f;    // seeded zombies never stand on top of each other
	constexpr int32 SeedAttemptsPerZombie = 24;
	constexpr float SpawnKeepOutCm = 800.f;         // nothing seeded within 8 m of the player spawn (city_layout's spawn)
	constexpr float CameraConeMarginDegrees = 15.f; // the frustum test is a cone: widen it past the screen corners
	constexpr float HeatCellCap = 100.f;            // one cell never accumulates past this (a spam guard, not a tuning knob)
	constexpr int32 PoolVariantsFallback = 24;      // UMAZombiePoolSubsystem's default PoolSize, when no pool subsystem is there

	// Seeding plan: city_layout.py's districts and provision zones in Unreal cm (its (x, z) metres x 100; Y is the
	// ground plane here, Z up). Counts sum to SeedPopulationCount. Dense: Main Street / downtown / hospital /
	// military / police. Sparse: farm belt and forest. The Kind of a row picks its row of the population mix
	// table below (P062): hospital medical, police and military security, downtown office plus Screamers, harbour
	// and industrial work plus HeavyBloated, streets and farms civilians with some FreshRunners.
	enum class EDistrictKind : uint8 { MainStreet, Downtown, Hospital, Police, Military, Harbour, Industrial, Town, Rural, Wild };

	struct FDistrictPlan
	{
		const TCHAR* Name;
		EDistrictKind Kind;
		FVector AnchorCm;
		float RadiusCm;
		int32 Count;
	};

	const FDistrictPlan DistrictPlans[] = {
		{ TEXT("main_street"),      EDistrictKind::MainStreet, FVector(0.0, -6000.0, 0.0),     5500.f,  10 }, // Central Spine by the spawn (0, -2 m)
		{ TEXT("centre_downtown"),  EDistrictKind::Downtown,   FVector(0.0, -12500.0, 0.0),    8500.f,  18 }, // CORE_CENTRE (0, -125 m)
		{ TEXT("hospital"),         EDistrictKind::Hospital,   FVector(12500.0, -17500.0, 0.0), 4500.f,  18 }, // prov_hospital (125, -175 m)
		{ TEXT("military_outpost"), EDistrictKind::Military,   FVector(34500.0, -37000.0, 0.0), 5000.f,  16 }, // MILITARY centre (345, -370 m)
		{ TEXT("police_central"),   EDistrictKind::Police,     FVector(2600.0, -2800.0, 0.0),   4000.f,   6 }, // prov_police_central (26, -28 m)
		{ TEXT("police_west"),      EDistrictKind::Police,     FVector(-23500.0, 1500.0, 0.0),  4000.f,   4 }, // prov_police_west (-235, 15 m)
		{ TEXT("police_east"),      EDistrictKind::Police,     FVector(26500.0, -15500.0, 0.0), 4000.f,   4 }, // prov_police_east (265, -155 m)
		{ TEXT("old_town"),         EDistrictKind::Town,       FVector(-18000.0, -8000.0, 0.0), 9000.f,  12 },
		{ TEXT("glassfield"),       EDistrictKind::Town,       FVector(-19000.0, -24000.0, 0.0), 8000.f,   9 },
		{ TEXT("northway"),         EDistrictKind::Town,       FVector(14000.0, -21000.0, 0.0), 8000.f,   9 },
		{ TEXT("charforge"),        EDistrictKind::Industrial, FVector(21000.0, -9500.0, 0.0),  7500.f,  10 }, // city_layout: charforge is the industrial sector
		{ TEXT("pear_harbour"),     EDistrictKind::Harbour,    FVector(9000.0, 0.0, 0.0),      7000.f,  10 }, // prov_harbour_warehouse_1/2 (70..135, 36..40 m)
		{ TEXT("west_district"),    EDistrictKind::Rural,      FVector(-31000.0, -1000.0, 0.0), 8500.f,   6 },
		{ TEXT("the_star"),         EDistrictKind::Downtown,   FVector(0.0, -29500.0, 0.0),   6500.f,   6 }, // city_layout: z < -260 m, sector centre
		{ TEXT("se_peninsula"),     EDistrictKind::Rural,      FVector(30000.0, 11000.0, 0.0), 7000.f,   6 },
		{ TEXT("privlands"),        EDistrictKind::Rural,      FVector(32000.0, -6000.0, 0.0), 8000.f,   6 },
		{ TEXT("farm_belt"),        EDistrictKind::Rural,      FVector(-30000.0, -43000.0, 0.0), 15000.f,  6 },
		{ TEXT("forest"),           EDistrictKind::Wild,       FVector(43000.0, 9000.0, 0.0),  12000.f,   4 },
	};

	const FVector PlayerSpawnCm(0.0, -200.0, 0.0); // city_layout SPAWN (0, ROAD_Y, -2 m) in Unreal cm

	double FlatDistanceCm(const FVector& A, const FVector& B)
	{
		return FMath::Sqrt(FMath::Square(A.X - B.X) + FMath::Square(A.Y - B.Y));
	}

	FVector CellCentreCm(const FIntPoint& Cell)
	{
		return FVector((Cell.X + 0.5f) * UMAHordeDirectorSubsystem::CellSizeCm, (Cell.Y + 0.5f) * UMAHordeDirectorSubsystem::CellSizeCm, 0.0);
	}

	// P062: the population mix of a district kind, in one table. Weights are against each other (0 is never
	// rolled, each row is normalised), in enum order: archetypes (Shambler, FreshRunner, Crawler, HeavyBloated,
	// ArmoredSecurity, Screamer), occupations (Civilian, Office, Work, Security, Medical). Rows follow
	// EDistrictKind's order exactly.
	struct FDistrictMix
	{
		float Archetype[6];
		float Occupation[5];
	};

	const FDistrictMix DistrictMixes[] = {
		{ { 70.f, 18.f, 6.f, 3.f, 0.f, 3.f }, { 80.f, 10.f, 10.f, 0.f, 0.f } },   // MainStreet: street civilians, some runners
		{ { 62.f, 8.f, 5.f, 2.f, 0.f, 15.f }, { 15.f, 70.f, 10.f, 0.f, 5.f } },   // Downtown: office workers + Screamers
		{ { 78.f, 6.f, 8.f, 4.f, 0.f, 4.f }, { 20.f, 5.f, 5.f, 0.f, 70.f } },     // Hospital: medical staff
		{ { 55.f, 10.f, 5.f, 2.f, 28.f, 0.f }, { 10.f, 0.f, 10.f, 80.f, 0.f } },  // Police: security + ArmoredSecurity
		{ { 50.f, 10.f, 4.f, 4.f, 32.f, 0.f }, { 5.f, 0.f, 20.f, 75.f, 0.f } },   // Military: security + ArmoredSecurity
		{ { 66.f, 8.f, 6.f, 18.f, 0.f, 2.f }, { 15.f, 5.f, 75.f, 0.f, 5.f } },    // Harbour: work crews + HeavyBloated
		{ { 70.f, 8.f, 7.f, 15.f, 0.f, 0.f }, { 15.f, 10.f, 70.f, 0.f, 5.f } },   // Industrial: work crews + HeavyBloated
		{ { 72.f, 15.f, 6.f, 3.f, 1.f, 3.f }, { 80.f, 12.f, 8.f, 0.f, 0.f } },    // Town: residential civilians, some runners
		{ { 74.f, 14.f, 5.f, 4.f, 0.f, 3.f }, { 55.f, 0.f, 45.f, 0.f, 0.f } },    // Rural: farm civilians + farm work, some runners
		{ { 80.f, 8.f, 6.f, 4.f, 0.f, 2.f }, { 70.f, 0.f, 30.f, 0.f, 0.f } },     // Wild: sparse stragglers
	};
	static_assert(UE_ARRAY_COUNT(DistrictMixes) == 10, "DistrictMixes must have one row per EDistrictKind, in enum order");

	int32 RollWeighted(FRandomStream& Dice, const float* Weights, int32 Num)
	{
		float Total = 0.f;
		for (int32 i = 0; i < Num; ++i)
		{
			Total += FMath::Max(Weights[i], 0.f);
		}
		if (Total <= 0.f)
		{
			return 0;
		}
		float R = Dice.FRand() * Total;
		for (int32 i = 0; i < Num; ++i)
		{
			R -= FMath::Max(Weights[i], 0.f);
			if (R < 0.f)
			{
				return i;
			}
		}
		return Num - 1;
	}

	const FDistrictMix& MixForKind(EDistrictKind Kind)
	{
		const int32 Index = FMath::Clamp(static_cast<int32>(Kind), 0, UE_ARRAY_COUNT(DistrictMixes) - 1);
		return DistrictMixes[Index];
	}

	EMAZombieClass RollArchetype(FRandomStream& Dice, EDistrictKind Kind)
	{
		return static_cast<EMAZombieClass>(RollWeighted(Dice, MixForKind(Kind).Archetype, 6));
	}

	EMAZombieOccupation RollOccupation(FRandomStream& Dice, EDistrictKind Kind)
	{
		return static_cast<EMAZombieOccupation>(RollWeighted(Dice, MixForKind(Kind).Occupation, 5));
	}

	/** The district kind of a point: the seeding row whose anchor is nearest (flat). For a fresh reinforcement
	 *  spawned in the ring outside the camera view, which belongs to no seeding row of its own (P062). */
	EDistrictKind DistrictKindAt(const FVector& PointCm)
	{
		EDistrictKind Best = EDistrictKind::Town;
		double BestDistSq = TNumericLimits<double>::Max();
		for (const FDistrictPlan& Plan : DistrictPlans)
		{
			const double DistSq = FMath::Square(PointCm.X - Plan.AnchorCm.X) + FMath::Square(PointCm.Y - Plan.AnchorCm.Y);
			if (DistSq < BestDistSq)
			{
				BestDistSq = DistSq;
				Best = Plan.Kind;
			}
		}
		return Best;
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The pure heat model

namespace MAHordeDirector
{
	float HeatForKind(EMAAcousticKind Kind, float PeakEnergy)
	{
		if (PeakEnergy <= 0.f)
		{
			return 0.f;
		}
		float Weight = 0.f;
		switch (Kind)
		{
		case EMAAcousticKind::GunSniper:         Weight = 1.2f;  break;
		case EMAAcousticKind::GunShotgun:        Weight = 1.1f;  break;
		case EMAAcousticKind::GunAssaultRifle:   Weight = 1.0f;  break;
		case EMAAcousticKind::GunPistol:         Weight = 0.8f;  break;
		case EMAAcousticKind::GunSuppressed:     Weight = 0.15f; break;
		case EMAAcousticKind::Explosion:         Weight = 1.6f;  break;
		case EMAAcousticKind::BreakingGlass:     Weight = 0.35f; break;
		case EMAAcousticKind::ThrownBottle:      Weight = 0.25f; break;
		case EMAAcousticKind::DoorBarge:         Weight = 0.20f; break;
		case EMAAcousticKind::MeleeHit:          Weight = 0.06f; break;
		case EMAAcousticKind::FootstepSprintHard:Weight = 0.04f; break;
		case EMAAcousticKind::FootstepSprint:    Weight = 0.025f;break;
		case EMAAcousticKind::FootstepWalk:      Weight = 0.01f; break;
		case EMAAcousticKind::FootstepCrouch:    Weight = 0.002f;break;
		default:                                 Weight = 0.30f; break; // Custom
		}
		return Weight * PeakEnergy;
	}

	float HeatAfterDecay(float Heat, float DeltaSeconds, float HalfLifeSeconds)
	{
		if (Heat <= 0.f || DeltaSeconds <= 0.f || HalfLifeSeconds <= 0.f)
		{
			return Heat;
		}
		return Heat * FMath::Pow(0.5f, DeltaSeconds / HalfLifeSeconds);
	}

	FIntPoint HeatCellOf(const FVector& LocationCm, float CellSizeCm)
	{
		const float Cell = FMath::Max(CellSizeCm, 1.f);
		return FIntPoint(FMath::FloorToInt(static_cast<float>(LocationCm.X / Cell)), FMath::FloorToInt(static_cast<float>(LocationCm.Y / Cell)));
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Subsystem lifecycle

bool UMAHordeDirectorSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	// Game worlds only, and never a client: Mass entities are the authority's (the server's bus feeds its zombies).
	return Super::ShouldCreateSubsystem(Outer) && World && World->IsGameWorld() && World->GetNetMode() != NM_Client
		&& !MACityLoader::IsWorldOnly();
}

TStatId UMAHordeDirectorSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMAHordeDirectorSubsystem, STATGROUP_Tickables);
}

void UMAHordeDirectorSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
}

void UMAHordeDirectorSubsystem::Deinitialize()
{
	if (UMAAcousticSubsystem* Bus = BoundBus.Get())
	{
		Bus->OnBatch.Remove(BatchHandle);
	}
	BatchHandle.Reset();
	BoundBus.Reset();
	Tracked.Reset();
	RecentSpawns.Reset();
	HeatCells.Empty();
	ParamsCache.Empty();
	Representation.Reset();
	bRepresentationSearched = false;
	NextRepresentationSearch = 0.0;
	LastAppliedCap = INDEX_NONE;
	ActiveCount = 0;
	bSeeded = false;
	PopulatedAreas.Reset();
	bSeedWaitLogged = false;
	NextSeedAttempt = 0.0;
	NextDirectorStep = 0.0;
	NextTrickleTime = 0.0;
	NextZombieIndex = 0;
	Super::Deinitialize();
}

int32 UMAHordeDirectorSubsystem::GetActiveCap() const
{
	return FMath::Clamp(GActiveCap, 0, 128);
}

float UMAHordeDirectorSubsystem::GetHeatAt(const FVector& LocationCm) const
{
	const FHeatCell* Cell = HeatCells.Find(MAHordeDirector::HeatCellOf(LocationCm, CellSizeCm));
	return Cell ? Cell->Heat : 0.f;
}

void UMAHordeDirectorSubsystem::RegisterTurnedZombie(FMassEntityHandle Entity)
{
	if (!Entity.IsValid())
	{
		return;
	}
	for (const FTracked& Entry : Tracked)
	{
		if (Entry.Entity == Entity)
		{
			return;
		}
	}
	Tracked.Add({ Entity, INDEX_NONE, false, EMAZombieAngerState::Dormant, 0.f });
}

bool UMAHordeDirectorSubsystem::GetHottestHeat(float& OutHeat, FVector& OutOriginCm) const
{
	OutHeat = 0.f;
	OutOriginCm = FVector::ZeroVector;
	for (const TPair<FIntPoint, FHeatCell>& Pair : HeatCells)
	{
		if (Pair.Value.Heat > OutHeat)
		{
			OutHeat = Pair.Value.Heat;
			OutOriginCm = Pair.Value.LastOriginCm;
		}
	}
	return OutHeat > 0.f;
}

void UMAHordeDirectorSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	const double Now = World->GetTimeSeconds();

	BindToBusIfNeeded(World);
	CoolHeat(FMath::Min(DeltaTime, 10.f));

	FMassEntityManager* Manager = UE::Mass::Utils::GetEntityManager(World);
	UNavigationSystemV1* NavSys = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
	const UMACityRuntimeSubsystem* City = UMACityRuntimeSubsystem::Get(World);
	if (City && City->IsSpawned())
	{
		if (Manager && NavSys && Now >= NextSeedAttempt && Tracked.Num() < SeedPopulationCount)
		{
			NextSeedAttempt = Now + 2.0;
			PopulateRuntimeCity(World, *Manager, *NavSys);
		}
	}
	else if (!bSeeded && Now >= NextSeedAttempt)
	{
		if (Manager && NavSys && !UNavigationSystemV1::IsNavigationBeingBuilt(World))
		{
			if (!SeedPopulation(World, *Manager, *NavSys))
			{
				NextSeedAttempt = Now + 2.0; // placed nobody: the navmesh is not usable yet, retry silently (P242)
			}
		}
		else
		{
			NextSeedAttempt = Now + 2.0;
			if ((!Manager || !NavSys) && !bSeedWaitLogged)
			{
				bSeedWaitLogged = true;
				UE_LOG(LogMAHordeDirector, Warning, TEXT("horde director idle: waiting for the Mass entity manager and the navmesh (the level's Mass setup) before seeding"));
			}
			// A navmesh still being built also lands here: wait silently, no seeded line until placement happens.
		}
	}

	if (Manager && Now >= NextDirectorStep)
	{
		NextDirectorStep = Now + DirectorStepSeconds;
		for (int32 i = RecentSpawns.Num() - 1; i >= 0; --i)
		{
			if (Now - RecentSpawns[i].TimeSeconds > 15.0)
			{
				RecentSpawns.RemoveAtSwap(i, EAllowShrinking::No);
			}
		}
		if (bSeeded)
		{
			DirectorStep(World, *Manager);
		}
	}

	if (GHordeDebug != 0)
	{
		DrawDebug();
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The heat grid

void UMAHordeDirectorSubsystem::BindToBusIfNeeded(UWorld* World)
{
	if (BoundBus.IsValid())
	{
		return;
	}
	if (UMAAcousticSubsystem* Bus = World ? World->GetSubsystem<UMAAcousticSubsystem>() : nullptr)
	{
		BatchHandle = Bus->OnBatch.AddUObject(this, &UMAHordeDirectorSubsystem::OnAcousticBatch);
		BoundBus = Bus;
	}
}

void UMAHordeDirectorSubsystem::OnAcousticBatch(const FMAAcousticEvent* Events, int32 Num)
{
	if (!Events)
	{
		return;
	}
	for (int32 i = 0; i < Num; ++i)
	{
		const float Weight = MAHordeDirector::HeatForKind(Events[i].Kind, Events[i].PeakEnergy);
		if (Weight > 0.f)
		{
			AddHeat(Events[i].Origin, Weight);
		}
	}
}

void UMAHordeDirectorSubsystem::AddHeat(const FVector& OriginCm, float Weight)
{
	static const int32 Offsets[9][2] = { { 0, 0 }, { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 }, { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 } };
	static const float Factors[9] = { 1.f, 0.35f, 0.35f, 0.35f, 0.35f, 0.18f, 0.18f, 0.18f, 0.18f };
	const FIntPoint Centre = MAHordeDirector::HeatCellOf(OriginCm, CellSizeCm);
	for (int32 i = 0; i < 9; ++i)
	{
		FHeatCell& Cell = HeatCells.FindOrAdd(FIntPoint(Centre.X + Offsets[i][0], Centre.Y + Offsets[i][1]));
		Cell.Heat = FMath::Min(Cell.Heat + Weight * Factors[i], HeatCellCap);
		Cell.LastOriginCm = OriginCm;
	}
}

void UMAHordeDirectorSubsystem::CoolHeat(float DeltaTime)
{
	const float HalfLife = FMath::Max(GHeatHalfLife, 0.1f);
	TArray<FIntPoint> Cold;
	for (TPair<FIntPoint, FHeatCell>& Pair : HeatCells)
	{
		Pair.Value.Heat = MAHordeDirector::HeatAfterDecay(Pair.Value.Heat, DeltaTime, HalfLife);
		if (Pair.Value.Heat < 0.02f)
		{
			Cold.Add(Pair.Key);
		}
	}
	for (const FIntPoint& Cell : Cold)
	{
		HeatCells.Remove(Cell);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Seeding and spawning

const FMAZombieMassParameters& UMAHordeDirectorSubsystem::ParamsForClass(EMAZombieClass ZombieClass)
{
	if (const FMAZombieMassParameters* Cached = ParamsCache.Find(ZombieClass))
	{
		return *Cached;
	}
	UMAZombieMassTrait* Trait = NewObject<UMAZombieMassTrait>(this);
	Trait->ZombieClass = ZombieClass;
	return ParamsCache.Add(ZombieClass, Trait->MakeParameters());
}

FMassEntityHandle UMAHordeDirectorSubsystem::SpawnZombieEntity(FMassEntityManager& Manager, const FVector& FeetCm, EMAZombieClass ZombieClass,
	EMAZombieOccupation Occupation, int32 ZombieIndex, bool bAngry, const FVector& AngerGoalCm)
{
	const FMAZombieMassParameters Params = ParamsForClass(ZombieClass); // a copy: the cache may grow on the next class
	UWorld* World = GetWorld();
	UMAZombiePoolSubsystem* Pool = World ? UMAZombiePoolSubsystem::Get(World) : nullptr;

	FMAZombieCombatFragment CombatInit;
	CombatInit.Health = Params.MaxHealth;
	CombatInit.PoolVariantIdx = static_cast<uint16>(Pool ? Pool->VariantIndexForZombie(ZombieIndex) : FMath::Max(ZombieIndex, 0) % PoolVariantsFallback);
	CombatInit.ArchetypeIdx = static_cast<uint8>(ZombieClass);
	CombatInit.Occupation = static_cast<uint8>(Occupation);
	if (const UMAZombieArchetypeData* Archetype = MAData::FindZombie(ZombieClass))
	{
		CombatInit.ArmorMask = static_cast<uint8>(Archetype->ArmorSlotMask & 0xFF);
	}
	CombatInit.bIsCrawler = (ZombieClass == EMAZombieClass::Crawler); // the trait's line; a lost leg later flips it in P052/P056

	FMAZombieAngerFragment AngerInit;
	if (bAngry)
	{
		AngerInit.AngerLevel = ReinforceAnger;
		AngerInit.State = EMAZombieAngerState::Hunting;
		AngerInit.LastStimulusLocation = AngerGoalCm;
		AngerInit.bHasStimulus = true;
	}

	// The builder pattern of the P052/P054/P056 tests, with the fragments the P051 trait adds.
	return Manager.MakeEntityBuilder()
		.Add<FTransformFragment>(FTransform(FRotator(0.0, Dice.FRandRange(0.f, 360.f), 0.0), FeetCm))
		.Add<FMassVelocityFragment>()
		.Add<FMAZombieMassTag>()
		.Add<FMAZombieCombatFragment>(CombatInit)
		.Add<FMAZombieAngerFragment>(AngerInit)
		.Add<FMAZombieMassParameters>(Params)
		.Commit();
}

// Generated maps only build tiles near navigation invokers. Populate explored streets
// once, as tiles become usable, instead of projecting the fixed street's district table.
void UMAHordeDirectorSubsystem::PopulateRuntimeCity(UWorld* World, FMassEntityManager& Manager, UNavigationSystemV1& NavSys)
{
	const auto* Loader = UMACityLoaderSubsystem::Get(World);
	const auto* Pool = UMAZombiePoolSubsystem::Get(World);
	if (!Loader || !Loader->IsDone() || !Pool || !Pool->IsActorPoolReady() || GetActiveCap() == 0)
	{
		return;
	}
	TArray<FVector> Players;
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (const APawn* Pawn = It->IsValid() ? It->Get()->GetPawn() : nullptr)
		{
			Players.Add(Pawn->GetActorLocation());
		}
	}
	for (const FVector& Centre : Players)
	{
		if (PopulatedAreas.ContainsByPredicate([&](const FVector& P) { return FlatDistanceCm(P, Centre) < 2800.f; }))
		{
			continue;
		}
		TArray<FVector> Nearby;
		for (const FTracked& Entry : Tracked)
		{
			if (!Manager.IsEntityValid(Entry.Entity)) { continue; }
			if (const auto* Transform = Manager.GetFragmentDataPtr<FTransformFragment>(Entry.Entity))
			{
				const FVector P = Transform->GetTransform().GetLocation();
				if (FlatDistanceCm(P, Centre) < 4100.f) { Nearby.Add(P); }
			}
		}
		const int32 Before = Nearby.Num();
		const int32 Goal = FMath::Min(18, GetActiveCap());
		FRandomStream Stream(Loader->GetSeed() ^ (PopulatedAreas.Num() * 7919));
		// Probe the street ahead first, then the surrounding block. Reject unsafe projections.
		const double Yaw = FMath::DegreesToRadians(UMACityRuntimeSubsystem::Get(World)->GetSpawnYawDegrees());
		for (int32 Try = 0; Try < 96 && Nearby.Num() < Goal && Tracked.Num() < SeedPopulationCount; ++Try)
		{
			const double Arc = PopulatedAreas.IsEmpty() && Try < 10 ? .37 : UE_DOUBLE_PI;
			const double Angle = Yaw + Stream.FRandRange(-Arc, Arc);
			const double Radius = Stream.FRandRange(1400.f, 3600.f);
			const FVector Candidate = Centre + FVector(FMath::Cos(Angle)*Radius, FMath::Sin(Angle)*Radius, -90.);
			FNavLocation Hit;
			if (!NavSys.ProjectPointToNavigation(Candidate, Hit, FVector(180.,180.,180.))) { continue; }
			const FVector P = Hit.Location;
			if (FMath::Abs(P.Z - Centre.Z) > 150.f) { continue; } // same floor only: no roofs or upper storeys
			if (Players.ContainsByPredicate([&](const FVector& Other) { return FlatDistanceCm(Other,P) < 1250.f; })
				|| Nearby.ContainsByPredicate([&](const FVector& Other) { return FlatDistanceCm(Other,P) < 260.f; }))
			{
				continue;
			}
			const int32 Id = NextZombieIndex++;
			// The street row of the mix table: mostly Shamblers, some FreshRunners, a few Crawlers, Bloated and
			// Screamers (it was all Shamblers, so the six archetypes only came as reinforcements).
			const EMAZombieClass ZombieClass = RollArchetype(Stream, EDistrictKind::MainStreet);
			const FMassEntityHandle Entity = SpawnZombieEntity(Manager, P, ZombieClass,
				RollOccupation(Stream, EDistrictKind::MainStreet), Id, false, FVector::ZeroVector);
			if (!Manager.IsEntityValid(Entity)) { continue; }
			if (auto* Combat = Manager.GetFragmentDataPtr<FMAZombieCombatFragment>(Entity))
			{
				Combat->InitialRise = Id % 9 == 1 ? 1 : Id % 9 == 5 ? 2 : 0;
			}
			Tracked.Add({ Entity, INDEX_NONE, false, EMAZombieAngerState::Dormant, 0.f });
			Nearby.Add(P);
			bSeeded = true;
		}
		if (Nearby.Num() >= Goal || (Nearby.Num() > 0 && Nearby.Num() == Before && !UNavigationSystemV1::IsNavigationBeingBuilt(World)))
		{
			PopulatedAreas.Add(Centre);
		}
		if (Nearby.Num() > Before)
		{
			UE_LOG(LogMAHordeDirector, Display, TEXT("CITY WALKERS seeded %d, nearby %d, tracked %d at %s"),
				Nearby.Num()-Before, Nearby.Num(), Tracked.Num(), *Centre.ToCompactString());
		}
	}
}

bool UMAHordeDirectorSubsystem::SeedPopulation(UWorld* World, FMassEntityManager& Manager, UNavigationSystemV1& NavSys)
{
	if (bSeeded)
	{
		return true;
	}

	Dice.Initialize(5711); // a retry after an unready navmesh starts from the same placement stream

	TArray<FVector> KeepOuts;
	KeepOuts.Add(PlayerSpawnCm);
	for (TActorIterator<APlayerStart> It(World); It; ++It)
	{
		if (IsValid(*It))
		{
			KeepOuts.Add(It->GetActorLocation());
		}
	}
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (const APawn* Pawn = It->IsValid() ? It->Get()->GetPawn() : nullptr)
		{
			KeepOuts.Add(Pawn->GetActorLocation());
		}
	}

	TArray<FVector> Placed;
	Placed.Reserve(SeedPopulationCount);
	FString Summary;
	int32 Failed = 0;
	int32 Planned = 0;
	for (int32 d = 0; d < UE_ARRAY_COUNT(DistrictPlans); ++d)
	{
		const FDistrictPlan& Plan = DistrictPlans[d];
		Planned += Plan.Count;
		int32 PlacedHere = 0;
		for (int32 i = 0; i < Plan.Count; ++i)
		{
			bool bPlaced = false;
			for (int32 Try = 0; Try < SeedAttemptsPerZombie && !bPlaced; ++Try)
			{
				// A seeded point of the district disc (sqrt: even over the area), onto the navmesh.
				const double Angle = Dice.FRandRange(0.f, static_cast<float>(UE_DOUBLE_PI));
				const double Reach = Plan.RadiusCm * FMath::Sqrt(static_cast<double>(Dice.FRand()));
				const FVector Candidate(Plan.AnchorCm.X + Reach * FMath::Cos(Angle), Plan.AnchorCm.Y + Reach * FMath::Sin(Angle), Plan.AnchorCm.Z);
				FNavLocation Loc;
				if (!NavSys.ProjectPointToNavigation(Candidate, Loc, FVector(500.0, 500.0, 400.0)))
				{
					continue;
				}
				const FVector Point(Loc.Location);
				bool bTooClose = false;
				for (const FVector& Other : Placed)
				{
					bTooClose |= FlatDistanceCm(Point, Other) < SeedMinSeparationCm;
				}
				for (const FVector& KeepOut : KeepOuts)
				{
					bTooClose |= FlatDistanceCm(Point, KeepOut) < SpawnKeepOutCm;
				}
				if (bTooClose)
				{
					continue;
				}
				const int32 ZombieIndex = NextZombieIndex++;
				const FMassEntityHandle Entity = SpawnZombieEntity(Manager, Point, RollArchetype(Dice, Plan.Kind), RollOccupation(Dice, Plan.Kind), ZombieIndex, false, FVector::ZeroVector);
				if (!Manager.IsEntityValid(Entity))
				{
					continue;
				}
				Placed.Add(Point);
				Tracked.Add({ Entity, d, false, EMAZombieAngerState::Dormant, 0.f });
				++PlacedHere;
				bPlaced = true;
			}
			if (!bPlaced)
			{
				++Failed;
			}
		}
		Summary += FString::Printf(TEXT("%s %d/%d; "), Plan.Name, PlacedHere, Plan.Count);
	}
	if (Planned != SeedPopulationCount)
	{
		UE_LOG(LogMAHordeDirector, Warning, TEXT("the district table plans %d zombies, SeedPopulationCount is %d"), Planned, SeedPopulationCount);
	}

	if (Placed.IsEmpty())
	{
		// Nobody could be projected onto the navmesh (its tiles are still building or streaming): that is not a
		// seeding. Retry silently instead of logging a "seeded 0" line a later attempt then contradicts (P242).
		UE_LOG(LogMAHordeDirector, Verbose, TEXT("seed attempt placed nobody yet (navmesh not ready): will retry"));
		return false;
	}

	bSeeded = true;
	UE_LOG(LogMAHordeDirector, Display, TEXT("seeded %d dormant zombies (%d could not be placed on the navmesh): %s"), Tracked.Num(), Failed, *Summary);
	return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// The director step

UMAZombieRepresentationProcessor* UMAHordeDirectorSubsystem::FindRepresentation(UWorld* World)
{
	if (UMAZombieRepresentationProcessor* Rep = Representation.Get())
	{
		return Rep;
	}
	if (!World || World->GetTimeSeconds() < NextRepresentationSearch)
	{
		return nullptr;
	}
	NextRepresentationSearch = World->GetTimeSeconds() + 2.0;
	for (TObjectIterator<UMAZombieRepresentationProcessor> It; It; ++It)
	{
		if (!It->HasAnyFlags(RF_ClassDefaultObject) && It->GetWorld() == World)
		{
			Representation = *It;
			bRepresentationSearched = true;
			LastAppliedCap = INDEX_NONE; // a new processor needs the cap applied again, even if it equals the last one
			return *It;
		}
	}
	return nullptr;
}

void UMAHordeDirectorSubsystem::ApplyCapToRepresentation(UWorld* World, int32 Cap)
{
	UMAZombieRepresentationProcessor* Rep = FindRepresentation(World);
	if (Rep && LastAppliedCap != Cap)
	{
		Rep->MaxHigh = Cap; // P052 then never stands more than Cap High actors, whoever woke the zombies
		LastAppliedCap = Cap;
		UE_LOG(LogMAHordeDirector, Display, TEXT("representation MaxHigh set to the active cap (%d)"), Cap);
	}
}

int32 UMAHordeDirectorSubsystem::PruneAndRecount(FMassEntityManager& Manager)
{
	TArray<FTracked> Kept;
	Kept.Reserve(Tracked.Num());
	int32 Active = 0;
	for (FTracked& Entry : Tracked)
	{
		if (!Manager.IsEntityValid(Entry.Entity))
		{
			continue; // destroyed (P052 retires a corpse's entity): the token frees itself here
		}
		const FMAZombieCombatFragment* Combat = Manager.GetFragmentDataPtr<FMAZombieCombatFragment>(Entry.Entity);
		const FMAZombieAngerFragment* Anger = Manager.GetFragmentDataPtr<FMAZombieAngerFragment>(Entry.Entity);
		if (!Combat || !Anger)
		{
			continue; // no longer a zombie entity: not ours to activate
		}
		if (Entry.bDirectorActive && (Combat->bDead || Anger->State == EMAZombieAngerState::Dormant))
		{
			Entry.bDirectorActive = false; // cooled back down (P056 forgot it) or died: hand the token back
			Entry.ActiveMinState = EMAZombieAngerState::Dormant;
			Entry.ActiveAngerFloor = 0.f;
		}
		if (Entry.bDirectorActive)
		{
			++Active;
		}
		Kept.Add(Entry);
	}
	Tracked = MoveTemp(Kept);
	ActiveCount = Active;
	return Active;
}

bool UMAHordeDirectorSubsystem::TryActivate(FMassEntityManager& Manager, int32 TrackedIndex, const FVector& GoalCm, float AngerFloor, EMAZombieAngerState MinState)
{
	if (!Tracked.IsValidIndex(TrackedIndex))
	{
		return false;
	}
	FTracked& Entry = Tracked[TrackedIndex];
	const bool bWasActive = Entry.bDirectorActive;
	if (!bWasActive && ActiveCount >= GetActiveCap())
	{
		return false; // the cap: no path past here
	}
	FMAZombieAngerFragment* Anger = Manager.GetFragmentDataPtr<FMAZombieAngerFragment>(Entry.Entity);
	if (!Anger)
	{
		return false;
	}
	if (!bWasActive)
	{
		Entry.ActiveMinState = MinState;
		Entry.ActiveAngerFloor = AngerFloor;
	}
	else
	{
		if (static_cast<int32>(MinState) > static_cast<int32>(Entry.ActiveMinState))
		{
			Entry.ActiveMinState = MinState;
		}
		Entry.ActiveAngerFloor = FMath::Max(Entry.ActiveAngerFloor, AngerFloor);
	}
	Anger->LastStimulusLocation = GoalCm; // the goal P054 walks Suspicious (and Hunting-with-no-prey) zombies to
	Anger->bHasStimulus = true;
	Anger->AngerLevel = FMath::Max(Anger->AngerLevel, Entry.ActiveAngerFloor);
	Anger->TimeSinceStimulus = 0.f;
	if (static_cast<int32>(Anger->State) < static_cast<int32>(Entry.ActiveMinState))
	{
		Anger->State = Entry.ActiveMinState;
	}
	if (!bWasActive)
	{
		Entry.bDirectorActive = true;
		++ActiveCount;
	}
	PushAngerToHighActor(Entry.Entity, Anger->AngerLevel, Anger->State >= EMAZombieAngerState::Hunting);
	return true;
}

void UMAHordeDirectorSubsystem::RefreshStimulus(FMassEntityManager& Manager, int32 TrackedIndex, const FVector& GoalCm)
{
	if (!Tracked.IsValidIndex(TrackedIndex))
	{
		return;
	}
	const FTracked& TrackedEntry = Tracked[TrackedIndex];
	const FMassEntityHandle Entity = TrackedEntry.Entity;
	const FMAZombieCombatFragment* Combat = Manager.GetFragmentDataPtr<FMAZombieCombatFragment>(Entity);
	FMAZombieAngerFragment* Anger = Manager.GetFragmentDataPtr<FMAZombieAngerFragment>(Entity);
	if (!Combat || !Anger || Combat->bDead)
	{
		return;
	}
	if (Anger->TargetActorWeak.IsValid() && Anger->State >= EMAZombieAngerState::Hunting)
	{
		return; // chasing somebody it sees: sight owns it, the director does not steer prey chases
	}
	// Keep the reason the token was taken: a trickled reinforcement stays Hunting (floor 55), a pulled one Suspicious (floor 30).
	const float Floor = TrackedEntry.bDirectorActive && TrackedEntry.ActiveAngerFloor > 0.f
		? TrackedEntry.ActiveAngerFloor
		: (Anger->State >= EMAZombieAngerState::Hunting ? ReinforceAnger : PullAnger);
	EMAZombieAngerState MinState = TrackedEntry.bDirectorActive ? TrackedEntry.ActiveMinState : EMAZombieAngerState::Dormant;
	if (MinState == EMAZombieAngerState::Dormant)
	{
		MinState = Floor >= ReinforceAnger ? EMAZombieAngerState::Hunting : EMAZombieAngerState::Suspicious;
	}
	Anger->LastStimulusLocation = GoalCm;
	Anger->bHasStimulus = true;
	Anger->AngerLevel = FMath::Max(Anger->AngerLevel, Floor);
	Anger->TimeSinceStimulus = 0.f;
	if (static_cast<int32>(Anger->State) < static_cast<int32>(MinState))
	{
		Anger->State = MinState;
	}
	PushAngerToHighActor(Entity, Anger->AngerLevel, Anger->State >= EMAZombieAngerState::Hunting);
}

void UMAHordeDirectorSubsystem::PushAngerToHighActor(FMassEntityHandle Entity, float AngerLevel, bool bChasing)
{
	// A High zombie's anger is copied actor -> entity every frame by P052: writing only the fragment would be
	// overwritten before P054/P056 read it. P056's PushToActors writes the same two places.
	UMAZombieRepresentationProcessor* Rep = Representation.Get();
	AMAZombieCharacter* Zombie = Rep ? Rep->GetActorOf(Entity) : nullptr;
	if (!Zombie)
	{
		return;
	}
	if (UAbilitySystemComponent* Abilities = Zombie->GetAbilitySystemComponent())
	{
		Abilities->SetNumericAttributeBase(UMAZombieAttributeSet::GetAngerAttribute(), AngerLevel);
	}
	Zombie->SetChasing(bChasing);
}

void UMAHordeDirectorSubsystem::DirectorStep(UWorld* World, FMassEntityManager& Manager)
{
	const int32 Cap = GetActiveCap();
	ApplyCapToRepresentation(World, Cap);
	PruneAndRecount(Manager);
	while (ActiveCount > Cap) // the cap was lowered at runtime: hand tokens back until the count fits it again
	{
		bool bReleased = false;
		for (int32 i = Tracked.Num() - 1; i >= 0 && !bReleased; --i)
		{
			if (Tracked[i].bDirectorActive)
			{
				Tracked[i].bDirectorActive = false; // its anger cools on P056's own clock from here
				Tracked[i].ActiveMinState = EMAZombieAngerState::Dormant;
				Tracked[i].ActiveAngerFloor = 0.f;
				--ActiveCount;
				bReleased = true;
			}
		}
		if (!bReleased)
		{
			break;
		}
	}

	float HotHeat = 0.f;
	FVector HotOrigin = FVector::ZeroVector;
	if (!GetHottestHeat(HotHeat, HotOrigin) || HotHeat < FMath::Max(GHeatPull, 0.f))
	{
		return; // cold region: nothing to pull, tokens free themselves as P056 cools the zombies
	}

	// Copies for the choices below: a trickle spawn may move Mass chunks, so no fragment pointer survives it.
	TArray<FSnapshot> Snapshot;
	Snapshot.Reserve(Tracked.Num());
	for (int32 i = 0; i < Tracked.Num(); ++i)
	{
		const FMassEntityHandle Entity = Tracked[i].Entity;
		const FTransformFragment* Transform = Manager.GetFragmentDataPtr<FTransformFragment>(Entity);
		const FMAZombieCombatFragment* Combat = Manager.GetFragmentDataPtr<FMAZombieCombatFragment>(Entity);
		const FMAZombieAngerFragment* Anger = Manager.GetFragmentDataPtr<FMAZombieAngerFragment>(Entity);
		if (!Transform || !Combat || !Anger)
		{
			continue;
		}
		FSnapshot& S = Snapshot.AddDefaulted_GetRef();
		S.TrackedIndex = i;
		S.PosCm = Transform->GetTransform().GetLocation();
		S.AngerLevel = Anger->AngerLevel;
		S.State = Anger->State;
		S.bDead = Combat->bDead;
		S.bHasTarget = Anger->TargetActorWeak.IsValid();
	}

	const double Now = World->GetTimeSeconds();
	if (HotHeat >= FMath::Max(GHeatReinforce, 0.f) && ActiveCount < Cap && Now >= NextTrickleTime)
	{
		NextTrickleTime = Now + TrickleIntervalSeconds; // spent whether it found somebody or not: bounded tries
		UNavigationSystemV1* NavSys = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
		TrickleReinforcement(World, Manager, NavSys, Snapshot, HotOrigin);
	}

	// Pull the nearest dormant zombies at the hot origin, while tokens remain.
	TArray<int32> Candidates;
	for (int32 i = 0; i < Snapshot.Num(); ++i)
	{
		const FSnapshot& S = Snapshot[i];
		if (S.bDead || S.State >= EMAZombieAngerState::Hunting || Tracked[S.TrackedIndex].bDirectorActive)
		{
			continue;
		}
		if (FlatDistanceCm(S.PosCm, HotOrigin) <= PullRadiusCm)
		{
			Candidates.Add(i);
		}
	}
	Candidates.Sort([this, &Snapshot, &HotOrigin](int32 A, int32 B)
	{
		return FlatDistanceCm(Snapshot[A].PosCm, HotOrigin) < FlatDistanceCm(Snapshot[B].PosCm, HotOrigin);
	});
	for (const int32 Index : Candidates)
	{
		if (ActiveCount >= Cap)
		{
			break;
		}
		TryActivate(Manager, Snapshot[Index].TrackedIndex, HotOrigin, PullAnger, EMAZombieAngerState::Suspicious);
	}

	// Keep the already-active ones pointed at the latest loud origin while the region is hot.
	for (int32 i = 0; i < Tracked.Num(); ++i)
	{
		if (Tracked[i].bDirectorActive)
		{
			RefreshStimulus(Manager, i, HotOrigin);
		}
	}

	// The count is derived, never trusted: recount the tokens before anybody reads ActiveCount.
	ActiveCount = 0;
	for (const FTracked& Entry : Tracked)
	{
		ActiveCount += Entry.bDirectorActive ? 1 : 0;
	}
	UE_LOG(LogMAHordeDirector, Verbose, TEXT("director step: hottest heat %.1f at (%.0f, %.0f), tracked %d, active %d/%d"), HotHeat, HotOrigin.X, HotOrigin.Y, Tracked.Num(), ActiveCount, Cap);
}

// ---------------------------------------------------------------------------------------------------------------------
// Camera views, the unseen ring, and the trickle

TArray<UMAHordeDirectorSubsystem::FCameraView> UMAHordeDirectorSubsystem::GatherCameraViews(UWorld* World) const
{
	TArray<FCameraView> Views;
	if (!World)
	{
		return Views;
	}
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		const APlayerController* Controller = It->IsValid() ? It->Get() : nullptr;
		if (!Controller)
		{
			continue;
		}
		FCameraView View;
		if (Controller->PlayerCameraManager)
		{
			View.LocationCm = Controller->PlayerCameraManager->GetCameraLocation();
			View.Forward = Controller->PlayerCameraManager->GetCameraRotation().Vector().GetSafeNormal();
			View.HalfAngleDegrees = FMath::Clamp(Controller->PlayerCameraManager->GetFOVAngle() * 0.5f, 5.f, 85.f);
		}
		else if (const APawn* Pawn = Controller->GetPawn())
		{
			View.LocationCm = Pawn->GetActorLocation();
			View.Forward = Pawn->GetActorRotation().Vector().GetSafeNormal();
			View.HalfAngleDegrees = 45.f;
		}
		else
		{
			continue;
		}
		if (!View.Forward.IsNearlyZero())
		{
			Views.Add(View);
		}
	}
	return Views;
}

bool UMAHordeDirectorSubsystem::IsOutsideCameraViews(const FVector& PointCm, const TArray<FCameraView>& Views) const
{
	for (const FCameraView& View : Views)
	{
		if (FVector::Dist(PointCm, View.LocationCm) < RingMinCm)
		{
			return false; // too close to a camera: it would pop into the peripheral view
		}
		const FVector ToPoint = (PointCm - View.LocationCm).GetSafeNormal();
		const float CosLimit = FMath::Cos(FMath::DegreesToRadians(View.HalfAngleDegrees + CameraConeMarginDegrees));
		if (FVector::DotProduct(View.Forward, ToPoint) > CosLimit)
		{
			return false; // inside the view cone (with margin): it would be seen arriving
		}
	}
	return true;
}

bool UMAHordeDirectorSubsystem::IsInSpawnRing(const FVector& PointCm, const FVector& HeatOriginCm, const TArray<FCameraView>& Views) const
{
	const double DistCm = FlatDistanceCm(PointCm, HeatOriginCm);
	return DistCm >= RingMinCm && DistCm <= RingMaxCm && IsOutsideCameraViews(PointCm, Views);
}

bool UMAHordeDirectorSubsystem::TrickleReinforcement(UWorld* World, FMassEntityManager& Manager, UNavigationSystemV1* NavSys, const TArray<FSnapshot>& Snapshot, const FVector& HeatOriginCm)
{
	if (!World || ActiveCount >= GetActiveCap())
	{
		return false; // the spawn path refuses past the cap on its own, not only at the caller
	}
	const TArray<FCameraView> Views = GatherCameraViews(World);

	// First choice: a dormant zombie already standing in the unseen ring, woken angry.
	TArray<int32> RingCandidates;
	for (const FSnapshot& S : Snapshot)
	{
		if (S.bDead || S.State >= EMAZombieAngerState::Hunting || Tracked[S.TrackedIndex].bDirectorActive)
		{
			continue;
		}
		if (IsInSpawnRing(S.PosCm, HeatOriginCm, Views))
		{
			RingCandidates.Add(S.TrackedIndex);
		}
	}
	if (!RingCandidates.IsEmpty())
	{
		const int32 Pick = RingCandidates[Dice.RandRange(0, RingCandidates.Num() - 1)];
		return TryActivate(Manager, Pick, HeatOriginCm, ReinforceAnger, EMAZombieAngerState::Hunting);
	}

	// Nobody stands there: spawn one there (bounded by the total tracked cap on top of the active cap).
	if (!NavSys || Tracked.Num() >= MaxTotalEntities || ActiveCount >= GetActiveCap())
	{
		return false;
	}
	for (int32 Try = 0; Try < SeedAttemptsPerZombie; ++Try)
	{
		const double Angle = Dice.FRandRange(0.f, static_cast<float>(UE_DOUBLE_PI));
		const double Reach = Dice.FRandRange(RingMinCm, RingMaxCm);
		const FVector Candidate(HeatOriginCm.X + Reach * FMath::Cos(Angle), HeatOriginCm.Y + Reach * FMath::Sin(Angle), HeatOriginCm.Z);
		FNavLocation Loc;
		if (!NavSys->ProjectPointToNavigation(Candidate, Loc, FVector(500.0, 500.0, 400.0)))
		{
			continue;
		}
		const FVector Point(Loc.Location);
		if (!IsInSpawnRing(Point, HeatOriginCm, Views))
		{
			continue;
		}
		bool bTooClose = false;
		for (const FSnapshot& S : Snapshot)
		{
			bTooClose |= FlatDistanceCm(Point, S.PosCm) < 150.0;
		}
		if (bTooClose)
		{
			continue;
		}
		const int32 ZombieIndex = NextZombieIndex++;
		// P062: a fresh reinforcement takes its district's mix. The district anchors are the old fixed street's:
		// the runtime city has no district table, so it takes the Town row there instead of a stale anchor's.
		const UMACityRuntimeSubsystem* City = UMACityRuntimeSubsystem::Get(World);
		const EDistrictKind SpawnKind = (City && City->IsSpawned()) ? EDistrictKind::Town : DistrictKindAt(Point);
		const FMassEntityHandle Entity = SpawnZombieEntity(Manager, Point, RollArchetype(Dice, SpawnKind), RollOccupation(Dice, SpawnKind), ZombieIndex, true, HeatOriginCm);
		if (!Manager.IsEntityValid(Entity))
		{
			continue;
		}
		Tracked.Add({ Entity, INDEX_NONE, true, EMAZombieAngerState::Hunting, ReinforceAnger });
		++ActiveCount;
		RecentSpawns.Add({ Point, World->GetTimeSeconds() });
		UE_LOG(LogMAHordeDirector, Verbose, TEXT("reinforcement spawned at (%.0f, %.0f, %.0f), %.0f m from the shooting"), Point.X, Point.Y, Point.Z, FlatDistanceCm(Point, HeatOriginCm) * 0.01);
		return true;
	}
	return false;
}

// ---------------------------------------------------------------------------------------------------------------------
// Debug drawing (MA.Zombie.HordeDebug 1 only)

void UMAHordeDirectorSubsystem::DrawDebug() const
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	for (const FDistrictPlan& Plan : DistrictPlans)
	{
		DrawDebugCircle(World, Plan.AnchorCm, Plan.RadiusCm, 48, FColor(70, 70, 70), false, 0.f, 0, 3.f, FVector(1, 0, 0), FVector(0, 1, 0), false);
	}

	const float Reinforce = FMath::Max(GHeatReinforce, 0.01f);
	for (const TPair<FIntPoint, FHeatCell>& Pair : HeatCells)
	{
		const float T = FMath::Clamp(Pair.Value.Heat / Reinforce, 0.f, 1.f);
		const FColor Color(static_cast<uint8>(255.f * T), static_cast<uint8>(190.f * (1.f - T)), 0);
		FVector Centre = CellCentreCm(Pair.Key);
		Centre.Z = Pair.Value.LastOriginCm.Z;
		DrawDebugBox(World, Centre + FVector(0.0, 0.0, 30.0), FVector(CellSizeCm * 0.5f, CellSizeCm * 0.5f, 20.f), Color, false, 0.f, 0, 3.f);
		DrawDebugPoint(World, Pair.Value.LastOriginCm + FVector(0.0, 0.0, 60.0), 16.f, Color, false, 0.f);
	}

	for (const FRecentSpawn& Spawn : RecentSpawns)
	{
		DrawDebugSphere(World, Spawn.LocationCm + FVector(0.0, 0.0, 100.0), 80.f, 12, FColor::Green, false, 0.f);
	}

	FMassEntityManager* Manager = UE::Mass::Utils::GetEntityManager(World);
	if (!Manager)
	{
		return;
	}
	for (const FTracked& Entry : Tracked)
	{
		const FTransformFragment* Transform = Manager->GetFragmentDataPtr<FTransformFragment>(Entry.Entity);
		const FMAZombieCombatFragment* Combat = Manager->GetFragmentDataPtr<FMAZombieCombatFragment>(Entry.Entity);
		if (!Transform || !Combat)
		{
			continue;
		}
		const FVector At = Transform->GetTransform().GetLocation() + FVector(0.0, 0.0, 120.0);
		if (Combat->bDead)
		{
			DrawDebugPoint(World, At, 10.f, FColor(90, 90, 90), false, 0.f);
		}
		else if (Entry.bDirectorActive)
		{
			DrawDebugPoint(World, At, 16.f, FColor::Red, false, 0.f);
		}
		else
		{
			DrawDebugPoint(World, At, 8.f, FColor(0, 160, 200), false, 0.f);
		}
	}
}
