#include "City/Runtime/MACityGameplay.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerStart.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "Misc/Paths.h"

#include <cmath>

#include "City/Interactables/ClimbRoute.h"
#include "Items/Loot.h"
#include "City/Runtime/MACitySubsystem.h"
#include "City/Interactables/MABreakableWindowActor.h"
#include "City/Interactables/MADoorActor.h"
#include "Vehicles/MADrivableVehicle.h"
#include "Vehicles/MAVehicleLoot.h"
#include "Vehicles/MAVehicleWeathering.h"
#include "City/Runtime/MACityLibrary.h"
#include "City/Runtime/MACityLooted.h"
#include "City/Runtime/MACityRuntime.h"

namespace
{
	TAutoConsoleVariable<float> CVarGameplayBudgetMs(TEXT("MA.City.GameplayBudgetMs"), 4.0f,
		TEXT("P294: milliseconds per frame the runtime city spends streaming in doors, windows and loot containers (nearest the player first)."),
		ECVF_Default);
	// At 200 m dense city spawns created over 30k searchable actors before play.
	// Keep doors and loot streaming ahead of the 55 m furniture draw distance.
	TAutoConsoleVariable<float> CVarGameplayRadiusM(TEXT("MA.City.GameplayRadiusM"), 90.0f,
		TEXT("P314: buildings farther than this from the player get their doors, windows and containers only as the player nears."),
		ECVF_Default);
	TAutoConsoleVariable<float> CVarGameplayNearMs(TEXT("MA.City.GameplayNearMs"), 800.0f,
		TEXT("P294: milliseconds spent before control streaming the buildings around the spawn (0 = none; all stream after)."),
		ECVF_Default);

	FVector CityToUnrealCm(const FVector& CityM)
	{
		return FVector(CityM.X * 100.0, CityM.Z * 100.0, CityM.Y * 100.0);
	}

	double YawDegOf(const FVector2D& UnrealXY)
	{
		return std::atan2((double)UnrealXY.Y, (double)UnrealXY.X) * (180.0 / PI);
	}

	/** The building's lot transform: the same one MACityRuntime places its meshes with (Unreal yaw = -rot_y). */
	FTransform BuildingTransform(const FMACityBuilding& B)
	{
		return FTransform(FRotator(0.0, -B.RotationYDeg, 0.0), CityToUnrealCm(B.OriginM), FVector::OneVector);
	}

	FTransform FurnitureWorldTransform(const FMACityLibraryFurniture& F, const FTransform& Building)
	{
		// UE composes left to right. Turning a chair must never rotate its building around the city origin.
		return FTransform(FRotator(0.0, F.Yaw, 0.0), F.At, FVector::OneVector) * Building;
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

	UStaticMesh* LoadBasicShape(const TCHAR* Name)
	{
		const FString Path = FString::Printf(TEXT("/Engine/BasicShapes/%s.%s"), Name, Name);
		return LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn);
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

	AActor* SpawnHostActor(UWorld* World, const FString& Label)
	{
		if (!World)
		{
			return nullptr;
		}
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AActor* Actor = World->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity, Params);
		if (!Actor)
		{
			return nullptr;
		}
		USceneComponent* Root = NewObject<USceneComponent>(Actor, TEXT("Root"));
		Root->SetMobility(EComponentMobility::Static);
		Actor->SetRootComponent(Root);
		Root->RegisterComponent();
		Actor->Tags.Add(TEXT("MACityGameplay"));
#if WITH_EDITOR
		Actor->SetActorLabel(Label);
#endif
		return Actor;
	}

	UHierarchicalInstancedStaticMeshComponent* MakeHism(AActor* Actor, const FString& Name, UStaticMesh* Mesh,
		const TCHAR* Profile, bool bVisible, bool bCastShadow)
	{
		if (!Actor || !Mesh)
		{
			return nullptr;
		}
		const FName ComponentName = MakeUniqueObjectName(Actor, UHierarchicalInstancedStaticMeshComponent::StaticClass(), FName(*Name));
		UHierarchicalInstancedStaticMeshComponent* Comp = NewObject<UHierarchicalInstancedStaticMeshComponent>(Actor, ComponentName);
		Actor->AddInstanceComponent(Comp);
		Comp->SetMobility(EComponentMobility::Static); // P360: never moved; physics does not keep it up every frame
		Comp->SetStaticMesh(Mesh);
		Comp->SetCollisionProfileName(FName(Profile));
		Comp->SetVisibility(bVisible, false);
		Comp->SetCastShadow(bCastShadow);
		Comp->SetupAttachment(Actor->GetRootComponent());
		Comp->RegisterComponent();
		return Comp;
	}

	/** A label-safe token (building ids and model names are already safe; room ids and kinds get cleaned here). */
	FString Token(const FString& In)
	{
		FString Out;
		Out.Reserve(In.Len());
		for (TCHAR C : In)
		{
			Out.AppendChar((FChar::IsAlnum(C) || C == TEXT('_') || C == TEXT('-')) ? C : TEXT('_'));
		}
		return Out.IsEmpty() ? TEXT("x") : Out;
	}

	/** The looted partner of a searchable prop: the pairs of assets/props/props.json (_closed -> _open, _full -> _empty). */
	FString PairModel(const FString& Model)
	{
		if (Model.EndsWith(TEXT("_closed")))
		{
			return Model.LeftChop(7) + TEXT("_open");
		}
		if (Model.EndsWith(TEXT("_full")))
		{
			return Model.LeftChop(5) + TEXT("_empty");
		}
		return Model + TEXT("_open");
	}

	/** +1/-1: the /Game/Vehicles fronts look along +Y/-Y (place_barricades.front_sign, off the ambulance bounds). */
	int32 VehicleFrontSign()
	{
		static int32 Cached = 0;
		if (Cached == 0)
		{
			Cached = 1;
			if (UStaticMesh* Ambulance = LoadMeshQuiet(TEXT("/Game/Vehicles/ambulance_intact")))
			{
				// The python sign is the bounds centre's Y: (min.y + max.y) < 0 -> front toward -Y.
				Cached = (Ambulance->GetBounds().Origin.Y < 0.f) ? -1 : 1;
			}
		}
		return Cached;
	}

	int32 CountVehicleLootSpots(AActor* Vehicle)
	{
		int32 Spots = 0;
		TArray<AActor*> Attached;
		Vehicle->GetAttachedActors(Attached);
		for (AActor* Child : Attached)
		{
			if (Cast<AMAVehicleLootContainer>(Child))
			{
				++Spots;
			}
		}
		return Spots;
	}
}

bool UMACityGameplaySubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && (World->WorldType == EWorldType::Game || World->WorldType == EWorldType::PIE
		|| World->WorldType == EWorldType::Editor) && Super::ShouldCreateSubsystem(Outer);
}

void UMACityGameplaySubsystem::Deinitialize()
{
	ClearGameplay();
	Super::Deinitialize();
}

const UMACityLibrary* UMACityGameplaySubsystem::ResolveLibrary(const UMACityLibrary* Override)
{
	if (Override)
	{
		LibraryAsset = const_cast<UMACityLibrary*>(Override); // read-only use; the cache member is non-const
		return LibraryAsset;
	}
	if (!LibraryAsset)
	{
		LibraryAsset = LoadObject<UMACityLibrary>(nullptr, TEXT("/Game/CityLib/CityLibrary.CityLibrary"), nullptr, LOAD_Quiet | LOAD_NoWarn);
		if (!LibraryAsset)
		{
			UE_LOG(LogTemp, Warning, TEXT("CITYGAMEPLAY no /Game/CityLib/CityLibrary: doors, climbs and furniture fall back to the layout"));
		}
	}
	return LibraryAsset;
}

void UMACityGameplaySubsystem::TrackActor(AActor* Actor)
{
	if (Actor)
	{
		SpawnedActors.Add(Actor);
	}
}

bool UMACityGameplaySubsystem::SpawnGameplayFromJson(const FString& Path)
{
	FMACityLayout Loaded;
	if (!Loaded.LoadFromJson(Path))
	{
		return false;
	}
	return SpawnGameplayForLayout(Loaded);
}

bool UMACityGameplaySubsystem::SpawnGameplayForRuntimeCity()
{
	UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(GetWorld());
	if (!Runtime || !Runtime->IsSpawned())
	{
		UE_LOG(LogTemp, Warning, TEXT("CITYGAMEPLAY no runtime city spawned in this world (MA.City.SpawnFromJson first)"));
		return false;
	}
	return SpawnGameplayForLayout(Runtime->GetLayout());
}

bool UMACityGameplaySubsystem::SpawnGameplayForLayout(const FMACityLayout& InLayout, const UMACityLibrary* LibraryOverride)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return false;
	}
	ClearGameplay();
	Layout = InLayout;
	Stats = FMACityGameplayStats();
	bSpawned = false;
	ResolveLibrary(LibraryOverride);

	const double TotalStart = FPlatformTime::Seconds();
	UE_LOG(LogTemp, Display, TEXT("CITYGAMEPLAY spawn %s"), *Layout.Summary());
	// P294: climbs, the static furniture, vehicles and the spawn go in at once (a few hundred ms); the per-building
	// doors, windows and searchable containers (10k+ actors) stream in nearest-the-player first, a few ms a frame.
	BeginStreaming();
	PlaceSpawn();
	PlaceClimbs();
	PlaceFurniture();
	PlaceVehiclesAndCover();
	if (UMACitySubsystem* City = UMACitySubsystem::Get(World))
	{
		City->SetFromRuntimeLayout(Layout);
	}
	bSpawned = true;
	static const auto* NearVar = IConsoleManager::Get().FindConsoleVariable(TEXT("MA.City.GameplayNearMs"));
	const double NearMs = NearVar ? (double)NearVar->GetFloat() : 800.0;
	if (NearMs > 0.0)
	{
		Stats.NearMs = StreamFor(NearMs * 0.001) * 1000.0;
		++Stats.StreamTicks;
	}
	Stats.TotalMs = (FPlatformTime::Seconds() - TotalStart) * 1000.0;
	LogSummary();
	UE_LOG(LogTemp, Display, TEXT("CITYGAMEPLAY control-ready: gameplay stage %.1f ms (near buildings %d of %d streamed in %.1f ms, %d still streaming)"),
		Stats.TotalMs, Stats.StreamedBuildings, Stats.Buildings, Stats.NearMs, StreamQueue.Num() + (CursorBuilding >= 0 ? 1 : 0));
	return true;
}

void UMACityGameplaySubsystem::ClearGameplay()
{
	for (AActor* Actor : SpawnedActors)
	{
		if (IsValid(Actor))
		{
			Actor->Destroy();
		}
	}
	SpawnedActors.Reset();
	StreamQueue.Reset();
	bStreaming = false;
	CursorBuilding = -1;
	PropMeshes.Reset();
	Layout = FMACityLayout();
	Stats = FMACityGameplayStats();
	bSpawned = false;
}

void UMACityGameplaySubsystem::LogSummary() const
{
	UE_LOG(LogTemp, Display,
		TEXT("CITYGAMEPLAY summary seed=%d buildings=%d library=%d no_library=%d door_slots=%d door_leaves=%d (library=%d layout=%d) windows=%d stair_routes=%d fe_climbs=%d fe_hull_boxes=%d furniture=%d placed=%d searchable=%d/%d pair_missing=%d mesh_missing=%d vehicles=%d vehicle_loot=%d/%d spots cover=%d/%d spawn=%d total=%.1f ms"),
		Layout.Seed, Stats.Buildings, Stats.BuildingsWithLibrary, Stats.BuildingsWithoutLibrary,
		Stats.DoorSlots, Stats.DoorLeaves, Stats.DoorSlotsLibrary, Stats.DoorSlotsLayout, Stats.Windows,
		Stats.StairRoutes, Stats.FireEscapeClimbs, Stats.FireEscapeHullBoxes, Stats.FurnitureItems,
		Stats.FurniturePlaced, Stats.FurnitureSearchablePlaced, Stats.FurnitureSearchable, Stats.FurniturePairMissing,
		Stats.FurnitureMissingMeshItems, Stats.Vehicles, Stats.VehicleLootVehicles, Stats.VehicleLootSpots,
		Stats.CoverPlaced, Stats.CoverItems, Stats.SpawnActors, Stats.TotalMs);
}

int32 UMACityGameplaySubsystem::DoorSlotCount(const FMACityBuilding& B) const
{
	if (const FMACityLibraryEntry* Entry = LibraryAsset ? LibraryAsset->Find(B.MeshId()) : nullptr)
	{
		return Entry->Doors.Num();
	}
	return B.PhysicsDoors.Num() > 0 ? B.PhysicsDoors.Num() : B.Doors.Num();
}

void UMACityGameplaySubsystem::SpawnDoorSlot(const FMACityBuilding& B, int32 DoorIndex)
{
	UWorld* World = GetWorld();
	auto SpawnLeaves = [&](const FVector& CentreCm, const FVector& AlongWorld, float WidthCm, float HeightCm,
		const FString& Kind)
	{
		const bool bTwo = WidthCm > 210.f; // place_world_physics: a doorway wider than 2.1 m gets two leaves
		const float Yaw = (float)YawDegOf(FVector2D(AlongWorld.X, AlongWorld.Y));
		for (int32 LeafIndex = 0; LeafIndex < (bTwo ? 2 : 1); ++LeafIndex)
		{
			const float Side = LeafIndex == 0 ? -0.5f : 0.5f;
			const FVector Hinge = CentreCm + AlongWorld * (WidthCm * Side);
			const float LeafYaw = Yaw + (LeafIndex == 1 ? 180.f : 0.f);
			const float LeafWidth = FMath::Max(10.f, bTwo ? (WidthCm * 0.5f - 1.f) : (WidthCm - 2.f));
			const FTransform At(FRotator(0.0, LeafYaw, 0.0), Hinge);
			AMADoorActor* Door = World->SpawnActorDeferred<AMADoorActor>(AMADoorActor::StaticClass(), At,
				nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
			if (!Door)
			{
				continue;
			}
			Door->DoorWidth = LeafWidth;
			Door->DoorHeight = HeightCm;
			Door->DoorThickness = 5.f;
			Door->FinishSpawning(At);
			// No SetActorLabel: it is editor-only work (unique-name search over every actor) and costs more than the spawn at 10k doors.
			Door->Tags.AddUnique(TEXT("MACityGameplay"));
			TrackActor(Door);
			++Stats.DoorLeaves;
		}
	};

	if (const FMACityLibraryEntry* Entry = LibraryAsset ? LibraryAsset->Find(B.MeshId()) : nullptr)
	{
		const FMACityLibraryDoor& D = Entry->Doors[DoorIndex];
		if (D.Width < 10.f || D.Height < 10.f)
		{
			return;
		}
		const FTransform BT = BuildingTransform(B);
		FVector AlongWorld = BT.TransformVector(FVector(D.Along.X, D.Along.Y, 0.0));
		AlongWorld.Z = 0.0;
		AlongWorld = AlongWorld.GetSafeNormal();
		if (AlongWorld.IsNearlyZero())
		{
			return;
		}
		SpawnLeaves(BT.TransformPosition(D.Position), AlongWorld, D.Width, D.Height, D.Kind);
		++Stats.DoorSlots;
		++Stats.DoorSlotsLibrary;
	}
	else if (B.PhysicsDoors.Num() > 0)
	{
		const FMACityPhysicsDoor& D = B.PhysicsDoors[DoorIndex];
		FVector AlongWorld(D.Tan.X, D.Tan.Y, 0.0);
		AlongWorld = AlongWorld.GetSafeNormal();
		const float WidthCm = (float)(D.WidthM * 100.0);
		const float HeightCm = (float)(D.HeightM * 100.0);
		if (AlongWorld.IsNearlyZero() || WidthCm < 10.f || HeightCm < 10.f)
		{
			return;
		}
		SpawnLeaves(CityToUnrealCm(D.AtM), AlongWorld, WidthCm, HeightCm, D.Kind);
		++Stats.DoorSlots;
		++Stats.DoorSlotsLayout;
	}
	else
	{
		const FMACityDoor& D = B.Doors[DoorIndex];
		FVector AlongWorld(-D.Normal.Y, D.Normal.X, 0.0); // along the wall, perpendicular to the outward normal
		AlongWorld = AlongWorld.GetSafeNormal();
		const float WidthCm = (float)(D.WidthM * 100.0);
		const float HeightCm = (float)(D.HeightM * 100.0);
		if (AlongWorld.IsNearlyZero() || WidthCm < 10.f || HeightCm < 10.f)
		{
			return;
		}
		SpawnLeaves(CityToUnrealCm(D.AtM), AlongWorld, WidthCm, HeightCm, D.Kind);
		++Stats.DoorSlots;
		++Stats.DoorSlotsLayout;
	}
}

void UMACityGameplaySubsystem::SpawnWindow(const FMACityBuilding& B, int32 WindowIndex)
{
	const FMACityPhysicsWindow& W = B.Windows[WindowIndex];
	const FVector2D Normal(W.Normal.X, W.Normal.Y);
	if (Normal.IsNearlyZero() || W.WidthM <= 0.0 || W.HeightM <= 0.0)
	{
		return;
	}
	// Pane space: actor +X is the pane's outward normal, origin the pane's centre.
	const FTransform At(FRotator(0.0, (float)YawDegOf(Normal), 0.0), CityToUnrealCm(W.AtM));
	AMABreakableWindowActor* Pane = AMABreakableWindowActor::SpawnPane(GetWorld(), At,
		FVector2D((float)(W.WidthM * 100.0), (float)(W.HeightM * 100.0)));
	if (!Pane)
	{
		return;
	}
	Pane->Tags.AddUnique(TEXT("MACityGameplay"));
	TrackActor(Pane);
	++Stats.Windows;
}

UStaticMesh* UMACityGameplaySubsystem::LoadPropMeshCached(const FString& Model)
{
	if (TObjectPtr<UStaticMesh>* Found = PropMeshes.Find(Model))
	{
		return Found->Get();
	}
	UStaticMesh* Mesh = LoadMeshQuiet(FString::Printf(TEXT("/Game/Props/%s/%s"), *Model, *Model));
	if (!Mesh)
	{
		Mesh = LoadMeshQuiet(FString::Printf(TEXT("/Game/Props/%s"), *Model));
	}
	PropMeshes.Add(Model, Mesh);
	return Mesh;
}

/** A searchable furniture piece as an ALootContainer. False when it is not one (no loot, or a mesh/pair is missing: the static pass places it). */
bool UMACityGameplaySubsystem::SpawnContainer(const FMACityBuilding& B, int32 ItemIndex)
{
	const FMACityLibraryEntry* Entry = LibraryAsset ? LibraryAsset->Find(B.MeshId()) : nullptr;
	if (!Entry || !Entry->Furniture.IsValidIndex(ItemIndex))
	{
		return false;
	}
	const FMACityLibraryFurniture& F = Entry->Furniture[ItemIndex];
	if (F.Loot.IsEmpty())
	{
		return false;
	}
	UStaticMesh* Mesh = LoadPropMeshCached(F.Model);
	UStaticMesh* PairMesh = Mesh ? LoadPropMeshCached(PairModel(F.Model)) : nullptr;
	if (!Mesh || !PairMesh)
	{
		return false;
	}
	FTransform WorldT = FurnitureWorldTransform(F, BuildingTransform(B));
	MACityLooted::Disturb(WorldT, Layout.Seed, B, *Entry, ItemIndex, Mesh); // P367: shoved or tipped by looters
	ALootContainer* Container = GetWorld()->SpawnActorDeferred<ALootContainer>(ALootContainer::StaticClass(),
		WorldT, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!Container)
	{
		return false;
	}
	Container->LootedMesh = PairMesh;
	Container->LootTableId = FName(*F.Loot);
	Container->ApplyProfileFor(F.Model); // P325: its scavenge time, noise and item spots (UMALootSettings)
	Container->FinishSpawning(WorldT);
	if (UStaticMeshComponent* Comp = Container->GetStaticMeshComponent())
	{
		Comp->SetMobility(EComponentMobility::Movable);
		Comp->SetStaticMesh(Mesh);
		Comp->SetCullDistance(5500.f);
		// Sheltered interior pieces still receive shadows. Keep them out of sun cascades.
		Comp->SetCastShadow(false);
	}
	MACityLooted::ApplyToContainer(*Container, Layout.Seed, B, ItemIndex); // P367: already searched, or less left
	Container->Tags.AddUnique(TEXT("MACityGameplay"));
	Container->Tags.AddUnique(TEXT("MARooms"));
	TrackActor(Container);
	++Stats.FurnitureSearchablePlaced;
	++Stats.FurniturePlaced;
	return true;
}

FVector UMACityGameplaySubsystem::StreamFocus() const
{
	if (const UWorld* World = GetWorld())
	{
		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
		{
			if (const APlayerController* PC = It->Get())
			{
				if (const APawn* Pawn = PC->GetPawn())
				{
					return Pawn->GetActorLocation();
				}
			}
		}
	}
	return CityToUnrealCm(Layout.Spawn.AtM);
}

void UMACityGameplaySubsystem::BeginStreaming()
{
	StreamQueue.Reset();
	for (int32 i = 0; i < Layout.Buildings.Num(); ++i)
	{
		StreamQueue.Add(i);
		++Stats.Buildings;
		const FMACityBuilding& B = Layout.Buildings[i];
		if (LibraryAsset && LibraryAsset->Find(B.MeshId()))
		{
			++Stats.BuildingsWithLibrary;
		}
		else
		{
			++Stats.BuildingsWithoutLibrary;
		}
	}
	CursorBuilding = -1;
	CursorPhase = 0;
	CursorIndex = 0;
	bStreaming = StreamQueue.Num() > 0;
	bFarOnly = false;
	bNearLogged = false;
}

double UMACityGameplaySubsystem::StreamFor(double BudgetSeconds, bool bAll)
{
	const double Start = FPlatformTime::Seconds();
	const double Deadline = Start + BudgetSeconds;
	const FVector Focus = StreamFocus();
	const double Reach = FMath::Abs((double)CVarGameplayRadiusM.GetValueOnGameThread() * 100.0);
	// Pending buildings are static. No building can enter range before we cross the
	// previous clearance, even after a radius change. BeginStreaming clears bFarOnly.
	if (bFarOnly && !bAll && NearestFarCm > Reach &&
		FVector::DistSquared2D(FarScanFocus, Focus) < FMath::Square(NearestFarCm - Reach))
	{
		return FPlatformTime::Seconds() - Start;
	}
	const double ReachSq = FMath::Square(Reach);
	bFarOnly = false;
	while (bStreaming)
	{
		if (CursorBuilding < 0)
		{
			// The nearest building to the player that still waits (a linear scan: a thousand or so entries).
			int32 BestQueueIndex = INDEX_NONE;
			double BestDist = TNumericLimits<double>::Max();
			for (int32 q = 0; q < StreamQueue.Num(); ++q)
			{
				const double D = FVector::DistSquared2D(CityToUnrealCm(Layout.Buildings[StreamQueue[q]].OriginM), Focus);
				if (D < BestDist)
				{
					BestDist = D;
					BestQueueIndex = q;
				}
			}
			if (BestQueueIndex == INDEX_NONE)
			{
				bStreaming = false;
				break;
			}
			if (!bAll && BestDist > ReachSq)
			{
				FarScanFocus = Focus;
				NearestFarCm = FMath::Sqrt(BestDist);
				bFarOnly = true;
				break;
			}
			CursorBuilding = StreamQueue[BestQueueIndex];
			StreamQueue.RemoveAtSwap(BestQueueIndex);
			CursorPhase = 0;
			CursorIndex = 0;
		}
		const FMACityBuilding& B = Layout.Buildings[CursorBuilding];
		bool bPhaseDone = false;
		if (CursorPhase == 0)
		{
			if (CursorIndex < DoorSlotCount(B))
			{
				SpawnDoorSlot(B, CursorIndex++);
			}
			else
			{
				bPhaseDone = true;
			}
		}
		else if (CursorPhase == 1)
		{
			if (CursorIndex < B.Windows.Num())
			{
				SpawnWindow(B, CursorIndex++);
			}
			else
			{
				bPhaseDone = true;
			}
		}
		else
		{
			const FMACityLibraryEntry* Entry = LibraryAsset ? LibraryAsset->Find(B.MeshId()) : nullptr;
			const int32 Count = Entry ? Entry->Furniture.Num() : 0;
			// Skip pieces that are not containers without paying a time check for each.
			while (CursorIndex < Count && !SpawnContainer(B, CursorIndex++))
			{
			}
			if (CursorIndex >= Count)
			{
				bPhaseDone = true;
			}
		}
		if (bPhaseDone)
		{
			if (++CursorPhase > 2)
			{
				CursorBuilding = -1;
				++Stats.StreamedBuildings;
			}
			else
			{
				CursorIndex = 0;
			}
		}
		if (FPlatformTime::Seconds() >= Deadline)
		{
			break;
		}
	}
	const double Used = FPlatformTime::Seconds() - Start;
	if ((!bStreaming || bFarOnly) && !bNearLogged)
	{
		bNearLogged = true;
		const FMACityGameplayStats& S = Stats;
		UE_LOG(LogTemp, Display,
			TEXT("CITYGAMEPLAY stream done: buildings=%d door_slots=%d door_leaves=%d windows=%d containers=%d near=%.1f ms stream=%.1f ms (%d ticks, worst %.1f ms)"),
			S.StreamedBuildings, S.DoorSlots, S.DoorLeaves, S.Windows, S.FurnitureSearchablePlaced,
			S.NearMs, S.StreamMs, S.StreamTicks, S.StreamWorstTickMs);
	}
	return Used;
}

void UMACityGameplaySubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (!bStreaming)
	{
		return;
	}
	static const auto* BudgetVar = IConsoleManager::Get().FindConsoleVariable(TEXT("MA.City.GameplayBudgetMs"));
	const double BudgetMs = BudgetVar ? (double)BudgetVar->GetFloat() : 4.0;
	const double Used = StreamFor(BudgetMs * 0.001) * 1000.0;
	Stats.StreamMs += Used;
	Stats.StreamWorstTickMs = FMath::Max(Stats.StreamWorstTickMs, Used);
	++Stats.StreamTicks;
	Stats.DoorsMs = Stats.StreamMs;
}

TStatId UMACityGameplaySubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMACityGameplaySubsystem, STATGROUP_Tickables);
}

void UMACityGameplaySubsystem::StreamAllNow()
{
	bNearLogged = false; // log the totals again once everything is in
	const double Used = StreamFor(1.0e9, true) * 1000.0;
	Stats.StreamMs += Used;
	++Stats.StreamTicks;
}

void UMACityGameplaySubsystem::PlaceClimbs()
{
	const double T0 = FPlatformTime::Seconds();
	UWorld* World = GetWorld();
	const UMACityLibrary* Library = LibraryAsset;
	TArray<FTransform> HullBoxes;

	for (const FMACityBuilding& B : Layout.Buildings)
	{
		const FMACityLibraryEntry* Entry = Library ? Library->Find(B.MeshId()) : nullptr;
		if (!Entry)
		{
			continue;
		}
		const FTransform BT = BuildingTransform(B);

		if (Entry->bHasStairRoute && Entry->StairRoute.Points.Num() >= 2)
		{
			++Stats.StairRoutes; // data only: the baked map has no stair route actor (see the header)
		}

		for (int32 ClimbIndex = 0; ClimbIndex < Entry->FireEscapeClimbs.Num(); ++ClimbIndex)
		{
			const FMACityLibraryRoute& Climb = Entry->FireEscapeClimbs[ClimbIndex];
			if (Climb.Points.Num() < 2)
			{
				continue;
			}
			TArray<FVector> WorldPoints;
			WorldPoints.Reserve(Climb.Points.Num());
			for (const FVector& P : Climb.Points)
			{
				WorldPoints.Add(BT.TransformPosition(P));
			}
			// Out of the wall, as routes.py derives it: from the point over the roof edge back to the one outside it.
			FVector Out = FVector::ForwardVector;
			if (WorldPoints.Num() >= 3)
			{
				Out = WorldPoints[WorldPoints.Num() - 3] - WorldPoints[WorldPoints.Num() - 2];
			}
			else
			{
				Out = WorldPoints[1] - WorldPoints[0];
			}
			Out.Z = 0.0;
			Out = Out.GetSafeNormal();
			if (Out.IsNearlyZero())
			{
				Out = FVector::ForwardVector;
			}
			AClimbRoute* Route = World->SpawnActorDeferred<AClimbRoute>(AClimbRoute::StaticClass(),
				FTransform(FRotator::ZeroRotator, WorldPoints[0]), nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
			if (!Route)
			{
				continue;
			}
			Route->Points = WorldPoints;
			Route->Out = Out;
			Route->FinishSpawning(FTransform(FRotator::ZeroRotator, WorldPoints[0]));
#if WITH_EDITOR
			Route->SetActorLabel(FString::Printf(TEXT("MACityClimb_%s_%d"), *Token(B.Id), ClimbIndex));
#endif
			Route->Tags.AddUnique(TEXT("MACityGameplay"));
			TrackActor(Route);
			++Stats.FireEscapeClimbs;
		}

		for (const FMACityLibraryHull& Hull : Entry->FireEscapeHulls)
		{
			if (Hull.Verts.Num() < 1)
			{
				continue;
			}
			FVector Min = Hull.Verts[0];
			FVector Max = Hull.Verts[0];
			for (const FVector& V : Hull.Verts)
			{
				Min = Min.ComponentMin(V);
				Max = Max.ComponentMax(V);
			}
			const FVector CentreLocal = (Min + Max) * 0.5;
			const FVector SizeCm = FVector(FMath::Max(Max.X - Min.X, 1.f), FMath::Max(Max.Y - Min.Y, 1.f), FMath::Max(Max.Z - Min.Z, 1.f));
			// One box per hull in the building's frame: an approximation of the baked companion hull mesh.
			HullBoxes.Add(FTransform(FRotator::ZeroRotator, CentreLocal, SizeCm / 100.f) * BT);
		}
	}

	if (HullBoxes.Num() > 0)
	{
		if (AActor* Actor = SpawnHostActor(World, TEXT("MACityFireEscapeHulls")))
		{
			TrackActor(Actor);
			if (UStaticMesh* Cube = LoadBasicShape(TEXT("Cube")))
			{
				if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor, TEXT("FireEscapeHulls"), Cube,
					TEXT("MA_SimpleWorld"), false, false))
				{
					Comp->AddInstances(HullBoxes, false, false, true);
					Stats.FireEscapeHullBoxes = HullBoxes.Num();
				}
			}
		}
	}

	Stats.ClimbsMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYGAMEPLAY stage Climbs: fe_climbs=%d fe_hull_boxes=%d stair_routes=%d %.1f ms"),
		Stats.FireEscapeClimbs, Stats.FireEscapeHullBoxes, Stats.StairRoutes, Stats.ClimbsMs);
}

void UMACityGameplaySubsystem::PlaceFurniture()
{
	const double T0 = FPlatformTime::Seconds();
	UWorld* World = GetWorld();
	const UMACityLibrary* Library = LibraryAsset;

	auto LoadPropMesh = [this](const FString& Model) { return LoadPropMeshCached(Model); };

	// Static pieces grouped per model, in first-seen order (rooms.py's HISM groups).
	TArray<FString> ModelOrder;
	TMap<FString, TArray<FTransform>> Groups;
	TMap<FString, int32> MissingItems;
	int32 PairMissingItems = 0;

	for (const FMACityBuilding& B : Layout.Buildings)
	{
		const FMACityLibraryEntry* Entry = Library ? Library->Find(B.MeshId()) : nullptr;
		if (!Entry)
		{
			continue;
		}
		const FTransform BT = BuildingTransform(B);
		for (int32 ItemIndex = 0; ItemIndex < Entry->Furniture.Num(); ++ItemIndex)
		{
			const FMACityLibraryFurniture& F = Entry->Furniture[ItemIndex];
			++Stats.FurnitureItems;
			const bool bSearchable = !F.Loot.IsEmpty();
			if (bSearchable)
			{
				++Stats.FurnitureSearchable; // the data count, whether or not its mesh is imported here
			}
			UStaticMesh* Mesh = LoadPropMesh(F.Model);
			if (!Mesh)
			{
				MissingItems.FindOrAdd(F.Model) += 1;
				continue;
			}
			FTransform WorldT = FurnitureWorldTransform(F, BT);
			MACityLooted::Disturb(WorldT, Layout.Seed, B, *Entry, ItemIndex, Mesh); // P367
			UStaticMesh* PairMesh = nullptr;
			if (bSearchable)
			{
				PairMesh = LoadPropMesh(PairModel(F.Model));
				if (!PairMesh)
				{
					++PairMissingItems; // no looted model to swap to: the piece stands as static furniture
				}
			}
			if (bSearchable && PairMesh)
			{
				continue; // a streamed ALootContainer (SpawnContainer)
			}
			if (!Groups.Contains(F.Model))
			{
				ModelOrder.Add(F.Model);
			}
			Groups.FindOrAdd(F.Model).Add(WorldT);
		}
	}

	if (ModelOrder.Num() > 0)
	{
		if (AActor* Actor = SpawnHostActor(World, TEXT("MACityFurniture")))
		{
			TrackActor(Actor);
			for (const FString& Model : ModelOrder)
			{
				UStaticMesh* Mesh = LoadPropMesh(Model);
				if (UHierarchicalInstancedStaticMeshComponent* Comp = MakeHism(Actor,
					FString::Printf(TEXT("Furniture_%s"), *Token(Model)), Mesh, TEXT("BlockAll"), true, false))
				{
					Comp->SetCullDistances(0, 5500);
					Comp->AddInstances(Groups[Model], false, false, true);
					Stats.FurniturePlaced += Groups[Model].Num();
				}
			}
		}
	}

	for (const TPair<FString, int32>& Pair : MissingItems)
	{
		Stats.FurnitureMissingMeshItems += Pair.Value;
	}
	Stats.FurniturePairMissing = PairMissingItems;
	if (MissingItems.Num() > 0)
	{
		TArray<FString> MissingModels;
		MissingItems.GetKeys(MissingModels);
		MissingModels.Sort();
		const int32 Shown = FMath::Min(MissingModels.Num(), 6);
		FString Examples;
		for (int32 i = 0; i < Shown; ++i)
		{
			Examples += (i > 0 ? TEXT(", ") : TEXT("")) + MissingModels[i];
		}
		UE_LOG(LogTemp, Warning, TEXT("CITYGAMEPLAY furniture: %d prop models missing under /Game/Props (%d items skipped; first: %s)"),
			MissingModels.Num(), Stats.FurnitureMissingMeshItems, *Examples);
	}

	Stats.FurnitureMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYGAMEPLAY stage Furniture: items=%d placed=%d (hism_models=%d) searchable=%d/%d pair_missing=%d mesh_missing=%d %.1f ms"),
		Stats.FurnitureItems, Stats.FurniturePlaced, ModelOrder.Num(), Stats.FurnitureSearchablePlaced,
		Stats.FurnitureSearchable, Stats.FurniturePairMissing, Stats.FurnitureMissingMeshItems, Stats.FurnitureMs);
}

void UMACityGameplaySubsystem::PlaceVehiclesAndCover()
{
	const double T0 = FPlatformTime::Seconds();
	UWorld* World = GetWorld();
	TMap<FString, UStaticMesh*> MeshCache;
	auto LoadCached = [&MeshCache](const FString& Path) -> UStaticMesh*
	{
		if (UStaticMesh** Found = MeshCache.Find(Path))
		{
			return *Found;
		}
		UStaticMesh* Mesh = LoadMeshQuiet(Path);
		MeshCache.Add(Path, Mesh);
		return Mesh;
	};

	auto SpawnMeshActor = [&](UStaticMesh* Mesh, const FVector& AtM, const FVector2D& Dir, bool bLongAxisIsFront,
		const FString& Label, const FString& KindTag) -> AStaticMeshActor*
	{
		const double YawBase = YawDegOf(Dir);
		const FBoxSphereBounds Bounds = Mesh->GetBounds();
		const bool bLongY = Bounds.BoxExtent.Y >= Bounds.BoxExtent.X;
		const double Yaw = bLongY ? YawBase - (bLongAxisIsFront ? (VehicleFrontSign() > 0 ? 90.0 : -90.0) : 90.0) : YawBase;
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AStaticMeshActor* Actor = World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(),
			FTransform(FRotator(0.0, (float)Yaw, 0.0), CityToUnrealCm(AtM)), Params);
		if (!Actor)
		{
			return nullptr;
		}
		if (UStaticMeshComponent* Comp = Actor->GetStaticMeshComponent())
		{
			// P294: Movable first. In a running game SetStaticMesh on a Static component is refused ("but Mobility is
			// Static"): the wrecks were left meshless, invisible, and the loot attach found no mesh.
			Comp->SetMobility(EComponentMobility::Movable);
			Comp->SetStaticMesh(Mesh);
			Comp->SetCollisionProfileName(TEXT("MA_SimpleWorld"));
		}
#if WITH_EDITOR
		Actor->SetActorLabel(Label);
#endif
		Actor->Tags.AddUnique(TEXT("MACityGameplay"));
		Actor->Tags.AddUnique(FName(*KindTag));
		return Actor;
	};

	for (int32 ItemIndex = 0; ItemIndex < Layout.Barricades.Num(); ++ItemIndex)
	{
		const FMACityBarricade& Item = Layout.Barricades[ItemIndex];
		if (Item.Kind != TEXT("vehicle"))
		{
			continue;
		}
		++Stats.Vehicles;
		// P-vis-vehicles: some sedans become police cruisers; every wreck gets its own paint, dust and pose (hash of the id)
		const FString WeatherKey = Item.Id.IsEmpty() ? FString::Printf(TEXT("vehicle_%d"), ItemIndex) : Item.Id;
		FString ModelName = MAVehicleWeathering::PickModel(Item.Model, WeatherKey);
		UStaticMesh* Mesh = LoadCached(FString::Printf(TEXT("/Game/Vehicles/%s"), *ModelName));
		if (!Mesh && ModelName != Item.Model)
		{
			ModelName = Item.Model;
			Mesh = LoadCached(FString::Printf(TEXT("/Game/Vehicles/%s"), *ModelName));
		}
		if (!Mesh)
		{
			++Stats.VehicleMeshesMissing;
			continue;
		}
		AStaticMeshActor* Actor = SpawnMeshActor(Mesh, Item.AtM, Item.Dir, true,
			FString::Printf(TEXT("MACityVehicle_%s"), *Token(WeatherKey)),
			TEXT("MABarricade_vehicle"));
		if (!Actor)
		{
			continue;
		}
		Actor->Tags.AddUnique(TEXT("MABarricade"));
		Actor->Tags.AddUnique(TEXT("MAVehicle"));
		TrackActor(Actor);
		MAVehicleWeathering::Apply(Actor, ModelName, WeatherKey);
		if (UMAVehicleLootSubsystem::AttachLootToVehicle(Actor))
		{
			++Stats.VehicleLootVehicles;
			Stats.VehicleLootSpots += CountVehicleLootSpots(Actor);
		}
		if (AActor* Lightbar = MAVehicleWeathering::AddPoliceLightbar(Actor))
		{
			TrackActor(Lightbar);
		}
		// P352: an intact one with a drivable version drives when a player comes near (paint, loot spots and lights on it)
		if (UMADrivableVehicleSubsystem* Drive = World->GetSubsystem<UMADrivableVehicleSubsystem>())
		{
			Drive->Offer(Actor);
		}
	}

	for (int32 ItemIndex = 0; ItemIndex < Layout.Cover.Num(); ++ItemIndex)
	{
		const FMACityCover& Item = Layout.Cover[ItemIndex];
		++Stats.CoverItems;
		// Cover used the old blockout wrecks even when the finished cars were installed.
		FString CoverModel = Item.Model;
		UStaticMesh* Mesh = nullptr;
		if (Item.Model == TEXT("pickup_wreck") || Item.Model == TEXT("sedan_wreck"))
		{
			const FString Crashed = Item.Model.LeftChop(6) + TEXT("_crashed");
			Mesh = LoadCached(FString::Printf(TEXT("/Game/Vehicles/%s"), *Crashed));
			if (Mesh)
			{
				CoverModel = Crashed;
			}
		}
		if (!Mesh)
		{
			Mesh = LoadCached(FString::Printf(TEXT("/Game/CityKit/Cover/%s/%s"), *Item.Model, *Item.Model));
		}
		if (!Mesh)
		{
			++Stats.CoverMeshesMissing;
			continue;
		}
		AStaticMeshActor* Actor = SpawnMeshActor(Mesh, Item.AtM, Item.Dir, CoverModel != Item.Model,
			FString::Printf(TEXT("MACityCover_%s_%d"), *Token(Item.Model), ItemIndex),
			FString::Printf(TEXT("MACover_%s"), *Token(Item.Model)));
		if (!Actor)
		{
			continue;
		}
		TrackActor(Actor);
		++Stats.CoverPlaced;
		if (Item.Model.Contains(TEXT("wreck")))
		{
			MAVehicleWeathering::Apply(Actor, CoverModel, FString::Printf(TEXT("cover_%d_%s"), ItemIndex, *Item.Model));
		}
		// The cover wrecks (sedan_wreck, pickup_wreck) carry vehicle loot in the baked map too.
		if (Item.Model.Contains(TEXT("wreck")) && UMAVehicleLootSubsystem::AttachLootToVehicle(Actor))
		{
			++Stats.CoverLootVehicles;
			Stats.VehicleLootVehicles += 1;
			Stats.VehicleLootSpots += CountVehicleLootSpots(Actor);
		}
	}

	Stats.VehiclesMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYGAMEPLAY stage Vehicles: vehicles=%d missing=%d loot_vehicles=%d loot_spots=%d cover=%d/%d cover_missing=%d cover_loot=%d %.1f ms"),
		Stats.Vehicles, Stats.VehicleMeshesMissing, Stats.VehicleLootVehicles, Stats.VehicleLootSpots,
		Stats.CoverPlaced, Stats.CoverItems, Stats.CoverMeshesMissing, Stats.CoverLootVehicles, Stats.VehiclesMs);
}

void UMACityGameplaySubsystem::PlaceSpawn()
{
	const double T0 = FPlatformTime::Seconds();
	UWorld* World = GetWorld();
	bool bHasPlayerStart = false;
	for (TActorIterator<APlayerStart> It(World); It; ++It)
	{
		bHasPlayerStart = true;
		break;
	}
	if (!bHasPlayerStart)
	{
		const FVector At = CityToUnrealCm(Layout.Spawn.AtM) + FVector(0.0, 0.0, 100.0); // 1 m up, like build_street's Spawn
		const float Yaw = (float)YawDegOf(Layout.Spawn.Facing);
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		if (APlayerStart* Start = World->SpawnActor<APlayerStart>(APlayerStart::StaticClass(),
			FTransform(FRotator(0.0, Yaw, 0.0), At), Params))
		{
#if WITH_EDITOR
			Start->SetActorLabel(TEXT("MACitySpawn"));
#endif
			Start->Tags.AddUnique(TEXT("MACityGameplay"));
			TrackActor(Start);
			Stats.SpawnActors = 1;
		}
	}
	Stats.SpawnMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	UE_LOG(LogTemp, Display, TEXT("CITYGAMEPLAY stage Spawn: player_starts=%d (existing kept=%d) %.1f ms"),
		Stats.SpawnActors, bHasPlayerStart ? 1 : 0, Stats.SpawnMs);
}

namespace
{
	FAutoConsoleCommandWithWorld GameplayCommand(
		TEXT("MA.City.Gameplay"),
		TEXT("P291: place the gameplay pieces (doors, windows, climbs, furniture, vehicle loot, spawn) of the runtime city spawned in this world."),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
		{
			if (UMACityGameplaySubsystem* Gameplay = UMACityGameplaySubsystem::Get(World))
			{
				if (!Gameplay->SpawnGameplayForRuntimeCity())
				{
					UE_LOG(LogTemp, Warning, TEXT("CITYGAMEPLAY MA.City.Gameplay: no runtime city in this world"));
				}
			}
		}));

	FAutoConsoleCommandWithWorld GameplayClearCommand(
		TEXT("MA.City.GameplayClear"),
		TEXT("P291: destroy the gameplay pieces placed by MA.City.Gameplay."),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
		{
			if (UMACityGameplaySubsystem* Gameplay = UMACityGameplaySubsystem::Get(World))
			{
				Gameplay->ClearGameplay();
				UE_LOG(LogTemp, Display, TEXT("CITYGAMEPLAY cleared"));
			}
		}));
}

UMACityGameplayCheckCommandlet::UMACityGameplayCheckCommandlet(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	LogToConsole = true;
	UseCommandletResultAsExitCode = true;
}

int32 UMACityGameplayCheckCommandlet::Main(const FString& Params)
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

	IConsoleVariable* NavVar = IConsoleManager::Get().FindConsoleVariable(TEXT("MA.City.RuntimeNav"));
	const bool bSetNavOff = NavVar != nullptr;
	if (bSetNavOff)
	{
		NavVar->Set(0);
	}

	FMACityLayout Layout;
	if (!Layout.LoadFromJson(InPath))
	{
		UE_LOG(LogTemp, Error, TEXT("CITYGAMEPLAY FAIL cannot load %s"), *InPath);
		if (bSetNavOff)
		{
			NavVar->Set(1);
		}
		return 1;
	}
	UE_LOG(LogTemp, Display, TEXT("CITYGAMEPLAY layout %s (%s)"), *Layout.Summary(), *InPath);

	if (!GEngine)
	{
		UE_LOG(LogTemp, Error, TEXT("CITYGAMEPLAY FAIL no engine"));
		return 1;
	}
	FWorldContext& WorldContext = GEngine->CreateNewWorldContext(EWorldType::Game);
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("MACityGameplayCheckWorld"));
	if (!World)
	{
		UE_LOG(LogTemp, Error, TEXT("CITYGAMEPLAY FAIL could not create a transient world"));
		return 1;
	}
	WorldContext.SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();

	int32 Result = 1;
	UMACityRuntimeSubsystem* Runtime = UMACityRuntimeSubsystem::Get(World);
	UMACityGameplaySubsystem* Gameplay = UMACityGameplaySubsystem::Get(World);
	if (!Runtime || !Gameplay)
	{
		UE_LOG(LogTemp, Error, TEXT("CITYGAMEPLAY FAIL no runtime/gameplay subsystem"));
	}
	else if (Runtime->SpawnFromLayout(Layout) && Gameplay->SpawnGameplayForRuntimeCity())
	{
		Gameplay->StreamAllNow();
		const FMACityGameplayStats& S = Gameplay->GetStats();
		UE_LOG(LogTemp, Display,
			TEXT("CITYGAMEPLAY OK buildings=%d door_slots=%d door_leaves=%d windows=%d fe_climbs=%d fe_hull_boxes=%d stair_routes=%d furniture=%d placed=%d searchable=%d/%d vehicles=%d vehicle_loot_spots=%d cover=%d/%d spawn=%d total=%.1f ms"),
			S.Buildings, S.DoorSlots, S.DoorLeaves, S.Windows, S.FireEscapeClimbs, S.FireEscapeHullBoxes,
			S.StairRoutes, S.FurnitureItems, S.FurniturePlaced, S.FurnitureSearchablePlaced, S.FurnitureSearchable,
			S.Vehicles, S.VehicleLootSpots, S.CoverPlaced, S.CoverItems, S.SpawnActors, S.TotalMs);
		Result = 0;
	}

	World->DestroyWorld(false);
	GEngine->DestroyWorldContext(World);
	if (bSetNavOff)
	{
		NavVar->Set(1);
	}
	return Result;
}
