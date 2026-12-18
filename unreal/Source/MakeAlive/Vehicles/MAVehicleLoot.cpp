#include "Vehicles/MAVehicleLoot.h"

#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Net/UnrealNetwork.h"
#include "Perception/AISense_Hearing.h"
#include "Zombies/AI/MAAcousticSubsystem.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAVehicleLoot, Log, All);

namespace
{
	// The front of a vehicle mesh is its +length axis in its own frame (/Game/Vehicles length runs along +Y,
	// the cover wrecks along the axis place_world_physics.py found long) unless the in-game check shows
	// bonnet and boot swapped, in which case this one sign flips both spots and the passenger side.
	constexpr float FrontSign = 1.f;

	struct FVehicleProfile
	{
		const TCHAR* Token; // found in the mesh name, lower case; most specific first
		EMAVehicleLootKind Kind;
		EMAVehicleLootSpot RearSpot;
		float CabinFraction; // where along the length the glovebox sits, from the centre toward the front
	};

	const FVehicleProfile Profiles[] = {
		{TEXT("military_truck"), EMAVehicleLootKind::Military, EMAVehicleLootSpot::Cargo, 0.17f}, // cab behind the long hood
		{TEXT("firetruck"), EMAVehicleLootKind::Emergency, EMAVehicleLootSpot::Cargo, 0.38f},
		{TEXT("ambulance"), EMAVehicleLootKind::Emergency, EMAVehicleLootSpot::Cargo, 0.35f},
		{TEXT("police"), EMAVehicleLootKind::Emergency, EMAVehicleLootSpot::Trunk, 0.24f},
		{TEXT("pickup"), EMAVehicleLootKind::Work, EMAVehicleLootSpot::Cargo, 0.28f},
		{TEXT("van"), EMAVehicleLootKind::Work, EMAVehicleLootSpot::Cargo, 0.35f},
		{TEXT("bus"), EMAVehicleLootKind::Work, EMAVehicleLootSpot::Cargo, 0.42f},
		{TEXT("suv4x4"), EMAVehicleLootKind::Civilian, EMAVehicleLootSpot::Trunk, 0.26f},
		{TEXT("taxi"), EMAVehicleLootKind::Civilian, EMAVehicleLootSpot::Trunk, 0.24f},
		{TEXT("sedan"), EMAVehicleLootKind::Civilian, EMAVehicleLootSpot::Trunk, 0.24f},
	};
	const FVehicleProfile DefaultProfile{TEXT(""), EMAVehicleLootKind::Civilian, EMAVehicleLootSpot::Trunk, 0.25f};

	const FVehicleProfile* FindProfile(const FString& MeshName)
	{
		const FString Lower = MeshName.ToLower();
		for (const FVehicleProfile& Profile : Profiles)
		{
			if (Lower.Contains(Profile.Token))
			{
				return &Profile;
			}
		}
		return nullptr;
	}

	FString VehicleMeshName(AActor* Vehicle)
	{
		UStaticMeshComponent* MeshComp = Vehicle ? Vehicle->FindComponentByClass<UStaticMeshComponent>() : nullptr;
		return MeshComp && MeshComp->GetStaticMesh() ? MeshComp->GetStaticMesh()->GetName() : FString();
	}

	bool IsVehicleActor(AActor* Vehicle, const FString& MeshName)
	{
		return FindProfile(MeshName) != nullptr || Vehicle->ActorHasTag(TEXT("MAVehicle"))
			|| Vehicle->ActorHasTag(TEXT("Vehicle")) || Vehicle->ActorHasTag(TEXT("MAVehicles"));
	}

	bool IsToken(const FVehicleProfile& Profile, const TCHAR* Token)
	{
		return FString(Profile.Token) == Token;
	}

	/** A spot's place in the vehicle's own frame (cm): at its surface, a hand's breadth outside it. */
	FVector SpotLocalPosition(const FVehicleProfile& Profile, EMAVehicleLootSpot Spot, const FBoxSphereBounds& Bounds, bool bLengthIsY)
	{
		const FVector FrontDir = (bLengthIsY ? FVector(0.f, 1.f, 0.f) : FVector(1.f, 0.f, 0.f)) * FrontSign;
		const FVector SideDir = (bLengthIsY ? FVector(1.f, 0.f, 0.f) : FVector(0.f, 1.f, 0.f)) * FrontSign; // the passenger side
		const float Length = (bLengthIsY ? Bounds.BoxExtent.Y : Bounds.BoxExtent.X) * 2.f;
		const float Width = (bLengthIsY ? Bounds.BoxExtent.X : Bounds.BoxExtent.Y) * 2.f;
		const float Height = Bounds.BoxExtent.Z * 2.f;
		const float BaseZ = Bounds.Origin.Z - Bounds.BoxExtent.Z;
		const auto At = [&Bounds, FrontDir, SideDir, BaseZ, Height](float AlongFront, float AlongSide, float HeightFraction)
		{
			FVector Place = Bounds.Origin + FrontDir * AlongFront + SideDir * AlongSide;
			Place.Z = BaseZ + Height * HeightFraction;
			return Place;
		};

		switch (Spot)
		{
		case EMAVehicleLootSpot::Glovebox:
			return At(Length * Profile.CabinFraction, Width * 0.5f + 10.f, 0.62f);
		case EMAVehicleLootSpot::Trunk:
			return At(-(Length * 0.5f + 10.f), 0.f, 0.55f);
		case EMAVehicleLootSpot::Cargo:
			if (IsToken(Profile, TEXT("pickup")))
			{
				return At(-Length * 0.28f, 0.f, 0.55f); // the bed, between its walls
			}
			if (IsToken(Profile, TEXT("bus")))
			{
				return At(-Length * 0.18f, Width * 0.5f + 10.f, 0.35f); // the rear side door
			}
			return At(-(Length * 0.5f + 10.f), 0.f, 0.5f); // the rear doors of a van or truck
		}
		return Bounds.Origin;
	}

	/** A spot box's half extents (cm) in the vehicle's frame: wide across the car at the boot, tall at rear doors. */
	FVector SpotBoxHalfExtents(const FVehicleProfile& Profile, EMAVehicleLootSpot Spot, bool bLengthIsY)
	{
		if (Spot == EMAVehicleLootSpot::Glovebox)
		{
			return bLengthIsY ? FVector(25.f, 35.f, 25.f) : FVector(35.f, 25.f, 25.f);
		}
		if (Spot == EMAVehicleLootSpot::Trunk)
		{
			return bLengthIsY ? FVector(45.f, 25.f, 30.f) : FVector(25.f, 45.f, 30.f);
		}
		if (IsToken(Profile, TEXT("pickup")))
		{
			return bLengthIsY ? FVector(45.f, 70.f, 30.f) : FVector(70.f, 45.f, 30.f);
		}
		if (IsToken(Profile, TEXT("bus")))
		{
			return bLengthIsY ? FVector(25.f, 35.f, 50.f) : FVector(35.f, 25.f, 50.f);
		}
		return bLengthIsY ? FVector(50.f, 25.f, 60.f) : FVector(25.f, 50.f, 60.f);
	}

	struct FVehicleCandidate
	{
		AActor* Actor = nullptr;
		FString MeshName;
		FVector Location = FVector::ZeroVector;
	};

	FAutoConsoleCommandWithWorld AttachAll(TEXT("MA.VehicleLoot"),
		TEXT("Attaches glovebox and trunk/cargo loot spots to every placed vehicle in this world (server; BeginPlay does it too)."),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
		{
			const int32 Attached = UMAVehicleLootSubsystem::AttachLootToAllVehicles(World);
			UE_LOG(LogMAVehicleLoot, Display, TEXT("VEHICLELOOT attached spots to %d vehicles"), Attached);
		}));

	FAutoConsoleCommandWithWorld Check(TEXT("MA.VehicleLootCheck"), TEXT("Lists every vehicle and the loot spots it got (or still needs)."),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
		{
			int32 Vehicles = 0, Spotted = 0;
			for (TActorIterator<AActor> It(World); It; ++It)
			{
				AActor* Vehicle = *It;
				if (!Vehicle || Cast<ALootContainer>(Vehicle))
				{
					continue;
				}
				const FString MeshName = VehicleMeshName(Vehicle);
				if (MeshName.IsEmpty() || !IsVehicleActor(Vehicle, MeshName))
				{
					continue;
				}
				++Vehicles;
				TArray<FString> Names;
				TArray<AActor*> Attached;
				Vehicle->GetAttachedActors(Attached);
				for (AActor* Child : Attached)
				{
					if (const AMAVehicleLootContainer* SpotActor = Cast<AMAVehicleLootContainer>(Child))
					{
						Names.Add(SpotActor->GetSpot() == EMAVehicleLootSpot::Glovebox ? TEXT("Glovebox")
							: SpotActor->GetSpot() == EMAVehicleLootSpot::Trunk ? TEXT("Trunk") : TEXT("Cargo"));
					}
				}
				Spotted += Names.Num() > 0 ? 1 : 0;
				UE_LOG(LogMAVehicleLoot, Display, TEXT("SHOT VEHICLELOOT %s mesh=%s table=%s spots=%d (%s)"),
					*Vehicle->GetActorNameOrLabel(), *MeshName,
					*UMAVehicleLootSubsystem::TableIdForKind(UMAVehicleLootSubsystem::KindForMeshName(MeshName)).ToString(),
					Names.Num(), *FString::Join(Names, TEXT(",")));
			}
			UE_LOG(LogMAVehicleLoot, Display, TEXT("SHOT VEHICLELOOT CHECK: %d of %d vehicles have spots"), Spotted, Vehicles);
		}));
}

// ---------------------------------------------------------------------------------------------------------------------
// AMAVehicleLootContainer

AMAVehicleLootContainer::AMAVehicleLootContainer()
{
	SpotBox = CreateDefaultSubobject<UBoxComponent>(TEXT("SpotBox"));
	SpotBox->SetupAttachment(GetRootComponent());
	SpotBox->SetMobility(EComponentMobility::Movable);
	SpotBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly); // found by Reached in overlap, felt by nobody
	SpotBox->SetCollisionObjectType(ECC_WorldDynamic);
	SpotBox->SetCollisionResponseToAllChannels(ECR_Overlap);
	SpotBox->SetGenerateOverlapEvents(true);
	SpotBox->SetCanEverAffectNavigation(false);
	SpotBox->SetBoxExtent(SpotBoxHalfExtents);
	// P325: a spot keeps the instant search (nothing to lay items out in): the loot goes straight to the pack
	bShowItems = false;

	// no drawn mesh: the vehicle itself is the furniture, and nothing swaps when a spot is searched
	GetStaticMeshComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	GetStaticMeshComponent()->SetVisibility(false);
	bAllowSearchWithoutLootedMesh = true;
	bReachableThroughShell = true;
	Tags.AddUnique(TEXT("MAVehicleLoot"));
}

void AMAVehicleLootContainer::BeginPlay()
{
	Super::BeginPlay();
	OnLootSearched.AddUObject(this, &AMAVehicleLootContainer::OnSearched);
}

void AMAVehicleLootContainer::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	OnLootSearched.RemoveAll(this);
	Super::EndPlay(EndPlayReason);
}

void AMAVehicleLootContainer::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMAVehicleLootContainer, Spot);
	DOREPLIFETIME(AMAVehicleLootContainer, VehicleKind);
	DOREPLIFETIME(AMAVehicleLootContainer, SearchNoiseRangeMeters);
	DOREPLIFETIME(AMAVehicleLootContainer, SpotBoxHalfExtents);
}

FBox AMAVehicleLootContainer::GetReachBox() const
{
	return SpotBox ? SpotBox->Bounds.GetBox() : Super::GetReachBox();
}

void AMAVehicleLootContainer::Configure(EMAVehicleLootSpot InSpot, EMAVehicleLootKind InKind, const FVector& BoxHalfExtentsCm)
{
	Spot = InSpot;
	VehicleKind = InKind;
	SpotBoxHalfExtents = BoxHalfExtentsCm;
	LootTableId = UMAVehicleLootSubsystem::TableIdForKind(InKind);
	LootTable.Reset();
	bAllowSearchWithoutLootedMesh = true;
	bReachableThroughShell = true;
	Tags.AddUnique(TEXT("MAVehicleLoot"));
	if (SpotBox)
	{
		SpotBox->SetBoxExtent(SpotBoxHalfExtents);
	}
}

float AMAVehicleLootContainer::DefaultNoiseRangeMeters(EMAVehicleLootSpot Spot)
{
	return Spot == EMAVehicleLootSpot::Glovebox ? 8.f : 35.f; // a creak, or the DoorBarge calibration
}

const TCHAR* AMAVehicleLootContainer::SpotName(EMAVehicleLootSpot Spot)
{
	switch (Spot)
	{
	case EMAVehicleLootSpot::Glovebox:
		return TEXT("Glovebox");
	case EMAVehicleLootSpot::Trunk:
		return TEXT("Trunk");
	default:
		return TEXT("Cargo");
	}
}

void AMAVehicleLootContainer::OnRep_VehicleLoot()
{
	if (SpotBox)
	{
		SpotBox->SetBoxExtent(SpotBoxHalfExtents);
	}
}

void AMAVehicleLootContainer::OnSearched(ALootContainer* Container, AActor* Interactor)
{
	EmitSearchNoise(Interactor);
}

void AMAVehicleLootContainer::EmitSearchNoise(AActor* Interactor) const
{
	const float RangeMeters = SearchNoiseRangeMeters > 0.f ? SearchNoiseRangeMeters : DefaultNoiseRangeMeters(Spot);
	UWorld* World = GetWorld();
	if (!HasAuthority() || RangeMeters <= 0.f || !World)
	{
		return;
	}
	const FVector Origin = GetActorLocation();
	UAISense_Hearing::ReportNoiseEvent(World, Origin, 1.f, Interactor, RangeMeters * 100.f, TEXT("MAVehicleLoot"));

	// voiced like a door (MADoorActor::Noise): a barge at 35 m is DoorBarge on the bus, anything quieter is Custom at its own range
	const UMAAcousticSubsystem* Bus = World->GetSubsystem<UMAAcousticSubsystem>();
	if (RangeMeters >= 30.f)
	{
		UMAAcousticSubsystem::Emit(this, EMAAcousticKind::DoorBarge, Origin, Interactor, Bus && Bus->IsIndoor(Origin), 1.f, RangeMeters);
	}
	else
	{
		UMAAcousticSubsystem::Emit(this, EMAAcousticKind::Custom, Origin, Interactor, Bus && Bus->IsIndoor(Origin),
			FMath::Clamp(RangeMeters / 35.f, 0.15f, 1.f), RangeMeters);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// UMAVehicleLootSubsystem

bool UMAVehicleLootSubsystem::DoesSupportWorldType(const EWorldType::Type Type) const
{
	return Type == EWorldType::Game || Type == EWorldType::PIE; // never the menu or the editing world
}

void UMAVehicleLootSubsystem::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	if (World.GetNetMode() == NM_Client)
	{
		return; // the server attaches the spots and they replicate with the vehicle
	}
	const int32 Attached = AttachLootToAllVehicles(&World);
	if (Attached > 0)
	{
		UE_LOG(LogMAVehicleLoot, Display, TEXT("VEHICLELOOT spots attached to %d vehicles"), Attached);
	}
}

int32 UMAVehicleLootSubsystem::AttachLootToAllVehicles(UWorld* World)
{
	if (!World || World->GetNetMode() == NM_Client)
	{
		return 0;
	}
	TArray<FVehicleCandidate> Candidates;
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		AActor* Vehicle = *It;
		if (!Vehicle || Cast<ALootContainer>(Vehicle) || Vehicle->ActorHasTag(TEXT("MAVehicleLootAttached")))
		{
			continue;
		}
		const FString MeshName = VehicleMeshName(Vehicle);
		if (!MeshName.IsEmpty() && IsVehicleActor(Vehicle, MeshName))
		{
			Candidates.Add(FVehicleCandidate{Vehicle, MeshName, Vehicle->GetActorLocation()});
		}
	}
	// fixed spawn order, so the same vehicles get the same UniqueIDs (and search seeds) every run
	Candidates.Sort([](const FVehicleCandidate& A, const FVehicleCandidate& B)
	{
		if (A.MeshName != B.MeshName)
		{
			return A.MeshName < B.MeshName;
		}
		if (!FMath::IsNearlyEqual(A.Location.X, B.Location.X))
		{
			return A.Location.X < B.Location.X;
		}
		if (!FMath::IsNearlyEqual(A.Location.Y, B.Location.Y))
		{
			return A.Location.Y < B.Location.Y;
		}
		if (!FMath::IsNearlyEqual(A.Location.Z, B.Location.Z))
		{
			return A.Location.Z < B.Location.Z;
		}
		return A.Actor->GetName() < B.Actor->GetName();
	});

	int32 Attached = 0;
	for (const FVehicleCandidate& Candidate : Candidates)
	{
		Attached += AttachLootToVehicle(Candidate.Actor) ? 1 : 0;
	}
	return Attached;
}

bool UMAVehicleLootSubsystem::AttachLootToVehicle(AActor* Vehicle)
{
	if (!Vehicle || Cast<ALootContainer>(Vehicle) || Vehicle->ActorHasTag(TEXT("MAVehicleLootAttached")))
	{
		return false;
	}
	UWorld* World = Vehicle->GetWorld();
	if (!World || World->GetNetMode() == NM_Client || !Vehicle->HasAuthority())
	{
		return false;
	}
	UStaticMeshComponent* MeshComp = Vehicle->FindComponentByClass<UStaticMeshComponent>();
	if (!MeshComp || !MeshComp->GetStaticMesh())
	{
		return false;
	}
	const FString MeshName = MeshComp->GetStaticMesh()->GetName();
	if (!IsVehicleActor(Vehicle, MeshName))
	{
		return false;
	}
	const FVehicleProfile* Found = FindProfile(MeshName);
	const FVehicleProfile& Profile = Found ? *Found : DefaultProfile;

	const FBoxSphereBounds Bounds = MeshComp->GetStaticMesh()->GetBounds();
	if (Bounds.BoxExtent.X <= 0.f || Bounds.BoxExtent.Y <= 0.f || Bounds.BoxExtent.Z <= 0.f)
	{
		return false;
	}
	const bool bLengthIsY = Bounds.BoxExtent.Y >= Bounds.BoxExtent.X;
	const FTransform VehicleTransform = Vehicle->GetActorTransform();
	const EMAVehicleLootSpot Spots[] = {EMAVehicleLootSpot::Glovebox, Profile.RearSpot};

	int32 Spawned = 0;
	for (EMAVehicleLootSpot SpotKind : Spots)
	{
		const FVector WorldPlace = VehicleTransform.TransformPosition(SpotLocalPosition(Profile, SpotKind, Bounds, bLengthIsY));
		FActorSpawnParameters Params;
		Params.Owner = Vehicle;
		Params.Name = FName(*FString::Printf(TEXT("%s_%s"), *Vehicle->GetName(), AMAVehicleLootContainer::SpotName(SpotKind)));
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AMAVehicleLootContainer* SpotActor = World->SpawnActor<AMAVehicleLootContainer>(WorldPlace, Vehicle->GetActorRotation(), Params);
		if (!SpotActor)
		{
			continue;
		}
		SpotActor->Configure(SpotKind, Profile.Kind, SpotBoxHalfExtents(Profile, SpotKind, bLengthIsY));
		SpotActor->AttachToActor(Vehicle, FAttachmentTransformRules::KeepWorldTransform); // a driven vehicle carries its spots
		++Spawned;
	}
	if (Spawned == 0)
	{
		return false;
	}
	Vehicle->Tags.AddUnique(TEXT("MAVehicleLootAttached"));
	UE_LOG(LogMAVehicleLoot, Display, TEXT("VEHICLELOOT %s (%s, %s) got %d spots"), *Vehicle->GetName(), *MeshName,
		*TableIdForKind(Profile.Kind).ToString(), Spawned);
	return true;
}

EMAVehicleLootKind UMAVehicleLootSubsystem::KindForMeshName(const FString& MeshName)
{
	const FVehicleProfile* Profile = FindProfile(MeshName);
	return Profile ? Profile->Kind : EMAVehicleLootKind::Civilian;
}

FName UMAVehicleLootSubsystem::TableIdForKind(EMAVehicleLootKind Kind)
{
	switch (Kind)
	{
	case EMAVehicleLootKind::Work:
		return FName(TEXT("vehicle_work"));
	case EMAVehicleLootKind::Emergency:
		return FName(TEXT("vehicle_emergency"));
	case EMAVehicleLootKind::Military:
		return FName(TEXT("vehicle_military"));
	default:
		return FName(TEXT("vehicle_civilian"));
	}
}
