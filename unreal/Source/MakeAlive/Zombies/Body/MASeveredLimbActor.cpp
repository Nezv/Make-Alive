#include "Zombies/Body/MASeveredLimbActor.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "PhysicsEngine/BodySetup.h"
#include "TimerManager.h"

DEFINE_LOG_CATEGORY_STATIC(LogMASeveredLimb, Log, All);

namespace
{
	constexpr float KWatchSeconds = 0.25f;
	constexpr float KRestWatchSeconds = 1.f;
	constexpr float KShapeHalfHeightUU = 50.f; // /Engine/BasicShapes: a cylinder 100 tall, 100 across; a ball 100 across

	/** One world's limbs. */
	struct FLimbPool
	{
		TArray<TWeakObjectPtr<AMASeveredLimbActor>> Actors;
	};

	TMap<TWeakObjectPtr<UWorld>, FLimbPool> GLimbPools;
	uint32 GLimbSerial = 0;

	float PickNumber(const TArray<float>& List, int32 Index, float Fallback)
	{
		return List.IsValidIndex(Index) ? List[Index] : Fallback;
	}

	UStaticMesh* LoadEngineShape(bool bBall)
	{
		return LoadObject<UStaticMesh>(nullptr, bBall ? TEXT("/Engine/BasicShapes/Sphere.Sphere") : TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	}

	bool HasSimpleCollision(const UStaticMesh* Mesh)
	{
		const UBodySetup* Body = Mesh ? Mesh->GetBodySetup() : nullptr;
		return Body && Body->AggGeom.GetElementCount() > 0;
	}
}

AMASeveredLimbActor::AMASeveredLimbActor()
{
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = false; // cosmetic: every machine makes its own from the replicated mask
	SetCanBeDamaged(false);

	Piece = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Piece"));
	SetRootComponent(Piece);
	Piece->SetMobility(EComponentMobility::Movable);
	Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Piece->SetGenerateOverlapEvents(false);
	Piece->SetCanEverAffectNavigation(false);
	Piece->SetVisibility(false);
	Piece->PrimaryComponentTick.bCanEverTick = false;

	Cap = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Cap"));
	Cap->SetupAttachment(Piece);
	Cap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Cap->SetGenerateOverlapEvents(false);
	Cap->SetCanEverAffectNavigation(false);
	Cap->SetVisibility(false);
	Cap->PrimaryComponentTick.bCanEverTick = false;
}

void AMASeveredLimbActor::EndPlay(const EEndPlayReason::Type Reason)
{
	ClearTimer();
	Super::EndPlay(Reason);
}

// ---------------------------------------------------------------------------------------------------------------------
// Pool

AMASeveredLimbActor* AMASeveredLimbActor::SpawnLimb(UWorld* World, TSubclassOf<AMASeveredLimbActor> Class, const FMASeveredLimbLaunch& Launch)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer)
	{
		return nullptr; // nobody to see it
	}
	UClass* WantedClass = Class ? Class.Get() : AMASeveredLimbActor::StaticClass();

	// Forget the worlds and the actors that are gone.
	for (auto It = GLimbPools.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid())
		{
			It.RemoveCurrent();
		}
	}
	FLimbPool& Pool = GLimbPools.FindOrAdd(World);
	Pool.Actors.RemoveAll([](const TWeakObjectPtr<AMASeveredLimbActor>& A) { return !A.IsValid(); });

	const int32 Limit = FMath::Max(1, GetDefault<AMASeveredLimbActor>(WantedClass)->MaxActive);
	AMASeveredLimbActor* Pick = nullptr;
	AMASeveredLimbActor* Oldest = nullptr;
	int32 OfClass = 0;
	for (const TWeakObjectPtr<AMASeveredLimbActor>& Weak : Pool.Actors)
	{
		AMASeveredLimbActor* A = Weak.Get();
		if (!A || A->GetClass() != WantedClass)
		{
			continue;
		}
		++OfClass;
		if (!A->bInUse)
		{
			Pick = A;
			break;
		}
		if (!Oldest || A->UseSerial < Oldest->UseSerial)
		{
			Oldest = A;
		}
	}

	if (!Pick && OfClass < Limit)
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Pick = World->SpawnActor<AMASeveredLimbActor>(WantedClass, FTransform(FRotator::ZeroRotator, Launch.CutLocation), Params);
		if (Pick)
		{
			Pool.Actors.Add(Pick);
		}
	}
	if (!Pick)
	{
		Pick = Oldest; // the pool is full: the limb that has lain there longest goes
	}
	if (!Pick)
	{
		UE_LOG(LogMASeveredLimb, Warning, TEXT("Could not make a severed limb of %s"), *GetNameSafe(WantedClass));
		return nullptr;
	}

	Pick->UseSerial = ++GLimbSerial;
	Pick->Launch(Launch);
	return Pick;
}

void AMASeveredLimbActor::RecycleAll(UWorld* World)
{
	if (const FLimbPool* Pool = GLimbPools.Find(World))
	{
		for (const TWeakObjectPtr<AMASeveredLimbActor>& Weak : Pool->Actors)
		{
			if (AMASeveredLimbActor* A = Weak.Get())
			{
				A->Park();
			}
		}
	}
}

int32 AMASeveredLimbActor::GetActiveCount(UWorld* World)
{
	int32 Count = 0;
	if (const FLimbPool* Pool = GLimbPools.Find(World))
	{
		for (const TWeakObjectPtr<AMASeveredLimbActor>& Weak : Pool->Actors)
		{
			const AMASeveredLimbActor* A = Weak.Get();
			Count += (A && A->bInUse) ? 1 : 0;
		}
	}
	return Count;
}

// ---------------------------------------------------------------------------------------------------------------------
// Life

void AMASeveredLimbActor::ClearTimer()
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(WatchTimer);
	}
}

void AMASeveredLimbActor::SetPhysicsLive(bool bLive)
{
	if (!Piece)
	{
		return;
	}
	if (bLive)
	{
		// The world and nothing else: it must not shove a pawn or a corpse, and it ignores every trace.
		Piece->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		Piece->SetCollisionObjectType(ECC_PhysicsBody);
		Piece->SetCollisionResponseToAllChannels(ECR_Ignore);
		Piece->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
		Piece->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
		Piece->SetSimulatePhysics(true);
	}
	else
	{
		Piece->SetSimulatePhysics(false);
	}
}

void AMASeveredLimbActor::Park()
{
	ClearTimer();
	bInUse = false;
	bAsleep = false;
	if (Piece)
	{
		Piece->SetSimulatePhysics(false);
		Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Piece->SetVisibility(false, /*bPropagateToChildren=*/true);
	}
	if (Cap)
	{
		Cap->SetVisibility(false);
	}
	TintMaterials.Reset();
}

void AMASeveredLimbActor::Sleep(bool bForce)
{
	bAsleep = true;
	if (!Piece)
	{
		return;
	}
	if (bForce)
	{
		Piece->SetSimulatePhysics(false); // still tumbling after MaxAwakeSeconds: stays where it is
	}
	else
	{
		Piece->PutRigidBodyToSleep();
	}
	// A limb at rest only has its lifetime and the floor to watch.
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().SetTimer(WatchTimer, this, &AMASeveredLimbActor::Watch, KRestWatchSeconds, true);
	}
}

void AMASeveredLimbActor::Watch()
{
	UWorld* World = GetWorld();
	if (!bInUse || !World || !Piece)
	{
		ClearTimer();
		return;
	}
	AgeSeconds += bAsleep ? KRestWatchSeconds : KWatchSeconds;

	// It fell through the world: gone at once (never let a runaway body fall forever).
	if (GetActorLocation().Z < StartZ - KillBelowCm || AgeSeconds >= LifetimeSeconds)
	{
		Park();
		return;
	}
	if (bAsleep || AgeSeconds < SleepAfterSeconds)
	{
		return;
	}
	const bool bAtRest = Piece->GetPhysicsLinearVelocity().Size() <= RestLinearSpeedCmS
		&& Piece->GetPhysicsAngularVelocityInDegrees().Size() <= RestAngularSpeedDeg;
	if (bAtRest)
	{
		Sleep(/*bForce=*/false);
	}
	else if (AgeSeconds >= MaxAwakeSeconds)
	{
		Sleep(/*bForce=*/true);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Launch

void AMASeveredLimbActor::ApplyTints(const FMASeveredLimbLaunch& L)
{
	TintMaterials.Reset();
	if (!Piece)
	{
		return;
	}
	// Sleeve or trouser leg for the arms and legs, skin for the head.
	const FLinearColor Main = L.Limb == EMAZombieLimb::Head ? L.SkinTint : L.FabricTint;
	const int32 Slots = Piece->GetNumMaterials();
	for (int32 I = 0; I < Slots; ++I)
	{
		if (UMaterialInstanceDynamic* Mid = Piece->CreateDynamicMaterialInstance(I))
		{
			Mid->SetVectorParameterValue(TEXT("Color"), Main);
			Mid->SetVectorParameterValue(TEXT("FabricTint"), L.FabricTint);
			Mid->SetVectorParameterValue(TEXT("SkinTint"), L.SkinTint);
			TintMaterials.Add(Mid);
		}
	}
}

void AMASeveredLimbActor::Launch(const FMASeveredLimbLaunch& L)
{
	UWorld* World = GetWorld();
	if (!World || !Piece || !Cap)
	{
		return;
	}
	Park(); // from nothing: no timer, no simulation, whatever the last limb left behind

	const int32 LimbIndex = static_cast<int32>(L.Limb);
	const bool bHead = L.Limb == EMAZombieLimb::Head;
	const FVector Axis = L.Axis.IsNearlyZero() ? FVector::UpVector : L.Axis.GetSafeNormal();
	const float Length = L.LengthCm > 0.f ? L.LengthCm : PickNumber(DefaultLengthsCm, LimbIndex, 50.f);
	const float Radius = L.RadiusCm > 0.f ? L.RadiusCm : PickNumber(DefaultRadiiCm, LimbIndex, 5.f);
	const float Mass = FMath::Max(0.2f, PickNumber(MassesKg, LimbIndex, 3.f));

	// ---- The piece: authored when there is one with collision, else the engine shape sized to the limb
	UStaticMesh* Shape = nullptr;
	const TMap<EMAZombieLimb, TSoftObjectPtr<UStaticMesh>>& Authored = L.bMale ? AuthoredPiecesMale : AuthoredPiecesFemale;
	if (const TSoftObjectPtr<UStaticMesh>* Found = Authored.Find(L.Limb))
	{
		if (!Found->IsNull())
		{
			UStaticMesh* Loaded = Found->LoadSynchronous();
			Shape = HasSimpleCollision(Loaded) ? Loaded : nullptr;
		}
	}
	bShapeFallback = Shape == nullptr;
	if (bShapeFallback)
	{
		Shape = LoadEngineShape(bHead);
	}
	if (!Shape)
	{
		UE_LOG(LogMASeveredLimb, Warning, TEXT("No mesh for a severed %d: not launched"), LimbIndex);
		return;
	}

	FVector Location;
	FRotator Rotation;
	FVector Scale = FVector::OneVector;
	if (bShapeFallback)
	{
		Location = L.CutLocation + Axis * (Length * 0.5f);
		Rotation = FRotationMatrix::MakeFromZ(Axis).Rotator();
		Scale = FVector(Radius / KShapeHalfHeightUU, Radius / KShapeHalfHeightUU, Length / (2.f * KShapeHalfHeightUU));
	}
	else
	{
		Location = L.CutLocation;
		Rotation = FRotationMatrix::MakeFromZ(-Axis).Rotator(); // +Z of the authored piece points back at the body
	}

	Piece->SetStaticMesh(Shape);
	Piece->SetWorldScale3D(Scale);
	SetActorLocationAndRotation(Location, Rotation, false, nullptr, ETeleportType::ResetPhysics);
	Piece->SetWorldScale3D(Scale);
	Piece->SetVisibility(true);
	Piece->SetMassOverrideInKg(NAME_None, Mass, true);
	ApplyTints(L);

	// ---- The cap on the cut end (the same frame as the piece's origin; the engine shape's cut end is its -Z end)
	const TMap<EMAZombieLimb, TSoftObjectPtr<UStaticMesh>>& Caps = L.bMale ? CapMeshesMale : CapMeshesFemale;
	UStaticMesh* CapShape = nullptr;
	if (const TSoftObjectPtr<UStaticMesh>* Found = Caps.Find(L.Limb))
	{
		CapShape = Found->IsNull() ? nullptr : Found->LoadSynchronous();
	}
	if (CapShape)
	{
		Cap->SetStaticMesh(CapShape);
		if (bShapeFallback)
		{
			// Undo the piece's scale so the cap keeps its own size, and turn it round: its +Z points out of the piece.
			Cap->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -KShapeHalfHeightUU), FRotator(180.f, 0.f, 0.f));
			Cap->SetRelativeScale3D(FVector(1.f / Scale.X, 1.f / Scale.Y, 1.f / Scale.Z));
		}
		else
		{
			Cap->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
			Cap->SetRelativeScale3D(FVector::OneVector);
		}
		Cap->SetVisibility(true);
	}
	else
	{
		Cap->SetVisibility(false);
	}

	// ---- Throw it
	FVector Direction = L.Impulse.GetSafeNormal();
	float Speed = MinLaunchSpeedCmS;
	if (Direction.IsNearlyZero())
	{
		Direction = L.OutwardDirection.GetSafeNormal();
	}
	else
	{
		Speed = FMath::Clamp(L.Impulse.Size() / Mass, MinLaunchSpeedCmS, MaxLaunchSpeedCmS);
	}
	const FVector Velocity = L.InheritedVelocity + Direction * Speed + FVector(0.f, 0.f, UpKickCmS);
	const FVector SpinAxis = FMath::VRand();
	const FVector Spin = SpinAxis * FMath::FRandRange(MinSpinDegS, MaxSpinDegS);

	StartZ = Location.Z;
	AgeSeconds = 0.f;
	bAsleep = false;
	bInUse = true;

	SetPhysicsLive(true);
	Piece->SetPhysicsLinearVelocity(Velocity);
	Piece->SetPhysicsAngularVelocityInDegrees(Spin);

	World->GetTimerManager().SetTimer(WatchTimer, this, &AMASeveredLimbActor::Watch, KWatchSeconds, true);
}
