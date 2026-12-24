#include "Vehicles/MADrivableVehicle.h"

#include "AnimationRuntime.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Containers/Ticker.h"
#include "Camera/CameraComponent.h"
#include "ChaosWheeledVehicleMovementComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/OverlapResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "Game/MAWorldKind.h"
#include "Game/MAGameState.h"
#include "Survivor/Companions/MASurvivorAIController.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Character/MASurvivorPlayerController.h"
#include "PhysicsEngine/BodySetup.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Vehicles/MAVehicleLoot.h"
#include "Vehicles/MAVehicleWeathering.h"
#include "TimerManager.h"
#include "Zombies/AI/MAAcousticSubsystem.h"
#include "Zombies/Body/MAZombieCharacter.h"

DEFINE_LOG_CATEGORY_STATIC(LogMADrive, Log, All);

static TAutoConsoleVariable<int32> CVarDrivable(TEXT("MA.Vehicles.Drivable"), 1,
	TEXT("P273: 1 (default) swaps placed intact cars that have a drivable version into drivable ones (the city's as players come near) and parks a few on the old street; 0 leaves every car static."));

namespace
{
	const TCHAR* AssetRoot = TEXT("/Game/Authored/Vehicles");
	const TCHAR* WheelPositions[] = {TEXT("fl"), TEXT("fr"), TEXT("ml"), TEXT("mr"), TEXT("rl"), TEXT("rr")};
	const FName DrivingTag(TEXT("MADriving"));

	/** The handling table. Heavy ordinary vehicles: real masses, modest torque, five or six gears, long stops. */
	TArray<FMADrivableProfile> MakeProfiles()
	{
		TArray<FMADrivableProfile> Out;
		auto Add = [&Out](FName Model, bool bHeavy, float Mass, float Torque, float MaxRPM, float Final, TArray<float> Gears,
			float Steer, float Brake, float Spring, float Preload, float Drag, bool bAWD, float Tank, float Per100, float Chase, float Seat)
		{
			FMADrivableProfile P;
			P.Model = Model;
			P.bHeavy = bHeavy;
			P.MassKg = Mass;
			P.MaxTorqueNm = Torque;
			P.MaxRPM = MaxRPM;
			P.IdleRPM = bHeavy ? 650.f : 800.f;
			P.FinalRatio = Final;
			P.Gears = MoveTemp(Gears);
			P.MaxSteerDeg = Steer;
			P.BrakeTorqueNm = Brake;
			P.HandbrakeTorqueNm = Brake * 1.8f;
			P.SpringRate = Spring;
			P.SpringPreload = Preload;
			P.SuspensionTravelCm = bHeavy ? 14.f : 10.f;
			P.DragCoefficient = Drag;
			P.bAllWheelDrive = bAWD;
			P.TankLitres = Tank;
			P.LitresPer100Km = Per100;
			P.ChaseDistanceCm = Chase;
			P.SeatHeightCm = Seat;
			Out.Add(P);
		};
		//   model                heavy  kg      Nm     rpm    final gears                                   steer brake  spring preload drag  AWD    tank L/100 chase seat
		Add(TEXT("sedan"),          false, 1450.f, 190.f, 5600.f, 3.55f, {3.40f, 2.05f, 1.40f, 1.00f, 0.80f},  34.f, 1700.f, 250.f, 50.f,  0.36f, false, 55.f, 11.f, 650.f, 95.f);
		Add(TEXT("taxi"),           false, 1500.f, 200.f, 5600.f, 3.55f, {3.40f, 2.05f, 1.40f, 1.00f, 0.80f},  34.f, 1700.f, 260.f, 55.f,  0.37f, false, 60.f, 12.f, 650.f, 95.f);
		Add(TEXT("police"),         false, 1600.f, 260.f, 6000.f, 3.27f, {3.10f, 1.90f, 1.35f, 1.00f, 0.78f},  34.f, 1900.f, 290.f, 60.f,  0.37f, false, 70.f, 14.f, 650.f, 95.f);
		Add(TEXT("van"),            false, 2100.f, 250.f, 5000.f, 3.90f, {3.60f, 2.15f, 1.45f, 1.00f, 0.82f},  33.f, 2100.f, 380.f, 90.f,  0.42f, false, 75.f, 14.f, 760.f, 115.f);
		Add(TEXT("ambulance"),      false, 2700.f, 300.f, 4800.f, 4.10f, {3.60f, 2.15f, 1.45f, 1.00f, 0.82f},  32.f, 2500.f, 480.f, 120.f, 0.45f, false, 90.f, 17.f, 820.f, 120.f);
		Add(TEXT("suv4x4"),         false, 2000.f, 300.f, 5200.f, 3.73f, {3.50f, 2.10f, 1.42f, 1.00f, 0.80f},  33.f, 2000.f, 360.f, 85.f,  0.44f, true,  80.f, 15.f, 700.f, 110.f);
		Add(TEXT("pickup"),         false, 1950.f, 320.f, 5000.f, 3.73f, {3.50f, 2.10f, 1.42f, 1.00f, 0.80f},  33.f, 2000.f, 360.f, 85.f,  0.43f, false, 80.f, 15.f, 720.f, 110.f);
		Add(TEXT("firetruck"),      true, 14000.f, 1400.f, 2600.f, 5.60f, {6.20f, 3.70f, 2.30f, 1.50f, 1.00f, 0.80f}, 30.f, 9000.f, 2400.f, 600.f, 0.60f, false, 300.f, 45.f, 1200.f, 160.f);
		Add(TEXT("bus"),            true, 12000.f, 1200.f, 2600.f, 5.30f, {5.80f, 3.40f, 2.10f, 1.40f, 1.00f, 0.80f}, 32.f, 8000.f, 2100.f, 550.f, 0.65f, false, 250.f, 40.f, 1350.f, 140.f);
		Add(TEXT("military_truck"), true,  9000.f, 1100.f, 2800.f, 5.90f, {6.40f, 3.80f, 2.40f, 1.50f, 1.00f, 0.80f}, 32.f, 7000.f, 1800.f, 450.f, 0.70f, true,  300.f, 40.f, 1100.f, 150.f);
		return Out;
	}

	const TArray<FMADrivableProfile>& Profiles()
	{
		static const TArray<FMADrivableProfile> Table = MakeProfiles();
		return Table;
	}

	FString SkeletalPath(FName Model)
	{
		const FString M = Model.ToString();
		return FString::Printf(TEXT("%s/%s/SK_%s.SK_%s"), AssetRoot, *M, *M, *M);
	}

	FString WheelPath(FName Model, const TCHAR* Pos)
	{
		const FString M = Model.ToString();
		return FString::Printf(TEXT("%s/%s/SM_%s_wheel_%s.SM_%s_wheel_%s"), AssetRoot, *M, *M, Pos, *M, Pos);
	}

	/** Chaos drives along its physics body's axes, and that body stands as the root bone does. A car imported with a turned
	 *  root has its wheel rays pointing sideways: it sinks onto its belly and cannot drive. import_drivable.py stands the root
 *  up; this is the safety check behind it (an asset imported some other way). */
	bool HasUprightRoot(FName Model)
	{
		const USkeletalMesh* Body = LoadObject<USkeletalMesh>(nullptr, *SkeletalPath(Model));
		return Body && Body->GetRefSkeleton().GetNum() > 0 && Body->GetRefSkeleton().GetRefBonePose()[0].GetRotation().IsIdentity(0.01);
	}

	/** The P202 set-dressing car whose frame the loot spots use (/Game/Vehicles/<model>_intact). */
	UStaticMesh* StaticCar(FName Model)
	{
		const FString M = Model.ToString() + TEXT("_intact");
		return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Vehicles/%s.%s"), *M, *M));
	}

	/** The P202 static cars look along their -Y (glTF's import keeps Blender's -Y), the drivable ones along +X. */
	const FRotator StaticInDrivable(0.f, 90.f, 0.f);

	bool IsAliveSurvivor(const ASurvivorCharacter* Survivor)
	{
		if (!Survivor || !Survivor->GetWorld())
		{
			return false;
		}
		const AMAGameState* GS = Survivor->GetWorld()->GetGameState<AMAGameState>();
		return !(GS && GS->IsSurvivorDead(Survivor));
	}

	/** Barkhead's parked drivable cars: the Central Spine's kerbs ahead of the spawn (street metres x, z; facing -Z or +Z). */
	struct FParkSpot { const TCHAR* Model; float X; float Z; float FacingZ; };
	const FParkSpot StreetSpots[] = {
		{TEXT("sedan"), 3.2f, -10.f, -1.f},
		{TEXT("pickup"), -3.2f, -16.f, 1.f},
		{TEXT("van"), -3.2f, -27.f, 1.f},   // across the road: the sedan's lane stays clear to the roadblock (z -44)
	};
}

// ------------------------------------------------------------------------------------------------------------------ wheels

static void SetupWheel(UChaosVehicleWheel* W, bool bFront, bool bHeavy)
{
	W->AxleType = bFront ? EAxleType::Front : EAxleType::Rear;
	W->WheelRadius = bHeavy ? 50.f : 34.f;
	W->WheelWidth = bHeavy ? 36.f : 23.f;
	W->WheelMass = bHeavy ? 80.f : 22.f;
	W->FrictionForceMultiplier = 2.6f;
	W->CorneringStiffness = bHeavy ? 1400.f : 1000.f;
	W->SideSlipModifier = 1.f;
	W->SlipThreshold = 20.f;
	W->SkidThreshold = 20.f;
	W->bAffectedBySteering = bFront;
	W->MaxSteerAngle = bFront ? (bHeavy ? 30.f : 34.f) : 0.f;
	W->bAffectedByBrake = true;
	W->bAffectedByHandbrake = !bFront;
	W->bABSEnabled = false;            // an old car: lock the wheels and slide
	W->bTractionControlEnabled = false;
	W->MaxBrakeTorque = bHeavy ? 8000.f : 1700.f;
	W->MaxHandBrakeTorque = bFront ? 0.f : (bHeavy ? 14000.f : 3000.f);
	W->SuspensionMaxRaise = bHeavy ? 14.f : 10.f;
	W->SuspensionMaxDrop = bHeavy ? 14.f : 10.f;
	W->SuspensionDampingRatio = 0.55f;
	W->WheelLoadRatio = 0.5f;
	W->SpringRate = bHeavy ? 2000.f : 250.f;
	W->SpringPreload = bHeavy ? 500.f : 50.f;
	W->SuspensionSmoothing = 0;
	W->RollbarScaling = 0.2f;
}

UMAWheelCarFront::UMAWheelCarFront() { SetupWheel(this, true, false); }
UMAWheelCarRear::UMAWheelCarRear() { SetupWheel(this, false, false); }
UMAWheelHeavyFront::UMAWheelHeavyFront() { SetupWheel(this, true, true); }
UMAWheelHeavyRear::UMAWheelHeavyRear() { SetupWheel(this, false, true); }

/** The Chaos setup from the profile: wheels on the wheel bones, engine, gearbox, steering, mass. Run again at BeginPlay, right
 *  before the vehicle's physics is rebuilt, so the sim never starts from a half-set component (an empty torque curve turns the
 *  mechanical sim off for good). */
static void ConfigureMove(UChaosWheeledVehicleMovementComponent* Move, const FMADrivableProfile& Profile, USkeletalMesh* Body)
{
	const FReferenceSkeleton& Ref = Body->GetRefSkeleton();
	Move->WheelSetups.Reset();
	for (const TCHAR* Pos : WheelPositions)
	{
		const FName Bone(*FString::Printf(TEXT("wheel_%s"), Pos));
		if (Ref.FindBoneIndex(Bone) == INDEX_NONE)
		{
			continue;
		}
		const bool bFront = Pos[0] == TEXT('f');
		FChaosWheelSetup Setup;
		Setup.BoneName = Bone;
		Setup.WheelClass = Profile.bHeavy ? (bFront ? UMAWheelHeavyFront::StaticClass() : UMAWheelHeavyRear::StaticClass())
			: (bFront ? UMAWheelCarFront::StaticClass() : UMAWheelCarRear::StaticClass());
		Move->WheelSetups.Add(Setup);
	}
	// P352: people are not ramps; a wheel that traces a capsule climbs onto it and leaves the car hung there
	Move->WheelTraceCollisionResponses.Pawn = ECR_Ignore;

	// a vehicle built before the torque curve was set turned this off for good (Chaos only ever clears it)
	Move->bMechanicalSimEnabled = true;

	// engine: a torque curve in Nm over rpm (Chaos normalises it and scales by MaxTorque)
	FVehicleEngineConfig& E = Move->EngineSetup;
	E.MaxTorque = Profile.MaxTorqueNm;
	E.MaxRPM = Profile.MaxRPM;
	E.EngineIdleRPM = Profile.IdleRPM;
	E.EngineBrakeEffect = 0.25f;
	E.EngineRevUpMOI = Profile.bHeavy ? 12.f : 5.f;
	E.EngineRevDownRate = Profile.bHeavy ? 400.f : 700.f;
	FRichCurve* Curve = E.TorqueCurve.GetRichCurve();
	Curve->Reset();
	Curve->AddKey(0.f, 0.55f * Profile.MaxTorqueNm);
	Curve->AddKey(Profile.IdleRPM, 0.70f * Profile.MaxTorqueNm);
	Curve->AddKey(0.55f * Profile.MaxRPM, Profile.MaxTorqueNm);
	Curve->AddKey(0.85f * Profile.MaxRPM, 0.88f * Profile.MaxTorqueNm);
	Curve->AddKey(Profile.MaxRPM, 0.65f * Profile.MaxTorqueNm);

	FVehicleTransmissionConfig& T = Move->TransmissionSetup;
	T.bUseAutomaticGears = true;
	T.bUseAutoReverse = true;
	T.FinalRatio = Profile.FinalRatio;
	T.ForwardGearRatios = Profile.Gears;
	T.ReverseGearRatios = {Profile.Gears[0] * 0.95f};
	T.ChangeUpRPM = 0.80f * Profile.MaxRPM;
	T.ChangeDownRPM = 0.38f * Profile.MaxRPM;
	T.GearChangeTime = Profile.bHeavy ? 0.7f : 0.45f;
	T.TransmissionEfficiency = 0.88f;

	Move->DifferentialSetup.DifferentialType = Profile.bAllWheelDrive ? EVehicleDifferential::AllWheelDrive : EVehicleDifferential::RearWheelDrive;
	Move->DifferentialSetup.FrontRearSplit = 0.45f;

	Move->SteeringSetup.SteeringType = ESteeringType::AngleRatio;
	Move->SteeringSetup.AngleRatio = 0.7f;
	FRichCurve* SteerCurve = Move->SteeringSetup.SteeringCurve.GetRichCurve();
	SteerCurve->Reset();
	SteerCurve->AddKey(0.f, 1.f);       // full lock parked
	SteerCurve->AddKey(25.f, 0.75f);    // mph
	SteerCurve->AddKey(60.f, 0.45f);
	SteerCurve->AddKey(120.f, 0.3f);

	const FBoxSphereBounds Bounds = Body->GetBounds();
	Move->Mass = Profile.MassKg;
	Move->ChassisWidth = Bounds.BoxExtent.Y * 2.f;
	Move->ChassisHeight = Bounds.BoxExtent.Z * 2.f;
	Move->DragCoefficient = Profile.DragCoefficient;
	Move->bEnableCenterOfMassOverride = true;
	Move->CenterOfMassOverride = FVector(0.f, 0.f, Profile.bHeavy ? 85.f : 48.f);
	Move->InertiaTensorScale = FVector(1.f, 1.2f, 1.f);
	Move->SetRequiresControllerForInputs(false);

}

// ------------------------------------------------------------------------------------------------------------------ vehicle

void UMAVehicleNavBlock::CalcAndCacheBounds() const
{
	Super::CalcAndCacheBounds();
	// the base leaves its fail-safe box unturned: the nav octree would miss the ends of a car standing across the axes
	if (const AActor* Car = GetOwner())
	{
		Bounds = FBox::BuildAABB(FVector::ZeroVector, FailsafeExtent).TransformBy(FTransform(Car->GetActorQuat(), Car->GetActorLocation()));
	}
}

AMADrivableVehicle::AMADrivableVehicle(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	PrimaryActorTick.bCanEverTick = true;
	AutoPossessAI = EAutoPossessAI::Disabled;
	AutoPossessPlayer = EAutoReceiveInput::Disabled;
	// P267's loot pass treats any actor with a car-named static mesh as a set-dressing car: this one's spots ride on the
	// hidden static car attached to it instead (UMADrivableVehicleSubsystem), so it is marked as done already.
	Tags.Add(TEXT("MAVehicleLootAttached"));
	Tags.Add(TEXT("MADrivable"));

	CameraArm = CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraArm"));
	CameraArm->SetupAttachment(GetMesh());
	CameraArm->SetUsingAbsoluteRotation(true);
	CameraArm->TargetArmLength = 650.f;
	CameraArm->SocketOffset = FVector(0.f, 0.f, 160.f);
	CameraArm->bDoCollisionTest = true;
	CameraArm->ProbeSize = 14.f;
	CameraArm->bEnableCameraLag = true;
	CameraArm->CameraLagSpeed = 8.f;
	CameraArm->bUsePawnControlRotation = false;

	ChaseCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("ChaseCamera"));
	ChaseCamera->SetupAttachment(CameraArm);
	ChaseCamera->FieldOfView = 80.f;

	for (int32 Side = 0; Side < 2; ++Side)
	{
		USpotLightComponent* L = CreateDefaultSubobject<USpotLightComponent>(Side == 0 ? TEXT("HeadlightLeft") : TEXT("HeadlightRight"));
		L->SetupAttachment(GetMesh());
		L->SetIntensityUnits(ELightUnits::Lumens);
		L->SetIntensity(2600.f);
		L->SetAttenuationRadius(4500.f);
		L->SetInnerConeAngle(14.f);
		L->SetOuterConeAngle(34.f);
		L->SetLightColor(FLinearColor(1.f, 0.93f, 0.80f));
		L->SetCastShadows(false);
		L->SetVisibility(false);
		L->SetRelativeRotation(FRotator(-4.f, 0.f, 0.f));
		(Side == 0 ? HeadlightLeft : HeadlightRight) = L;
	}

	GetMesh()->SetNotifyRigidBodyCollision(true);
	NavBlock = CreateDefaultSubobject<UMAVehicleNavBlock>(TEXT("NavBlock")); // follows the car by itself
}

TArray<FName> AMADrivableVehicle::KnownModels()
{
	TArray<FName> Out;
	for (const FMADrivableProfile& P : Profiles())
	{
		Out.Add(P.Model);
	}
	return Out;
}

const FMADrivableProfile* AMADrivableVehicle::FindProfile(FName InModel)
{
	return Profiles().FindByPredicate([InModel](const FMADrivableProfile& P) { return P.Model == InModel; });
}

bool AMADrivableVehicle::HasAssets(FName InModel)
{
	return FindProfile(InModel) && LoadObject<USkeletalMesh>(nullptr, *SkeletalPath(InModel), nullptr, LOAD_NoWarn | LOAD_Quiet);
}

AMADrivableVehicle* AMADrivableVehicle::SpawnDrivable(UWorld* World, FName InModel, const FTransform& Transform)
{
	if (!World || !HasAssets(InModel))
	{
		UE_LOG(LogMADrive, Warning, TEXT("DRIVE no drivable %s (%s missing)"), *InModel.ToString(), *SkeletalPath(InModel));
		return nullptr;
	}
	AMADrivableVehicle* Car = World->SpawnActorDeferred<AMADrivableVehicle>(AMADrivableVehicle::StaticClass(), Transform, nullptr,
		nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!Car)
	{
		return nullptr;
	}
	if (!Car->ApplyProfile(InModel))
	{
		Car->Destroy();
		return nullptr;
	}
	Car->FinishSpawning(Transform);
	UE_LOG(LogMADrive, Display, TEXT("DRIVE spawned %s %s at %s yaw %.0f"), *InModel.ToString(), *Car->GetName(),
		*Transform.GetLocation().ToCompactString(), Transform.Rotator().Yaw);
	return Car;
}

void AMADrivableVehicle::WearLook(const UStaticMeshComponent* From)
{
	MAVehicleWeathering::CopyLook(From, GetMesh());
	for (UStaticMeshComponent* Wheel : WheelMeshes)
	{
		MAVehicleWeathering::CopyLook(From, Wheel);
	}
}

bool AMADrivableVehicle::ApplyProfile(FName InModel)
{
	const FMADrivableProfile* Found = FindProfile(InModel);
	USkeletalMesh* Body = Found ? LoadObject<USkeletalMesh>(nullptr, *SkeletalPath(InModel)) : nullptr;
	UChaosWheeledVehicleMovementComponent* Move = Cast<UChaosWheeledVehicleMovementComponent>(GetVehicleMovementComponent());
	if (!Found || !Body || !Move || !Body->GetPhysicsAsset())
	{
		UE_LOG(LogMADrive, Warning, TEXT("DRIVE %s: no profile, body, physics asset or movement"), *InModel.ToString());
		return false;
	}
	Model = InModel;
	Profile = *Found;
	FuelLitres = Profile.TankLitres * 0.45f;

	USkeletalMeshComponent* Skin = GetMesh();
	Skin->SetSkeletalMeshAsset(Body);
	Skin->SetSimulatePhysics(true);
	Skin->OnComponentHit.AddUniqueDynamic(this, &AMADrivableVehicle::OnChassisHit);

	// the wheels: one Chaos wheel and one drawn wheel per wheel bone
	const FReferenceSkeleton& Ref = Body->GetRefSkeleton();
	for (UStaticMeshComponent* Old : WheelMeshes)
	{
		if (Old)
		{
			Old->DestroyComponent();
		}
	}
	WheelMeshes.Reset();
	WheelRest.Reset();
	for (const TCHAR* Pos : WheelPositions)
	{
		const FName Bone(*FString::Printf(TEXT("wheel_%s"), Pos));
		const int32 BoneIndex = Ref.FindBoneIndex(Bone);
		if (BoneIndex == INDEX_NONE)
		{
			continue;
		}
		const FVector Rest = FAnimationRuntime::GetComponentSpaceTransformRefPose(Ref, BoneIndex).GetLocation();
		WheelRest.Add(Rest);
		UStaticMeshComponent* Drawn = NewObject<UStaticMeshComponent>(this, FName(*FString::Printf(TEXT("Wheel_%s"), Pos)));
		Drawn->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, *WheelPath(InModel, Pos)));
		Drawn->SetMobility(EComponentMobility::Movable);
		Drawn->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Drawn->SetupAttachment(Skin);
		Drawn->SetRelativeLocation(Rest);
		AddInstanceComponent(Drawn);
		Drawn->RegisterComponent();
		WheelMeshes.Add(Drawn);
	}
	if (WheelMeshes.Num() < 4)
	{
		UE_LOG(LogMADrive, Warning, TEXT("DRIVE %s: %d wheel bones"), *InModel.ToString(), WheelMeshes.Num());
		return false;
	}

	ConfigureMove(Move, Profile, Body);

	const FBoxSphereBounds Bounds = Body->GetBounds();
	NavBlock->FailsafeExtent = Bounds.BoxExtent; // no part of the car is nav geometry: this box is the obstacle
	// the chase camera and the headlamps from the body's size
	CameraArm->TargetArmLength = Profile.ChaseDistanceCm;
	CameraArm->SocketOffset = FVector(0.f, 0.f, Bounds.BoxExtent.Z * 2.f * 0.9f);
	CameraArm->SetRelativeLocation(FVector(0.f, 0.f, Bounds.Origin.Z + Bounds.BoxExtent.Z));
	const float FrontX = Bounds.Origin.X + Bounds.BoxExtent.X - 8.f;
	const float LampZ = Bounds.Origin.Z - Bounds.BoxExtent.Z + (Profile.bHeavy ? 105.f : 72.f);
	const float LampY = Bounds.BoxExtent.Y * 0.62f;
	HeadlightLeft->SetRelativeLocation(FVector(FrontX, -LampY, LampZ));
	HeadlightRight->SetRelativeLocation(FVector(FrontX, LampY, LampZ));

	if (Skin->IsRegistered())
	{
		Skin->RecreatePhysicsState();
		Move->RecreatePhysicsState();
	}
	return true;
}

void AMADrivableVehicle::BeginPlay()
{
	Super::BeginPlay();
	if (UChaosWheeledVehicleMovementComponent* Move = Cast<UChaosWheeledVehicleMovementComponent>(GetVehicleMovementComponent()))
	{
		// the sim from the final setup (a vehicle made while the component was half set has no engine or springs)
		if (USkeletalMesh* Body = GetMesh()->GetSkeletalMeshAsset())
		{
			ConfigureMove(Move, Profile, Body);
			Move->RecreatePhysicsState();
		}
		// per-model wheel radius and suspension on the shared wheel classes (the sim's own copies)
		const float Radius = WheelRest.Num() ? WheelRest[0].Z : 32.f;
		for (int32 I = 0; I < Move->WheelSetups.Num(); ++I)
		{
			Move->SetWheelRadius(I, WheelRest.IsValidIndex(I) ? WheelRest[I].Z : Radius);
			Move->SetSuspensionParams(Profile.SpringRate, 0.55f, Profile.SpringPreload, Profile.SuspensionTravelCm, Profile.SuspensionTravelCm, I);
			const bool bFront = Move->WheelSetups[I].BoneName.ToString().EndsWith(TEXT("fl")) || Move->WheelSetups[I].BoneName.ToString().EndsWith(TEXT("fr"));
			Move->SetWheelMaxBrakeTorque(I, Profile.BrakeTorqueNm * (bFront ? 1.f : 0.7f));
			Move->SetWheelHandbrakeTorque(I, bFront ? 0.f : Profile.HandbrakeTorqueNm);
			Move->SetWheelMaxSteerAngle(I, bFront ? Profile.MaxSteerDeg : 0.f);
		}
		ApplyInputs(0.f, 0.f, 0.f, true); // parked
		UE_LOG(LogMADrive, Display, TEXT("DRIVE %s %s ready: %d wheels, torque keys %d, mass %.0f kg, physics %d, engine %d"), *GetName(), *Model.ToString(),
			Move->GetNumWheels(), Move->EngineSetup.TorqueCurve.GetRichCurveConst()->GetNumKeys(), Move->Mass, GetMesh()->IsSimulatingPhysics() ? 1 : 0, Move->bMechanicalSimEnabled ? 1 : 0);
	}
}

void AMADrivableVehicle::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Driver.IsValid() && Reason == EEndPlayReason::Destroyed)
	{
		Exit();
	}
	Super::EndPlay(Reason);
}

float AMADrivableVehicle::GetSpeedKmh() const
{
	const UChaosVehicleMovementComponent* Move = GetVehicleMovementComponent();
	return Move ? Move->GetForwardSpeed() * 0.036f : 0.f;
}

void AMADrivableVehicle::SetHeadlights(bool bOn)
{
	bHeadlights = bOn;
	HeadlightLeft->SetVisibility(bOn);
	HeadlightRight->SetVisibility(bOn);
}

void AMADrivableVehicle::SetScriptedInputs(bool bOn, float Throttle, float Brake, float Steer, bool bHandbrake)
{
	bScripted = bOn;
	ScriptThrottle = Throttle;
	ScriptBrake = Brake;
	ScriptSteer = Steer;
	bScriptHandbrake = bHandbrake;
}

void AMADrivableVehicle::ApplyInputs(float Throttle, float Brake, float Steer, bool bHandbrake)
{
	UChaosVehicleMovementComponent* Move = GetVehicleMovementComponent();
	if (!Move)
	{
		return;
	}
	if (FuelLitres <= 0.f)
	{
		Throttle = 0.f;
	}
	CurThrottle = Throttle;
	CurBrake = Brake;
	Move->SetThrottleInput(Throttle);
	Move->SetBrakeInput(Brake);
	Move->SetSteeringInput(Steer);
	Move->SetHandbrakeInput(bHandbrake);
}

// ------------------------------------------------------------------------------------------------------------------ seat

FVector AMADrivableVehicle::GetDriverDoorLocation() const
{
	const FBoxSphereBounds B = GetMesh()->GetSkeletalMeshAsset() ? GetMesh()->GetSkeletalMeshAsset()->GetBounds() : FBoxSphereBounds(FVector::ZeroVector, FVector(250.f, 100.f, 80.f), 270.f);
	// the driver sits on the left (-Y), a third of the way back from the front axle towards the middle
	const FVector Local(B.Origin.X + B.BoxExtent.X * 0.12f, B.Origin.Y - B.BoxExtent.Y - 25.f, 90.f);
	return GetActorTransform().TransformPosition(Local);
}

bool AMADrivableVehicle::CanEnter(const ASurvivorCharacter* Survivor) const
{
	if (!Survivor || Driver.IsValid() || !IsAliveSurvivor(Survivor) || Survivor->IsClimbing() || FindSeatOf(Survivor))
	{
		return false;
	}
	const UCharacterMovementComponent* CM = Survivor->GetCharacterMovement();
	if (!CM || !CM->IsMovingOnGround())
	{
		return false;
	}
	return FVector::Dist2D(Survivor->GetActorLocation(), GetDriverDoorLocation()) <= EnterRangeCm;
}

AMADrivableVehicle* AMADrivableVehicle::FindSeatOf(const ASurvivorCharacter* Survivor)
{
	if (!Survivor || !Survivor->ActorHasTag(DrivingTag))
	{
		return nullptr;
	}
	return Cast<AMADrivableVehicle>(Survivor->GetAttachParentActor());
}

void AMADrivableVehicle::GetInteractions(const APawn& User, TArray<FMAInteractionOption>& Out) const
{
	const ASurvivorCharacter* Survivor = Cast<ASurvivorCharacter>(&User);
	const bool bInside = FindSeatOf(Survivor) == this;
	if (!bInside && !CanEnter(Survivor))
	{
		return;
	}
	FMAInteractionOption& Option = Out.AddDefaulted_GetRef();
	Option.Verb = bInside ? FName(TEXT("Exit")) : FName(TEXT("Enter"));
	Option.Prompt = bInside ? NSLOCTEXT("MAInteract", "ExitCar", "Get out") : NSLOCTEXT("MAInteract", "EnterCar", "Drive");
	Option.Bounds = bInside ? GetMesh()->Bounds.GetBox() : FBox::BuildAABB(GetDriverDoorLocation(), FVector(45.f, 45.f, 60.f));
	Option.ReachCm = EnterRangeCm;
	Option.bNeedsSight = false; // the hull is the thing itself
}

bool AMADrivableVehicle::ExecuteInteraction(APawn& User, FName Verb, int32 Index)
{
	ASurvivorCharacter* Survivor = Cast<ASurvivorCharacter>(&User);
	return Survivor && (GetDriver() == Survivor ? Exit() : Enter(Survivor));
}

APlayerController* AMADrivableVehicle::GetDriverPlayer() const
{
	const ASurvivorCharacter* D = Driver.Get();
	APlayerController* PC = D ? Cast<APlayerController>(D->GetController()) : nullptr;
	return PC && PC->IsLocalController() ? PC : nullptr;
}

bool AMADrivableVehicle::Enter(ASurvivorCharacter* Survivor)
{
	if (!HasAuthority() || !CanEnter(Survivor))
	{
		return false;
	}
	Driver = Survivor;
	bWasDriven = true;
	NavBlock->SetNavigationRelevancy(false); // no tile rebuilds under a moving car
	UCharacterMovementComponent* CM = Survivor->GetCharacterMovement();
	CM->StopMovementImmediately();
	CM->DisableMovement();
	Survivor->SetActorEnableCollision(false);
	const FBoxSphereBounds B = GetMesh()->GetSkeletalMeshAsset()->GetBounds();
	const FVector Seat(B.Origin.X + B.BoxExtent.X * 0.05f, -B.BoxExtent.Y * 0.38f, Profile.SeatHeightCm);
	Survivor->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepWorldTransform);
	Survivor->SetActorRelativeLocation(Seat);
	Survivor->SetActorRelativeRotation(FRotator::ZeroRotator);
	Survivor->SetActorHiddenInGame(true);
	Survivor->Tags.AddUnique(DrivingTag);
	// P352: what hangs on the driver as its own actor hides too, or it shows through the roof
	TArray<AActor*> Carried;
	Survivor->GetAttachedActors(Carried, true, true);
	for (AActor* Item : Carried)
	{
		if (!Item->IsHidden())
		{
			Item->SetActorHiddenInGame(true);
			HiddenWithDriver.Add(Item);
		}
	}
	if (APlayerController* PC = GetDriverPlayer())
	{
		PC->SetControlRotation(FRotator(-8.f, GetActorRotation().Yaw, 0.f));
		LastControl = PC->GetControlRotation();
		PC->SetViewTargetWithBlend(this, 0.45f, VTBlend_EaseInOut, 2.f);
	}
	ApplyInputs(0.f, 0.f, 0.f, false);
	UMAAcousticSubsystem::Emit(this, EMAAcousticKind::Custom, GetActorLocation(), Survivor, false, 0.6f, 12.f); // the door
	UE_LOG(LogMADrive, Display, TEXT("DRIVE %s got into %s (%s), fuel %.1f L"), *Survivor->GetName(), *GetName(), *Model.ToString(), FuelLitres);
	return true;
}

FVector AMADrivableVehicle::FindExitSpot(bool& bOutFound) const
{
	bOutFound = false;
	const ASurvivorCharacter* D = Driver.Get();
	UWorld* World = GetWorld();
	if (!D || !World)
	{
		return GetActorLocation();
	}
	const UCapsuleComponent* Cap = D->GetCapsuleComponent();
	const float R = Cap->GetScaledCapsuleRadius();
	const float H = Cap->GetScaledCapsuleHalfHeight();
	const FBoxSphereBounds B = GetMesh()->GetSkeletalMeshAsset()->GetBounds();
	const float Side = B.BoxExtent.Y + R + 25.f;
	const float DoorX = B.Origin.X + B.BoxExtent.X * 0.12f;
	const FVector Candidates[] = {
		FVector(DoorX, -Side, 0.f), FVector(DoorX - 120.f, -Side, 0.f), FVector(DoorX, Side, 0.f),
		FVector(B.Origin.X - B.BoxExtent.X - R - 30.f, 0.f, 0.f), FVector(B.Origin.X + B.BoxExtent.X + R + 30.f, 0.f, 0.f),
	};
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MADriveExit), false, this);
	Params.AddIgnoredActor(D);
	for (const FVector& Local : Candidates)
	{
		const FVector Top = GetActorTransform().TransformPosition(Local + FVector(0.f, 0.f, 220.f));
		FHitResult Ground;
		FVector Spot = Top;
		if (World->LineTraceSingleByChannel(Ground, Top, Top - FVector(0.f, 0.f, 600.f), ECC_Visibility, Params))
		{
			Spot = Ground.ImpactPoint + FVector(0.f, 0.f, H + 4.f);
		}
		if (!World->OverlapBlockingTestByChannel(Spot, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(R, H), Params))
		{
			bOutFound = true;
			return Spot;
		}
	}
	// the roof, the last way out
	bOutFound = true;
	return GetActorTransform().TransformPosition(FVector(B.Origin.X, 0.f, B.Origin.Z + B.BoxExtent.Z + H + 10.f));
}

bool AMADrivableVehicle::Exit()
{
	ASurvivorCharacter* D = Driver.Get();
	if (!D || !HasAuthority())
	{
		return false;
	}
	bool bFound = false;
	const FVector Spot = FindExitSpot(bFound);
	APlayerController* PC = GetDriverPlayer();
	D->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	D->Tags.Remove(DrivingTag);
	D->SetActorHiddenInGame(false);
	for (const TWeakObjectPtr<AActor>& Item : HiddenWithDriver)
	{
		if (AActor* Actor = Item.Get())
		{
			Actor->SetActorHiddenInGame(false);
		}
	}
	HiddenWithDriver.Reset();
	D->SetActorEnableCollision(true);
	D->TeleportTo(Spot, FRotator(0.f, GetActorRotation().Yaw, 0.f), false, true);
	D->GetCharacterMovement()->SetMovementMode(MOVE_Falling);
	if (AController* Brain = SuspendedBrain.Get())
	{
		if (AMASurvivorAIController* AI = Cast<AMASurvivorAIController>(Brain))
		{
			AI->SetBrainSuspended(false);
		}
	}
	SuspendedBrain.Reset();
	Driver.Reset();
	NavBlock->SetNavigationRelevancy(true);
	SetScriptedInputs(false, 0.f, 0.f, 0.f, true);
	ApplyInputs(0.f, 0.f, 0.f, true);
	if (PC)
	{
		PC->SetControlRotation(FRotator(0.f, GetActorRotation().Yaw, 0.f));
		PC->SetViewTargetWithBlend(D, 0.35f, VTBlend_EaseInOut, 2.f);
		D->SettleView();
	}
	UMAAcousticSubsystem::Emit(this, EMAAcousticKind::Custom, GetActorLocation(), D, false, 0.6f, 12.f);
	UE_LOG(LogMADrive, Display, TEXT("DRIVE %s got out of %s at %s, fuel %.1f L"), *D->GetName(), *GetName(), *Spot.ToCompactString(), FuelLitres);
	return true;
}

// ------------------------------------------------------------------------------------------------------------------ tick

void AMADrivableVehicle::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	TickWheels();
	ASurvivorCharacter* D = Driver.Get();
	if (D && HasAuthority() && !IsAliveSurvivor(D))
	{
		Exit(); // the driver died at the wheel: the body comes out for the ragdoll and the handoff
		D = nullptr;
	}
	TickParkedDriver();
	TickDriverInput(DeltaSeconds);
	TickCamera(DeltaSeconds);
	TickNoiseAndFuel(DeltaSeconds);
	TickRunOver();
}

void AMADrivableVehicle::TickWheels()
{
	UChaosWheeledVehicleMovementComponent* Move = Cast<UChaosWheeledVehicleMovementComponent>(GetVehicleMovementComponent());
	if (!Move)
	{
		return;
	}
	for (int32 I = 0; I < WheelMeshes.Num() && I < Move->Wheels.Num(); ++I)
	{
		const UChaosVehicleWheel* W = Move->Wheels[I];
		UStaticMeshComponent* Drawn = WheelMeshes[I];
		if (!W || !Drawn)
		{
			continue;
		}
		const FQuat Steer = FRotator(0.f, W->GetSteerAngle(), 0.f).Quaternion();
		const FQuat Spin = FRotator(W->GetRotationAngle(), 0.f, 0.f).Quaternion();
		Drawn->SetRelativeLocationAndRotation(WheelRest[I] + FVector(0.f, 0.f, W->GetSuspensionOffset()), Steer * Spin);
	}
}

void AMADrivableVehicle::TickParkedDriver()
{
	ASurvivorCharacter* D = Driver.Get();
	AController* Holder = D ? D->GetController() : nullptr;
	AMASurvivorAIController* AI = Cast<AMASurvivorAIController>(Holder);
	// a brain suspended for this seat that no longer holds the driver goes back to work
	if (AController* Old = SuspendedBrain.Get(); Old && Old != Holder)
	{
		if (AMASurvivorAIController* OldAI = Cast<AMASurvivorAIController>(Old))
		{
			OldAI->SetBrainSuspended(false);
		}
		SuspendedBrain.Reset();
	}
	// TAB left this survivor at the wheel: it stays in the car, its brain held still, the car parked
	if (AI && HasAuthority() && !AI->IsBrainSuspended())
	{
		AI->SetBrainSuspended(true);
		SuspendedBrain = AI;
		UE_LOG(LogMADrive, Display, TEXT("DRIVE %s left at the wheel of %s: parked"), *D->GetName(), *GetName());
	}
}

void AMADrivableVehicle::TickDriverInput(float DeltaSeconds)
{
	APlayerController* PC = GetDriverPlayer();
	if (bScripted && Driver.IsValid())
	{
		ApplyInputs(ScriptThrottle, ScriptBrake, ScriptSteer, bScriptHandbrake);
		return;
	}
	if (!PC)
	{
		ApplyInputs(0.f, 0.f, 0.f, true); // nobody at the wheel (or only the AI): parked
		return;
	}
	const AMASurvivorPlayerController* MAPC = Cast<AMASurvivorPlayerController>(PC);
	const bool bBusy = UGameplayStatics::IsGamePaused(this) || (MAPC && (MAPC->Picking() || MAPC->IsDialogueOpen()));
	if (bBusy)
	{
		ApplyInputs(0.f, 0.f, 0.f, false);
		return;
	}
	const float Throttle = PC->IsInputKeyDown(EKeys::W) ? 1.f : 0.f;
	const float Brake = PC->IsInputKeyDown(EKeys::S) ? 1.f : 0.f;
	const float Steer = (PC->IsInputKeyDown(EKeys::D) ? 1.f : 0.f) - (PC->IsInputKeyDown(EKeys::A) ? 1.f : 0.f);
	ApplyInputs(Throttle, Brake, Steer, PC->IsInputKeyDown(EKeys::SpaceBar));
	if (PC->WasInputKeyJustPressed(EKeys::F))
	{
		SetHeadlights(!bHeadlights);
	}
	if (GEngine)
	{
		const UChaosVehicleMovementComponent* Move = GetVehicleMovementComponent();
		GEngine->AddOnScreenDebugMessage(static_cast<uint64>(GetUniqueID()) + 7300000ull, DeltaSeconds * 2.f + 0.05f, FColor(225, 220, 200),
			FString::Printf(TEXT("%s  %3.0f km/h  gear %d  fuel %.1f L%s%s"), *Model.ToString(), FMath::Abs(GetSpeedKmh()),
				Move ? Move->GetCurrentGear() : 0, FuelLitres, bHeadlights ? TEXT("  lights") : TEXT(""),
				FuelLitres <= 0.f ? TEXT("  OUT OF FUEL") : TEXT("")));
	}
}

void AMADrivableVehicle::TickCamera(float DeltaSeconds)
{
	APlayerController* PC = GetDriverPlayer();
	if (!PC)
	{
		return;
	}
	const AMASurvivorPlayerController* MAPC = Cast<AMASurvivorPlayerController>(PC);
	if (PC->GetViewTarget() != this && !(MAPC && MAPC->IsDeathCinematicActive()))
	{
		PC->SetViewTargetWithBlend(this, 0.45f, VTBlend_EaseInOut, 2.f); // back at the wheel after TAB
	}
	// the mouse looks around the car; left alone while moving, the view swings back behind it
	FRotator Control = PC->GetControlRotation();
	const bool bLooked = !Control.Equals(LastControl, 0.05f);
	LookIdle = bLooked ? 0.f : LookIdle + DeltaSeconds;
	if (LookIdle > 1.2f && FMath::Abs(GetSpeedKmh()) > 8.f)
	{
		const float CarYaw = GetActorRotation().Yaw + (GetSpeedKmh() < -2.f ? 180.f : 0.f);
		Control.Yaw = FMath::RInterpTo(FRotator(0.f, Control.Yaw, 0.f), FRotator(0.f, CarYaw, 0.f), DeltaSeconds, 2.2f).Yaw;
		Control.Pitch = FMath::FInterpTo(FRotator::NormalizeAxis(Control.Pitch), -8.f, DeltaSeconds, 1.5f);
		PC->SetControlRotation(Control);
	}
	LastControl = PC->GetControlRotation();
	const float Pitch = FMath::Clamp(FRotator::NormalizeAxis(LastControl.Pitch), -40.f, 12.f) - 6.f;
	CameraArm->SetWorldRotation(FRotator(Pitch, LastControl.Yaw, 0.f));
}

void AMADrivableVehicle::TickNoiseAndFuel(float DeltaSeconds)
{
	if (!HasAuthority())
	{
		return;
	}
	const bool bRunning = GetDriverPlayer() != nullptr || (bScripted && Driver.IsValid());
	if (!bRunning)
	{
		return; // parked, engine off: quiet and no fuel used
	}
	const UChaosWheeledVehicleMovementComponent* Move = Cast<UChaosWheeledVehicleMovementComponent>(GetVehicleMovementComponent());
	const float SpeedKmh = FMath::Abs(GetSpeedKmh());
	// fuel: idle use plus the distance at the profile's rate, more with the pedal down
	if (FuelLitres > 0.f)
	{
		const float Km = SpeedKmh * DeltaSeconds / 3600.f;
		const float Idle = (Profile.bHeavy ? 2.5f : 0.8f) * DeltaSeconds / 3600.f;
		FuelLitres = FMath::Max(0.f, FuelLitres - Idle - Km * Profile.LitresPer100Km / 100.f * (0.6f + 0.8f * CurThrottle));
		if (FuelLitres <= 0.f)
		{
			UE_LOG(LogMADrive, Display, TEXT("DRIVE %s ran out of fuel"), *GetName());
		}
	}
	NoiseClock -= DeltaSeconds;
	SkidClock -= DeltaSeconds;
	CrashClock -= DeltaSeconds;
	ASurvivorCharacter* D = Driver.Get();
	if (NoiseClock <= 0.f && FuelLitres > 0.f && Move)
	{
		NoiseClock = 0.5f;
		const float Rpm = Move->GetEngineRotationSpeed();
		const float Rev = FMath::Clamp((Rpm - Profile.IdleRPM) / FMath::Max(1.f, Profile.MaxRPM - Profile.IdleRPM), 0.f, 1.f);
		const float Load = FMath::Clamp(0.55f * Rev + 0.45f * CurThrottle, 0.f, 1.f);
		const float Radius = (Profile.bHeavy ? 55.f : 40.f) + 35.f * Load; // 40 m idle .. 75 m flat out (heavy 55 .. 90)
		UMAAcousticSubsystem::Emit(this, EMAAcousticKind::Custom, GetActorLocation(), D, false, 0.55f + 0.45f * Load, Radius);
	}
	if (SkidClock <= 0.f && Move && SpeedKmh > 15.f)
	{
		for (int32 I = 0; I < Move->WheelSetups.Num(); ++I)
		{
			if (Move->GetWheelState(I).bIsSkidding)
			{
				SkidClock = 0.5f;
				UMAAcousticSubsystem::Emit(this, EMAAcousticKind::Custom, GetActorLocation(), D, false, 0.8f, 30.f); // tyres
				break;
			}
		}
	}
}

void AMADrivableVehicle::TickRunOver()
{
	UWorld* World = GetWorld();
	if (!World || !HasAuthority())
	{
		return;
	}
	// give the capsules back after their moment
	const double Now = World->GetTimeSeconds();
	for (int32 I = LetThrough.Num() - 1; I >= 0; --I)
	{
		if (Now >= LetThrough[I].Value)
		{
			if (UPrimitiveComponent* Cap = LetThrough[I].Key.Get())
			{
				if (GetMesh()->Bounds.GetBox().Intersect(Cap->Bounds.GetBox()))
				{
					continue; // P352: still inside the car: made solid now, they would throw it into the air
				}
				Cap->SetCollisionResponseToChannel(ECC_Vehicle, ECR_Block);
			}
			LetThrough.RemoveAt(I);
		}
	}
	const float SpeedKmh = GetSpeedKmh();
	// P352: standing still with the driver pushing, the survivors against that bumper step clear too, or one companion
	// holds the car there. Zombies may hold it.
	const bool bHeld = FMath::Abs(SpeedKmh) < 3.f;
	if ((bHeld && CurThrottle <= 0.f && CurBrake <= 0.f) || !GetMesh()->GetSkeletalMeshAsset())
	{
		return;
	}
	const float Way = (bHeld ? CurThrottle > 0.f : SpeedKmh > 0.f) ? 1.f : -1.f;
	// what is in the box the car sweeps through this moment: its body, stretched 60 cm the way it goes
	const FBoxSphereBounds B = GetMesh()->GetSkeletalMeshAsset()->GetBounds();
	const float Ahead = 60.f * Way;
	const FVector LocalCentre(B.Origin.X + Ahead * 0.5f, B.Origin.Y, B.Origin.Z);
	const FVector Half(B.BoxExtent.X + 30.f, B.BoxExtent.Y + 10.f, B.BoxExtent.Z);
	TArray<FOverlapResult> Hits;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MADriveRunOver), false, this);
	if (ASurvivorCharacter* D = Driver.Get())
	{
		Params.AddIgnoredActor(D);
	}
	World->OverlapMultiByObjectType(Hits, GetActorTransform().TransformPosition(LocalCentre), GetActorQuat(),
		FCollisionObjectQueryParams(ECC_Pawn), FCollisionShape::MakeBox(Half), Params);
	const FVector Dir = GetActorForwardVector() * Way;
	const float Speed = FMath::Abs(SpeedKmh);
	for (const FOverlapResult& O : Hits)
	{
		ACharacter* Who = Cast<ACharacter>(O.GetActor());
		if (!Who || LetThrough.ContainsByPredicate([Who](const auto& P) { return P.Key.Get() == Who->GetCapsuleComponent(); }))
		{
			continue;
		}
		// off to the nearer side and ahead of the car
		const FVector Rel = Who->GetActorLocation() - GetActorLocation();
		const FVector Aside = FVector::CrossProduct(FVector::UpVector, Dir) * (FVector::DotProduct(Rel, FVector::CrossProduct(FVector::UpVector, Dir)) >= 0.f ? 1.f : -1.f);
		const FVector Velocity = (Dir * 0.8f + Aside * 0.6f).GetSafeNormal() * FMath::Clamp(Speed * 27.8f, 250.f, 1600.f) + FVector(0.f, 0.f, 120.f + Speed * 4.f);
		if (AMAZombieCharacter* Z = Cast<AMAZombieCharacter>(Who))
		{
			if (Z->IsDead() || bHeld)
			{
				continue;
			}
			const FVector Impulse = Velocity * 70.f; // kg * cm/s
			bool bDown = false;
			if (Speed >= 12.f)
			{
				if (Speed >= 35.f)
				{
					Z->ApplyZombieHit((Speed - 30.f) * 3.f, NAME_None, Impulse);
				}
				bDown = !Z->IsDead() && Z->KnockDown(NAME_None, Impulse);
			}
			if (!bDown && !Z->IsDead())
			{
				Z->LaunchCharacter(Velocity * 0.6f, true, true);
			}
			UMAAcousticSubsystem::Emit(this, EMAAcousticKind::MeleeHit, Z->GetActorLocation(), Driver.Get());
			UE_LOG(LogMADrive, Display, TEXT("DRIVE %s hit zombie %s at %.0f km/h (%s)"), *GetName(), *Z->GetName(), Speed,
				Z->IsDead() ? TEXT("dead") : (bDown ? TEXT("knocked down") : TEXT("pushed")));
		}
		else if (ASurvivorCharacter* S = Cast<ASurvivorCharacter>(Who))
		{
			if (S->ActorHasTag(DrivingTag))
			{
				continue;
			}
			S->LaunchCharacter(Aside * 450.f + FVector(0.f, 0.f, 150.f), true, true); // people jump clear
		}
		else
		{
			continue;
		}
		UCapsuleComponent* Cap = Who->GetCapsuleComponent();
		Cap->SetCollisionResponseToChannel(ECC_Vehicle, ECR_Ignore);
		LetThrough.Add({Cap, Now + 1.5});
	}
}

void AMADrivableVehicle::OnChassisHit(UPrimitiveComponent* HitComp, AActor* Other, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit)
{
	// a crash: a change of speed of more than ~3 m/s in one hit
	if (CrashClock > 0.f || NormalImpulse.Size() < Profile.MassKg * 300.f)
	{
		return;
	}
	CrashClock = 1.f;
	UMAAcousticSubsystem::Emit(this, EMAAcousticKind::Custom, Hit.ImpactPoint, Driver.Get(), false, 1.f, 55.f);
	UE_LOG(LogMADrive, Display, TEXT("DRIVE %s crashed into %s (impulse %.0f)"), *GetName(), Other ? *Other->GetName() : TEXT("?"), NormalImpulse.Size());
}

// ------------------------------------------------------------------------------------------------------------------ placement

bool UMADrivableVehicleSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && (World->WorldType == EWorldType::Game || World->WorldType == EWorldType::PIE);
}

void UMADrivableVehicleSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	if (InWorld.GetNetMode() != NM_Client && CVarDrivable.GetValueOnGameThread() != 0)
	{
		PlaceDrivables(&InWorld);
	}
}

/** The hidden P202 car that carries P267's loot spots on a drivable one (spots follow their actor). */
static void CarryLoot(AMADrivableVehicle* Car, AStaticMeshActor* StaticCar)
{
	if (!Car || !StaticCar)
	{
		return;
	}
	UStaticMeshComponent* Comp = StaticCar->GetStaticMeshComponent();
	Comp->SetMobility(EComponentMobility::Movable);
	Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	StaticCar->SetActorHiddenInGame(true);
	StaticCar->SetActorEnableCollision(false);
	StaticCar->AttachToComponent(Car->GetMesh(), FAttachmentTransformRules::KeepWorldTransform);
	StaticCar->SetActorRelativeTransform(FTransform(StaticInDrivable));
	UMAVehicleLootSubsystem::AttachLootToVehicle(StaticCar); // no-op when its spots are already on (they ride along)
}

int32 UMADrivableVehicleSubsystem::PlaceDrivables(UWorld* World)
{
	if (!World)
	{
		return 0;
	}
	int32 Made = 0;
	// 1. placed intact P202 cars with a drivable version
	TArray<AStaticMeshActor*> Swap;
	for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
	{
		const UStaticMesh* SM = It->GetStaticMeshComponent() ? It->GetStaticMeshComponent()->GetStaticMesh() : nullptr;
		if (SM && SM->GetName().EndsWith(TEXT("_intact")) && !It->GetAttachParentActor() && !It->IsHidden())
		{
			const FName M(*SM->GetName().LeftChop(7));
			if (AMADrivableVehicle::HasAssets(M))
			{
				Swap.Add(*It);
			}
		}
	}
	for (AStaticMeshActor* StaticCar : Swap)
	{
		const FName M(*StaticCar->GetStaticMeshComponent()->GetStaticMesh()->GetName().LeftChop(7));
		FTransform T = StaticCar->GetActorTransform();
		T.SetRotation(T.GetRotation() * StaticInDrivable.GetInverse().Quaternion());
		T.SetScale3D(FVector::OneVector);
		T.AddToTranslation(FVector(0.f, 0.f, 8.f));
		if (AMADrivableVehicle* Car = AMADrivableVehicle::SpawnDrivable(World, M, T))
		{
			CarryLoot(Car, StaticCar);
			++Made;
		}
	}
	// 2. Barkhead: a few parked at the Central Spine's kerbs ahead of the spawn
	if (MAWorld::KindOf(World) == EMAWorldKind::OldStreet)
	{
		FCollisionQueryParams Params(SCENE_QUERY_STAT(MADrivePark), false);
		for (const FParkSpot& Spot : StreetSpots)
		{
			const FName M(Spot.Model);
			if (!AMADrivableVehicle::HasAssets(M))
			{
				continue;
			}
			FVector At(Spot.X * 100.f, Spot.Z * 100.f, 600.f); // street (x, y, z) m -> Unreal (x, z, y) cm
			bool bNear = false;
			for (TActorIterator<AMADrivableVehicle> It(World); It; ++It)
			{
				bNear |= FVector::Dist2D(It->GetActorLocation(), At) < 600.f;
			}
			if (bNear)
			{
				continue;
			}
			FHitResult Ground;
			if (World->LineTraceSingleByChannel(Ground, At, At - FVector(0.f, 0.f, 1500.f), ECC_Visibility, Params))
			{
				At = Ground.ImpactPoint;
			}
			else
			{
				At.Z = 0.f;
			}
			At.Z += 6.f;
			const FRotator Facing(0.f, Spot.FacingZ < 0.f ? -90.f : 90.f, 0.f);
			AMADrivableVehicle* Car = AMADrivableVehicle::SpawnDrivable(World, M, FTransform(Facing, At));
			if (!Car)
			{
				continue;
			}
			if (UStaticMesh* SM = StaticCar(M))
			{
				FActorSpawnParameters P;
				P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
				P.Name = MakeUniqueObjectName(World->GetCurrentLevel(), AStaticMeshActor::StaticClass(), FName(*FString::Printf(TEXT("%s_loot_frame"), Spot.Model)));
				AStaticMeshActor* Frame = World->SpawnActor<AStaticMeshActor>(At, Facing + StaticInDrivable, P);
				if (Frame)
				{
					Frame->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
					Frame->GetStaticMeshComponent()->SetStaticMesh(SM);
					CarryLoot(Car, Frame);
				}
			}
			++Made;
		}
	}
	UE_LOG(LogMADrive, Display, TEXT("DRIVE placed %d drivable vehicles (%d swapped from placed intact cars) in %s"), Made, Swap.Num(), *World->GetMapName());
	return Made;
}

// ------------------------------------------------------------------------------------------------------------------ the city's cars

void UMADrivableVehicleSubsystem::Offer(AStaticMeshActor* StaticCar)
{
	UWorld* World = GetWorld();
	const UStaticMeshComponent* Comp = StaticCar ? StaticCar->GetStaticMeshComponent() : nullptr;
	const UStaticMesh* Mesh = Comp ? Comp->GetStaticMesh() : nullptr;
	if (!World || World->GetNetMode() == NM_Client || CVarDrivable.GetValueOnGameThread() == 0 || !Mesh
		|| !Mesh->GetName().EndsWith(TEXT("_intact")))
	{
		return;
	}
	const FName Model(*Mesh->GetName().LeftChop(7));
	if (!AMADrivableVehicle::HasAssets(Model))
	{
		return;
	}
	FCityCar& Car = Offered.AddDefaulted_GetRef();
	Car.Static = StaticCar;
	Car.Model = Model;
	Car.Home = StaticCar->GetActorTransform();
	if (!RefreshTimer.IsValid())
	{
		World->GetTimerManager().SetTimer(RefreshTimer, this, &UMADrivableVehicleSubsystem::Refresh, 0.5f, true);
	}
}

void UMADrivableVehicleSubsystem::CountOffered(int32& OutOffered, int32& OutDrivable) const
{
	OutOffered = Offered.Num();
	OutDrivable = 0;
	for (const FCityCar& Car : Offered)
	{
		OutDrivable += Car.Drivable.IsValid() ? 1 : 0;
	}
}

bool UMADrivableVehicleSubsystem::HasRoom(const FCityCar& Car, const FTransform& At) const
{
	const USkeletalMesh* Body = LoadObject<USkeletalMesh>(nullptr, *SkeletalPath(Car.Model));
	if (!Body)
	{
		return false;
	}
	// the body's box, drawn in at the sides and lifted off the road
	const FBoxSphereBounds B = Body->GetBounds();
	const FVector Half(FMath::Max(10.0, B.BoxExtent.X - 12.0), FMath::Max(10.0, B.BoxExtent.Y - 12.0), FMath::Max(10.0, B.BoxExtent.Z - 25.0));
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MADriveRoom), false, Car.Static.Get());
	TArray<FOverlapResult> Hits;
	GetWorld()->OverlapMultiByChannel(Hits, At.TransformPosition(B.Origin + FVector(0.0, 0.0, 20.0)), At.GetRotation(), ECC_Vehicle,
		FCollisionShape::MakeBox(Half), Params);
	return !Hits.ContainsByPredicate([](const FOverlapResult& Hit) { return Hit.bBlockingHit && !Cast<ACharacter>(Hit.GetActor()); });
}

bool UMADrivableVehicleSubsystem::SwapIn(FCityCar& Car, const FTransform* Restored)
{
	AStaticMeshActor* Static = Car.Static.Get();
	UStaticMeshComponent* Comp = Static ? Static->GetStaticMeshComponent() : nullptr;
	if (!Comp)
	{
		return false;
	}
	if (!HasUprightRoot(Car.Model)) // should never happen; a car that cannot drive would only sink into the road
	{
		static TSet<FName> Said;
		bool bSaid = false;
		Said.Add(Car.Model, &bSaid);
		UE_CLOG(!bSaid, LogMADrive, Warning, TEXT("DRIVE city: %s stays static, its skeletal mesh has a turned root bone (re-import it)"), *Car.Model.ToString());
		return false;
	}
	FTransform T = Car.Home;
	T.SetRotation(T.GetRotation() * StaticInDrivable.GetInverse().Quaternion());
	T.SetScale3D(FVector::OneVector);
	T.AddToTranslation(FVector(0.f, 0.f, 8.f));
	if (Restored)
	{
		T = *Restored; // P119: it stood there when the game was saved
	}
	else if (!HasRoom(Car, T))
	{
		return false;
	}
	AMADrivableVehicle* Drivable = AMADrivableVehicle::SpawnDrivable(GetWorld(), Car.Model, T);
	if (!Drivable)
	{
		return false;
	}
	Drivable->WearLook(Comp);
	Car.CollisionProfile = Comp->GetCollisionProfileName();
	CarryLoot(Drivable, Static);
	Car.Drivable = Drivable;
	Car.SwappedAt = GetWorld()->GetTimeSeconds();
	Car.bSwapped = true;
	Car.bRedressed = false;
	Car.bAsleep = false;
	return true;
}

void UMADrivableVehicleSubsystem::SwapOut(FCityCar& Car)
{
	if (AStaticMeshActor* Static = Car.Static.Get())
	{
		Static->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
		Static->SetActorTransform(Car.Home);
		Static->SetActorHiddenInGame(false);
		Static->SetActorEnableCollision(true);
		Static->GetStaticMeshComponent()->SetCollisionProfileName(Car.CollisionProfile);
	}
	if (AMADrivableVehicle* Drivable = Car.Drivable.Get())
	{
		Drivable->Destroy();
	}
	Car.Drivable.Reset();
	Car.bSwapped = false;
}

void UMADrivableVehicleSubsystem::Refresh()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	TArray<FVector, TInlineAllocator<4>> Players;
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		const APlayerController* PC = It->Get();
		if (const ASurvivorCharacter* Survivor = PC ? Cast<ASurvivorCharacter>(PC->GetPawn()) : nullptr)
		{
			Players.Add(Survivor->GetActorLocation());
		}
	}
	const UMAVehicleSettings* Settings = GetDefault<UMAVehicleSettings>();
	const float RadiusCm = Settings->DrivableRadiusMeters * 100.f;

	struct FNear { int32 Index; float Distance; };
	TArray<FNear> Near;
	for (int32 I = Offered.Num() - 1; I >= 0; --I)
	{
		FCityCar& Car = Offered[I];
		AMADrivableVehicle* Drivable = Car.Drivable.Get();
		if (!Car.Static.IsValid()) // the city was cleared
		{
			if (Drivable && !Car.bKept)
			{
				Drivable->Destroy();
			}
			Offered.RemoveAt(I); // from the back: the indices already in Near are above I
			for (FNear& Each : Near)
			{
				--Each.Index;
			}
			continue;
		}
		if (Car.bSwapped && !Drivable) // the drivable one is gone (fell out of the world): the static one comes back
		{
			SwapOut(Car);
			Car.bKept = false;
		}
		if (Drivable)
		{
			if (!Car.bRedressed && World->GetTimeSeconds() - Car.SwappedAt > 0.3)
			{
				Drivable->WearLook(Car.Static->GetStaticMeshComponent());
				Car.bRedressed = true;
			}
			Car.bKept |= Drivable->WasDriven() || (Car.bAsleep && FVector::Dist(Drivable->GetActorLocation(), Car.Parked) > 40.f);
			// parked: once it has settled on its springs, asleep until something touches it or a driver pulls away
			if (!Car.bAsleep && World->GetTimeSeconds() - Car.SwappedAt > 2.0 && Drivable->GetVelocity().Size() < 10.f)
			{
				if (UChaosVehicleMovementComponent* Move = Drivable->GetVehicleMovementComponent())
				{
					Move->SetSleeping(true);
				}
				Car.Parked = Drivable->GetActorLocation();
				Car.bAsleep = true;
			}
		}
		const FVector At = Drivable ? Drivable->GetActorLocation() : Car.Home.GetLocation();
		float Distance = TNumericLimits<float>::Max();
		for (const FVector& Player : Players)
		{
			Distance = FMath::Min(Distance, FVector::Dist2D(At, Player));
		}
		if (Drivable)
		{
			Distance -= 300.f; // a car that is drivable already holds its place against one barely nearer
		}
		if (Distance < RadiusCm)
		{
			Near.Add({I, Distance});
		}
	}
	if (Players.IsEmpty())
	{
		return;
	}
	Near.Sort([](const FNear& A, const FNear& B) { return A.Distance < B.Distance; });
	TSet<int32> Wanted;
	int32 SwappedIn = 0;
	for (const FNear& Each : Near)
	{
		if (Wanted.Num() >= Settings->MaxDrivableNear)
		{
			break;
		}
		FCityCar& Car = Offered[Each.Index];
		const bool bWas = Car.Drivable.IsValid();
		if (bWas || SwapIn(Car))
		{
			Wanted.Add(Each.Index);
			SwappedIn += bWas ? 0 : 1;
		}
	}
	int32 SwappedOut = 0;
	for (int32 I = 0; I < Offered.Num(); ++I)
	{
		if (Offered[I].Drivable.IsValid() && !Offered[I].bKept && !Wanted.Contains(I))
		{
			SwapOut(Offered[I]);
			++SwappedOut;
		}
	}
	if (SwappedIn || SwappedOut)
	{
		int32 All = 0, Now = 0;
		CountOffered(All, Now);
		UE_LOG(LogMADrive, Display, TEXT("DRIVE city cars: %d made drivable, %d given back; %d of %d intact cars drivable"),
			SwappedIn, SwappedOut, Now, All);
	}
}

TArray<FMAKeptCar> UMADrivableVehicleSubsystem::KeptCars() const
{
	TArray<FMAKeptCar> Out;
	for (const FCityCar& Car : Offered)
	{
		const AMADrivableVehicle* Drivable = Car.Drivable.Get();
		// Refresh has not looked yet when a car was driven or pushed a moment ago
		if (Drivable && (Car.bKept || Drivable->WasDriven() || (Car.bAsleep && FVector::Dist(Drivable->GetActorLocation(), Car.Parked) > 40.f)))
		{
			FMAKeptCar& One = Out.AddDefaulted_GetRef();
			One.Home = Car.Home.GetLocation();
			One.At = Drivable->GetActorTransform();
			One.FuelLitres = Drivable->GetFuelLitres();
			One.bHeadlights = Drivable->AreHeadlightsOn();
		}
	}
	return Out;
}

AMADrivableVehicle* UMADrivableVehicleSubsystem::RestoreCar(const FMAKeptCar& Saved)
{
	for (FCityCar& Car : Offered)
	{
		if (!Car.Static.IsValid() || FVector::Dist(Car.Home.GetLocation(), Saved.Home) > 30.f)
		{
			continue;
		}
		if (Car.bSwapped)
		{
			SwapOut(Car);
		}
		const FTransform At(Saved.At.GetRotation(), Saved.At.GetLocation() + FVector(0.f, 0.f, 4.f));
		if (!SwapIn(Car, &At))
		{
			return nullptr;
		}
		Car.bKept = true;
		AMADrivableVehicle* Drivable = Car.Drivable.Get();
		Drivable->SetFuelLitres(Saved.FuelLitres);
		Drivable->SetHeadlights(Saved.bHeadlights);
		return Drivable;
	}
	return nullptr;
}

bool UMADrivableVehicleSubsystem::HomeOf(const AMADrivableVehicle* Drivable, FVector& OutHome) const
{
	for (const FCityCar& Car : Offered)
	{
		if (Drivable && Car.Drivable.Get() == Drivable)
		{
			OutHome = Car.Home.GetLocation();
			return true;
		}
	}
	return false;
}

// ------------------------------------------------------------------------------------------------------------------ console

namespace
{
	ASurvivorCharacter* PlayerSurvivor(UWorld* World)
	{
		APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		return PC ? Cast<ASurvivorCharacter>(PC->GetPawn()) : nullptr;
	}

	AMADrivableVehicle* NearestCar(UWorld* World, const FVector& From)
	{
		AMADrivableVehicle* Best = nullptr;
		float BestD = TNumericLimits<float>::Max();
		for (TActorIterator<AMADrivableVehicle> It(World); It; ++It)
		{
			const float D = FVector::Dist(It->GetActorLocation(), From);
			if (D < BestD)
			{
				Best = *It;
				BestD = D;
			}
		}
		return Best;
	}

	/** MA.Vehicles.TestDrive: the scripted drive (the verification run): seat the player, pull away, turn, brake, get out. */
	struct FTestDrive
	{
		TWeakObjectPtr<AMADrivableVehicle> Car;
		double Start = 0.0;
		float Length = 14.f;
		int32 LastSecond = -1;
		FVector From = FVector::ZeroVector;
		float TopSpeed = 0.f;
		bool bStay = false; // "stay": the driver stays at the wheel at the end (the route's own E gets out)
		FTSTicker::FDelegateHandle Handle;
	};
	FTestDrive GTestDrive;

	bool TickTestDrive(float)
	{
		AMADrivableVehicle* Car = GTestDrive.Car.Get();
		UWorld* World = Car ? Car->GetWorld() : nullptr;
		if (!Car || !World)
		{
			GTestDrive.Handle.Reset();
			return false;
		}
		const float T = static_cast<float>(World->GetTimeSeconds() - GTestDrive.Start);
		const float L = GTestDrive.Length;
		if (T < 1.f)
		{
			Car->SetScriptedInputs(true, 0.f, 0.f, 0.f, false);
		}
		else if (T < L * 0.5f)
		{
			Car->SetScriptedInputs(true, 1.f, 0.f, 0.f, false);                // pull away, straight down the street
		}
		else if (T < L * 0.62f)
		{
			Car->SetScriptedInputs(true, 0.5f, 0.f, 0.18f, false);             // a gentle bend
		}
		else if (T < L * 0.70f)
		{
			Car->SetScriptedInputs(true, 0.5f, 0.f, -0.18f, false);            // and back
		}
		else if (T < L * 0.92f)
		{
			Car->SetScriptedInputs(true, 0.f, 1.f, 0.f, false);                // brake hard
		}
		else if (T < L)
		{
			Car->SetScriptedInputs(true, 0.f, 0.f, 0.f, true);                 // handbrake on
		}
		const int32 Second = FMath::FloorToInt(T);
		GTestDrive.TopSpeed = FMath::Max(GTestDrive.TopSpeed, Car->GetSpeedKmh());
		if (Second != GTestDrive.LastSecond)
		{
			GTestDrive.LastSecond = Second;
			const UChaosWheeledVehicleMovementComponent* Move = Cast<UChaosWheeledVehicleMovementComponent>(Car->GetVehicleMovementComponent());
			UE_LOG(LogMADrive, Display, TEXT("DRIVETEST t=%d speed=%.1f km/h rpm=%.0f gear=%d fuel=%.2f L moved=%.1f m at %s"), Second,
				Car->GetSpeedKmh(), Move ? Move->GetEngineRotationSpeed() : 0.f, Move ? Move->GetCurrentGear() : 0, Car->GetFuelLitres(),
				FVector::Dist2D(Car->GetActorLocation(), GTestDrive.From) / 100.f, *Car->GetActorLocation().ToCompactString());
		}
		if (T >= L)
		{
			Car->SetScriptedInputs(false, 0.f, 0.f, 0.f, true);
			const bool bOut = GTestDrive.bStay || Car->Exit();
			UE_LOG(LogMADrive, Display, TEXT("DRIVETEST done: top %.1f km/h, %.1f m from the start, final %.1f km/h, exit %s"),
				GTestDrive.TopSpeed, FVector::Dist2D(Car->GetActorLocation(), GTestDrive.From) / 100.f, Car->GetSpeedKmh(),
				GTestDrive.bStay ? TEXT("left to the player") : (bOut ? TEXT("ok") : TEXT("FAILED")));
			GTestDrive.Handle.Reset();
			return false;
		}
		return true;
	}

	FAutoConsoleCommandWithWorldAndArgs TestDriveCmd(TEXT("MA.Vehicles.TestDrive"),
		TEXT("P273: puts the player in the nearest drivable car and drives it: 1 s still, throttle, a bend, hard brake, handbrake, out. Args: seconds (14), stay (stays at the wheel at the end)."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			ASurvivorCharacter* Me = PlayerSurvivor(World);
			AMADrivableVehicle* Car = Me ? NearestCar(World, Me->GetActorLocation()) : nullptr;
			if (!Car)
			{
				UE_LOG(LogMADrive, Warning, TEXT("DRIVETEST no player survivor or no drivable car"));
				return;
			}
			if (Car->GetDriver() != Me)
			{
				// walk up to the door (teleport) and get in
				const FVector Door = Car->GetDriverDoorLocation();
				Me->TeleportTo(FVector(Door.X, Door.Y, Me->GetActorLocation().Z + 30.f), Me->GetActorRotation());
				Me->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
				if (!Car->Enter(Me))
				{
					UE_LOG(LogMADrive, Warning, TEXT("DRIVETEST could not enter %s (door %.0f cm away, on ground %d, driver %s, car up %.2f)"), *Car->GetName(),
					FVector::Dist2D(Me->GetActorLocation(), Car->GetDriverDoorLocation()), Me->GetCharacterMovement()->IsMovingOnGround() ? 1 : 0,
					Car->GetDriver() ? *Car->GetDriver()->GetName() : TEXT("none"), Car->GetActorUpVector().Z);
					return;
				}
			}
			GTestDrive.Car = Car;
			GTestDrive.Start = World->GetTimeSeconds();
			GTestDrive.Length = Args.Num() > 0 && FCString::Atof(*Args[0]) > 0.f ? FMath::Max(6.f, FCString::Atof(*Args[0])) : 14.f;
			GTestDrive.LastSecond = -1;
			GTestDrive.TopSpeed = 0.f;
			GTestDrive.bStay = Args.Contains(TEXT("stay"));
			GTestDrive.From = Car->GetActorLocation();
			if (!GTestDrive.Handle.IsValid())
			{
				GTestDrive.Handle = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateStatic(&TickTestDrive), 0.f);
			}
			UE_LOG(LogMADrive, Display, TEXT("DRIVETEST start in %s (%s), %.0f s"), *Car->GetName(), *Car->GetModel().ToString(), GTestDrive.Length);
		}));

	FAutoConsoleCommandWithWorldAndArgs SpawnCmd(TEXT("MA.Vehicles.Spawn"),
		TEXT("P273: spawns a drivable car (arg: model, default sedan) 6 m in front of the player."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			ASurvivorCharacter* Me = PlayerSurvivor(World);
			if (!Me)
			{
				return;
			}
			const FRotator Yaw(0.f, Me->GetActorRotation().Yaw, 0.f);
			const FVector At = Me->GetActorLocation() + Yaw.Vector() * 600.f - FVector(0.f, 0.f, Me->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() - 10.f);
			AMADrivableVehicle::SpawnDrivable(World, FName(Args.Num() ? *Args[0] : TEXT("sedan")), FTransform(Yaw + FRotator(0.f, 90.f, 0.f), At));
		}));

	FAutoConsoleCommandWithWorld InfoCmd(TEXT("MA.Vehicles.Info"),
		TEXT("P273: logs every drivable car: model, place, speed, fuel, driver, lights."),
		FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
		{
			if (const UMADrivableVehicleSubsystem* Drive = World ? World->GetSubsystem<UMADrivableVehicleSubsystem>() : nullptr)
			{
				int32 All = 0, Now = 0;
				Drive->CountOffered(All, Now);
				UE_LOG(LogMADrive, Display, TEXT("DRIVEINFO city: %d intact cars offered, %d drivable now"), All, Now);
			}
			for (TActorIterator<AMADrivableVehicle> It(World); It; ++It)
			{
				UE_LOG(LogMADrive, Display, TEXT("DRIVEINFO %s %s at %s yaw %.0f up %.2f speed %.1f km/h fuel %.1f L driver %s lights %d"),
					*It->GetName(), *It->GetModel().ToString(), *It->GetActorLocation().ToCompactString(), It->GetActorRotation().Yaw, It->GetActorUpVector().Z,
					It->GetSpeedKmh(), It->GetFuelLitres(), It->GetDriver() ? *It->GetDriver()->GetName() : TEXT("none"), It->AreHeadlightsOn() ? 1 : 0);
			}
		}));

	FAutoConsoleCommandWithWorldAndArgs SwitchCmd(TEXT("MA.Vehicles.Switch"),
		TEXT("P273: the TAB switch by command: to another living survivor of the group, or with 'driver' back to one left at a wheel."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			AMASurvivorPlayerController* PC = World ? Cast<AMASurvivorPlayerController>(World->GetFirstPlayerController()) : nullptr;
			const AMAGameState* GS = World ? World->GetGameState<AMAGameState>() : nullptr;
			ASurvivorCharacter* Me = PlayerSurvivor(World);
			if (!PC || !GS || !Me)
			{
				return;
			}
			ASurvivorCharacter* Target = nullptr;
			if (Args.Contains(TEXT("driver")))
			{
				for (TActorIterator<AMADrivableVehicle> It(World); It && !Target; ++It)
				{
					ASurvivorCharacter* D = It->GetDriver();
					Target = D && D != Me ? D : nullptr;
				}
			}
			else
			{
				for (ASurvivorCharacter* S : GS->GetCommunity())
				{
					if (S && S != Me && !GS->IsSurvivorDead(S) && !AMADrivableVehicle::FindSeatOf(S))
					{
						Target = S;
						break;
					}
				}
			}
			UE_LOG(LogMADrive, Display, TEXT("DRIVE switch from %s to %s"), *Me->GetName(), Target ? *Target->GetName() : TEXT("nobody"));
			if (Target)
			{
				PC->Server_SwitchToSurvivor(Target);
			}
		}));

	FAutoConsoleCommandWithWorldAndArgs LightsCmd(TEXT("MA.Vehicles.Lights"),
		TEXT("P273: headlights of the player's car on (1) or off (0)."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
		{
			if (AMADrivableVehicle* Car = AMADrivableVehicle::FindSeatOf(PlayerSurvivor(World)))
			{
				Car->SetHeadlights(Args.Num() == 0 || FCString::Atoi(*Args[0]) != 0);
			}
		}));
}

// ------------------------------------------------------------------------------------------------------------------ editor helpers

FString UMADrivableVehicleLibrary::BuildChassisPhysics(USkeletalMesh* Mesh, FName BodyBone, const TArray<FVector>& Points,
	const TArray<int32>& HullSizes, UPhysicalMaterial* PhysMaterial)
{
#if WITH_EDITOR
	if (!Mesh)
	{
		return TEXT("ERROR no mesh");
	}
	UPhysicsAsset* PA = Mesh->GetPhysicsAsset();
	if (!PA)
	{
		// the importer made none: a new PHYS_<mesh> beside the mesh
		const FString Folder = FPackageName::GetLongPackagePath(Mesh->GetOutermost()->GetName());
		const FString Name = TEXT("PHYS_") + Mesh->GetName().RightChop(Mesh->GetName().StartsWith(TEXT("SK_")) ? 3 : 0);
		UPackage* Package = CreatePackage(*(Folder / Name));
		PA = NewObject<UPhysicsAsset>(Package, *Name, RF_Public | RF_Standalone | RF_Transactional);
		FAssetRegistryModule::AssetCreated(PA);
		Mesh->Modify();
		Mesh->SetPhysicsAsset(PA);
	}
	if (Mesh->GetRefSkeleton().FindBoneIndex(BodyBone) == INDEX_NONE)
	{
		return FString::Printf(TEXT("ERROR no bone %s"), *BodyBone.ToString());
	}
	// the hulls come in component space; a body lives in its bone's frame (a glTF root bone carries a rotation)
	const FTransform BoneInComponent = FAnimationRuntime::GetComponentSpaceTransformRefPose(Mesh->GetRefSkeleton(),
		Mesh->GetRefSkeleton().FindBoneIndex(BodyBone));
	PA->Modify();
	PA->SkeletalBodySetups.Reset();
	PA->ConstraintSetup.Reset();
	USkeletalBodySetup* Body = NewObject<USkeletalBodySetup>(PA, NAME_None, RF_Transactional);
	Body->BoneName = BodyBone;
	Body->PhysicsType = PhysType_Default;
	Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
	Body->PhysMaterial = PhysMaterial;
	int32 At = 0;
	for (int32 Count : HullSizes)
	{
		FKConvexElem Elem;
		for (int32 I = 0; I < Count && At < Points.Num(); ++I, ++At)
		{
			Elem.VertexData.Add(BoneInComponent.InverseTransformPosition(Points[At]));
		}
		Elem.UpdateElemBox();
		Body->AggGeom.ConvexElems.Add(Elem);
	}
	Body->InvalidatePhysicsData();
	Body->CreatePhysicsMeshes();
	PA->SkeletalBodySetups.Add(Body);
	PA->UpdateBodySetupIndexMap();
	PA->UpdateBoundsBodiesArray();
	PA->SetPreviewMesh(Mesh);
	PA->MarkPackageDirty();
	Mesh->MarkPackageDirty();
	const FBox Box = Body->AggGeom.CalcAABB(BoneInComponent); // in component space, as the points came
	return FString::Printf(TEXT("chassis on %s: %d hulls, %d points, box %s .. %s"), *BodyBone.ToString(), Body->AggGeom.ConvexElems.Num(),
		Points.Num(), *Box.Min.ToCompactString(), *Box.Max.ToCompactString());
#else
	return TEXT("ERROR editor only");
#endif
}

TArray<FVector> UMADrivableVehicleLibrary::BoneLocations(USkeletalMesh* Mesh, const TArray<FName>& Bones)
{
	TArray<FVector> Out;
	if (!Mesh)
	{
		return Out;
	}
	const FReferenceSkeleton& Ref = Mesh->GetRefSkeleton();
	for (const FName& Bone : Bones)
	{
		const int32 Index = Ref.FindBoneIndex(Bone);
		Out.Add(Index == INDEX_NONE ? FVector::ZeroVector : FAnimationRuntime::GetComponentSpaceTransformRefPose(Ref, Index).GetLocation());
		if (Index == INDEX_NONE)
		{
			UE_LOG(LogMADrive, Warning, TEXT("DRIVE %s has no bone %s"), *Mesh->GetName(), *Bone.ToString());
		}
	}
	return Out;
}
