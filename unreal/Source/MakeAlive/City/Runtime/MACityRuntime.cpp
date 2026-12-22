#include "City/Runtime/MACityRuntime.h"
#include "City/Runtime/MACityCorridorProps.h"
#include "City/Runtime/MACityGrass.h"
#include "City/Runtime/MACityLoader.h"
#include "City/Runtime/MACityPropSpawner.h"
#include "City/Runtime/MACityRoadMarkings.h"
#include "City/Runtime/MACityRuntimeParts.h"
#include "City/Runtime/MACityStreetClutter.h"
#include "City/Runtime/MACityStreetFurniture.h"
#include "City/Runtime/MACityLooted.h"
#include "City/Runtime/MACityValidator.h"
#include "City/Runtime/MACityFarmFences.h"
#include "City/Runtime/MACityWaterfront.h"

#include "AI/Navigation/NavigationBounds.h"
#include "Components/BoxComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Misc/FileHelper.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "NavMesh/NavMeshBoundsVolume.h"
#include "NavigationData.h"
#include "NavMesh/RecastNavMesh.h"
#include "NavigationSystem.h"
#include "UObject/UnrealType.h"

#include "Zombies/Body/MAZombieCharacter.h"

#include <cmath>

using namespace MACityParts;

namespace
{
	/** P286: runtime city navmesh. Off leaves the baked map's tiles untouched (the default map never calls the spawner). */
	TAutoConsoleVariable<int32> CVarRuntimeNav(
		TEXT("MA.City.RuntimeNav"),
		1,
		TEXT("P286: 1 (default) MA.City.SpawnFromJson tunes the RecastNavMesh to Dynamic and calls a bounded rebuild over the spawned city; 0 leaves navigation untouched."),
		ECVF_Default);

	/** P298: 1 (default) the runtime navmesh is generated only around invokers (survivors, active zombies), near the player first; 0 builds the whole city (P294). -MANavMode=<n> on the command line wins. */
	TAutoConsoleVariable<int32> CVarNavMode(
		TEXT("MA.City.NavMode"),
		1,
		TEXT("P298: 1 (default) runtime city navmesh built only around navigation invokers on the survivors and the active zombies; 0 builds every tile of the city bounds (P294 behaviour)."),
		ECVF_Default);
	TAutoConsoleVariable<float> CVarNavSurvivorRadiusM(TEXT("MA.City.NavSurvivorRadiusM"), 95.f,
		TEXT("P298: metres round each survivor in which navmesh tiles are generated (removed beyond 1.5x)."), ECVF_Default);
	TAutoConsoleVariable<float> CVarNavZombieRadiusM(TEXT("MA.City.NavZombieRadiusM"), 15.f,
		TEXT("P298: metres round each active zombie in which navmesh tiles are generated (removed beyond 1.6x)."), ECVF_Default);
	TAutoConsoleVariable<float> CVarNavTickSec(TEXT("MA.City.NavInvokerTickSec"), 0.5f,
		TEXT("P298: seconds between two refreshes of the invoker set (and the navigation system's own active tiles update)."), ECVF_Default);
	/** P348: 1 lets the loading screen temporarily gather navmesh geometry on the game thread so tile tasks build on all
	 *  workers while the screen is up (engine TickAsyncBuild allows only 1 task at a time with async gathering on);
	 *  0 leaves the engine's setting untouched. */
	TAutoConsoleVariable<int32> CVarNavLoadBoost(TEXT("MA.City.NavLoadBoost"), 1,
		TEXT("P348: 1 lets the loading screen switch the runtime navmesh to game-thread geometry gathering during loading so tiles build in parallel; async gathering comes back once the spawn area is ready."), ECVF_Default);

	bool WantsInvokerMode()
	{
		int32 Mode = CVarNavMode.GetValueOnAnyThread();
		FParse::Value(FCommandLine::Get(), TEXT("MANavMode="), Mode);
		return Mode != 0;
	}

	/** P344: buildings' drawn HISM instances cull beyond this many metres from the camera (shadows included, the same
	 *  per-instance cull distance the city's trees use). Slightly past MA.City.GameplayRadiusM (90 m) so a building the
	 *  gameplay streamer has dressed is never missing from view. 0 switches building culling off (all 2,033 drawn). */
	TAutoConsoleVariable<float> CVarBuildingCullM(
		TEXT("MA.City.BuildingCullM"),
		140.f,
		TEXT("P344: metres from the camera beyond which the runtime city's building meshes (and their shadow casters) are culled; read at spawn. Must be >= MA.City.GameplayRadiusM (90) so streamed gameplay stays visible; 0 disables the cull."),
		ECVF_Default);

	float BuildingCullCm()
	{
		const float Metres = CVarBuildingCullM.GetValueOnGameThread();
		return Metres > 0.f ? Metres * 100.f : 0.f;
	}

	const double NavCellM = 40.0;
	const double NavPadM = 15.0;
	const double TreeCullCm = 42000.0;

	FVector CityToUnrealCm(const FVector& CityM)
	{
		return FVector(CityM.X * 100.0, CityM.Z * 100.0, CityM.Y * 100.0);
	}

	FVector PlaceCm(double X, double YUp, double Z)
	{
		return FVector(X * 100.0, Z * 100.0, YUp * 100.0);
	}

	UStaticMesh* LoadMeshQuiet(const FString& PackagePath)
	{
		if (PackagePath.IsEmpty())
		{
			return nullptr;
		}
		FString Full = PackagePath;
		if (!Full.Contains(TEXT(".")))
		{
			Full = PackagePath + TEXT(".") + FPaths::GetBaseFilename(PackagePath);
		}
		return LoadObject<UStaticMesh>(nullptr, *Full, nullptr, LOAD_Quiet | LOAD_NoWarn);
	}

	/** Accepts an absolute path, or a relative path from the process, the project or the project's parent (models/city/city.json). */
	FString ResolveCityJsonPath(const FString& In)
	{
		const FString Clean = In.TrimQuotes();
		if (FPaths::FileExists(Clean))
		{
			return FPaths::ConvertRelativePathToFull(Clean);
		}
		if (!FPaths::IsRelative(Clean))
		{
			return FPaths::ConvertRelativePathToFull(Clean);
		}
		const TArray<FString> Bases = {
			FPaths::ProjectDir(),
			FPaths::Combine(FPaths::ProjectDir(), TEXT("../")),
			FPaths::ProjectContentDir()
		};
		for (const FString& Base : Bases)
		{
			const FString Candidate = FPaths::ConvertRelativePathToFull(FPaths::Combine(Base, Clean));
			if (FPaths::FileExists(Candidate))
			{
				return Candidate;
			}
		}
		return FPaths::ConvertRelativePathToFull(Clean);
	}

	double OffSegment(const FVector2D& P, const FVector2D& A, const FVector2D& B)
	{
		const double Dx = B.X - A.X;
		const double Dz = B.Y - A.Y;
		const double Len2 = Dx * Dx + Dz * Dz;
		double T = 0.0;
		if (Len2 > 1e-18)
		{
			T = ((P.X - A.X) * Dx + (P.Y - A.Y) * Dz) / Len2;
			T = FMath::Clamp(T, 0.0, 1.0);
		}
		const double Cx = A.X + Dx * T;
		const double Cz = A.Y + Dz * T;
		return FMath::Sqrt((P.X - Cx) * (P.X - Cx) + (P.Y - Cz) * (P.Y - Cz));
	}

	struct FRoadEnds
	{
		bool bValid = false;
		FVector2D A = FVector2D::ZeroVector;
		FVector2D B = FVector2D::ZeroVector;
		FVector2D Along = FVector2D(1.0, 0.0);
		double Length = 0.0;
		FVector2D Min = FVector2D::ZeroVector;
		FVector2D Max = FVector2D::ZeroVector;
	};

	void ComputeRoadEnds(const FMACityLayout& Layout, TArray<FRoadEnds>& Out)
	{
		const TArray<FMACityRoad>& Roads = Layout.Roads;
		Out.SetNum(Roads.Num());
		for (int32 i = 0; i < Roads.Num(); ++i)
		{
			const FMACityRoad& R = Roads[i];
			const double Dx = R.B.X - R.A.X;
			const double Dz = R.B.Y - R.A.Y;
			const double Len = FMath::Sqrt(Dx * Dx + Dz * Dz);
			if (Len < 1e-6)
			{
				continue;
			}
			const FVector2D U(Dx / Len, Dz / Len);
			FVector2D Ends[2];
			const FVector2D Raw[2] = { R.A, R.B };
			const double Signs[2] = { -1.0, 1.0 };
			for (int32 EndIndex = 0; EndIndex < 2; ++EndIndex)
			{
				bool bJoined = false;
				for (int32 j = 0; j < Roads.Num(); ++j)
				{
					if (j == i)
					{
						continue;
					}
					if (OffSegment(Raw[EndIndex], Roads[j].A, Roads[j].B) < 0.6)
					{
						bJoined = true;
						break;
					}
				}
				const double Grow = bJoined ? R.RoadWidthM * 0.5 : 0.0;
				Ends[EndIndex] = FVector2D(Raw[EndIndex].X + U.X * Signs[EndIndex] * Grow,
					Raw[EndIndex].Y + U.Y * Signs[EndIndex] * Grow);
			}
			FRoadEnds& E = Out[i];
			E.bValid = true;
			E.A = Ends[0];
			E.B = Ends[1];
			E.Along = U;
			E.Length = Len;
			E.Min = FVector2D(FMath::Min(E.A.X, E.B.X), FMath::Min(E.A.Y, E.B.Y));
			E.Max = FVector2D(FMath::Max(E.A.X, E.B.X), FMath::Max(E.A.Y, E.B.Y));
		}
	}

	bool PolygonBounds(const TArray<FVector2D>& Points, FVector2D& Min, FVector2D& Max)
	{
		if (Points.Num() < 1)
		{
			return false;
		}
		Min = Max = Points[0];
		for (const FVector2D& P : Points)
		{
			Min.X = FMath::Min(Min.X, P.X);
			Min.Y = FMath::Min(Min.Y, P.Y);
			Max.X = FMath::Max(Max.X, P.X);
			Max.Y = FMath::Max(Max.Y, P.Y);
		}
		return Max.X > Min.X && Max.Y > Min.Y;
	}

	struct FNamedGroup
	{
		FString Id;
		TArray<FTransform> Transforms;
	};

	int32 FindOrAddGroup(TArray<FNamedGroup>& Groups, TMap<FString, int32>& Lookup, const FString& Id)
	{
		if (const int32* Found = Lookup.Find(Id))
		{
			return *Found;
		}
		const int32 Index = Groups.AddDefaulted();
		Groups[Index].Id = Id;
		Lookup.Add(Id, Index);
		return Index;
	}

	double TreeFallbackHeightM(const FString& Species)
	{
		if (Species == TEXT("spruce_tall")) return 14.0;
		if (Species == TEXT("pine_tall")) return 12.0;
		if (Species == TEXT("fir_dense")) return 12.5;
		if (Species == TEXT("oak_broad")) return 10.0;
		if (Species == TEXT("birch_slender")) return 9.0;
		if (Species == TEXT("pine_sapling")) return 5.0;
		if (Species == TEXT("pine_01_a")) return 19.8;
		if (Species == TEXT("pine_01_b")) return 15.25;
		if (Species == TEXT("pine_01_c")) return 17.81;
		return 10.0;
	}

	struct FNavBox
	{
		double X0 = 0.0;
		double Z0 = 0.0;
		double X1 = 0.0;
		double Z1 = 0.0;
	};

	/** The merged 40 m cells that hold a lot, road or plaza, padded 15 m: same rule as tools/P035_ZombieLook_WaveOne/zombies/setup_navmesh.py. */
	void BuildNavBoxes(const FMACityLayout& Layout, TArray<FNavBox>& OutBoxes)
	{
		TMap<int32, TArray<int32>> Rows;
		auto Mark = [&Rows](double X0, double Z0, double X1, double Z1)
		{
			const int32 I0 = FMath::FloorToInt(X0 / NavCellM);
			const int32 I1 = FMath::FloorToInt(X1 / NavCellM);
			const int32 J0 = FMath::FloorToInt(Z0 / NavCellM);
			const int32 J1 = FMath::FloorToInt(Z1 / NavCellM);
			for (int32 J = J0; J <= J1; ++J)
			{
				TArray<int32>& Cols = Rows.FindOrAdd(J);
				for (int32 I = I0; I <= I1; ++I)
				{
					Cols.AddUnique(I);
				}
			}
		};

		for (const FMACityBuilding& B : Layout.Buildings)
		{
			FVector2D Min, Max;
			const TArray<FVector2D>& Poly = B.Lot.Num() >= 3 ? B.Lot : B.Footprint;
			if (PolygonBounds(Poly, Min, Max))
			{
				Mark(Min.X - NavPadM, Min.Y - NavPadM, Max.X + NavPadM, Max.Y + NavPadM);
			}
		}
		for (const FMACityRoad& R : Layout.Roads)
		{
			const double Dx = R.B.X - R.A.X;
			const double Dz = R.B.Y - R.A.Y;
			const double Len = FMath::Sqrt(Dx * Dx + Dz * Dz);
			const double Half = R.RoadWidthM * 0.5 + R.CurbWidthM + NavPadM;
			if (Len < 1e-6)
			{
				Mark(R.A.X - Half, R.A.Y - Half, R.A.X + Half, R.A.Y + Half);
				continue;
			}
			const int32 N = FMath::Max(1, FMath::FloorToInt(Len / 10.0));
			for (int32 K = 0; K <= N; ++K)
			{
				const double T = (double)K / (double)N;
				const double X = R.A.X + Dx * T;
				const double Z = R.A.Y + Dz * T;
				Mark(X - Half, Z - Half, X + Half, Z + Half);
			}
		}
		for (const FMACityPlaza& P : Layout.Plazas)
		{
			FVector2D Min, Max;
			if (PolygonBounds(P.Polygon, Min, Max))
			{
				Mark(Min.X - NavPadM, Min.Y - NavPadM, Max.X + NavPadM, Max.Y + NavPadM);
			}
		}

		TArray<int32> RowKeys;
		Rows.GetKeys(RowKeys);
		RowKeys.Sort();

		struct FRun
		{
			int32 Start = 0;
			int32 End = 0;
			TArray<int32> Rows;
		};
		TArray<FRun> Runs;
		TMap<uint64, int32> RunLookup;
		for (int32 J : RowKeys)
		{
			TArray<int32>& Cols = Rows.FindChecked(J);
			Cols.Sort();
			int32 Index = 0;
			while (Index < Cols.Num())
			{
				const int32 Start = Cols[Index];
				int32 End = Start;
				while (Index + 1 < Cols.Num() && Cols[Index + 1] == End + 1)
				{
					++Index;
					End = Cols[Index];
				}
				const uint64 Key = ((uint64)(uint32)Start << 32) | (uint64)(uint32)End;
				int32* Found = RunLookup.Find(Key);
				if (!Found)
				{
					const int32 NewIndex = Runs.AddDefaulted();
					Runs[NewIndex].Start = Start;
					Runs[NewIndex].End = End;
					RunLookup.Add(Key, NewIndex);
					Found = RunLookup.Find(Key);
				}
				Runs[*Found].Rows.Add(J);
				++Index;
			}
		}

		for (FRun& Run : Runs)
		{
			Run.Rows.Sort();
			int32 Index = 0;
			while (Index < Run.Rows.Num())
			{
				const int32 First = Run.Rows[Index];
				int32 Last = First;
				while (Index + 1 < Run.Rows.Num() && Run.Rows[Index + 1] == Last + 1)
				{
					++Index;
					Last = Run.Rows[Index];
				}
				FNavBox Box;
				Box.X0 = Run.Start * NavCellM;
				Box.Z0 = First * NavCellM;
				Box.X1 = (Run.End + 1) * NavCellM;
				Box.Z1 = (Last + 1) * NavCellM;
				OutBoxes.Add(Box);
				++Index;
			}
		}
		OutBoxes.Sort([](const FNavBox& A, const FNavBox& B)
		{
			if (A.X0 != B.X0) return A.X0 < B.X0;
			if (A.Z0 != B.Z0) return A.Z0 < B.Z0;
			if (A.X1 != B.X1) return A.X1 < B.X1;
			return A.Z1 < B.Z1;
		});
	}
}

bool UMACityRuntimeSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && (World->WorldType == EWorldType::Game || World->WorldType == EWorldType::PIE
		|| World->WorldType == EWorldType::Editor) && Super::ShouldCreateSubsystem(Outer);
}

void UMACityRuntimeSubsystem::Deinitialize()
{
	Clear();
	Super::Deinitialize();
}

void UMACityRuntimeSubsystem::TrackActor(AActor* Actor)
{
	if (Actor)
	{
		SpawnedActors.Add(Actor);
	}
}

bool UMACityRuntimeSubsystem::SpawnFromJson(const FString& Path)
{
	FMACityLayout Loaded;
	if (!Loaded.LoadFromJson(Path))
	{
		return false;
	}
	return SpawnFromLayout(Loaded);
}

bool UMACityRuntimeSubsystem::SpawnFromLayout(const FMACityLayout& InLayout)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return false;
	}
	Clear();
	Layout = InLayout;
	if (!MACityLoader::AreBuildingsDrawn())
	{
		Layout.Buildings.Empty(); // P315: gameplay reads this layout too, so no doors, windows, climbs or furniture
	}
	Stats = FMACitySpawnStats();
	bSpawned = false;
	if (CVarRuntimeNav.GetValueOnGameThread() != 0 && WantsInvokerMode())
	{
		EnterNavInvokerMode(); // before the geometry: the nav octree then gathers it lazily, per tile, instead of per actor
	}

	const double TotalStart = FPlatformTime::Seconds();
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME spawn %s"), *Layout.Summary());
	SpawnGround();
	SpawnRoads();
	MACityRoadMarkings::Spawn(GetWorld(), Layout, SpawnedActors);
	SpawnPavements();
	SpawnPlazas();
	SpawnFarms();
	MACityFarmFences::Spawn(GetWorld(), Layout, Water, Terrain, SpawnedActors);
	SpawnBuildings();
	SpawnForest();
	MACityCorridorProps::Spawn(GetWorld(), Layout, Water, Terrain, SpawnedActors);
	SpawnLamps();
	{
		const double PropsT0 = FPlatformTime::Seconds();
		Stats.Props = MACityPropSpawner::Spawn(GetWorld(), Layout, Water, Terrain, SpawnedActors);
		Stats.PropsMs = (FPlatformTime::Seconds() - PropsT0) * 1000.0;
	}
	SpawnBarricades();
	for (AActor* Furniture : MACityStreetFurniture::Build(GetWorld(), Layout, Water, Terrain)) { TrackActor(Furniture); }
	MACityLooted::Apply(GetWorld(), Layout, SpawnedActors); // P367: looted levels, room surfaces, litter
	SpawnWater();
	MACityWaterfront::Spawn(GetWorld(), Layout, Water, Terrain, SpawnedActors);
	SpawnGrass();
	MACityStreetClutter::Spawn(GetWorld(), Layout, GroundMap, SpawnedActors);
	MACityValidator::Run(Layout, Water, Terrain);
	ConfigureRuntimeNavmesh();
	Stats.TotalMs = (FPlatformTime::Seconds() - TotalStart) * 1000.0;
	bSpawned = true;
	LogSummary();
	return true;
}

void UMACityRuntimeSubsystem::Clear()
{
	for (AActor* Actor : SpawnedActors)
	{
		if (IsValid(Actor))
		{
			Actor->Destroy();
		}
	}
	SpawnedActors.Reset();
	LeaveNavInvokerMode();
	if (Stats.bNavMeshConfigured)
	{
		if (UWorld* World = GetWorld())
		{
			if (UNavigationSystemV1* NavSys = UNavigationSystemV1::GetCurrent(World))
			{
				NavSys->SetBuildBounds(FBox());
			}
		}
	}
	Layout = FMACityLayout();
	Stats = FMACitySpawnStats();
	bSpawned = false;
}

FVector UMACityRuntimeSubsystem::GetSpawnLocationCm() const
{
	return CityToUnrealCm(Layout.Spawn.AtM);
}

double UMACityRuntimeSubsystem::GetSpawnYawDegrees() const
{
	return std::atan2(Layout.Spawn.Facing.Y, Layout.Spawn.Facing.X) * (180.0 / PI);
}

void UMACityRuntimeSubsystem::SpawnGrass()
{
	if (AMACityGrass* Grass = GetWorld()->SpawnActor<AMACityGrass>())
	{
		Grass->Tags.Add(TEXT("MACityRuntime"));
		Grass->Init(&GroundMap);
		TrackActor(Grass);
	}
}

void UMACityRuntimeSubsystem::LogSummary() const
{
	UE_LOG(LogTemp, Display,
		TEXT("CITYRUNTIME summary seed=%d name=%s buildings=%d library_mesh=%d collision_mesh=%d grey_box=%d doors=%d roads=%d pavements=%d lot_pads=%d plazas=%d farms=%d farm_rows=%d trees=%d tree_fallback=%d lamps=%d barricades=%d props=%d nav_bounds=%d total=%.1f ms"),
		Layout.Seed, *Layout.Name, Stats.Buildings, Stats.BuildLibraryMeshes, Stats.BuildCollisionMeshes,
		Stats.BuildGreyBoxes, Stats.Doors, Stats.Roads, Stats.Pavements, Stats.LotPads, Stats.Plazas,
		Stats.Farms, Stats.FarmRows, Stats.Trees, Stats.TreeFallbacks, Stats.Lamps, Stats.Barricades,
		Stats.Props, Stats.NavBounds, Stats.TotalMs);
}

void UMACityRuntimeSubsystem::SpawnRoads()
{
	const double T0 = FPlatformTime::Seconds();
	TArray<FRoadEnds> Ends;
	ComputeRoadEnds(Layout, Ends);
	TArray<FTransform> Asphalt;
	TArray<FTransform> Dirt;
	Asphalt.Reserve(Layout.Roads.Num());
	Dirt.Reserve(4);
	for (int32 i = 0; i < Layout.Roads.Num(); ++i)
	{
		if (!Ends[i].bValid)
		{
			continue;
		}
		const FMACityRoad& R = Layout.Roads[i];
		const bool bDirt = R.Kind == TEXT("dirt");
		const double TopY = bDirt ? -0.008 : Layout.RoadY;
		const FTransform T = SlabTransform(Ends[i].A, Ends[i].B, R.RoadWidthM, TopY, 0.2);
		if (bDirt)
		{
			Dirt.Add(T);
		}
		else
		{
			Asphalt.Add(T);
		}
		++Stats.Roads;
	}
	if (Asphalt.Num() > 0 || Dirt.Num() > 0)
	{
		if (AActor* Actor = SpawnStageActor(GetWorld()))
		{
			TrackActor(Actor);
			if (UStaticMesh* Cube = LoadBasicShape(TEXT("Cube")))
			{
				if (Asphalt.Num() > 0)
				{
					if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("RoadsAsphalt"), Cube, TEXT("MA_SimpleWorld"), true, true))
					{
						Dress(Comp, TEXT("Asphalt"));
						Comp->AddInstances(Asphalt, false, false, true);
					}
				}
				if (Dirt.Num() > 0)
				{
					if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("RoadsDirt"), Cube, TEXT("MA_SimpleWorld"), true, true))
					{
						Dress(Comp, TEXT("Dirt"));
						Comp->AddInstances(Dirt, false, false, true);
					}
				}
			}
		}
	}
	Stats.RoadsMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Roads: segments=%d (asphalt=%d dirt=%d) %.1f ms"), Stats.Roads, Asphalt.Num(), Dirt.Num(), Stats.RoadsMs);
}

void UMACityRuntimeSubsystem::SpawnPavements()
{
	const double T0 = FPlatformTime::Seconds();
	TArray<FRoadEnds> Ends;
	ComputeRoadEnds(Layout, Ends);
	TArray<FTransform> PavementTransforms;
	TArray<FTransform> LotPadTransforms;
	TArray<FTransform> DenseLotPadTransforms;
	TArray<FTransform> ConcreteBaseTransforms;
	const double GroundY = Layout.Ground.YM;
	const double LotThick = FMath::Max(0.05, Layout.PavementY - GroundY);

	// a town has well over a thousand road segments: each pavement sample only looks at the ones near it
	const double CellM = 32.0;
	const double ReachM = 12.0;
	TMap<FIntPoint, TArray<int32>> Beside;
	for (int32 j = 0; j < Layout.Roads.Num(); ++j)
	{
		if (!Ends[j].bValid)
		{
			continue;
		}
		for (int32 X = FMath::FloorToInt32((Ends[j].Min.X - ReachM) / CellM); X <= FMath::FloorToInt32((Ends[j].Max.X + ReachM) / CellM); ++X)
		{
			for (int32 Y = FMath::FloorToInt32((Ends[j].Min.Y - ReachM) / CellM); Y <= FMath::FloorToInt32((Ends[j].Max.Y + ReachM) / CellM); ++Y)
			{
				Beside.FindOrAdd(FIntPoint(X, Y)).Add(j);
			}
		}
	}

	for (int32 i = 0; i < Layout.Roads.Num(); ++i)
	{
		const FMACityRoad& R = Layout.Roads[i];
		if (!Ends[i].bValid || R.Kind != TEXT("asphalt") || R.Tier > 4 || R.CurbWidthM <= 0.0)
		{
			continue;
		}
		const FVector2D A = R.A;
		const FVector2D U = Ends[i].Along;
		const double Len = Ends[i].Length;
		const double Wide = R.CurbWidthM;
		for (int32 SideIndex = 0; SideIndex < 2; ++SideIndex)
		{
			const double Side = SideIndex == 0 ? -1.0 : 1.0;
			const double Off = Side * (R.RoadWidthM + Wide) * 0.5;
			const FVector2D Start(A.X - U.Y * Off, A.Y + U.X * Off);
			auto At = [&Start, &U](double S) { return FVector2D(Start.X + U.X * S, Start.Y + U.Y * S); };
			auto Free = [&](double S)
			{
				const FVector2D P = At(S);
				if (P.X < Layout.Ground.MinM.X || P.X > Layout.Ground.MaxM.X || P.Y < Layout.Ground.MinM.Y || P.Y > Layout.Ground.MaxM.Y)
				{
					return false;
				}
				const TArray<int32>* Close = Beside.Find(FIntPoint(FMath::FloorToInt32(P.X / CellM), FMath::FloorToInt32(P.Y / CellM)));
				if (!Close)
				{
					return true;
				}
				for (const int32 j : *Close)
				{
					if (j == i)
					{
						continue;
					}
					const double Margin = Layout.Roads[j].RoadWidthM * 0.5 + Wide * 0.5;
					if (P.X < Ends[j].Min.X - Margin || P.X > Ends[j].Max.X + Margin
						|| P.Y < Ends[j].Min.Y - Margin || P.Y > Ends[j].Max.Y + Margin)
					{
						continue;
					}
					if (OffSegment(P, Ends[j].A, Ends[j].B) < Margin - 0.05)
					{
						return false;
					}
				}
				return true;
			};

			const double Step = 0.5;
			const int32 Steps = FMath::Max(1, FMath::CeilToInt((Len + Wide) / Step));
			TArray<double> Run;
			auto Flush = [&]()
			{
				if (Run.Num() >= 2 && Run.Last() - Run[0] >= 1.0)
				{
					const FVector2D P = At(Run[0]);
					const FVector2D Q = At(Run.Last());
					PavementTransforms.Add(SlabTransform(P, Q, Wide, Layout.PavementY, FMath::Max(0.05, Layout.PavementY - GroundY)));
					++Stats.Pavements;
				}
				Run.Reset();
			};
			for (int32 K = 0; K <= Steps; ++K)
			{
				const double S = -Wide * 0.5 + (Len + Wide) * (double)K / (double)Steps;
				if (Free(S))
				{
					Run.Add(S);
				}
				else
				{
					Flush();
				}
			}
			Flush();
		}
	}

	auto IsDenseUrban = [](const FMACityBuilding& B)
	{
		const FString& D = B.WorldDistrict.IsEmpty() ? B.District : B.WorldDistrict;
		return D == TEXT("downtown") || D == TEXT("old_town") || D == TEXT("commercial_strip")
			|| D == TEXT("civic") || D == TEXT("harbour") || D == TEXT("industrial") || B.HeightM >= 10.0 || B.Floors >= 3;
	};
	auto DryEdge = [this](const FVector2D& P0, const FVector2D& P1)
	{
		if (!Water.HasWater())
		{
			return true;
		}
		for (int32 S = 0; S <= 4; ++S)
		{
			if (Water.IsWet(FMath::Lerp(P0, P1, static_cast<double>(S) / 4.0)))
			{
				return false;
			}
		}
		return true;
	};
	const double DenseExpandM = 2.2;
	const double DensePadY = Layout.PavementY - 0.015;
	const double DenseLotThick = FMath::Max(0.05, DensePadY - GroundY);

	for (const FMACityBuilding& B : Layout.Buildings)
	{
		const bool bDense = IsDenseUrban(B);
		// lots stand at the angle of their street: lay the pad along the lot's own sides, not its bounding box
		const bool bRect = B.Lot.Num() == 4
			&& FMath::IsNearlyEqual(FVector2D::Distance(B.Lot[0], B.Lot[1]), FVector2D::Distance(B.Lot[3], B.Lot[2]), 0.1)
			&& FMath::IsNearlyEqual(FVector2D::Distance(B.Lot[0], B.Lot[3]), FVector2D::Distance(B.Lot[1], B.Lot[2]), 0.1)
			&& FMath::IsNearlyEqual(FVector2D::Distance(B.Lot[0], B.Lot[2]), FVector2D::Distance(B.Lot[1], B.Lot[3]), 0.1);
		FVector2D Min, Max;
		if (bRect)
		{
			const FVector2D Mid03 = (B.Lot[0] + B.Lot[3]) * 0.5;
			const FVector2D Mid12 = (B.Lot[1] + B.Lot[2]) * 0.5;
			const double Width = FVector2D::Distance(B.Lot[0], B.Lot[3]);
			if (bDense)
			{
				const FVector2D Along = (Mid12 - Mid03).GetSafeNormal();
				const FVector2D Across = (B.Lot[3] - B.Lot[0]).GetSafeNormal();
				const double ExtStart = DryEdge(B.Lot[0] - Along * DenseExpandM, B.Lot[3] - Along * DenseExpandM) ? DenseExpandM : 0.0;
				const double ExtEnd = DryEdge(B.Lot[1] + Along * DenseExpandM, B.Lot[2] + Along * DenseExpandM) ? DenseExpandM : 0.0;
				const double ExtLeft = DryEdge(B.Lot[0] - Across * DenseExpandM, B.Lot[1] - Across * DenseExpandM) ? DenseExpandM : 0.0;
				const double ExtRight = DryEdge(B.Lot[3] + Across * DenseExpandM, B.Lot[2] + Across * DenseExpandM) ? DenseExpandM : 0.0;
				const FVector2D Shift = Across * ((ExtRight - ExtLeft) * 0.5);
				DenseLotPadTransforms.Add(SlabTransform(Mid03 - Along * ExtStart + Shift, Mid12 + Along * ExtEnd + Shift,
					Width + ExtLeft + ExtRight, DensePadY, DenseLotThick));
			}
			else
			{
				LotPadTransforms.Add(SlabTransform(Mid03, Mid12, Width, Layout.PavementY, LotThick));
			}
			++Stats.LotPads;
		}
		else if (PolygonBounds(B.Lot, Min, Max))
		{
			if (bDense)
			{
				const double X0 = Min.X - (DryEdge(FVector2D(Min.X - DenseExpandM, Min.Y), FVector2D(Min.X - DenseExpandM, Max.Y)) ? DenseExpandM : 0.0);
				const double X1 = Max.X + (DryEdge(FVector2D(Max.X + DenseExpandM, Min.Y), FVector2D(Max.X + DenseExpandM, Max.Y)) ? DenseExpandM : 0.0);
				const double Y0 = Min.Y - (DryEdge(FVector2D(Min.X, Min.Y - DenseExpandM), FVector2D(Max.X, Min.Y - DenseExpandM)) ? DenseExpandM : 0.0);
				const double Y1 = Max.Y + (DryEdge(FVector2D(Min.X, Max.Y + DenseExpandM), FVector2D(Max.X, Max.Y + DenseExpandM)) ? DenseExpandM : 0.0);
				DenseLotPadTransforms.Add(RectSlabTransform(X0, Y0, X1, Y1, DensePadY, DenseLotThick));
			}
			else
			{
				LotPadTransforms.Add(RectSlabTransform(Min.X, Min.Y, Max.X, Max.Y, Layout.PavementY, LotThick));
			}
			++Stats.LotPads;
		}
	}

	// P326: one continuous concrete base under every alley, setback, courtyard and gap between dense or commercial
	// buildings, so no grass or bare earth shows between them. A 2 m raster: cells within 12 m of a dense lot, closed
	// so narrow pockets fill, then opened again for water, park lawns and every carriageway; merged into rectangles.
	{
		const double ConcreteCellM = 2.0;
		const double ConcreteReachM = 12.0;
		const int32 CloseCells = 3;
		const double ConcreteTopY = Layout.PavementY - 0.020;
		const double ConcreteThick = FMath::Max(0.05, ConcreteTopY - GroundY + 0.25);
		TArray<const TArray<FVector2D>*> DenseAreas;
		FBox2D Region(ForceInit);
		for (const FMACityBuilding& B : Layout.Buildings)
		{
			const TArray<FVector2D>* Area = B.Lot.Num() >= 3 ? &B.Lot : (B.Footprint.Num() >= 3 ? &B.Footprint : nullptr);
			if (Area && IsDenseUrban(B))
			{
				DenseAreas.Add(Area);
				Region += FBox2D(*Area);
			}
		}
		if (DenseAreas.Num() > 0 && Region.bIsValid)
		{
			const double Pad = ConcreteReachM + (CloseCells + 1) * ConcreteCellM;
			const FVector2D Lo(FMath::Max(Region.Min.X - Pad, Layout.Ground.MinM.X), FMath::Max(Region.Min.Y - Pad, Layout.Ground.MinM.Y));
			const FVector2D Hi(FMath::Min(Region.Max.X + Pad, Layout.Ground.MaxM.X), FMath::Min(Region.Max.Y + Pad, Layout.Ground.MaxM.Y));
			const int32 Nx = FMath::Max(0, FMath::FloorToInt32((Hi.X - Lo.X) / ConcreteCellM));
			const int32 Nz = FMath::Max(0, FMath::FloorToInt32((Hi.Y - Lo.Y) / ConcreteCellM));
			TArray<uint8> Mask;
			Mask.Init(0, Nx * Nz);
			auto CentreOf = [&](int32 X, int32 Z)
			{
				return FVector2D(Lo.X + (X + 0.5) * ConcreteCellM, Lo.Y + (Z + 0.5) * ConcreteCellM);
			};
			auto CellRange = [&](const FVector2D& BoxLo, const FVector2D& BoxHi, FIntPoint& C0, FIntPoint& C1)
			{
				C0 = FIntPoint(FMath::Max(0, FMath::FloorToInt32((BoxLo.X - Lo.X) / ConcreteCellM)), FMath::Max(0, FMath::FloorToInt32((BoxLo.Y - Lo.Y) / ConcreteCellM)));
				C1 = FIntPoint(FMath::Min(Nx - 1, FMath::FloorToInt32((BoxHi.X - Lo.X) / ConcreteCellM)), FMath::Min(Nz - 1, FMath::FloorToInt32((BoxHi.Y - Lo.Y) / ConcreteCellM)));
			};
			auto InsidePoly = [](const TArray<FVector2D>& Poly, const FVector2D& P)
			{
				bool bIn = false;
				for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
				{
					if ((Poly[I].Y > P.Y) != (Poly[J].Y > P.Y)
						&& P.X < (Poly[J].X - Poly[I].X) * (P.Y - Poly[I].Y) / (Poly[J].Y - Poly[I].Y) + Poly[I].X)
					{
						bIn = !bIn;
					}
				}
				return bIn;
			};
			auto PolyDistance = [&InsidePoly](const TArray<FVector2D>& Poly, const FVector2D& P)
			{
				if (InsidePoly(Poly, P))
				{
					return 0.0;
				}
				double Best = TNumericLimits<double>::Max();
				for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
				{
					Best = FMath::Min(Best, OffSegment(P, Poly[J], Poly[I]));
				}
				return Best;
			};
			// near a dense lot
			for (const TArray<FVector2D>* Area : DenseAreas)
			{
				const FBox2D Box(*Area);
				FIntPoint C0, C1;
				CellRange(Box.Min - FVector2D(ConcreteReachM, ConcreteReachM), Box.Max + FVector2D(ConcreteReachM, ConcreteReachM), C0, C1);
				for (int32 Z = C0.Y; Z <= C1.Y; ++Z)
				{
					for (int32 X = C0.X; X <= C1.X; ++X)
					{
						uint8& Cell = Mask[Z * Nx + X];
						if (!Cell && PolyDistance(*Area, CentreOf(X, Z)) < ConcreteReachM)
						{
							Cell = 1;
						}
					}
				}
			}
			// closing: grow by CloseCells, then shrink back, so alleys and pockets narrower than that fill in
			auto Spread = [Nx, Nz](const TArray<uint8>& In, uint8 Want, int32 Radius)
			{
				// Want 1: a cell is set if any within Radius is (grow); Want 0: cleared if any within Radius is clear (shrink)
				TArray<uint8> Rows, Result;
				Rows.Init(0, Nx * Nz);
				Result.Init(0, Nx * Nz);
				for (int32 Z = 0; Z < Nz; ++Z)
				{
					for (int32 X = 0; X < Nx; ++X)
					{
						bool bHit = false;
						for (int32 D = -Radius; D <= Radius && !bHit; ++D)
						{
							const int32 Q = X + D;
							bHit = Q >= 0 && Q < Nx ? In[Z * Nx + Q] == Want : Want == 0;
						}
						Rows[Z * Nx + X] = bHit ? Want : static_cast<uint8>(1 - Want);
					}
				}
				for (int32 Z = 0; Z < Nz; ++Z)
				{
					for (int32 X = 0; X < Nx; ++X)
					{
						bool bHit = false;
						for (int32 D = -Radius; D <= Radius && !bHit; ++D)
						{
							const int32 Q = Z + D;
							bHit = Q >= 0 && Q < Nz ? Rows[Q * Nx + X] == Want : Want == 0;
						}
						Result[Z * Nx + X] = bHit ? Want : static_cast<uint8>(1 - Want);
					}
				}
				return Result;
			};
			Mask = Spread(Spread(Mask, 1, CloseCells), 0, CloseCells);
			// never over water or a park's lawn
			for (int32 Z = 0; Z < Nz; ++Z)
			{
				for (int32 X = 0; X < Nx; ++X)
				{
					uint8& Cell = Mask[Z * Nx + X];
					if (Cell && Water.HasWater())
					{
						const FVector2D C = CentreOf(X, Z);
						const double H = ConcreteCellM * 0.5;
						if (Water.IsWet(C) || Water.IsWet(C + FVector2D(H, H)) || Water.IsWet(C + FVector2D(-H, H))
							|| Water.IsWet(C + FVector2D(H, -H)) || Water.IsWet(C + FVector2D(-H, -H)))
						{
							Cell = 0;
						}
					}
				}
			}
			auto ClearPolygon = [&](const TArray<FVector2D>& Poly)
			{
				if (Poly.Num() < 3)
				{
					return;
				}
				const FBox2D Box(Poly);
				FIntPoint C0, C1;
				CellRange(Box.Min - FVector2D(ConcreteCellM, ConcreteCellM), Box.Max + FVector2D(ConcreteCellM, ConcreteCellM), C0, C1);
				for (int32 Z = C0.Y; Z <= C1.Y; ++Z)
				{
					for (int32 X = C0.X; X <= C1.X; ++X)
					{
						uint8& Cell = Mask[Z * Nx + X];
						if (Cell && PolyDistance(Poly, CentreOf(X, Z)) < ConcreteCellM * 0.75)
						{
							Cell = 0;
						}
					}
				}
			};
			for (const FMACityPlaza& Plaza : Layout.Plazas)
			{
				if (Plaza.Kind == TEXT("greensward"))
				{
					ClearPolygon(Plaza.Polygon);
				}
			}
			// fields lie lower than the concrete: never pave over one
			for (const FMACityFarm& Farm : Layout.Farms)
			{
				ClearPolygon(Farm.Polygon);
			}
			// nor over any carriageway: the asphalt stands lower (RoadY) than the concrete
			for (int32 j = 0; j < Layout.Roads.Num(); ++j)
			{
				if (!Ends[j].bValid)
				{
					continue;
				}
				const double Half = Layout.Roads[j].RoadWidthM * 0.5 + ConcreteCellM * 0.5;
				FIntPoint C0, C1;
				CellRange(Ends[j].Min - FVector2D(Half, Half), Ends[j].Max + FVector2D(Half, Half), C0, C1);
				for (int32 Z = C0.Y; Z <= C1.Y; ++Z)
				{
					for (int32 X = C0.X; X <= C1.X; ++X)
					{
						uint8& Cell = Mask[Z * Nx + X];
						if (Cell && OffSegment(CentreOf(X, Z), Ends[j].A, Ends[j].B) < Half)
						{
							Cell = 0;
						}
					}
				}
			}
			// merged into rectangles: widest run along X first, then as many rows down as stay full
			for (int32 Z = 0; Z < Nz; ++Z)
			{
				for (int32 X = 0; X < Nx; ++X)
				{
					if (Mask[Z * Nx + X] != 1)
					{
						continue;
					}
					int32 X1 = X;
					while (X1 + 1 < Nx && Mask[Z * Nx + X1 + 1] == 1)
					{
						++X1;
					}
					int32 Z1 = Z;
					for (bool bFull = true; bFull && Z1 + 1 < Nz;)
					{
						for (int32 Q = X; Q <= X1 && bFull; ++Q)
						{
							bFull = Mask[(Z1 + 1) * Nx + Q] == 1;
						}
						if (bFull)
						{
							++Z1;
						}
					}
					for (int32 Rz = Z; Rz <= Z1; ++Rz)
					{
						for (int32 Rx = X; Rx <= X1; ++Rx)
						{
							Mask[Rz * Nx + Rx] = 2;
						}
					}
					ConcreteBaseTransforms.Add(RectSlabTransform(Lo.X + X * ConcreteCellM, Lo.Y + Z * ConcreteCellM,
						Lo.X + (X1 + 1) * ConcreteCellM, Lo.Y + (Z1 + 1) * ConcreteCellM, ConcreteTopY, ConcreteThick));
				}
			}
		}
	}

	if (PavementTransforms.Num() > 0 || LotPadTransforms.Num() > 0 || DenseLotPadTransforms.Num() > 0 || ConcreteBaseTransforms.Num() > 0)
	{
		if (AActor* Actor = SpawnStageActor(GetWorld()))
		{
			TrackActor(Actor);
			if (UStaticMesh* Cube = LoadBasicShape(TEXT("Cube")))
			{
				if (PavementTransforms.Num() > 0)
				{
					if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("Pavements"), Cube, TEXT("MA_SimpleWorld"), true, true))
					{
						Dress(Comp, TEXT("Pavement"));
						Comp->AddInstances(PavementTransforms, false, false, true);
					}
				}
				if (LotPadTransforms.Num() > 0)
				{
					if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("LotPads"), Cube, TEXT("MA_SimpleWorld"), true, true))
					{
						Dress(Comp, TEXT("Lot"));
						Comp->AddInstances(LotPadTransforms, false, false, true);
					}
				}
				// P326: dense and commercial lots stand on concrete, not the muddy house-lot ground
				if (DenseLotPadTransforms.Num() > 0)
				{
					if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("DenseLotPads"), Cube, TEXT("MA_SimpleWorld"), true, true))
					{
						Dress(Comp, TEXT("Concrete"));
						Comp->AddInstances(DenseLotPadTransforms, false, false, true);
					}
				}
				if (ConcreteBaseTransforms.Num() > 0)
				{
					if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("UrbanConcreteBase"), Cube, TEXT("MA_SimpleWorld"), true, true))
					{
						Dress(Comp, TEXT("Concrete"));
						Comp->AddInstances(ConcreteBaseTransforms, false, false, true);
					}
				}
			}
		}
	}
	Stats.PavementsMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Pavements: strips=%d lot_pads=%d (dense=%d) concrete_base=%d %.1f ms"),
		Stats.Pavements, Stats.LotPads, DenseLotPadTransforms.Num(), ConcreteBaseTransforms.Num(), Stats.PavementsMs);
}

void UMACityRuntimeSubsystem::SpawnPlazas()
{
	const double T0 = FPlatformTime::Seconds();
	TArray<FTransform> Paved;
	TArray<FTransform> Lawns;
	for (const FMACityPlaza& P : Layout.Plazas)
	{
		FVector2D Min, Max;
		if (!PolygonBounds(P.Polygon, Min, Max))
		{
			continue;
		}
		const double Thick = FMath::Max(0.05, P.YM - Layout.Ground.YM);
		TArray<FTransform>& Dest = P.Kind == TEXT("greensward") ? Lawns : Paved;
		// An axis-aligned rectangle is one slab. Any other outline (L, angled) is cut into thin strips
		// along x, one slab per inside interval, so the concrete never bleeds over streets and grass.
		bool bRect = P.Polygon.Num() <= 5;
		for (int32 I = 0; I < P.Polygon.Num() && bRect; ++I)
		{
			const FVector2D& A = P.Polygon[I];
			const FVector2D& B = P.Polygon[(I + 1) % P.Polygon.Num()];
			bRect = FMath::Abs(A.X - B.X) < 0.05 || FMath::Abs(A.Y - B.Y) < 0.05;
		}
		if (bRect)
		{
			Dest.Add(RectSlabTransform(Min.X, Min.Y, Max.X, Max.Y, P.YM, Thick));
		}
		else
		{
			const double Step = FMath::Max(1.0, (Max.Y - Min.Y) / 90.0);
			const int32 Rows = FMath::Max(1, FMath::CeilToInt((Max.Y - Min.Y) / Step));
			const double RowH = (Max.Y - Min.Y) / Rows;
			for (int32 Row = 0; Row < Rows; ++Row)
			{
				const double Y0 = Min.Y + RowH * Row;
				const double Yc = Y0 + RowH * 0.5;
				TArray<double> Xs;
				for (int32 I = 0, J = P.Polygon.Num() - 1; I < P.Polygon.Num(); J = I++)
				{
					const FVector2D& A = P.Polygon[I];
					const FVector2D& B = P.Polygon[J];
					if ((A.Y > Yc) != (B.Y > Yc))
					{
						Xs.Add(A.X + (Yc - A.Y) * (B.X - A.X) / (B.Y - A.Y));
					}
				}
				Xs.Sort();
				for (int32 K = 0; K + 1 < Xs.Num(); K += 2)
				{
					if (Xs[K + 1] - Xs[K] > 0.05)
					{
						Dest.Add(RectSlabTransform(Xs[K], Y0, Xs[K + 1], Y0 + RowH, P.YM, Thick));
					}
				}
			}
		}
		++Stats.Plazas;
	}
	if (Paved.Num() > 0 || Lawns.Num() > 0)
	{
		if (AActor* Actor = SpawnStageActor(GetWorld()))
		{
			TrackActor(Actor);
			if (UStaticMesh* Cube = LoadBasicShape(TEXT("Cube")))
			{
				if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("Plazas"), Cube, TEXT("MA_SimpleWorld"), true, true))
				{
					Dress(Comp, TEXT("Plaza"));
					Comp->AddInstances(Paved, false, false, true);
				}
				if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("Lawns"), Cube, TEXT("MA_SimpleWorld"), true, true))
				{
					Dress(Comp, TEXT("Lawn"));
					Comp->AddInstances(Lawns, false, false, true);
				}
			}
		}
	}
	Stats.PlazasMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Plazas: count=%d %.1f ms"), Stats.Plazas, Stats.PlazasMs);
}

void UMACityRuntimeSubsystem::SpawnFarms()
{
	const double T0 = FPlatformTime::Seconds();
	TArray<FTransform> FieldTransforms;
	TArray<FTransform> PastureTransforms;
	TArray<FTransform> RowTransforms;
	const double RowSpacing = 4.0;
	const double RowWidth = 0.6;
	const double RowThick = 0.06;
	FieldTransforms.Reserve(Layout.Farms.Num() * 24);
	// P322: a field is its polygon, not its box: slabs in strips along the rows, each cut where the polygon's edges are
	const double StripWidth = 1.0;
	for (const FMACityFarm& F : Layout.Farms)
	{
		if (F.Polygon.Num() < 3)
		{
			continue;
		}
		const double FieldThick = FMath::Max(0.04, F.YM - Layout.Ground.YM + 0.02);
		const bool bCrop = F.Kind == TEXT("crop");
		const double Rad = F.RowAngleDeg * (PI / 180.0);
		const FVector2D Along(std::cos(Rad), std::sin(Rad));
		const FVector2D Perp(-Along.Y, Along.X);
		double VMin = 0.0;
		double VMax = 0.0;
		TArray<double> UCoord;
		UCoord.SetNum(F.Polygon.Num());
		TArray<double> VCoord;
		VCoord.SetNum(F.Polygon.Num());
		for (int32 i = 0; i < F.Polygon.Num(); ++i)
		{
			const FVector2D& P = F.Polygon[i];
			UCoord[i] = P.X * Along.X + P.Y * Along.Y;
			VCoord[i] = P.X * Perp.X + P.Y * Perp.Y;
			VMin = i == 0 ? VCoord[i] : FMath::Min(VMin, VCoord[i]);
			VMax = i == 0 ? VCoord[i] : FMath::Max(VMax, VCoord[i]);
		}
		// where the line at RowV (along the rows) is inside the polygon: pairs of U
		auto Crossings = [&](double RowV, TArray<double>& Cross)
		{
			Cross.Reset();
			const int32 N = F.Polygon.Num();
			for (int32 i = 0; i < N; ++i)
			{
				const int32 J = (i + 1) % N;
				const double V1 = VCoord[i];
				const double V2 = VCoord[J];
				if ((V1 <= RowV && V2 > RowV) || (V2 <= RowV && V1 > RowV))
				{
					Cross.Add(UCoord[i] + (UCoord[J] - UCoord[i]) * ((RowV - V1) / (V2 - V1)));
				}
			}
			Cross.Sort();
		};
		TArray<double> Cross;
		++Stats.Farms;
		for (double SlabV = (std::floor(VMin / StripWidth) + 0.5) * StripWidth; SlabV - StripWidth * 0.5 < VMax; SlabV += StripWidth)
		{
			Crossings(SlabV, Cross);
			for (int32 K = 0; K + 1 < Cross.Num(); K += 2)
			{
				const double U0 = Cross[K];
				const double U1 = Cross[K + 1];
				if (U1 - U0 < 0.5)
				{
					continue;
				}
				const double Uc = (U0 + U1) * 0.5;
				(bCrop ? FieldTransforms : PastureTransforms).Add(FTransform(FRotator(0.0, F.RowAngleDeg, 0.0),
					FVector((Uc * Along.X + SlabV * Perp.X) * 100.0, (Uc * Along.Y + SlabV * Perp.Y) * 100.0, (F.YM - FieldThick * 0.5) * 100.0),
					FVector(U1 - U0, StripWidth + 0.02, FieldThick)));
			}
		}
		if (!bCrop)
		{
			continue;
		}
		const double FirstV = std::ceil(VMin / RowSpacing) * RowSpacing;
		for (double RowV = FirstV; RowV < VMax; RowV += RowSpacing)
		{
			Crossings(RowV, Cross);
			for (int32 K = 0; K + 1 < Cross.Num(); K += 2)
			{
				const double U0 = Cross[K];
				const double U1 = Cross[K + 1];
				if (U1 - U0 < 0.5)
				{
					continue;
				}
				const double Uc = (U0 + U1) * 0.5;
				const double Xc = Uc * Along.X + RowV * Perp.X;
				const double Zc = Uc * Along.Y + RowV * Perp.Y;
				RowTransforms.Add(FTransform(FRotator(0.0, F.RowAngleDeg, 0.0),
					FVector(Xc * 100.0, Zc * 100.0, (F.YM + RowThick) * 100.0),
					FVector(U1 - U0, RowWidth, RowThick)));
				++Stats.FarmRows;
			}
		}
	}
	if (FieldTransforms.Num() > 0 || PastureTransforms.Num() > 0 || RowTransforms.Num() > 0)
	{
		if (AActor* Actor = SpawnStageActor(GetWorld()))
		{
			TrackActor(Actor);
			if (UStaticMesh* Cube = LoadBasicShape(TEXT("Cube")))
			{
				if (FieldTransforms.Num() > 0)
				{
					if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("Farms"), Cube, TEXT("MA_SimpleWorld"), true, true))
					{
						Dress(Comp, TEXT("Crop"));
						Comp->AddInstances(FieldTransforms, false, false, true);
					}
				}
				if (PastureTransforms.Num() > 0)
				{
					if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("Pastures"), Cube, TEXT("MA_SimpleWorld"), true, true))
					{
						Dress(Comp, TEXT("Pasture"));
						Comp->AddInstances(PastureTransforms, false, false, true);
					}
				}
				if (RowTransforms.Num() > 0)
				{
					if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("FarmRows"), Cube, TEXT("NoCollision"), true, true))
					{
						Dress(Comp, TEXT("CropRow"));
						Comp->AddInstances(RowTransforms, false, false, true);
					}
				}
			}
		}
	}
	Stats.FarmsMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Farms: fields=%d rows=%d %.1f ms"), Stats.Farms, Stats.FarmRows, Stats.FarmsMs);
}

void UMACityRuntimeSubsystem::SpawnBuildings()
{
	const double T0 = FPlatformTime::Seconds();
	struct FBuildGroup
	{
		FString Id;
		TArray<FTransform> MeshTransforms;
		TArray<FTransform> GreyTransforms;
	};
	TArray<FBuildGroup> Groups;
	TMap<FString, int32> Lookup;
	int32 Doors = 0;
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		const FString& Id = B.MeshId();
		int32* Found = Lookup.Find(Id);
		int32 Index = 0;
		if (Found)
		{
			Index = *Found;
		}
		else
		{
			Index = Groups.AddDefaulted();
			Groups[Index].Id = Id;
			Lookup.Add(Id, Index);
		}
		const FTransform T(FRotator(0.0, -B.RotationYDeg, 0.0), CityToUnrealCm(B.OriginM), FVector::OneVector);
		Groups[Index].MeshTransforms.Add(T);

		FVector2D Min, Max;
		const TArray<FVector2D>& Poly = B.Footprint.Num() >= 3 ? B.Footprint : B.Lot;
		double W = 8.0, D = 8.0, Cx = B.OriginM.X, Cz = B.OriginM.Z;
		if (PolygonBounds(Poly, Min, Max))
		{
			W = Max.X - Min.X;
			D = Max.Y - Min.Y;
			Cx = (Min.X + Max.X) * 0.5;
			Cz = (Min.Y + Max.Y) * 0.5;
		}
		const double Height = B.HeightM > 0.0 ? B.HeightM : FMath::Max(3.0, B.TopM - B.OriginM.Y);
		const FTransform Grey(FRotator::ZeroRotator,
			FVector(Cx * 100.0, Cz * 100.0, (B.OriginM.Y + Height * 0.5) * 100.0),
			FVector(W, D, Height));
		Groups[Index].GreyTransforms.Add(Grey);
		Doors += B.Doors.Num();
		++Stats.Buildings;
	}
	Stats.Doors = Doors;

	TArray<FString> MissingIds;
	AActor* Actor = Groups.Num() > 0 ? SpawnStageActor(GetWorld()) : nullptr;
	// P344: per-instance cull distance on the drawn meshes only. The engine culls HISM instances past the end distance
	// for every view (main, shadow and reflection passes: same mechanism as the trees in SpawnForest), so distant
	// buildings cost no draw calls, sections or shadow draws while nearby ones stay full detail. Collision is never
	// distance-culled by the engine, so the invisible _col HISM and its collision/nav stay as they were.
	const int32 CullCm = FMath::RoundToInt(BuildingCullCm());
	if (Actor)
	{
		TrackActor(Actor);
		UStaticMesh* Cube = LoadBasicShape(TEXT("Cube"));
		for (const FBuildGroup& G : Groups)
		{
			UStaticMesh* Drawn = LoadMeshQuiet(FString::Printf(TEXT("/Game/CityLib/%s/%s"), *G.Id, *G.Id));
			UStaticMesh* Collision = Drawn ? LoadMeshQuiet(FString::Printf(TEXT("/Game/CityLib/%s/%s_col"), *G.Id, *G.Id)) : nullptr;
			if (Drawn)
			{
				if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, FString::Printf(TEXT("Drawn_%s"), *G.Id), Drawn,
					Collision ? TEXT("NoCollision") : TEXT("MA_SimpleWorld"), true, true))
				{
					if (CullCm > 0)
					{
						Comp->SetCullDistances(0, CullCm);
					}
					Comp->AddInstances(G.MeshTransforms, false, false, true);
					Stats.BuildLibraryMeshes += G.MeshTransforms.Num();
				}
				if (Collision)
				{
					if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, FString::Printf(TEXT("Col_%s"), *G.Id), Collision,
						TEXT("MA_SimpleWorld"), false, false))
					{
						Comp->AddInstances(G.MeshTransforms, false, false, true);
						Stats.BuildCollisionMeshes += G.MeshTransforms.Num();
					}
				}
			}
			else
			{
				MissingIds.Add(G.Id);
				if (Cube)
				{
					if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, FString::Printf(TEXT("Grey_%s"), *G.Id), Cube,
						TEXT("MA_SimpleWorld"), true, true))
					{
						if (CullCm > 0)
						{
							Comp->SetCullDistances(0, CullCm);
						}
						Comp->AddInstances(G.GreyTransforms, false, false, true);
						Stats.BuildGreyBoxes += G.GreyTransforms.Num();
					}
				}
			}
		}
	}
	if (MissingIds.Num() > 0)
	{
		UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME buildings: no /Game/CityLib meshes yet for %d archetypes (first: %s): grey boxes used"),
			MissingIds.Num(), *MissingIds[0]);
	}
	Stats.BuildingsMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	const FString CullLabel = CullCm > 0 ? FString::Printf(TEXT("%dm"), CullCm / 100) : FString(TEXT("off"));
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Buildings: total=%d library=%d collision=%d grey_box=%d doors=%d cull=%s %.1f ms"),
		Stats.Buildings, Stats.BuildLibraryMeshes, Stats.BuildCollisionMeshes, Stats.BuildGreyBoxes, Stats.Doors,
		*CullLabel, Stats.BuildingsMs);
}

void UMACityRuntimeSubsystem::SpawnForest()
{
	const double T0 = FPlatformTime::Seconds();
	TArray<FNamedGroup> Groups;
	TMap<FString, int32> Lookup;
	for (const FMACityTree& Tree : Layout.Forest)
	{
		if (Water.IsWet(FVector2D(Tree.AtM.X, Tree.AtM.Z)))
		{
			++Stats.WetTrees;
			continue;
		}
		const int32 Index = FindOrAddGroup(Groups, Lookup, Tree.Species);
		// on a hill the trunk goes into the slope a little, so its downhill side does not hang in the air
		// (below the datum on a shore ramp the sink is |Rise|-limited, so the trunk never floats)
		const double GroundY = Terrain.HeightAt(FVector2D(Tree.AtM.X, Tree.AtM.Z));
		const double Sink = FMath::Min(FMath::Abs(GroundY - Layout.Ground.YM), 0.25);
		const FVector At(Tree.AtM.X, GroundY - Sink, Tree.AtM.Z);
		const FTransform T(FRotator(0.0, -Tree.YawDeg, 0.0), CityToUnrealCm(At), FVector(Tree.Scale));
		Groups[Index].Transforms.Add(T);
	}
	AActor* Actor = Groups.Num() > 0 ? SpawnStageActor(GetWorld()) : nullptr;
	TArray<FTransform> Fallback;
	if (Actor)
	{
		TrackActor(Actor);
		UStaticMesh* FallbackCylinder = nullptr;
		for (const FNamedGroup& G : Groups)
		{
			UStaticMesh* Mesh = LoadMeshQuiet(FString::Printf(TEXT("/Game/CityKit/Trees/%s/%s"), *G.Id, *G.Id));
			if (Mesh)
			{
				if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, FString::Printf(TEXT("Trees_%s"), *G.Id), Mesh, TEXT("BlockAll"), true, true))
				{
					Comp->SetCullDistances(0, (int32)TreeCullCm);
					Comp->AddInstances(G.Transforms, false, false, true);
					Stats.Trees += G.Transforms.Num();
				}
			}
			else
			{
				if (!FallbackCylinder)
				{
					FallbackCylinder = LoadBasicShape(TEXT("Cylinder"));
				}
				const double HeightBase = TreeFallbackHeightM(G.Id);
				for (const FTransform& T : G.Transforms)
				{
					const double S = T.GetScale3D().X;
					const double HeightM = HeightBase * S;
					const FVector Loc = T.GetLocation() + FVector(0.0, 0.0, HeightM * 50.0);
					Fallback.Add(FTransform(FRotator(0.0, T.Rotator().Yaw, 0.0), Loc, FVector(0.55 * S, 0.55 * S, HeightM)));
					++Stats.TreeFallbacks;
				}
				Stats.Trees += G.Transforms.Num();
			}
		}
		if (Fallback.Num() > 0 && FallbackCylinder)
		{
			if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("TreesFallback"), FallbackCylinder, TEXT("BlockAll"), true, true))
			{
				Comp->AddInstances(Fallback, false, false, true);
			}
		}
	}
	Stats.ForestMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Forest: trees=%d fallback=%d species=%d %.1f ms"),
		Stats.Trees, Stats.TreeFallbacks, Groups.Num(), Stats.ForestMs);
}

void UMACityRuntimeSubsystem::SpawnLamps()
{
	const double T0 = FPlatformTime::Seconds();
	if (Layout.Lamps.Num() > 0)
	{
		if (AActor* Actor = SpawnStageActor(GetWorld()))
		{
			TrackActor(Actor);
			UStaticMesh* Cube = LoadBasicShape(TEXT("Cube"));
			UStaticMesh* Cylinder = LoadBasicShape(TEXT("Cylinder"));
			TArray<FTransform> Base;
			TArray<FTransform> Pole;
			TArray<FTransform> Arm;
			TArray<FTransform> Hood;
			TArray<FTransform> Glow;
			Base.Reserve(Layout.Lamps.Num());
			Pole.Reserve(Layout.Lamps.Num());
			Arm.Reserve(Layout.Lamps.Num());
			Hood.Reserve(Layout.Lamps.Num());
			Glow.Reserve(Layout.Lamps.Num());
			auto Part = [](const FVector& AtCm, const FVector& SizeCm)
			{
				return FTransform(FRotator::ZeroRotator, AtCm, SizeCm / 100.0);
			};
			for (const FMACityLamp& L : Layout.Lamps)
			{
				// A post on wet ground goes. FMACityLamp stores no road tier, so the nearest road within 12 m
				// decides: only tier 1-2 arterials keep their cobra lamps, and bridges carry none.
				const FVector2D Foot(L.AtM.X, L.AtM.Z);
				if (Water.IsWet(Foot))
				{
					++Stats.WetLamps;
					continue;
				}
				const FMACityRoad* Nearest = nullptr;
				double NearestD = 12.0;
				for (const FMACityRoad& Road : Layout.Roads)
				{
					const double D = FVector2D::Distance(Foot, FMath::ClosestPointOnSegment2D(Foot, Road.A, Road.B));
					if (D < NearestD)
					{
						NearestD = D;
						Nearest = &Road;
					}
				}
				if (Nearest && (Nearest->bBridge || Nearest->Tier >= 3))
				{
					continue;
				}
				FVector LampAt = L.AtM;
				LampAt.Y = FMath::Max(L.AtM.Y, Terrain.HeightAt(Foot));
				// street_data.py: a city lamp's yaw is the arm's heading from +z toward +x; Unreal yaw = 90 - yaw.
				const FTransform Post(FRotator(0.0, 90.0 - L.YawDeg, 0.0), CityToUnrealCm(LampAt));
				Base.Add(Part(FVector(0.0, 0.0, 20.0), FVector(26.0, 26.0, 40.0)) * Post);
				Pole.Add(Part(FVector(0.0, 0.0, 200.0), FVector(11.0, 11.0, 400.0)) * Post);
				Arm.Add(Part(FVector(42.0, 0.0, 397.0), FVector(90.0, 6.0, 7.0)) * Post);
				Hood.Add(Part(FVector(88.0, 0.0, 396.0), FVector(46.0, 30.0, 14.0)) * Post);
				Glow.Add(Part(FVector(88.0, 0.0, 386.0), FVector(36.0, 22.0, 7.0)) * Post);
				++Stats.Lamps;
			}
			if (Cylinder)
			{
				if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("LampBase"), Cylinder, TEXT("BlockAll"), true, true))
				{
					Comp->AddInstances(Base, false, false, true);
				}
				if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("LampPole"), Cylinder, TEXT("BlockAll"), true, true))
				{
					Comp->AddInstances(Pole, false, false, true);
				}
			}
			if (Cube)
			{
				if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("LampArm"), Cube, TEXT("NoCollision"), true, true))
				{
					Comp->AddInstances(Arm, false, false, true);
				}
				if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("LampHood"), Cube, TEXT("NoCollision"), true, true))
				{
					Comp->AddInstances(Hood, false, false, true);
				}
				if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("LampGlow"), Cube, TEXT("NoCollision"), true, false))
				{
					Comp->AddInstances(Glow, false, false, true);
				}
			}
		}
	}
	Stats.LampsMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Lamps: posts=%d (HISM engine shapes, lights deferred) %.1f ms"), Stats.Lamps, Stats.LampsMs);
}

void UMACityRuntimeSubsystem::SpawnBarricades()
{
	const double T0 = FPlatformTime::Seconds();
	// One bucket per (mesh, colour): real meshes keep their own materials, blockout shapes get a weathered coloured instance.
	struct FBarBucket
	{
		UStaticMesh* Mesh = nullptr;
		UMaterialInterface* Material = nullptr;
		TArray<FTransform> T;
	};
	TMap<FString, FBarBucket> Buckets;
	TMap<FString, UMaterialInstanceDynamic*> Mids;
	UMaterialInterface* BaseMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"), nullptr, LOAD_Quiet | LOAD_NoWarn);
	TMap<FString, UStaticMesh*> Real;
	auto RealMesh = [&Real](const TCHAR* Pkg, const TCHAR* Name) -> UStaticMesh*
	{
		const FString Key = FString(Pkg) + Name;
		if (UStaticMesh** F = Real.Find(Key)) { return *F; }
		UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("%s/%s/%s.%s"), Pkg, Name, Name, Name), nullptr, LOAD_Quiet | LOAD_NoWarn);
		if (!M) { M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("%s/%s.%s"), Pkg, Name, Name), nullptr, LOAD_Quiet | LOAD_NoWarn); }
		Real.Add(Key, M);
		return M;
	};
	AActor* Actor = nullptr;
	auto Colour = [&](const FLinearColor& C) -> UMaterialInterface*
	{
		const FString Key = C.ToFColor(true).ToHex();
		if (UMaterialInstanceDynamic** F = Mids.Find(Key)) { return *F; }
		UMaterialInstanceDynamic* Mid = nullptr;
		if (BaseMat)
		{
			Mid = UMaterialInstanceDynamic::Create(BaseMat, Actor);
			Mid->SetVectorParameterValue(TEXT("Color"), C);
		}
		Mids.Add(Key, Mid);
		return Mid;
	};
	Actor = Layout.Barricades.Num() > 0 ? SpawnStageActor(GetWorld()) : nullptr;
	if (Actor) { TrackActor(Actor); }
	auto Add = [&](const FString& Key, UStaticMesh* Mesh, const FLinearColor* C, const FTransform& T)
	{
		if (!Mesh) { return; }
		FBarBucket* B = Buckets.Find(Key);
		if (!B)
		{
			B = &Buckets.Add(Key);
			B->Mesh = Mesh;
			B->Material = C ? Colour(*C) : nullptr;
		}
		B->T.Add(T);
	};
	const FLinearColor Bark(0.060f, 0.045f, 0.032f);
	const FLinearColor RustySteel(0.16f, 0.09f, 0.06f);
	const FLinearColor Concrete(0.22f, 0.21f, 0.19f);
	const FLinearColor Wood(0.17f, 0.13f, 0.095f);
	const FLinearColor BoothGrey(0.10f, 0.105f, 0.10f);
	for (const FMACityBarricade& B : Layout.Barricades)
	{
		// Gameplay spawns the vehicle mesh with its own collision. A blockout here encloses the car.
		if (B.Kind == TEXT("vehicle") && !MACityLoader::IsWorldOnly())
		{
			continue;
		}
		if (!Actor) { break; }
		const double X = B.AtM.X;
		const double Y = B.AtM.Y;
		const double Z = B.AtM.Z;
		const double Yaw = std::atan2(B.Dir.Y, B.Dir.X) * (180.0 / PI);
		const double W = B.SizeM.X > 0.0 ? B.SizeM.X : 0.5;
		const double L = B.SizeM.Y > 0.0 ? B.SizeM.Y : 0.5;
		const double H = B.SizeM.Z > 0.0 ? B.SizeM.Z : 0.5;
		UStaticMesh* Cube = LoadBasicShape(TEXT("Cube"));
		UStaticMesh* Cylinder = LoadBasicShape(TEXT("Cylinder"));

		// a real mesh stretched to the item's footprint, set on its base
		auto Fit = [&](const TCHAR* Pkg, const TCHAR* Name) -> bool
		{
			UStaticMesh* M = RealMesh(Pkg, Name);
			if (!M) { return false; }
			const FBoxSphereBounds Bd = M->GetBounds();
			const FVector Ext = Bd.BoxExtent * 2.0;
			if (Ext.X < 1.0 || Ext.Y < 1.0 || Ext.Z < 1.0) { return false; }
			const double Sx = FMath::Clamp(L * 100.0 / Ext.X, 0.4, 4.0);
			const double Sy = FMath::Clamp(W * 100.0 / Ext.Y, 0.4, 4.0);
			const double Sz = FMath::Clamp(H * 100.0 / Ext.Z, 0.4, 4.0);
			const double Lift = -(Bd.Origin.Z - Bd.BoxExtent.Z) * Sz;
			Add(Name, M, nullptr, FTransform(FRotator(0.0, Yaw, 0.0), FVector(X * 100.0, Z * 100.0, Y * 100.0 + Lift), FVector(Sx, Sy, Sz)));
			return true;
		};
		bool bPlaced = false;
		if (B.Kind == TEXT("jersey_barrier") || B.Kind == TEXT("jersey_block"))
		{
			bPlaced = Fit(TEXT("/Game/CityKit/Cover"), TEXT("jersey_barrier"));
		}
		else if (B.Kind == TEXT("sandbag_wall"))
		{
			bPlaced = Fit(TEXT("/Game/CityKit/Cover"), TEXT("sandbag_wall"));
		}
		else if (B.Kind == TEXT("crate"))
		{
			bPlaced = Fit(TEXT("/Game/Props"), TEXT("crate_legs_closed"));
		}
		if (bPlaced)
		{
			++Stats.Barricades;
			continue;
		}
		// weathered blockout shapes, never the checkerboard
		if (B.Kind == TEXT("fallen_tree") || B.Kind == TEXT("razor_wire"))
		{
			const bool bTree = B.Kind == TEXT("fallen_tree");
			const double Diameter = bTree ? 0.55 : W;
			Add(bTree ? TEXT("cyl_bark") : TEXT("cyl_steel"), Cylinder, bTree ? &Bark : &RustySteel,
				FTransform(FRotator(90.0, Yaw, 0.0), FVector(X * 100.0, Z * 100.0, (Y + Diameter * 0.5) * 100.0), FVector(Diameter, Diameter, L)));
		}
		else
		{
			const bool bGate = B.Kind == TEXT("checkpoint_gate");
			const bool bBooth = B.Kind == TEXT("checkpoint_booth");
			const bool bConcrete = B.Kind == TEXT("jersey_barrier") || B.Kind == TEXT("jersey_block");
			const FLinearColor* C = bGate ? &RustySteel : (bBooth ? &BoothGrey : (bConcrete ? &Concrete : &Wood));
			const FString Key = bGate ? TEXT("cube_gate") : (bBooth ? TEXT("cube_booth") : (bConcrete ? TEXT("cube_concrete") : TEXT("cube_wood")));
			Add(Key, Cube, C, FTransform(FRotator(0.0, Yaw, 0.0),
				FVector(X * 100.0, Z * 100.0, (bGate ? Y + 1.05 : Y + H * 0.5) * 100.0), FVector(L, W, H)));
		}
		++Stats.Barricades;
	}
	if (Actor)
	{
		int32 Idx = 0;
		for (TPair<FString, FBarBucket>& KV : Buckets)
		{
			if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, FString::Printf(TEXT("Barricades_%d"), Idx++), KV.Value.Mesh, TEXT("MA_SimpleWorld"), true, true))
			{
				if (KV.Value.Material) { Comp->SetMaterial(0, KV.Value.Material); }
				Comp->AddInstances(KV.Value.T, false, false, true);
			}
		}
	}
	Stats.BarricadesMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Barricades: items=%d (real meshes where present, weathered blockouts otherwise) %.1f ms"), Stats.Barricades, Stats.BarricadesMs);
}

void UMACityRuntimeSubsystem::ConfigureRuntimeNavmesh()
{
	const double T0 = FPlatformTime::Seconds();
	if (CVarRuntimeNav.GetValueOnGameThread() == 0)
	{
		Stats.NavmeshMs = (FPlatformTime::Seconds() - T0) * 1000.0;
		UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Navmesh: skipped (MA.City.RuntimeNav 0) %.1f ms"), Stats.NavmeshMs);
		return;
	}
	UWorld* World = GetWorld();
	UNavigationSystemV1* NavSys = UNavigationSystemV1::GetCurrent(World);
	if (!NavSys)
	{
		Stats.NavmeshMs = (FPlatformTime::Seconds() - T0) * 1000.0;
		UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Navmesh: skipped (no navigation system in world) %.1f ms"), Stats.NavmeshMs);
		return;
	}
	// P294: not GetDefaultNavDataInstance(Create): that spawns a bare ARecastNavMesh whose agent does not match
	// SupportedAgents ("RegistrationFailed_AgentNotValid ... will be removed"), so the city had no navmesh at all.
	// The instance is made from the supported agent, as the navigation system itself does, and dynamic.
	ANavigationData* NavData = NavSys->GetDefaultNavDataInstance(FNavigationSystem::DontCreate);
	bool bFreshNavData = false;
	if (!NavData)
	{
		const TArray<FNavDataConfig>& Agents = NavSys->GetSupportedAgents();
		if (Agents.Num() == 0)
		{
			Stats.NavmeshMs = (FPlatformTime::Seconds() - T0) * 1000.0;
			UE_LOG(LogTemp, Warning, TEXT("CITYRUNTIME stage Navmesh: no supported navigation agent %.1f ms"), Stats.NavmeshMs);
			return;
		}
		// New instances copy their class defaults: make the Recast defaults dynamic for the moment of the spawn only.
		UClass* NavClass = Agents[0].GetNavDataClass<ANavigationData>();
		ANavigationData* Cdo = NavClass ? NavClass->GetDefaultObject<ANavigationData>() : nullptr;
		FEnumProperty* GenProp = Cdo ? FindFProperty<FEnumProperty>(Cdo->GetClass(), TEXT("RuntimeGeneration")) : nullptr;
		int64 OldGen = 0;
		if (GenProp)
		{
			OldGen = GenProp->GetUnderlyingProperty()->GetSignedIntPropertyValue(GenProp->ContainerPtrToValuePtr<void>(Cdo));
			GenProp->GetUnderlyingProperty()->SetIntPropertyValue(GenProp->ContainerPtrToValuePtr<void>(Cdo), (int64)ERuntimeGenerationType::Dynamic);
		}
		NavData = NavSys->CreateNavigationDataInstanceInLevel(Agents[0], nullptr);
		if (GenProp)
		{
			GenProp->GetUnderlyingProperty()->SetIntPropertyValue(GenProp->ContainerPtrToValuePtr<void>(Cdo), OldGen);
		}
		bFreshNavData = NavData != nullptr;
	}
	if (!NavData)
	{
		Stats.NavmeshMs = (FPlatformTime::Seconds() - T0) * 1000.0;
		UE_LOG(LogTemp, Warning, TEXT("CITYRUNTIME stage Navmesh: no default navigation data %.1f ms"), Stats.NavmeshMs);
		return;
	}
	if (FEnumProperty* Prop = FindFProperty<FEnumProperty>(NavData->GetClass(), TEXT("RuntimeGeneration")))
	{
		Prop->GetUnderlyingProperty()->SetIntPropertyValue(Prop->ContainerPtrToValuePtr<void>(NavData), (int64)ERuntimeGenerationType::Dynamic);
	}
	if (bFreshNavData)
	{
		NavSys->RequestRegistrationDeferred(*NavData);
	}
	if (bNavInvokerMode)
	{
		NavData->RestrictBuildingToActiveTiles(true);
		TickNavInvokers(0.f);
		NavInvokerTicker = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateUObject(this, &UMACityRuntimeSubsystem::TickNavInvokers),
			FMath::Max(0.1f, CVarNavTickSec.GetValueOnGameThread()));
	}

	TArray<FNavBox> Boxes;
	BuildNavBoxes(Layout, Boxes);
	double MaxTopM = 20.0;
	for (const FMACityBuilding& B : Layout.Buildings)
	{
		MaxTopM = FMath::Max(MaxTopM, B.TopM + 8.0);
	}
	const double TopM = FMath::Max3(20.0, MaxTopM, Terrain.TopM() + 8.0);
	const double BottomM = FMath::Min(-3.0, Layout.Ground.YM - 2.0);
	double TotalMinX = 0.0, TotalMinZ = 0.0, TotalMaxX = 0.0, TotalMaxZ = 0.0;
	bool bFirst = true;
	for (int32 K = 0; K < Boxes.Num(); ++K)
	{
		const FNavBox& B = Boxes[K];
		const FVector Centre((B.X0 + B.X1) * 50.0, (B.Z0 + B.Z1) * 50.0, (TopM + BottomM) * 50.0);
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		ANavMeshBoundsVolume* Volume = World->SpawnActor<ANavMeshBoundsVolume>(ANavMeshBoundsVolume::StaticClass(),
			FTransform(FRotator::ZeroRotator, Centre), Params);
		if (!Volume)
		{
			continue;
		}
		TrackActor(Volume);
		UBoxComponent* Box = NewObject<UBoxComponent>(Volume, FName(*FString::Printf(TEXT("NavBox_%d"), K)));
		Box->SetupAttachment(Volume->GetRootComponent());
		Box->SetBoxExtent(FVector((B.X1 - B.X0) * 50.0, (B.Z1 - B.Z0) * 50.0, (TopM - BottomM) * 50.0));
		Box->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Box->SetHiddenInGame(true);
		Box->RegisterComponent();
		NavSys->OnNavigationBoundsUpdated(Volume);
		++Stats.NavBounds;
		if (bFirst)
		{
			TotalMinX = B.X0;
			TotalMinZ = B.Z0;
			TotalMaxX = B.X1;
			TotalMaxZ = B.Z1;
			bFirst = false;
		}
		else
		{
			TotalMinX = FMath::Min(TotalMinX, B.X0);
			TotalMinZ = FMath::Min(TotalMinZ, B.Z0);
			TotalMaxX = FMath::Max(TotalMaxX, B.X1);
			TotalMaxZ = FMath::Max(TotalMaxZ, B.Z1);
		}
	}
	if (Boxes.Num() > 0)
	{
		const FBox BuildBounds(FVector(TotalMinX * 100.0, TotalMinZ * 100.0, BottomM * 100.0),
			FVector(TotalMaxX * 100.0, TotalMaxZ * 100.0, TopM * 100.0));
		// P294: no NavSys->Build(): it blocks until every tile is done (seconds, on a 10 cm mesh). The registered dynamic
		// navmesh builds its tiles on worker threads over the following frames, around where the survivors stand first.
		(void)BuildBounds;
		Stats.bNavMeshConfigured = true;
	}
	Stats.NavmeshMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME stage Navmesh: mode=%s tiles=%s boxes=%d configured=%s %.1f ms"),
		NavData->GetRuntimeGenerationMode() == ERuntimeGenerationType::Dynamic ? TEXT("Dynamic") : TEXT("other"),
		bNavInvokerMode ? TEXT("invokers") : TEXT("whole city"),
		Stats.NavBounds, Stats.bNavMeshConfigured ? TEXT("yes") : TEXT("no"), Stats.NavmeshMs);
}

// ---- P298: navmesh tiles only around invokers ------------------------------------------------------------------------
// The whole-city build (P294) made zombies wait 1.5-3 min for tiles nobody stood near, and it competed with the door
// streaming. UNavigationSystemV1's own setting bGenerateNavigationOnlyAroundNavigationInvokers is a project-wide config
// (it would also switch the baked Street map's saved tiles to invoker removal), so it is turned on here, in this world only,
// by property reflection (the member is protected), and back off in Clear. Survivors and active zombies are registered as
// invokers every NavInvokerTickSec; the engine builds the tiles in its radius, nearest the survivors first, on worker threads.

void UMACityRuntimeSubsystem::EnterNavInvokerMode()
{
	UWorld* World = GetWorld();
	UNavigationSystemV1* NavSys = World ? UNavigationSystemV1::GetCurrent(World) : nullptr;
	if (!NavSys || bNavInvokerMode)
	{
		return;
	}
	FBoolProperty* Flag = FindFProperty<FBoolProperty>(UNavigationSystemV1::StaticClass(), TEXT("bGenerateNavigationOnlyAroundNavigationInvokers"));
	if (!Flag)
	{
		UE_LOG(LogTemp, Warning, TEXT("CITYRUNTIME navmesh: bGenerateNavigationOnlyAroundNavigationInvokers not found, building the whole city"));
		return;
	}
	bSavedInvokerFlag = Flag->GetPropertyValue_InContainer(NavSys);
	Flag->SetPropertyValue_InContainer(NavSys, true);
	if (FFloatProperty* Interval = FindFProperty<FFloatProperty>(UNavigationSystemV1::StaticClass(), TEXT("ActiveTilesUpdateInterval")))
	{
		SavedActiveTilesInterval = Interval->GetPropertyValue_InContainer(NavSys);
		Interval->SetPropertyValue_InContainer(NavSys, 0.5f);
	}
	NavSys->SetGeometryGatheringMode(ENavDataGatheringModeConfig::Lazy);
	bNavInvokerMode = true;
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME navmesh: tiles only around invokers (survivors %.0f m, active zombies %.0f m)"),
		CVarNavSurvivorRadiusM.GetValueOnGameThread(), CVarNavZombieRadiusM.GetValueOnGameThread());
}

void UMACityRuntimeSubsystem::LeaveNavInvokerMode()
{
	SetNavLoadBoost(false);
	if (NavInvokerTicker.IsValid())
	{
		FTSTicker::GetCoreTicker().RemoveTicker(NavInvokerTicker);
		NavInvokerTicker.Reset();
	}
	if (!bNavInvokerMode)
	{
		return;
	}
	bNavInvokerMode = false;
	UWorld* World = GetWorld();
	UNavigationSystemV1* NavSys = World ? UNavigationSystemV1::GetCurrent(World) : nullptr;
	if (NavSys)
	{
		for (const TWeakObjectPtr<AActor>& Weak : NavInvokerActors)
		{
			if (AActor* Actor = Weak.Get())
			{
				NavSys->UnregisterInvoker(*Actor);
			}
		}
		if (FBoolProperty* Flag = FindFProperty<FBoolProperty>(UNavigationSystemV1::StaticClass(), TEXT("bGenerateNavigationOnlyAroundNavigationInvokers")))
		{
			Flag->SetPropertyValue_InContainer(NavSys, bSavedInvokerFlag);
		}
		if (FFloatProperty* Interval = FindFProperty<FFloatProperty>(UNavigationSystemV1::StaticClass(), TEXT("ActiveTilesUpdateInterval")))
		{
			Interval->SetPropertyValue_InContainer(NavSys, SavedActiveTilesInterval);
		}
		NavSys->SetGeometryGatheringMode(ENavDataGatheringModeConfig::Instant);
		if (ANavigationData* NavData = NavSys->GetDefaultNavDataInstance(FNavigationSystem::DontCreate))
		{
			NavData->RestrictBuildingToActiveTiles(bSavedInvokerFlag);
		}
	}
	NavInvokerActors.Reset();
}

// P348: while the loading screen is up, let Recast build tiles on all workers instead of the single task the engine
// permits when bDoFullyAsyncNavDataGathering is on (FRecastNavMeshGenerator::TickAsyncBuild: "temp solution to enforce
// only one worker thread if GatherGeometryOnGameThread == false"). The async gather comes back as soon as the spawn area
// is ready, so gameplay keeps its hitches off the game thread. Off when MA.City.NavLoadBoost is 0 or no navmesh yet.
bool UMACityRuntimeSubsystem::SetNavLoadBoost(bool bOn)
{
	if (bOn && CVarNavLoadBoost.GetValueOnGameThread() == 0)
	{
		return false;
	}
	if (bOn == bNavLoadBoost)
	{
		return bNavLoadBoost;
	}
	UWorld* World = GetWorld();
	UNavigationSystemV1* NavSys = World ? UNavigationSystemV1::GetCurrent(World) : nullptr;
	ARecastNavMesh* Recast = NavSys ? Cast<ARecastNavMesh>(NavSys->GetDefaultNavDataInstance(FNavigationSystem::DontCreate)) : nullptr;
	FBoolProperty* AsyncGather = FindFProperty<FBoolProperty>(ARecastNavMesh::StaticClass(), TEXT("bDoFullyAsyncNavDataGathering"));
	if (!Recast || !AsyncGather)
	{
		// No navmesh yet while the city builds: the loading screen tries again next frame.
		return false;
	}
	if (bOn)
	{
		bSavedAsyncGather = AsyncGather->GetPropertyValue_InContainer(Recast);
		bNavLoadBoost = true;
		AsyncGather->SetPropertyValue_InContainer(Recast, false);
		UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME navmesh: load boost on (async gather %s -> off, game-thread gather, tile tasks on all workers)"),
			bSavedAsyncGather ? TEXT("on") : TEXT("already off"));
		return true;
	}
	bNavLoadBoost = false;
	AsyncGather->SetPropertyValue_InContainer(Recast, bSavedAsyncGather);
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME navmesh: load boost off (async gather %s)"), bSavedAsyncGather ? TEXT("back on") : TEXT("left off"));
	return false;
}

bool UMACityRuntimeSubsystem::TickNavInvokers(float DeltaTime)
{
	UWorld* World = GetWorld();
	UNavigationSystemV1* NavSys = World ? UNavigationSystemV1::GetCurrent(World) : nullptr;
	if (!NavSys || !bNavInvokerMode)
	{
		return true;
	}
	const float SurvivorGen = FMath::Max(10.f, CVarNavSurvivorRadiusM.GetValueOnGameThread()) * 100.f;
	const float ZombieGen = FMath::Max(5.f, CVarNavZombieRadiusM.GetValueOnGameThread()) * 100.f;
	TSet<TWeakObjectPtr<AActor>> Now;
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (const APlayerController* PC = It->Get())
		{
			if (AActor* Pawn = PC->GetPawn())
			{
				NavSys->RegisterInvoker(*Pawn, SurvivorGen, SurvivorGen * 1.5f, FNavAgentSelector(), ENavigationInvokerPriority::VeryHigh);
				Now.Add(Pawn);
			}
		}
	}
	for (TActorIterator<AMAZombieCharacter> It(World); It; ++It)
	{
		AMAZombieCharacter* Zombie = *It;
		if (Zombie && Zombie->IsActivated() && !Zombie->IsHidden())
		{
			NavSys->RegisterInvoker(*Zombie, ZombieGen, ZombieGen * 1.6f, FNavAgentSelector(), ENavigationInvokerPriority::Default);
			Now.Add(Zombie);
		}
	}
	for (const TWeakObjectPtr<AActor>& Weak : NavInvokerActors)
	{
		if (!Now.Contains(Weak))
		{
			if (AActor* Gone = Weak.Get())
			{
				NavSys->UnregisterInvoker(*Gone);
			}
		}
	}
	NavInvokerActors = MoveTemp(Now);
	return true;
}

namespace
{
	FAutoConsoleCommandWithWorldAndArgs SpawnFromJsonCommand(
		TEXT("MA.City.SpawnFromJson"),
		TEXT("P286: MA.City.SpawnFromJson <path>: spawn a city.json city at runtime (clears the previous runtime city)."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (!World)
			{
				return;
			}
			UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(World);
			if (!Runtime)
			{
				return;
			}
			if (Args.Num() < 1)
			{
				UE_LOG(LogTemp, Warning, TEXT("CITYRUNTIME MA.City.SpawnFromJson needs a path, e.g. MA.City.SpawnFromJson models/city/city.json"));
				return;
			}
			const FString Path = ResolveCityJsonPath(Args[0]);
			if (!Runtime->SpawnFromJson(Path))
			{
				UE_LOG(LogTemp, Warning, TEXT("CITYRUNTIME could not spawn %s"), *Path);
			}
		}));

	FAutoConsoleCommandWithWorld ClearCommand(
		TEXT("MA.City.Clear"),
		TEXT("P286: destroy the runtime city spawned by MA.City.SpawnFromJson."),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
		{
			if (UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(World))
			{
				Runtime->Clear();
				UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME cleared"));
			}
		}));
}

UMACitySpawnCheckCommandlet::UMACitySpawnCheckCommandlet(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	LogToConsole = true;
	UseCommandletResultAsExitCode = true;
}

int32 UMACitySpawnCheckCommandlet::Main(const FString& Params)
{
	FString InPath;
	if (FParse::Value(*Params, TEXT("in="), InPath))
	{
		InPath = ResolveCityJsonPath(InPath);
	}
	else
	{
		InPath = ResolveCityJsonPath(TEXT("models/city/city.json"));
	}

	FString NavText;
	const bool bHasNavArg = FParse::Value(*Params, TEXT("nav="), NavText);
	const bool bNav = bHasNavArg && (NavText == TEXT("1") || NavText.Equals(TEXT("true"), ESearchCase::IgnoreCase));
	if (!bNav)
	{
		CVarRuntimeNav.AsVariable()->Set(0);
	}

	FMACityLayout Layout;
	if (!Layout.LoadFromJson(InPath))
	{
		UE_LOG(LogTemp, Error, TEXT("CITYRUNTIME FAIL cannot load %s"), *InPath);
		return 1;
	}
	UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME layout %s (%s)"), *Layout.Summary(), *InPath);

	if (!GEngine)
	{
		UE_LOG(LogTemp, Error, TEXT("CITYRUNTIME FAIL no engine"));
		return 1;
	}
	FWorldContext& WorldContext = GEngine->CreateNewWorldContext(EWorldType::Game);
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("MACitySpawnCheckWorld"));
	if (!World)
	{
		UE_LOG(LogTemp, Error, TEXT("CITYRUNTIME FAIL could not create a transient world"));
		return 1;
	}
	WorldContext.SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();

	int32 Result = 1;
	UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(World);
	if (!Runtime)
	{
		UE_LOG(LogTemp, Error, TEXT("CITYRUNTIME FAIL no runtime subsystem"));
	}
	else if (Runtime->SpawnFromLayout(Layout))
	{
		const FMACitySpawnStats& S = Runtime->GetStats();
		UE_LOG(LogTemp, Display,
			TEXT("CITYRUNTIME OK buildings=%d roads=%d pavements=%d trees=%d lamps=%d farms=%d rows=%d barricades=%d navbounds=%d total=%.1f ms"),
			S.Buildings, S.Roads, S.Pavements, S.Trees, S.Lamps, S.Farms, S.FarmRows, S.Barricades, S.NavBounds, S.TotalMs);
		World->Tick(LEVELTICK_All, 0.05f);
		Result = Runtime->CheckWater() ? 0 : 1;

		// the hills have to hold a body up: down onto every 7th corner above the level, the ground where it is drawn
		{
			const FMACityTerrain& Land = Runtime->GetTerrain();
			const FMACityLayout& L = Runtime->GetLayout();
			int32 Tried = 0, Missed = 0;
			for (int32 K = 3; K < Land.CornersZ() - 1; K += 7)
			{
				for (int32 I = 3; I < Land.CornersX() - 1; I += 7)
				{
					const FVector2D P(L.Ground.MinM.X + I * 10.0 + 3.0, L.Ground.MinM.Y + K * 10.0 + 1.0);
					const double H = Land.HeightAt(P);
					if (H < L.Ground.YM + 3.0)
					{
						continue;
					}
					TArray<FHitResult> Hits;
					World->LineTraceMultiByObjectType(Hits, FVector(P.X, P.Y, H + 0.5) * 100.0, FVector(P.X, P.Y, H - 0.5) * 100.0,
						FCollisionObjectQueryParams(FCollisionObjectQueryParams::AllObjects));
					++Tried;
					Missed += Hits.ContainsByPredicate([H](const FHitResult& Hit) { return FMath::Abs(Hit.ImpactPoint.Z - H * 100.0) < 5.0; }) ? 0 : 1;
				}
			}
			UE_LOG(LogTemp, Display, TEXT("CITYRUNTIME hill check %s: points=%d missed=%d"), Missed == 0 ? TEXT("OK") : TEXT("FAIL"), Tried, Missed);
			Result = Missed == 0 ? Result : 1;
		}

		// -heights=<file>: the lie of the land, two int32 (corners across, down) then float32 metres, row by row
		FString HeightsPath;
		if (FParse::Value(*Params, TEXT("heights="), HeightsPath))
		{
			const FMACityTerrain& Land = Runtime->GetTerrain();
			const int32 Size[2] = { Land.CornersX(), Land.CornersZ() };
			TArray<uint8> Bytes;
			Bytes.Append(reinterpret_cast<const uint8*>(Size), sizeof(Size));
			Bytes.Append(reinterpret_cast<const uint8*>(Land.Heights().GetData()), Land.Heights().Num() * sizeof(float));
			FFileHelper::SaveArrayToFile(Bytes, *HeightsPath);
		}
	}

	World->DestroyWorld(false);
	GEngine->DestroyWorldContext(World);
	if (!bNav)
	{
		CVarRuntimeNav.AsVariable()->Set(1);
	}
	return Result;
}
