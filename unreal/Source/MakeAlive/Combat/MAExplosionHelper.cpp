#include "Combat/MAExplosionHelper.h"

#include "Components/PrimitiveComponent.h"
#include "Components/SceneComponent.h"
#include "EngineUtils.h"
#include "GameFramework/DamageType.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "StreetAcousticsSubsystem.h"
#include "Net/UnrealNetwork.h"
#include "Perception/AISense_Hearing.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Sound/SoundBase.h"
#include "Physics/MAPhysicalHitReactionComponent.h"
#include "Physics/MAPhysicsClutterActor.h"
#include "Physics/MAPhysicsTypes.h"
#include "Physics/MARagdollComponent.h"
#include "City/Interactables/MABreakableWindowActor.h"
#include "City/Interactables/MADoorActor.h"
#include "Data/MASurfaceImpactData.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAExplosion, Log, All);

static TAutoConsoleVariable<int32> CVarExplosionLog(TEXT("MA.Explosion.Log"), 0, TEXT("1 logs every detonation's result."));

float UMAExplosionHelper::Falloff(float Distance, float InnerRadius, float Radius)
{
	if (Distance >= Radius)
	{
		return 0.f;
	}
	if (Distance <= InnerRadius || InnerRadius <= 0.f)
	{
		return 1.f;
	}
	const float Ratio = InnerRadius / Distance;
	// Inverse square, faded to exactly 0 over the last fifth so the sphere's edge is not a cliff.
	const float EdgeFade = FMath::Clamp((Radius - Distance) / FMath::Max(1.f, Radius * 0.2f), 0.f, 1.f);
	return Ratio * Ratio * EdgeFade;
}

namespace
{
	/** Concrete, brick, asphalt and metal stop a blast at any thickness; glass and wood do not (they break or splinter). */
	bool IsHardWall(const FHitResult& Hit)
	{
		const UPhysicalMaterial* Phys = Hit.PhysMaterial.Get();
		if (!Phys)
		{
			// A world mesh with no physical material: a building wall. Pawns, doors, panes and loose props never count.
			const AActor* A = Hit.GetActor();
			return !(A && (A->IsA<APawn>() || A->IsA<AMADoorActor>() || A->IsA<AMABreakableWindowActor>() || A->IsA<AMAPhysicsClutterActor>()));
		}
		switch (Phys->SurfaceType)
		{
		case SurfaceType_Default: return true;
		default: break;
		}
		const FString Name = Phys->GetName();
		return !(Name.Contains(TEXT("Glass")) || Name.Contains(TEXT("Wood")) || Name.Contains(TEXT("Flesh")) || Name.Contains(TEXT("Cloth")) || Name.Contains(TEXT("Cardboard")));
	}
}

bool UMAExplosionHelper::IsExposed(const FVector& Origin, const AActor* Target, const AActor* Causer) const
{
	const UWorld* World = GetWorld();
	if (!World || !Target)
	{
		return false;
	}
	FVector Centre, Extent;
	Target->GetActorBounds(true, Centre, Extent);
	const FVector Points[] = {
		Centre,
		Centre + FVector(0.f, 0.f, Extent.Z * 0.8f),
		Centre - FVector(0.f, 0.f, Extent.Z * 0.8f),
	};
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MAExplosionLoS), true, Causer);
	Params.bReturnPhysicalMaterial = true;
	Params.AddIgnoredActor(Target);
	for (const FVector& Point : Points)
	{
		// Walk along the line: a hit on something soft (pawn, glass, wood, door) is stepped past, a hard wall stops it.
		FCollisionQueryParams Walk = Params;
		FVector From = Origin;
		bool bBlocked = false;
		for (int32 Step = 0; Step < 6; ++Step)
		{
			FHitResult Hit;
			if (!World->LineTraceSingleByChannel(Hit, From, Point, MAPhysics::ECC_Bullet, Walk))
			{
				break;
			}
			if (IsHardWall(Hit))
			{
				bBlocked = true;
				break;
			}
			if (AActor* Soft = Hit.GetActor())
			{
				Walk.AddIgnoredActor(Soft);
			}
			else
			{
				break;
			}
			From = Hit.ImpactPoint;
		}
		if (!bBlocked)
		{
			return true;
		}
	}
	return false;
}

FMAExplosionResult UMAExplosionHelper::Detonate(UObject* WorldContextObject, FVector Origin, const FMAExplosionParams& Params, AActor* Causer, AController* InstigatorController)
{
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	if (UMAExplosionHelper* Helper = Get(World))
	{
		return Helper->DetonateRadial(Origin, Params, Causer, InstigatorController);
	}
	return FMAExplosionResult();
}

FMAExplosionResult UMAExplosionHelper::DetonateRadial(FVector Origin, const FMAExplosionParams& Params, AActor* Causer, AController* InstigatorController)
{
	FMAExplosionResult Result;
	UWorld* World = GetWorld();
	if (!World || World->GetNetMode() == NM_Client)
	{
		return Result;
	}
	const float Radius = FMath::Max(Params.Radius, 1.f);
	const float Inner = FMath::Clamp(Params.InnerRadius, 1.f, Radius);

	// ---- Cue everywhere + the 180 m noise -----------------------------------------------------------------------
	{
		FActorSpawnParameters Spawn;
		Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		if (AMAExplosionCueActor* CueActor = World->SpawnActor<AMAExplosionCueActor>(Origin, FRotator::ZeroRotator, Spawn))
		{
			CueActor->BlastRadius = Radius;
		}
		else
		{
			Cue(Origin, Radius); // standalone fallback
		}
		if (Params.NoiseRangeCm > 0.f)
		{
			UAISense_Hearing::ReportNoiseEvent(World, Origin, 1.f, Causer, Params.NoiseRangeCm, TEXT("MAExplosion"));
		}
	}

	// ---- Windows: their own radius query, glass does not shield itself -----------------------------------------
	{
		const float WindowRadius = Radius * FMath::Max(Params.WindowRadiusScale, 0.f);
		for (TActorIterator<AMABreakableWindowActor> It(World); It; ++It)
		{
			AMABreakableWindowActor* Pane = *It;
			if (Pane->IsShattered() || FVector::Dist(Pane->GetActorLocation(), Origin) > WindowRadius)
			{
				continue;
			}
			if (!IsExposed(Origin, Pane, Causer))
			{
				++Result.Shielded;
				continue;
			}
			if (Pane->Break(Pane->GetActorLocation(), (Pane->GetActorLocation() - Origin).GetSafeNormal(), EMAGlassBreakCause::Explosion, Causer))
			{
				++Result.WindowsBroken;
			}
		}
	}

	// ---- The sphere ----------------------------------------------------------------------------------------------
	TArray<FOverlapResult> Overlaps;
	FCollisionQueryParams QueryParams(SCENE_QUERY_STAT(MAExplosion), false, Causer);
	World->OverlapMultiByChannel(Overlaps, Origin, FQuat::Identity, MAPhysics::ECC_Bullet, FCollisionShape::MakeSphere(Radius), QueryParams);
	// Pawns and loose bodies are not always blocking on the Bullet channel: ask by object type too.
	{
		FCollisionObjectQueryParams Objects;
		Objects.AddObjectTypesToQuery(ECC_Pawn);
		Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
		Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
		Objects.AddObjectTypesToQuery(MAPhysics::ECC_Zombie);
		Objects.AddObjectTypesToQuery(MAPhysics::ECC_Survivor);
		Objects.AddObjectTypesToQuery(MAPhysics::ECC_Hitbox);
		World->OverlapMultiByObjectType(Overlaps, Origin, FQuat::Identity, Objects, FCollisionShape::MakeSphere(Radius), QueryParams);
	}

	TSet<AActor*> Seen;
	for (const FOverlapResult& Overlap : Overlaps)
	{
		AActor* Actor = Overlap.GetActor();
		if (!Actor || Actor == Causer || Actor->IsA<AMABreakableWindowActor>() || Seen.Contains(Actor))
		{
			continue;
		}
		Seen.Add(Actor);

		// Distance to the nearest point of the actor, not to its pivot: a long wall bit near the blast is near it.
		FVector Closest = Actor->GetActorLocation();
		if (UPrimitiveComponent* Comp = Overlap.GetComponent())
		{
			FVector OnBody;
			if (Comp->GetClosestPointOnCollision(Origin, OnBody) > 0.f)
			{
				Closest = OnBody;
			}
		}
		const float Distance = FVector::Dist(Origin, Closest);
		const float Scale = Falloff(Distance, Inner, Radius);
		if (Scale <= 0.f)
		{
			continue;
		}

		AMADoorActor* Door = Cast<AMADoorActor>(Actor);
		AMAPhysicsClutterActor* Clutter = Cast<AMAPhysicsClutterActor>(Actor);
		APawn* Pawn = Cast<APawn>(Actor);
		const bool bBody = Overlap.GetComponent() && Overlap.GetComponent()->IsSimulatingPhysics();
		if (!Door && !Clutter && !Pawn && !bBody && !Actor->CanBeDamaged())
		{
			continue; // static world: it is a wall, not a target
		}

		if (!IsExposed(Origin, Actor, Causer))
		{
			++Result.Shielded;
			continue;
		}

		const FVector Away = (Closest - Origin).GetSafeNormal();
		FVector Dir = (Away + FVector::UpVector * Params.UpwardBias).GetSafeNormal();
		if (Away.IsNearlyZero())
		{
			Dir = FVector::UpVector;
		}
		const float Damage = Params.Damage * Scale;

		if (Door)
		{
			if (!Door->IsBroken())
			{
				const bool bClose = Distance <= Radius * Params.DoorBreakFraction;
				// MaxDoorHealth * 2 splinters it whatever is left of it; farther doors take what the blast gives.
				if (Door->BashDoor(bClose ? Door->MaxDoorHealth * 2.f + 1.f : Damage, Causer))
				{
					++Result.DoorsBroken;
				}
				else if (Door->IsClosed() && Causer)
				{
					if (Door->Barge(Causer))
					{
						++Result.DoorsFlung;
					}
				}
			}
			continue;
		}

		if (Clutter)
		{
			Clutter->Kick(Dir * Params.ClutterSpeedAtInner * Scale, Closest);
			++Result.ClutterPushed;
			continue;
		}

		if (Damage > 0.f && Actor->CanBeDamaged())
		{
			FRadialDamageEvent Event;
			Event.Params = FRadialDamageParams(Params.Damage, Inner, Radius, 1.f);
			Event.Origin = Origin;
			Event.DamageTypeClass = UDamageType::StaticClass();
			FHitResult Hit;
			Hit.ImpactPoint = Closest;
			Hit.Location = Closest;
			Hit.ImpactNormal = -Away;
			Hit.HitObjectHandle = FActorInstanceHandle(Actor);
			Event.ComponentHits.Add(Hit);
			// TakeDamage reads Event.Params with the engine falloff; we hand it the inverse-square amount ourselves.
			Actor->TakeDamage(Damage, Event, InstigatorController, Causer);
			++Result.ActorsDamaged;
		}

		const FVector Impulse = Dir * Params.ImpulseAtInner * Scale;
		FName NearBone = NAME_None;
		if (Pawn)
		{
			if (UMARagdollComponent* Ragdoll = Pawn->FindComponentByClass<UMARagdollComponent>())
			{
				if (USkeletalMeshComponent* Mesh = Ragdoll->GetTargetMesh())
				{
					NearBone = Mesh->FindClosestBone(Closest);
					if (Ragdoll->IsRagdolling() && !Ragdoll->IsFrozen())
					{
						Mesh->AddImpulseAtLocation(Impulse, Closest, NearBone);
						++Result.RagdollsPushed;
					}
					else if (!Ragdoll->IsRagdolling())
					{
						if (UMAPhysicalHitReactionComponent* Flinch = Pawn->FindComponentByClass<UMAPhysicalHitReactionComponent>())
						{
							Flinch->ReactToHit(NearBone, Impulse);
						}
						if (ACharacter* Char = Cast<ACharacter>(Pawn))
						{
							Char->LaunchCharacter(Dir * Params.ClutterSpeedAtInner * Scale * 0.5f, true, true);
						}
					}
				}
			}
			if (Damage >= Params.DismemberDamage)
			{
				OnLimbBlast.Broadcast(Actor, NearBone, Impulse, Damage);
				++Result.LimbHooks;
			}
		}
		else if (UPrimitiveComponent* Body = Overlap.GetComponent(); Body && Body->IsSimulatingPhysics())
		{
			Body->AddImpulseAtLocation(Impulse, Closest);
		}
	}

	if (CVarExplosionLog.GetValueOnGameThread() != 0)
	{
		UE_LOG(LogMAExplosion, Log, TEXT("Blast at %s r=%.0f: damaged %d, shielded %d, ragdolls %d, clutter %d, doors %d broken/%d flung, windows %d, limb hooks %d"),
			*Origin.ToString(), Radius, Result.ActorsDamaged, Result.Shielded, Result.RagdollsPushed, Result.ClutterPushed,
			Result.DoorsBroken, Result.DoorsFlung, Result.WindowsBroken, Result.LimbHooks);
	}
	return Result;
}

void UMAExplosionHelper::Cue(const FVector& Origin, float Radius)
{
	if (USoundBase* Boom = BoomSound.LoadSynchronous())
	{
		if (UStreetAcousticsSubsystem* Acoustics = GetWorld() ? GetWorld()->GetSubsystem<UStreetAcousticsSubsystem>() : nullptr)
		{
			Acoustics->PlaySpatialSound(Boom, Origin, 1.f, 1.f, 500.f, FMath::Clamp(Radius * 4.f, 4000.f, 18000.f));
		}
		else
		{
			UGameplayStatics::PlaySoundAtLocation(this, Boom, Origin);
		}
	}
	OnCue.Broadcast(Origin, Radius);
}

// ---- The cue actor ---------------------------------------------------------------------------------------------

AMAExplosionCueActor::AMAExplosionCueActor()
{
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = true;
	SetReplicatingMovement(false);
	bAlwaysRelevant = true; // a blast is heard far past the net cull distance
	SetCanBeDamaged(false);
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	InitialLifeSpan = 4.f;
}

void AMAExplosionCueActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME_CONDITION(AMAExplosionCueActor, BlastRadius, COND_InitialOnly);
}

void AMAExplosionCueActor::BeginPlay()
{
	Super::BeginPlay();
	if (UMAExplosionHelper* Helper = UMAExplosionHelper::Get(GetWorld()))
	{
		Helper->Cue(GetActorLocation(), BlastRadius);
	}
}
