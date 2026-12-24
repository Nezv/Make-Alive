#include "City/Interactables/MABreakableWindowActor.h"

#include "Audio/MASoundSettings.h"
#include "City/Interactables/ClimbRoute.h" // IMATraverser
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/Engine.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/Controller.h"
#include "GameFramework/Pawn.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Perception/AISense_Hearing.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Physics/MAPhysicsTypes.h"
#include "Physics/MATraversalPhysics.h"
#include "Zombies/AI/MAAcousticSubsystem.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"
#include "UObject/UnrealType.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAWindow, Log, All);

namespace
{
	constexpr float PaneThicknessCm = 2.f;
	constexpr float VaultHalfDepthCm = 45.f;
	constexpr int32 MaxTeeth = 160;
	constexpr int32 DebrisChips = 18;
	constexpr float SleepAfterSeconds = 1.5f;
	const FName VerbClimbThrough(TEXT("ClimbThrough"));
	constexpr float SillSeconds = 0.6f;       // the survivor's move over it; then the cut is rolled
	constexpr float SillHeightCm[] = { 20.f, 170.f }; // a sill above the feet, from a high pavement or a low room floor
	constexpr float SillStandCm = 170.f;      // how near the pane's plane one stands to get over

	/** Niagara is not linked into this module: its pooled spawn function is called by name, and skipped if the plugin is not there. */
	void SpawnNiagaraPooled(UObject* World, UObject* System, const FVector& At, const FRotator& Rotation)
	{
		if (!System)
		{
			return;
		}
		UClass* Library = FindObject<UClass>(nullptr, TEXT("/Script/Niagara.NiagaraFunctionLibrary"));
		UFunction* Function = Library ? Library->FindFunctionByName(TEXT("SpawnSystemAtLocation")) : nullptr;
		if (!Function)
		{
			return;
		}
		uint8* Params = static_cast<uint8*>(FMemory::Malloc(Function->ParmsSize, 16));
		FMemory::Memzero(Params, Function->ParmsSize);
		Function->InitializeStruct(Params);
		auto SetObject = [&](const TCHAR* Name, UObject* Value)
		{
			if (FObjectProperty* P = CastField<FObjectProperty>(Function->FindPropertyByName(Name)))
			{
				P->SetObjectPropertyValue(P->ContainerPtrToValuePtr<void>(Params), Value);
			}
		};
		auto SetBool = [&](const TCHAR* Name, bool Value)
		{
			if (FBoolProperty* P = CastField<FBoolProperty>(Function->FindPropertyByName(Name)))
			{
				P->SetPropertyValue(P->ContainerPtrToValuePtr<void>(Params), Value);
			}
		};
		auto SetStruct = [&](const TCHAR* Name, const auto& Value)
		{
			if (FStructProperty* P = CastField<FStructProperty>(Function->FindPropertyByName(Name)))
			{
				if (P->Struct->GetStructureSize() == sizeof(Value))
				{
					FMemory::Memcpy(P->ContainerPtrToValuePtr<void>(Params), &Value, sizeof(Value));
				}
			}
		};
		SetObject(TEXT("WorldContextObject"), World);
		SetObject(TEXT("SystemTemplate"), System);
		SetStruct(TEXT("Location"), At);
		SetStruct(TEXT("Rotation"), Rotation);
		SetStruct(TEXT("Scale"), FVector::OneVector);
		SetBool(TEXT("bAutoDestroy"), true);
		SetBool(TEXT("bAutoActivate"), true);
		SetBool(TEXT("bPreCullCheck"), true);
		// ENCPoolMethod::AutoRelease == 1: the engine's own pool takes the component back when it finishes.
		if (FProperty* Pool = Function->FindPropertyByName(TEXT("PoolingMethod")))
		{
			void* Where = Pool->ContainerPtrToValuePtr<void>(Params);
			if (FEnumProperty* E = CastField<FEnumProperty>(Pool))
			{
				E->GetUnderlyingProperty()->SetIntPropertyValue(Where, static_cast<int64>(1));
			}
			else if (FByteProperty* B = CastField<FByteProperty>(Pool))
			{
				B->SetIntPropertyValue(Where, static_cast<int64>(1));
			}
		}
		Library->GetDefaultObject()->ProcessEvent(Function, Params);
		Function->DestroyStruct(Params);
		FMemory::Free(Params);
	}
}

// ==== AMABreakableWindowActor ======================================================================================

AMABreakableWindowActor::AMABreakableWindowActor()
{
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = true;
	bNetLoadOnClient = true;
	SetReplicateMovement(false);
	SetNetUpdateFrequency(1.f);
	SetNetCullDistanceSquared(12000.f * 12000.f);
	SetCanBeDamaged(true);

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ConeFinder(TEXT("/Engine/BasicShapes/Cone.Cone"));

	Pane = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Pane"));
	Pane->SetupAttachment(Root);
	if (CubeFinder.Succeeded())
	{
		Pane->SetStaticMesh(CubeFinder.Object);
	}
	// BlockAll, then the Breakable object type: bullets, melee, sight, pawns and physics bodies all stop on the intact glass.
	Pane->SetCollisionProfileName(TEXT("BlockAll"));
	Pane->SetCollisionObjectType(MAPhysics::ECC_Breakable);
	Pane->SetCastShadow(false);
	Pane->SetCanEverAffectNavigation(false);
	Pane->SetNotifyRigidBodyCollision(true); // thrown things report their impulse (OnPaneHit)

	Rim = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Rim"));
	Rim->SetupAttachment(Root);
	if (ConeFinder.Succeeded())
	{
		Rim->SetStaticMesh(ConeFinder.Object);
	}
	Rim->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Rim->SetCastShadow(false);
	Rim->SetCanEverAffectNavigation(false);

	Debris = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Debris"));
	Debris->SetupAttachment(Root);
	if (CubeFinder.Succeeded())
	{
		Debris->SetStaticMesh(CubeFinder.Object);
	}
	Debris->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Debris->SetCastShadow(false);
	Debris->SetCanEverAffectNavigation(false);

	VaultVolume = CreateDefaultSubobject<UBoxComponent>(TEXT("VaultVolume"));
	VaultVolume->SetupAttachment(Root);
	VaultVolume->SetCollisionEnabled(ECollisionEnabled::NoCollision); // until the pane is gone
	VaultVolume->SetCanEverAffectNavigation(false);
	VaultVolume->SetHiddenInGame(true);

	ApplyPaneSize();
}

void AMABreakableWindowActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME_CONDITION(AMABreakableWindowActor, PaneSizeCm, COND_InitialOnly);
	DOREPLIFETIME(AMABreakableWindowActor, bShattered);
	DOREPLIFETIME(AMABreakableWindowActor, ShatterSeed);
	DOREPLIFETIME(AMABreakableWindowActor, ShatterPoint);
	DOREPLIFETIME(AMABreakableWindowActor, ShatterDir);
	DOREPLIFETIME(AMABreakableWindowActor, bShardsCleared);
}

AMABreakableWindowActor* AMABreakableWindowActor::SpawnPane(UWorld* World, const FTransform& At, const FVector2D& SizeCm)
{
	if (!World)
	{
		return nullptr;
	}
	AMABreakableWindowActor* Window = World->SpawnActorDeferred<AMABreakableWindowActor>(StaticClass(), At, nullptr, nullptr,
		ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (Window)
	{
		Window->PaneSizeCm = SizeCm;
		Window->FinishSpawning(At);
	}
	return Window;
}

void AMABreakableWindowActor::SetPaneSize(const FVector2D& SizeCm)
{
	PaneSizeCm = SizeCm;
	ApplyPaneSize();
}

void AMABreakableWindowActor::ApplyPaneSize()
{
	const float W = FMath::Max(10.f, static_cast<float>(PaneSizeCm.X));
	const float H = FMath::Max(10.f, static_cast<float>(PaneSizeCm.Y));
	if (Pane)
	{
		Pane->SetRelativeScale3D(FVector(PaneThicknessCm / 100.f, W / 100.f, H / 100.f)); // the engine's cube is 100 cm
	}
	if (VaultVolume)
	{
		VaultVolume->SetBoxExtent(FVector(VaultHalfDepthCm, W * 0.5f, H * 0.5f));
	}
}

void AMABreakableWindowActor::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyPaneSize();
}

UMaterialInterface* AMABreakableWindowActor::Glass()
{
	if (!GlassLoaded)
	{
		GlassLoaded = GlassMaterial.LoadSynchronous();
		if (!GlassLoaded)
		{
			GlassLoaded = LoadObject<UMaterialInterface>(nullptr, TEXT("/NightGlass/Materials/MI_NG_Window.MI_NG_Window"));
		}
	}
	return GlassLoaded;
}

void AMABreakableWindowActor::BeginPlay()
{
	Super::BeginPlay();
	ApplyPaneSize();
	if (UMaterialInterface* Material = Glass())
	{
		Pane->SetMaterial(0, Material);
		Rim->SetMaterial(0, Material);
	}
	// A bullet hole decal / impact sound reads the surface from the physical material.
	if (UPhysicalMaterial* PM = LoadObject<UPhysicalMaterial>(nullptr, TEXT("/Game/Authored/Physics/PM_Glass.PM_Glass")))
	{
		Pane->SetPhysMaterialOverride(PM);
	}
	if (HasAuthority())
	{
		Pane->OnComponentHit.AddDynamic(this, &AMABreakableWindowActor::OnPaneHit);
		// Idle windows cost the net nothing: asleep until one breaks. A client that joins later still gets the state once.
		if (!bShattered)
		{
			SetNetDormancy(DORM_DormantAll);
		}
	}
	// The state may have arrived before BeginPlay (a late joiner): the silent apply is idempotent.
	ApplyShatteredState();
}

FVector2D AMABreakableWindowActor::LocalPaneSpot(const FVector& WorldPoint) const
{
	const FVector Local = GetActorTransform().InverseTransformPosition(WorldPoint);
	const float HW = static_cast<float>(PaneSizeCm.X) * 0.5f;
	const float HH = static_cast<float>(PaneSizeCm.Y) * 0.5f;
	return FVector2D(FMath::Clamp(Local.Y, -HW, HW), FMath::Clamp(Local.Z, -HH, HH));
}

// ---- Breaking -----------------------------------------------------------------------------------------------------

bool AMABreakableWindowActor::Break(FVector Point, FVector Dir, EMAGlassBreakCause Cause, AActor* Culprit)
{
	if (!HasAuthority() || bShattered)
	{
		return false;
	}
	FlushNetDormancy();
	const FVector2D Spot = LocalPaneSpot(Point);
	const FVector SpotWorld = GetActorTransform().TransformPosition(FVector(0.f, Spot.X, Spot.Y));
	FVector Way = Dir.GetSafeNormal();
	if (Way.IsNearlyZero())
	{
		Way = -GetActorForwardVector();
	}
	ShatterSeed = FMath::Rand() & 0x7fffffff;
	ShatterPoint = SpotWorld;
	ShatterDir = Way;
	bShardsCleared = false;
	bShattered = true;
	ApplyShatteredState(); // the server's own copy (a dedicated server only needs the collision gone)
	Multicast_ShatterCue(ShatterPoint, ShatterDir, ShatterSeed, Cause);

	const FVector Heard = GetActorLocation();
	UAISense_Hearing::ReportNoiseEvent(GetWorld(), Heard, 1.f, Culprit, NoiseRangeCm, TEXT("GlassBreak"));
	// P062: the same break onto the acoustic bus (P055), once, on the authority (Break is server-only): the
	// BreakingGlass calibration (55 m) at this pane's NoiseRangeCm, peak 1. Whatever broke it (bullet, melee,
	// thrown, explosion, vault) makes the same crash; an explosion breaking many panes at once emits one per
	// pane, which the bus's per-frame cap and the director's heat cap already bound.
	if (const UMAAcousticSubsystem* Bus = GetWorld()->GetSubsystem<UMAAcousticSubsystem>())
	{
		UMAAcousticSubsystem::Emit(this, EMAAcousticKind::BreakingGlass, Heard, Culprit, Bus->IsIndoor(Heard), 1.f, NoiseRangeCm * 0.01f);
	}
	if (UMAGlassSubsystem* Glassy = GetWorld()->GetSubsystem<UMAGlassSubsystem>())
	{
		Glassy->OnGlassNoise.Broadcast(Heard, NoiseRangeCm, Culprit);
	}
	OnBroken.Broadcast(this, Cause, Culprit);
	ForceNetUpdate();
	GetWorldTimerManager().SetTimer(SleepTimer, FTimerDelegate::CreateWeakLambda(this, [this]() { SetNetDormancy(DORM_DormantAll); }),
		SleepAfterSeconds, false);
	return true;
}

int32 AMABreakableWindowActor::BreakAllInRadius(UObject* WorldContextObject, FVector Center, float RadiusCm, AActor* Culprit)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::LogAndReturnNull) : nullptr;
	if (!World || World->GetNetMode() == NM_Client)
	{
		return 0;
	}
	TArray<FOverlapResult> Overlaps;
	World->OverlapMultiByObjectType(Overlaps, Center, FQuat::Identity, FCollisionObjectQueryParams(MAPhysics::ECC_Breakable),
		FCollisionShape::MakeSphere(RadiusCm));
	int32 Broken = 0;
	for (const FOverlapResult& Overlap : Overlaps)
	{
		AMABreakableWindowActor* Window = Cast<AMABreakableWindowActor>(Overlap.GetActor());
		if (!Window || Window->bShattered)
		{
			continue;
		}
		const FVector At = Window->GetActorLocation();
		FCollisionQueryParams Query(SCENE_QUERY_STAT(MAGlassBlast), false, Window);
		if (World->LineTraceTestByChannel(Center, At, ECC_Visibility, Query))
		{
			continue; // a wall between the blast and the glass
		}
		if (Window->Break(At, (At - Center).GetSafeNormal(), EMAGlassBreakCause::Explosion, Culprit))
		{
			++Broken;
		}
	}
	return Broken;
}

bool AMABreakableWindowActor::TraceBullet(UObject* WorldContextObject, FVector Start, FVector End, AActor* IgnoredActor, AActor* Culprit,
	float& InOutSpeedScale, FHitResult& OutHit, int32& OutPanesBroken)
{
	OutPanesBroken = 0;
	OutHit = FHitResult();
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::LogAndReturnNull) : nullptr;
	if (!World)
	{
		return false;
	}
	FCollisionQueryParams Query(SCENE_QUERY_STAT(MAGlassBullet), true, IgnoredActor);
	const FVector Dir = (End - Start).GetSafeNormal();
	FVector From = Start;
	for (int32 Pass = 0; Pass < 6; ++Pass)
	{
		FHitResult Hit;
		if (!World->LineTraceSingleByChannel(Hit, From, End, MAPhysics::ECC_Bullet, Query))
		{
			return false; // the round flew its whole way
		}
		AMABreakableWindowActor* Window = Cast<AMABreakableWindowActor>(Hit.GetActor());
		if (!Window)
		{
			OutHit = Hit;
			return true;
		}
		if (Window->HasAuthority() && Window->Break(Hit.ImpactPoint, Dir, EMAGlassBreakCause::Bullet, Culprit))
		{
			++OutPanesBroken;
		}
		InOutSpeedScale *= Window->BulletSpeedRetention;
		if (InOutSpeedScale < Window->MinPenetrationSpeedScale)
		{
			OutHit = Hit;
			return true; // too slow to get through: the pane broke but kept the round
		}
		Query.AddIgnoredActor(Window);
		From = Hit.ImpactPoint + Dir * 0.5f;
	}
	return false;
}

float AMABreakableWindowActor::TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
	const float Taken = Super::TakeDamage(DamageAmount, DamageEvent, EventInstigator, DamageCauser);
	if (!HasAuthority() || bShattered || DamageAmount < MinBreakDamage)
	{
		return Taken;
	}
	FVector Point = GetActorLocation();
	FVector Dir = -GetActorForwardVector();
	EMAGlassBreakCause Cause = EMAGlassBreakCause::Bullet;
	if (DamageEvent.IsOfType(FPointDamageEvent::ClassID))
	{
		const FPointDamageEvent& Point_ = static_cast<const FPointDamageEvent&>(DamageEvent);
		Point = Point_.HitInfo.ImpactPoint.IsNearlyZero() ? Point : FVector(Point_.HitInfo.ImpactPoint);
		Dir = Point_.ShotDirection;
		// A swing comes from a body; a round from a gun or a projectile.
		Cause = Cast<APawn>(DamageCauser) ? EMAGlassBreakCause::Melee : EMAGlassBreakCause::Bullet;
	}
	else if (DamageEvent.IsOfType(FRadialDamageEvent::ClassID))
	{
		const FRadialDamageEvent& Radial = static_cast<const FRadialDamageEvent&>(DamageEvent);
		Dir = (GetActorLocation() - Radial.Origin).GetSafeNormal();
		Cause = EMAGlassBreakCause::Explosion;
	}
	AActor* Who = EventInstigator && EventInstigator->GetPawn() ? static_cast<AActor*>(EventInstigator->GetPawn()) : DamageCauser;
	Break(Point, Dir, Cause, Who);
	return Taken;
}

void AMABreakableWindowActor::OnPaneHit(UPrimitiveComponent* HitComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit)
{
	if (bShattered || !OtherActor || Cast<APawn>(OtherActor) || NormalImpulse.Size() < ThrowBreakImpulse)
	{
		return; // walking into the glass is not a blow; a vault asks (QueryVault)
	}
	Break(Hit.ImpactPoint, -Hit.ImpactNormal, EMAGlassBreakCause::Thrown, OtherActor);
}

// ---- The silent state and the cue ---------------------------------------------------------------------------------

void AMABreakableWindowActor::OnRep_PaneSize()
{
	ApplyPaneSize();
	if (bAppliedShatter)
	{
		BuildRim();
		BuildDebris();
	}
}

void AMABreakableWindowActor::Restore(int32 Seed, const FVector& Point, const FVector& Dir, bool bCleared)
{
	if (!HasAuthority() || bShattered)
	{
		return;
	}
	FlushNetDormancy();
	ShatterSeed = Seed;
	ShatterPoint = Point;
	ShatterDir = Dir;
	bShardsCleared = bCleared;
	bShattered = true;
	ApplyShatteredState();
}

void AMABreakableWindowActor::OnRep_Shattered()
{
	ApplyShatteredState();
}

void AMABreakableWindowActor::OnRep_ShardsCleared()
{
	if (bShardsCleared)
	{
		ApplyShardsCleared();
	}
}

void AMABreakableWindowActor::ApplyShatteredState()
{
	if (!bShattered)
	{
		return;
	}
	if (!bAppliedShatter)
	{
		bAppliedShatter = true;
		Pane->SetCollisionEnabled(ECollisionEnabled::NoCollision); // the next bullet trace goes straight through
		Pane->SetVisibility(false);
		Pane->SetNotifyRigidBodyCollision(false);
		// The empty frame: aimed at with the Interact trace (to vault), overlaps pawns, blocks nothing.
		VaultVolume->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		VaultVolume->SetCollisionObjectType(ECC_PhysicsBody); // the traversal probe must not take the hole for a wall
		VaultVolume->SetCollisionResponseToAllChannels(ECR_Ignore);
		VaultVolume->SetCollisionResponseToChannel(MAPhysics::ECC_Interact, ECR_Block);
		VaultVolume->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
	}
	if (bShardsCleared)
	{
		ApplyShardsCleared();
	}
	else
	{
		BuildRim();
		BuildDebris();
	}
}

void AMABreakableWindowActor::ApplyShardsCleared()
{
	bAppliedCleared = true;
	bRimBuilt = false;
	Rim->ClearInstances();
	Debris->ClearInstances();
}

void AMABreakableWindowActor::BuildRim()
{
	Rim->ClearInstances();
	bRimBuilt = false;
	const UStaticMesh* Mesh = Rim->GetStaticMesh();
	if (IsNetMode(NM_DedicatedServer) || !bShattered || bShardsCleared || !Mesh)
	{
		return;
	}
	const FBoxSphereBounds Bounds = Mesh->GetBounds();
	const FVector Ext(FMath::Max(Bounds.BoxExtent.X, 1.0), FMath::Max(Bounds.BoxExtent.Y, 1.0), FMath::Max(Bounds.BoxExtent.Z, 1.0));
	const float ZMin = static_cast<float>(Bounds.Origin.Z - Ext.Z); // the cone's base, where the tooth is rooted
	const float HW = static_cast<float>(PaneSizeCm.X) * 0.5f;
	const float HH = static_cast<float>(PaneSizeCm.Y) * 0.5f;
	const FVector Hit3 = GetActorTransform().InverseTransformPosition(FVector(ShatterPoint));
	const FVector2D Hit(Hit3.Y, Hit3.Z);
	const float Reach = 0.65f * FMath::Max(HW, HH) * 2.f;

	struct FEdge
	{
		FVector2D From, Along, In;
		float Length;
	};
	const FEdge Edges[4] = {
		{ FVector2D(-HW, -HH), FVector2D(1, 0), FVector2D(0, 1), 2.f * HW },
		{ FVector2D(-HW, HH), FVector2D(1, 0), FVector2D(0, -1), 2.f * HW },
		{ FVector2D(-HW, -HH), FVector2D(0, 1), FVector2D(1, 0), 2.f * HH },
		{ FVector2D(HW, -HH), FVector2D(0, 1), FVector2D(-1, 0), 2.f * HH },
	};
	FRandomStream Random(ShatterSeed);
	TArray<FTransform> Teeth;
	for (const FEdge& Edge : Edges)
	{
		const FVector Inward(0.f, Edge.In.X, Edge.In.Y);
		const FVector Tangent(0.f, Edge.Along.X, Edge.Along.Y);
		const FQuat Base = FRotationMatrix::MakeFromZX(Inward, FVector::XAxisVector).ToQuat();
		float T = Random.FRandRange(0.f, 4.f);
		while (T < Edge.Length && Teeth.Num() < MaxTeeth)
		{
			const float Width = Random.FRandRange(4.f, 11.f);
			const float Centre = T + Width * 0.5f;
			if (Centre > Edge.Length)
			{
				break;
			}
			const FVector2D On = Edge.From + Edge.Along * Centre;
			const float Near = FMath::Clamp(1.f - static_cast<float>(FVector2D::Distance(On, Hit)) / Reach, 0.f, 1.f); // longer where it was struck
			const float Length = FMath::Min(Random.FRandRange(2.f, 9.f) * (1.f + 2.2f * Near), 0.45f * FMath::Min(HW, HH) * 2.f);
			const float TiltIn = FMath::DegreesToRadians(Random.FRandRange(-20.f, 20.f));
			const float TiltOut = FMath::DegreesToRadians(Random.FRandRange(-10.f, 10.f));
			const bool bGap = Random.FRand() < 0.1f;
			T += Width * Random.FRandRange(0.55f, 0.95f);
			if (bGap)
			{
				continue;
			}
			const FQuat Rotation = FQuat(Tangent, TiltOut) * FQuat(FVector::XAxisVector, TiltIn) * Base;
			const FVector Scale(0.25f / (2.f * Ext.X), Width / (2.f * Ext.Y), Length / (2.f * Ext.Z));
			const FVector Root = FVector(0.f, On.X, On.Y) - Inward; // rooted 1 cm into the frame
			Teeth.Add(FTransform(Rotation, Root - Rotation.RotateVector(FVector(0.f, 0.f, ZMin * Scale.Z)), Scale));
		}
	}
	Rim->AddInstances(Teeth, false, false, false);
	bRimBuilt = true;
}

void AMABreakableWindowActor::BuildDebris()
{
	Debris->ClearInstances();
	if (IsNetMode(NM_DedicatedServer) || !bShattered || bShardsCleared || !Debris->GetStaticMesh() || !GetWorld())
	{
		return;
	}
	// The floor under the pane, found locally (the same world on every machine).
	const FVector Centre = GetActorLocation();
	const float HW = static_cast<float>(PaneSizeCm.X) * 0.5f;
	const float HH = static_cast<float>(PaneSizeCm.Y) * 0.5f;
	FHitResult Floor;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(MAGlassFloor), false, this);
	const bool bFloor = GetWorld()->LineTraceSingleByChannel(Floor, Centre, Centre - FVector(0.f, 0.f, HH + 300.f), ECC_Visibility, Query);
	const float FloorZ = bFloor ? static_cast<float>(Floor.ImpactPoint.Z) + 0.3f : static_cast<float>(Centre.Z) - HH - 20.f;

	FRandomStream Random(ShatterSeed ^ 0x2545F491);
	TArray<FTransform> Chips;
	for (int32 i = 0; i < DebrisChips; ++i)
	{
		const FVector Local(Random.FRandRange(-45.f, 80.f), Random.FRandRange(-HW, HW) * 0.95f, 0.f);
		FVector At = GetActorTransform().TransformPosition(Local);
		At.Z = FloorZ;
		const FQuat Rotation(FVector::UpVector, FMath::DegreesToRadians(Random.FRandRange(0.f, 360.f)));
		const FVector Size(Random.FRandRange(3.f, 9.f), Random.FRandRange(2.f, 6.f), 0.25f);
		Chips.Add(FTransform(Rotation, At, Size * 0.01f));
	}
	Debris->AddInstances(Chips, false, true, false);
	if (UMaterialInterface* Material = Glass())
	{
		Debris->SetMaterial(0, Material);
	}
}

void AMABreakableWindowActor::Multicast_ShatterCue_Implementation(FVector_NetQuantize10 Point, FVector_NetQuantizeNormal Dir, int32 Seed, EMAGlassBreakCause Cause)
{
	if (IsNetMode(NM_DedicatedServer))
	{
		return;
	}
	ApplyShatteredState(); // normally the RepNotify has done it; idempotent
	PlayCue(FVector(Point), FVector(Dir), Seed);
}

void AMABreakableWindowActor::PlayCue(const FVector& Point, const FVector& Dir, int32 Seed)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	if (UMAGlassSubsystem* Glassy = World->GetSubsystem<UMAGlassSubsystem>())
	{
		Glassy->SpawnShardBurst(GetActorLocation(), GetActorForwardVector(), PaneSizeCm, Point, Dir, Seed, ShardBurstCount, Glass());
	}
	if (UObject* System = ShardBurstSystem.LoadSynchronous())
	{
		SpawnNiagaraPooled(World, System, Point, (-Dir).Rotation());
	}

	MASound::Play(this, TEXT("WindowShatter"), Point);
}

// ---- Vaulting -----------------------------------------------------------------------------------------------------

float AMABreakableWindowActor::RollCutChance(bool bBrokeIt) const
{
	return bBrokeIt ? CutChanceFreshBreak : (bShardsCleared ? CutChanceCleared : CutChanceShards);
}

FMAWindowVaultInfo AMABreakableWindowActor::QueryVault(AActor* Vaulter, bool bBreakIfIntact)
{
	FMAWindowVaultInfo Info;
	if (!bShattered)
	{
		if (!bBreakIfIntact || !HasAuthority())
		{
			return Info;
		}
		const FVector From = Vaulter ? Vaulter->GetActorLocation() : GetActorLocation() + GetActorForwardVector() * 50.f;
		Break(GetActorLocation(), -GetActorForwardVector() * FMath::Sign(static_cast<float>(FVector::DotProduct(From - GetActorLocation(), GetActorForwardVector())) + 0.001f),
			EMAGlassBreakCause::Vault, Vaulter);
		Info.bBrokeIt = bShattered;
	}
	if (!bShattered)
	{
		return Info;
	}
	Info.bAllowed = true;
	Info.CutChance = RollCutChance(Info.bBrokeIt);
	const FVector Normal = GetActorForwardVector();
	const float Side = (Vaulter && FVector::DotProduct(Vaulter->GetActorLocation() - GetActorLocation(), Normal) < 0.f) ? -1.f : 1.f;
	const FVector Sill = GetActorLocation() - FVector(0.f, 0.f, static_cast<float>(PaneSizeCm.Y) * 0.5f);
	Info.Entry = Sill + Normal * Side * 60.f;
	Info.Exit = Sill - Normal * Side * 60.f;
	return Info;
}

bool AMABreakableWindowActor::CompleteVault(AActor* Vaulter, bool bBrokeIt)
{
	if (!HasAuthority() || !bShattered || !Vaulter)
	{
		return false;
	}
	if (FMath::FRand() >= RollCutChance(bBrokeIt))
	{
		return false;
	}
	OnVaultCut.Broadcast(this, Vaulter, FMath::FRandRange(0.3f, 1.f));
	return true;
}

bool AMABreakableWindowActor::FindWayThrough(const APawn& User, FVector& OutApex, FVector& OutLanding) const
{
	const ACharacter* Body = Cast<ACharacter>(&User);
	const FVector Local = GetActorTransform().InverseTransformPosition(User.GetActorLocation());
	if (!Body || FMath::Abs(Local.X) > SillStandCm || FMath::Abs(Local.Y) > PaneSizeCm.X * 0.5)
	{
		return false; // not in front of the opening
	}
	const float FeetZ = Body->GetActorLocation().Z - Body->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const float Sill = GetActorLocation().Z - PaneSizeCm.Y * 0.5 - FeetZ;
	if (Sill < SillHeightCm[0] || Sill > SillHeightCm[1])
	{
		return false;
	}
	FMATraversalParams Params;
	Params.MinHeight = SillHeightCm[0];
	// Not the highest sill there is: the probe takes what stands just over its MaxHeight for a wall, and seen from a
	// floor higher than the street's that is the lintel of a low window.
	Params.MaxHeight = Sill + 10.f;
	FMATraversalResult Way;
	const FVector Through = GetActorForwardVector() * (Local.X > 0.0 ? -1.0 : 1.0);
	if (!FMATraversalProbe::FindVaultOrMantleLedge(Body, Through, Params, Way) || Way.Kind != EMATraversalKind::Vault
		|| GetActorTransform().InverseTransformPosition(Way.WarpLanding).X * Local.X >= 0.0)
	{
		return false; // no sill to get over, no floor beyond it, or it lands on this side of the glass
	}
	OutApex = Way.WarpApex;
	OutLanding = Way.WarpLanding;
	return true;
}

void AMABreakableWindowActor::GetInteractions(const APawn& User, TArray<FMAInteractionOption>& Out) const
{
	const IMATraverser* Body = Cast<IMATraverser>(&User);
	FVector Apex, Landing;
	if (!Body || Body->IsTraversing() || !FindWayThrough(User, Apex, Landing))
	{
		return;
	}
	FMAInteractionOption& Option = Out.AddDefaulted_GetRef();
	Option.Verb = VerbClimbThrough;
	Option.Prompt = NSLOCTEXT("MAInteract", "ClimbThrough", "Climb through");
	// the part of the opening in front of the survivor: a wide shop window is looked at where one stands
	const double Half = FMath::Max(0.0, PaneSizeCm.X * 0.5 - 45.0);
	const double Y = FMath::Clamp(GetActorTransform().InverseTransformPosition(User.GetActorLocation()).Y, -Half, Half);
	const double Up = PaneSizeCm.Y * 0.5;
	Option.Bounds = FBox(FVector(-2.0, Y - 45.0, -Up), FVector(2.0, Y + 45.0, Up)).TransformBy(GetActorTransform());
}

bool AMABreakableWindowActor::ExecuteInteraction(APawn& User, FName Verb, int32 Index)
{
	IMATraverser* Body = Cast<IMATraverser>(&User);
	FVector Apex, Landing;
	if (Verb != VerbClimbThrough || !Body || !FindWayThrough(User, Apex, Landing))
	{
		return false;
	}
	const FMAWindowVaultInfo Info = QueryVault(&User, true);
	if (!Info.bAllowed || !Body->GoThrough(*this, Apex, Landing))
	{
		return false;
	}
	FTimerHandle Over;
	GetWorldTimerManager().SetTimer(Over, FTimerDelegate::CreateWeakLambda(this,
		[this, Who = TWeakObjectPtr<APawn>(&User), bBrokeIt = Info.bBrokeIt]()
		{
			if (Who.IsValid())
			{
				const bool bCut = CompleteVault(Who.Get(), bBrokeIt);
				UE_LOG(LogMAWindow, Display, TEXT("WINDOW %s over %s%s: %s"), *Who->GetName(), *GetName(),
					bBrokeIt ? TEXT(" (broke it)") : TEXT(""), bCut ? TEXT("cut") : TEXT("not cut"));
			}
		}), SillSeconds, false);
	return true;
}

bool AMABreakableWindowActor::ClearShards()
{
	if (!HasAuthority() || !bShattered || bShardsCleared)
	{
		return false;
	}
	FlushNetDormancy();
	bShardsCleared = true;
	ApplyShardsCleared();
	ForceNetUpdate();
	GetWorldTimerManager().SetTimer(SleepTimer, FTimerDelegate::CreateWeakLambda(this, [this]() { SetNetDormancy(DORM_DormantAll); }),
		SleepAfterSeconds, false);
	return true;
}

// ==== UMAGlassSubsystem ==============================================================================================

bool UMAGlassSubsystem::DoesSupportWorldType(const EWorldType::Type Type) const
{
	return Type == EWorldType::Game || Type == EWorldType::PIE;
}

void UMAGlassSubsystem::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	if (UNightGunEvents* Events = World.GetSubsystem<UNightGunEvents>())
	{
		Events->OnGunEvent.AddDynamic(this, &UMAGlassSubsystem::OnGunEvent);
		bBound = true;
	}
}

void UMAGlassSubsystem::Deinitialize()
{
	if (bBound && GetWorld())
	{
		if (UNightGunEvents* Events = GetWorld()->GetSubsystem<UNightGunEvents>())
		{
			Events->OnGunEvent.RemoveDynamic(this, &UMAGlassSubsystem::OnGunEvent);
		}
	}
	bBound = false;
	if (Host)
	{
		Host->Destroy();
		Host = nullptr;
	}
	Pool = nullptr;
	Shards.Reset();
	Super::Deinitialize();
}

void UMAGlassSubsystem::OnGunEvent(const FNightGunEvent& Event)
{
	if (Event.Type != ENightGunEvent::Impact)
	{
		return;
	}
	AMABreakableWindowActor* Window = Cast<AMABreakableWindowActor>(Event.HitActor.Get());
	if (!Window || !Window->HasAuthority())
	{
		return;
	}
	// The round that struck the pane is NightGuns' (its trace stops here); later rounds pass through the broken frame.
	const FVector Normal = Event.Transform.GetRotation().GetForwardVector();
	Window->Break(Event.Transform.GetLocation(), -Normal, EMAGlassBreakCause::Bullet, Event.Shooter);
}

bool UMAGlassSubsystem::IsTickable() const
{
	return Super::IsTickable() && (Shards.Num() > 0 || LastDrawn > 0);
}

TStatId UMAGlassSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMAGlassSubsystem, STATGROUP_Tickables);
}

void UMAGlassSubsystem::EnsurePool(UMaterialInterface* Glass)
{
	if (Pool && Host)
	{
		return;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	if (!Cube)
	{
		Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	}
	if (!Cube)
	{
		return;
	}
	FActorSpawnParameters Params;
	Params.ObjectFlags |= RF_Transient;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Host = World->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity, Params);
	if (!Host)
	{
		return;
	}
	USceneComponent* Root = NewObject<USceneComponent>(Host, TEXT("GlassPoolRoot"));
	Host->SetRootComponent(Root);
	Root->RegisterComponent();
	Pool = NewObject<UInstancedStaticMeshComponent>(Host, TEXT("GlassPool"));
	Pool->SetStaticMesh(Cube);
	if (Glass)
	{
		Pool->SetMaterial(0, Glass);
	}
	Pool->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Pool->SetCastShadow(false);
	Pool->SetCanEverAffectNavigation(false);
	Pool->SetupAttachment(Root);
	Pool->RegisterComponent();
	TArray<FTransform> Parked;
	Parked.Init(FTransform(FQuat::Identity, Park, FVector(0.001)), Capacity);
	Pool->AddInstances(Parked, false, true, false);
	LastDrawn = 0;
}

void UMAGlassSubsystem::SpawnShardBurst(const FVector& Center, const FVector& Normal, const FVector2D& SizeCm, const FVector& Point,
	const FVector& Dir, int32 Seed, int32 Count, UMaterialInterface* Glass)
{
	UWorld* World = GetWorld();
	if (!World || World->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	if (!Pool)
	{
		Park = Center;
	}
	EnsurePool(Glass);
	Count = FMath::Min(Count, Capacity - Shards.Num());
	if (!Pool || Count <= 0)
	{
		return;
	}
	FHitResult Floor;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(MAGlassBurstFloor), false);
	const bool bFloor = World->LineTraceSingleByChannel(Floor, Center, Center - FVector(0.f, 0.f, SizeCm.Y * 0.5 + 500.0), ECC_Visibility, Query);
	const float FloorZ = bFloor ? static_cast<float>(Floor.ImpactPoint.Z) + 0.3f : static_cast<float>(Center.Z - SizeCm.Y * 0.5) - 20.f;

	const FVector Right = FVector::CrossProduct(FVector::UpVector, Normal).GetSafeNormal();
	const FVector Blow = Dir.GetSafeNormal();
	const float HitY = static_cast<float>(FVector::DotProduct(Point - Center, Right));
	const float HitZ = static_cast<float>(Point.Z - Center.Z);
	FRandomStream Random(Seed ^ 0x5bd1e995);
	for (int32 i = 0; i < Count; ++i)
	{
		FShard S;
		float Y = Random.FRandRange(-0.5f, 0.5f) * static_cast<float>(SizeCm.X);
		float Z = Random.FRandRange(-0.5f, 0.5f) * static_cast<float>(SizeCm.Y);
		const float Pull = 0.35f * Random.FRand(); // a share of the shards come from where it was struck
		Y = FMath::Lerp(Y, HitY, Pull);
		Z = FMath::Lerp(Z, HitZ, Pull);
		S.At = Center + Right * Y + FVector::UpVector * Z;
		S.Velocity = Blow * Random.FRandRange(120.f, 420.f) + Right * Random.FRandRange(-170.f, 170.f) + FVector::UpVector * Random.FRandRange(-40.f, 150.f);
		S.Size = FVector(Random.FRandRange(2.f, 7.f), Random.FRandRange(2.f, 7.f), 0.25f);
		S.Rotation = Random.GetUnitVector().ToOrientationQuat();
		S.SpinAxis = Random.GetUnitVector();
		S.SpinRate = Random.FRandRange(4.f, 14.f);
		S.FloorZ = FloorZ;
		S.Life = Random.FRandRange(1.2f, 2.4f);
		Shards.Add(S);
	}
}

void UMAGlassSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	const float Dt = FMath::Min(DeltaTime, 0.1f);
	for (int32 i = Shards.Num() - 1; i >= 0; --i)
	{
		FShard& S = Shards[i];
		S.Age += Dt;
		if (S.RestedFor < 0.f)
		{
			S.Velocity.Z -= 980.f * Dt;
			S.Velocity *= FMath::Max(0.f, 1.f - 0.6f * Dt);
			S.At += S.Velocity * Dt;
			S.Rotation = (FQuat(S.SpinAxis, S.SpinRate * Dt) * S.Rotation).GetNormalized();
			if (S.At.Z <= S.FloorZ && S.Velocity.Z < 0.f)
			{
				S.At.Z = S.FloorZ;
				S.RestedFor = 0.f;
				S.Rotation = FQuat(FVector::UpVector, FMath::DegreesToRadians(S.Rotation.Rotator().Yaw)); // lies flat
			}
		}
		else
		{
			S.RestedFor += Dt;
		}
		if (S.RestedFor >= 0.4f || S.Age >= S.Life + 2.f)
		{
			Shards.RemoveAtSwap(i, EAllowShrinking::No); // the static chips of the debris are what stays on the floor
		}
	}
	if (!Pool)
	{
		return;
	}
	const int32 Now = Shards.Num();
	const int32 Draw = FMath::Max(Now, LastDrawn);
	TArray<FTransform> Out;
	Out.Reserve(Draw);
	for (int32 i = 0; i < Draw; ++i)
	{
		if (i < Now)
		{
			const FShard& S = Shards[i];
			const float Fade = S.RestedFor < 0.f ? 1.f : FMath::Clamp(1.f - (S.RestedFor - 0.15f) / 0.25f, 0.f, 1.f);
			Out.Add(FTransform(S.Rotation, S.At, S.Size * (0.01f * Fade)));
		}
		else
		{
			Out.Add(FTransform(FQuat::Identity, Park, FVector(0.001)));
		}
	}
	if (Draw > 0)
	{
		Pool->BatchUpdateInstancesTransforms(0, Out, true, true, true);
	}
	LastDrawn = Now;
}
