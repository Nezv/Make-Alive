#include "Physics/MAPhysicsClutterActor.h"

#include "Components/AudioComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "StreetAcousticsSubsystem.h"
#include "Physics/MAPhysicsTypes.h"
#include "Net/UnrealNetwork.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Sound/SoundBase.h"
#include "Zombies/AI/MAAcousticSubsystem.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAClutter, Log, All);

FMAAnyClutterNoise AMAPhysicsClutterActor::OnAnyClutterNoise;

namespace
{
	constexpr float RestPollSeconds = 0.2f; // the watch runs at 5 Hz, and only while the prop is awake
	constexpr float SleepThresholdMultiplier = 4.f; // Chaos: bigger = falls asleep at higher speeds
	constexpr float ClutterLinearDamping = 0.35f;
	constexpr float ClutterAngularDamping = 0.8f;
}

AMAPhysicsClutterActor::AMAPhysicsClutterActor()
{
	PrimaryActorTick.bCanEverTick = false; // sleeping props cost nothing: no tick, the rest watch is a timer that exists only while awake

	bReplicates = true;
	SetReplicatingMovement(false); // each machine tumbles it locally; kicks arrive as a quantized multicast
	SetNetUpdateFrequency(1.f);
	bNetLoadOnClient = true;

	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ClutterMesh"));
	SetRootComponent(Mesh);
	Mesh->SetMobility(EComponentMobility::Movable);
	Mesh->SetCollisionProfileName(MAPhysics::Profile::PhysicsClutter);
	Mesh->SetSimulatePhysics(true);
	Mesh->SetNotifyRigidBodyCollision(true); // "Simulation Generates Hit Events": OnComponentHit
	Mesh->SetGenerateOverlapEvents(false);
	Mesh->SetCastShadow(true);
	Mesh->bReceivesDecals = false;

	FBodyInstance& Body = Mesh->BodyInstance;
	Body.bStartAwake = false; // asleep from the first frame
	Body.bGenerateWakeEvents = true; // OnComponentWake / OnComponentSleep start and stop the rest watch
	Body.SleepFamily = ESleepFamily::Custom;
	Body.CustomSleepThresholdMultiplier = SleepThresholdMultiplier;
	Body.LinearDamping = ClutterLinearDamping;
	Body.AngularDamping = ClutterAngularDamping;
	Body.bUpdateMassWhenScaleChanges = true;

	KickSensor = CreateDefaultSubobject<USphereComponent>(TEXT("KickSensor"));
	KickSensor->SetupAttachment(Mesh);
	KickSensor->SetSphereRadius(40.f);
	KickSensor->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	KickSensor->SetCollisionObjectType(ECC_WorldDynamic);
	KickSensor->SetCollisionResponseToAllChannels(ECR_Ignore);
	KickSensor->SetCollisionResponseToChannel(MAPhysics::ECC_Survivor, ECR_Overlap);
	KickSensor->SetCollisionResponseToChannel(MAPhysics::ECC_Zombie, ECR_Overlap);
	KickSensor->SetGenerateOverlapEvents(true);
	KickSensor->SetCanEverAffectNavigation(false);
	KickSensor->SetHiddenInGame(true);

	SurfaceData = TSoftObjectPtr<UMASurfaceImpactData>(FSoftObjectPath(TEXT("/Game/Authored/Physics/DA_SurfaceImpacts.DA_SurfaceImpacts")));
}

AMAPhysicsClutterActor::FKindDefaults AMAPhysicsClutterActor::GetKindDefaults(EMAClutterKind InKind)
{
	switch (InKind)
	{
	case EMAClutterKind::TinCan:       return { 0.15f, 68.f, EMASurfaceType::Metal };
	case EMAClutterKind::PaintBucket:  return { 2.5f,  74.f, EMASurfaceType::Metal };
	case EMAClutterKind::Bottle:       return { 0.4f,  66.f, EMASurfaceType::Glass };
	case EMAClutterKind::OfficeChair:  return { 9.f,   72.f, EMASurfaceType::Metal };
	case EMAClutterKind::CardboardBox: return { 1.2f,  52.f, EMASurfaceType::Wood };
	default:                           return { 1.f,   62.f, EMASurfaceType::Default };
	}
}

void AMAPhysicsClutterActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME_CONDITION(AMAPhysicsClutterActor, PlacementSeed, COND_InitialOnly);
}

// ---------------------------------------------------------------------------------------------------------------------
// Lifecycle

void AMAPhysicsClutterActor::BeginPlay()
{
	Super::BeginPlay();

	LoadedSurfaceData = SurfaceData.IsNull() ? nullptr : SurfaceData.LoadSynchronous(); // one shared asset, loaded once

	if (HasAuthority() && PlacementSeed == 0)
	{
		const FVector Location = GetActorLocation();
		PlacementSeed = static_cast<int32>(HashCombineFast(HashCombineFast(GetTypeHash(FMath::RoundToInt(Location.X)), GetTypeHash(FMath::RoundToInt(Location.Y))), GetTypeHash(FMath::RoundToInt(Location.Z))));
		if (PlacementSeed == 0)
		{
			PlacementSeed = 1;
		}
	}
	BaseScale = GetActorScale3D();
	BaseRotation = GetActorRotation();
	bBegunPlay = true;

	Mesh->OnComponentHit.AddDynamic(this, &AMAPhysicsClutterActor::OnMeshHit);
	Mesh->OnComponentWake.AddDynamic(this, &AMAPhysicsClutterActor::OnMeshWake);
	Mesh->OnComponentSleep.AddDynamic(this, &AMAPhysicsClutterActor::OnMeshSleep);
	KickSensor->OnComponentBeginOverlap.AddDynamic(this, &AMAPhysicsClutterActor::OnSensorBeginOverlap);

	ApplySeedVariation();

	const FKindDefaults Defaults = GetKindDefaults(Kind);
	Mesh->SetMassOverrideInKg(NAME_None, MassKgOverride > 0.f ? MassKgOverride : Defaults.MassKg, true);
	SizeSensor();

	SendToSleep(); // no timer, no tick: 0 ms until something wakes it
}

void AMAPhysicsClutterActor::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	StopRestWatch();
	Super::EndPlay(EndPlayReason);
}

void AMAPhysicsClutterActor::OnRep_PlacementSeed()
{
	if (bBegunPlay)
	{
		ApplySeedVariation();
		SendToSleep();
	}
}

void AMAPhysicsClutterActor::ApplySeedVariation()
{
	if (PlacementSeed == 0 || PlacementSeed == AppliedSeed)
	{
		return;
	}
	AppliedSeed = PlacementSeed;

	FRandomStream Stream(PlacementSeed);
	if (MeshVariants.Num() > 0)
	{
		if (UStaticMesh* Variant = MeshVariants[Stream.RandRange(0, MeshVariants.Num() - 1)])
		{
			Mesh->SetStaticMesh(Variant);
		}
	}
	if (ScaleJitter > 0.f)
	{
		SetActorScale3D(BaseScale * (1.f + Stream.FRandRange(-ScaleJitter, ScaleJitter)));
	}
	if (bRandomizeYawFromSeed)
	{
		FRotator Rotation = BaseRotation;
		Rotation.Yaw = Stream.FRandRange(0.f, 360.f);
		SetActorRotation(Rotation, ETeleportType::TeleportPhysics);
	}
}

void AMAPhysicsClutterActor::SizeSensor()
{
	const float Scale = FMath::Max(0.01f, Mesh->GetComponentScale().GetMax());
	const float WorldRadius = Mesh->Bounds.SphereRadius + SensorMarginCm;
	KickSensor->SetSphereRadius(WorldRadius / Scale);
}

float AMAPhysicsClutterActor::GetMassKg() const
{
	return FMath::Max(0.05f, Mesh->GetMass());
}

bool AMAPhysicsClutterActor::IsClutterAwake() const
{
	return Mesh && Mesh->RigidBodyIsAwake();
}

// ---------------------------------------------------------------------------------------------------------------------
// Sleeping

void AMAPhysicsClutterActor::SendToSleep()
{
	StopRestWatch();
	if (Mesh)
	{
		Mesh->PutRigidBodyToSleep();
	}
}

void AMAPhysicsClutterActor::StartRestWatch()
{
	if (UWorld* World = GetWorld(); World && !World->GetTimerManager().IsTimerActive(RestTimer))
	{
		RestSeconds = 0.f;
		AwakeSeconds = 0.f;
		World->GetTimerManager().SetTimer(RestTimer, this, &AMAPhysicsClutterActor::RestWatchTick, RestPollSeconds, true);
	}
}

void AMAPhysicsClutterActor::StopRestWatch()
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(RestTimer);
	}
}

void AMAPhysicsClutterActor::RestWatchTick()
{
	AwakeSeconds += RestPollSeconds;

	const bool bSlow = Mesh->GetPhysicsLinearVelocity().Size() <= RestLinearSpeedCmS
		&& Mesh->GetPhysicsAngularVelocityInDegrees().Size() <= RestAngularSpeedDeg;
	RestSeconds = bSlow ? RestSeconds + RestPollSeconds : 0.f;

	if (RestSeconds >= SleepAfterSeconds || AwakeSeconds >= MaxAwakeSeconds || !Mesh->RigidBodyIsAwake())
	{
		SendToSleep();
	}
}

void AMAPhysicsClutterActor::OnMeshWake(UPrimitiveComponent* WakingComponent, FName BoneName)
{
	StartRestWatch(); // woken by anything: our kick, a falling body, a ragdoll
}

void AMAPhysicsClutterActor::OnMeshSleep(UPrimitiveComponent* SleepingComponent, FName BoneName)
{
	StopRestWatch();
}

// ---------------------------------------------------------------------------------------------------------------------
// Kicks

void AMAPhysicsClutterActor::Kick(FVector VelocityChange, FVector WorldLocation)
{
	if (!HasAuthority())
	{
		UE_LOG(LogMAClutter, Verbose, TEXT("Kick on %s ignored: only the authority kicks"), *GetName());
		return;
	}
	Multicast_Kick(VelocityChange, WorldLocation); // runs here too (standalone, listen and dedicated server)
}

void AMAPhysicsClutterActor::Multicast_Kick_Implementation(FVector_NetQuantize10 VelocityChange, FVector_NetQuantize10 WorldLocation)
{
	ApplyKickLocal(VelocityChange, WorldLocation);
}

void AMAPhysicsClutterActor::ApplyKickLocal(const FVector& VelocityChange, const FVector& WorldLocation)
{
	if (!Mesh || VelocityChange.IsNearlyZero())
	{
		return;
	}
	Mesh->WakeRigidBody();
	Mesh->AddImpulseAtLocation(VelocityChange * GetMassKg(), WorldLocation); // impulse = m * dv: the same speed whatever the mass
	StartRestWatch();
}

void AMAPhysicsClutterActor::ApplyRadialBlast(FVector Origin, float Radius, float PeakSpeedCmS)
{
	if (!HasAuthority() || Radius <= 0.f)
	{
		return;
	}
	const FVector Center = Mesh->Bounds.Origin;
	const float Distance = FVector::Dist(Origin, Center);
	if (Distance >= Radius)
	{
		return;
	}
	FVector Away = (Center - Origin).GetSafeNormal();
	if (Away.IsNearlyZero())
	{
		Away = FVector::UpVector;
	}
	Away = (Away + FVector(0.f, 0.f, 0.45f)).GetSafeNormal(); // a blast also lifts
	const float Speed = PeakSpeedCmS * (1.f - Distance / Radius) / (1.f + GetMassKg() / 12.f);
	Kick(Away * Speed, Center - FVector(0.f, 0.f, Mesh->Bounds.BoxExtent.Z * 0.4f)); // below the centre: it tumbles
}

float AMAPhysicsClutterActor::TakeDamage(float DamageAmount, FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
	const float Result = Super::TakeDamage(DamageAmount, DamageEvent, EventInstigator, DamageCauser);
	if (!HasAuthority() || DamageAmount <= 0.f)
	{
		return Result;
	}

	if (DamageEvent.IsOfType(FRadialDamageEvent::ClassID))
	{
		const FRadialDamageEvent& Radial = static_cast<const FRadialDamageEvent&>(DamageEvent);
		ApplyRadialBlast(Radial.Origin, Radial.Params.OuterRadius, ExplosionKickSpeedCmS);
	}
	else if (DamageEvent.IsOfType(FPointDamageEvent::ClassID))
	{
		const FPointDamageEvent& Point = static_cast<const FPointDamageEvent&>(DamageEvent);
		const FVector Direction = Point.ShotDirection.GetSafeNormal();
		const FVector HitAt = Point.HitInfo.ImpactPoint.IsNearlyZero() ? FVector(Mesh->Bounds.Origin) : FVector(Point.HitInfo.ImpactPoint);
		const float Speed = HitKickSpeedCmS * FMath::Clamp(DamageAmount / 20.f, 0.5f, 2.f) / (1.f + GetMassKg() / 8.f);
		Kick(Direction * Speed, HitAt);
	}
	else if (const AActor* Cause = DamageCauser) // any other blow (melee as generic damage): away from whoever struck
	{
		FVector Away = (Mesh->Bounds.Origin - Cause->GetActorLocation()).GetSafeNormal2D();
		Away = (Away + FVector(0.f, 0.f, 0.3f)).GetSafeNormal();
		Kick(Away * HitKickSpeedCmS / (1.f + GetMassKg() / 8.f), Mesh->Bounds.Origin);
	}
	return Result;
}

void AMAPhysicsClutterActor::OnSensorBeginOverlap(UPrimitiveComponent* OverlappedComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult)
{
	if (!HasAuthority() || !Cast<APawn>(OtherActor))
	{
		return;
	}
	const UWorld* World = GetWorld();
	const float Now = World ? World->GetTimeSeconds() : 0.f;
	if (Now - LastBumpTime < BumpCooldownSeconds)
	{
		return;
	}
	const FVector Velocity = OtherActor->GetVelocity();
	const float Speed = Velocity.Size2D();
	if (Speed < SprintBumpMinSpeedCmS)
	{
		return; // walking past
	}
	LastBumpTime = Now;

	FVector Direction = Velocity.GetSafeNormal2D();
	Direction = (Direction + FVector(0.f, 0.f, 0.35f)).GetSafeNormal();
	const float KickSpeed = Speed * BumpSpeedTransfer / (1.f + GetMassKg() / 12.f);
	Kick(Direction * KickSpeed, FVector(Mesh->Bounds.Origin) - FVector(0.f, 0.f, Mesh->Bounds.BoxExtent.Z * 0.5f));
}

// ---------------------------------------------------------------------------------------------------------------------
// Noise

void AMAPhysicsClutterActor::OnMeshHit(UPrimitiveComponent* HitComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit)
{
	const UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	// Debounce first, it is the cheapest test: a sliding or rattling prop produces a hit every frame.
	const float Now = World->GetTimeSeconds();
	if (Now - LastHitTime < HitCooldownSeconds)
	{
		return;
	}

	// Impact speed along the contact normal. A slide or a roll has a tiny normal impulse (about m*g*dt: ~16 cm/s).
	const float ImpactSpeed = NormalImpulse.Size() / GetMassKg();
	if (ImpactSpeed < MinImpactSpeedCmS)
	{
		return;
	}
	LastHitTime = Now;

	// What it hit: the other body's physical material, else the prop's own kind default.
	const FKindDefaults Defaults = GetKindDefaults(Kind);
	EMASurfaceType Surface = EMASurfaceType::Default;
	float SurfaceDb = 60.f; // UMASurfaceImpactData's default ImpactLoudnessDb: no offset
	if (LoadedSurfaceData)
	{
		if (const UPhysicalMaterial* PhysMaterial = Hit.PhysMaterial.Get())
		{
			Surface = LoadedSurfaceData->GetSurfaceOfPhysicalMaterial(PhysMaterial);
		}
		if (Surface != EMASurfaceType::Default)
		{
			SurfaceDb = LoadedSurfaceData->GetEntryOrDefault(Surface).ImpactLoudnessDb;
		}
	}

	// dB at 1 m: the kind's number at the reference speed, 6 dB per doubling of speed, half of the surface's departure from 60.
	const float KindDb = LoudnessDbOverride > 0.f ? LoudnessDbOverride : Defaults.LoudnessDb;
	const float SpeedDb = 20.f * FMath::LogX(10.f, FMath::Max(ImpactSpeed, 1.f) / FMath::Max(ReferenceImpactSpeedCmS, 1.f));
	const float LoudnessDb = FMath::Clamp(KindDb + SpeedDb + (SurfaceDb - 60.f) * 0.5f, 0.f, 120.f);
	const FVector Location = Hit.ImpactPoint.IsNearlyZero() ? FVector(Mesh->Bounds.Origin) : FVector(Hit.ImpactPoint);

	// Local audio (nothing on a dedicated server).
	if (GetNetMode() != NM_DedicatedServer)
	{
		USoundBase* Sound = nullptr;
		if (const TObjectPtr<USoundBase>* Found = SurfaceClatterSounds.Find(Surface))
		{
			Sound = Found->Get();
		}
		if (!Sound)
		{
			Sound = ClatterSound;
		}
		if (Sound)
		{
			const float Volume = FMath::Clamp(ImpactSpeed / FMath::Max(ReferenceImpactSpeedCmS, 1.f), 0.15f, 1.5f);
			const float Pitch = FMath::FRandRange(0.92f, 1.08f);
			if (UStreetAcousticsSubsystem* Acoustics = GetWorld() ? GetWorld()->GetSubsystem<UStreetAcousticsSubsystem>() : nullptr)
			{
				if (UAudioComponent* Comp = UGameplayStatics::SpawnSoundAtLocation(this, Sound, Location, FRotator::ZeroRotator, Volume, Pitch, 0.f, ClatterAttenuation, nullptr, true))
				{
					Comp->bAllowSpatialization = true;
					Comp->bIsUISound = false;
					Acoustics->Adopt(Comp);
				}
			}
			else
			{
				UGameplayStatics::PlaySoundAtLocation(this, Sound, Location, Volume, Pitch, 0.f, ClatterAttenuation);
			}
		}
	}

	// The event for zombie hearing: server / standalone only, once per debounced impact. (Phase 2 subscribes to
	// OnAnyClutterNoise and turns it into a hearing stimulus; nothing is reported to AIPerception here.)
	if (HasAuthority() && LoudnessDb >= MinBroadcastLoudnessDb)
	{
		OnMakeClutterNoise.Broadcast(Location, LoudnessDb);
		OnAnyClutterNoise.Broadcast(this, Location, LoudnessDb);

		// P062: onto the acoustic bus (P055), at this same debounced impact (a kick itself is silent until the
		// prop lands and clatters; the kick's impulse is already in ImpactSpeed, hence in LoudnessDb). The kind's
		// dB at 1 m (52 cardboard .. 74 paint bucket at ReferenceImpactSpeedCmS, 6 dB per doubling of speed, half
		// the surface's offset) becomes an audible radius at a 40 dB hearing floor by spherical spreading
		// (R = 10^((dB-40)/20) m, clamped 3..60 m) and a peak energy against a 70 dB reference (clamped 0.1..2).
		// No clutter kind exists on the bus, so this is Custom with an explicit radius.
		const float RadiusMeters = FMath::Clamp(FMath::Pow(10.f, (LoudnessDb - 40.f) / 20.f), 3.f, 60.f);
		const float PeakEnergy = FMath::Clamp(FMath::Pow(10.f, (LoudnessDb - 70.f) / 20.f), 0.1f, 2.f);
		const UMAAcousticSubsystem* Bus = World->GetSubsystem<UMAAcousticSubsystem>();
		UMAAcousticSubsystem::Emit(this, EMAAcousticKind::Custom, Location, this, Bus && Bus->IsIndoor(Location), PeakEnergy, RadiusMeters);
	}
}
