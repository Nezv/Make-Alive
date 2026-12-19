#include "Zombies/Crowd/MAZombieRepresentationProcessor.h"

#include "AbilitySystemComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Async/TaskGraphInterfaces.h"
#include "Containers/Ticker.h"
#include "Engine/Engine.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "MassCommandBuffer.h"
#include "MassCommonFragments.h"
#include "MassEntityBuilder.h"
#include "MassEntityManager.h"
#include "MassExecutionContext.h"
#include "MassExecutor.h"
#include "MassMovementFragments.h"
#include "MassProcessingContext.h"
#include "UObject/UObjectGlobals.h"
#include "Zombies/Body/MAZombieAttributeSet.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Zombies/Body/MAZombieDamageComponent.h"
#include "Zombies/Body/MAZombiePoolSubsystem.h"

#include UE_INLINE_GENERATED_CPP_BY_NAME(MAZombieRepresentationProcessor)

DEFINE_LOG_CATEGORY_STATIC(LogMAZombieLod, Log, All);

namespace
{
	/** The feet of a zombie actor: the capsule's centre less its half-height (the posture changes the half-height, never the feet). */
	FVector FeetOf(const AMAZombieCharacter& Zombie)
	{
		const UCapsuleComponent* Capsule = Zombie.GetCapsuleComponent();
		return Zombie.GetActorLocation() - FVector(0.0, 0.0, Capsule ? Capsule->GetScaledCapsuleHalfHeight() : 0.0);
	}

	FVector CentreFromFeet(const AMAZombieCharacter& Zombie, const FVector& Feet)
	{
		const UCapsuleComponent* Capsule = Zombie.GetCapsuleComponent();
		return Feet + FVector(0.0, 0.0, Capsule ? Capsule->GetScaledCapsuleHalfHeight() : 0.0);
	}
}

UMAZombieRepresentationProcessor::UMAZombieRepresentationProcessor()
	: EntityQuery(*this)
{
	ExecutionFlags = static_cast<int32>(EProcessorExecutionFlags::Standalone | EProcessorExecutionFlags::Server);
	ProcessingPhase = EMassProcessingPhase::PostPhysics; // after the characters have moved this frame
	bRequiresGameThreadExecution = true;                  // pool, actors and attributes
}

void UMAZombieRepresentationProcessor::ConfigureQueries(const TSharedRef<FMassEntityManager>& EntityManager)
{
	EntityQuery.AddTagRequirement<FMAZombieMassTag>(EMassFragmentPresence::All);
	EntityQuery.AddRequirement<FTransformFragment>(EMassFragmentAccess::ReadWrite);
	EntityQuery.AddRequirement<FMassVelocityFragment>(EMassFragmentAccess::ReadWrite);
	EntityQuery.AddRequirement<FMAZombieCombatFragment>(EMassFragmentAccess::ReadWrite);
	EntityQuery.AddRequirement<FMAZombieAngerFragment>(EMassFragmentAccess::ReadWrite);
	EntityQuery.AddConstSharedRequirement<FMAZombieMassParameters>(EMassFragmentPresence::All);
}

// ---------------------------------------------------------------------------------------------------------------------
// Small helpers

UMAZombiePoolSubsystem* UMAZombieRepresentationProcessor::GetPool(UWorld* World) const
{
	return UMAZombiePoolSubsystem::Get(World);
}

UWorld* UMAZombieRepresentationProcessor::ResolveWorld(const FMassEntityManager& EntityManager) const
{
	if (UWorld* World = CachedWorld.Get())
	{
		return World;
	}
	return GetWorld();
}

void UMAZombieRepresentationProcessor::GatherViewers(UWorld* World, TArray<FVector>& OutViewers) const
{
	OutViewers.Reset();
	if (!ViewerOverride.IsEmpty())
	{
		OutViewers = ViewerOverride;
		return;
	}
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		const APlayerController* Controller = It->Get();
		if (!Controller)
		{
			continue;
		}
		if (const APawn* Pawn = Controller->GetPawn())
		{
			OutViewers.Add(Pawn->GetActorLocation());
		}
		else if (Controller->PlayerCameraManager)
		{
			OutViewers.Add(Controller->PlayerCameraManager->GetCameraLocation());
		}
	}
}

float UMAZombieRepresentationProcessor::NearestDistanceCm(const FVector& Location, const TArray<FVector>& Viewers)
{
	double Best = TNumericLimits<double>::Max();
	for (const FVector& Viewer : Viewers)
	{
		Best = FMath::Min(Best, FVector::DistSquared(Location, Viewer));
	}
	return Viewers.IsEmpty() ? TNumericLimits<float>::Max() : static_cast<float>(FMath::Sqrt(Best));
}

AMAZombieCharacter* UMAZombieRepresentationProcessor::GetActorOf(FMassEntityHandle Entity) const
{
	const FLink* Link = Links.Find(Entity);
	return Link ? Link->Actor.Get() : nullptr;
}

EMAZombieLod UMAZombieRepresentationProcessor::GetLodOf(FMassEntityHandle Entity) const
{
	const FLink* Link = Links.Find(Entity);
	return (Link && Link->Actor.IsValid()) ? Link->Lod : EMAZombieLod::Low;
}

int32 UMAZombieRepresentationProcessor::CountWithLod(EMAZombieLod Lod) const
{
	int32 Count = 0;
	for (const TPair<FMassEntityHandle, FLink>& Pair : Links)
	{
		Count += (Pair.Value.Actor.IsValid() && Pair.Value.Lod == Lod) ? 1 : 0;
	}
	return Count;
}

// ---------------------------------------------------------------------------------------------------------------------
// Actor modes

void UMAZombieRepresentationProcessor::RestoreFullMode(AMAZombieCharacter& Zombie) const
{
	Zombie.SetActorTickInterval(0.f);
	if (USkeletalMeshComponent* Body = Zombie.GetMesh())
	{
		Body->SetComponentTickInterval(0.f);
		Body->SetForcedLOD(0);
		Body->ResumeClothingSimulation();
		Body->SetAllowRigidBodyAnimNode(true);
	}
	if (UCharacterMovementComponent* Movement = Zombie.GetCharacterMovement())
	{
		if (!Movement->IsComponentTickEnabled() && Movement->MovementMode != MOVE_None)
		{
			Movement->SetComponentTickEnabled(true);
		}
	}
}

void UMAZombieRepresentationProcessor::ApplyLodMode(AMAZombieCharacter& Zombie, EMAZombieLod Lod) const
{
	if (Lod != EMAZombieLod::Medium)
	{
		RestoreFullMode(Zombie);
		return;
	}
	// Medium: the entity moves the actor, 15 Hz, the coarse mesh LOD, no cloth, no rigid-body or AnimDynamics-style physics in the pose.
	const float Interval = 1.f / FMath::Max(MediumTickHz, 1.f);
	Zombie.SetActorTickInterval(Interval);
	if (USkeletalMeshComponent* Body = Zombie.GetMesh())
	{
		Body->SetComponentTickInterval(Interval);
		Body->SetForcedLOD(MediumForcedLod);
		Body->SuspendClothingSimulation();
		Body->SetAllowRigidBodyAnimNode(false);
	}
	if (UCharacterMovementComponent* Movement = Zombie.GetCharacterMovement())
	{
		Movement->StopMovementImmediately();
		Movement->SetComponentTickEnabled(false);
	}
}

void UMAZombieRepresentationProcessor::PushMediumActor(AMAZombieCharacter& Zombie, const FVector& FeetLocation, const FRotator& Rotation, UWorld* World) const
{
	FVector Feet = FeetLocation;
	if (bSnapMediumToGround)
	{
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(MAZombieMediumGround), false, &Zombie);
		if (World->LineTraceSingleByChannel(Hit, Feet + FVector(0.0, 0.0, GroundTraceUpCm), Feet - FVector(0.0, 0.0, GroundTraceDownCm), ECC_WorldStatic, Params))
		{
			Feet.Z = Hit.ImpactPoint.Z;
		}
	}
	Zombie.SetActorLocationAndRotation(CentreFromFeet(Zombie, Feet), Rotation, false, nullptr, ETeleportType::TeleportPhysics);
}

// ---------------------------------------------------------------------------------------------------------------------
// Sync

void UMAZombieRepresentationProcessor::SyncEntityFromActor(const AMAZombieCharacter& Zombie, FTransformFragment& Transform, FMassVelocityFragment& Velocity, FMAZombieCombatFragment& Combat, FMAZombieAngerFragment& Anger)
{
	FTransform& Placement = Transform.GetMutableTransform();
	Placement.SetLocation(FeetOf(Zombie));
	Placement.SetRotation(FQuat(FRotator(0.0, Zombie.GetActorRotation().Yaw, 0.0)));
	Velocity.Value = Zombie.GetVelocity();

	const FMAZombieSpawnSpec Spec = Zombie.GetSpawnSpec();
	if (const UMAZombieAttributeSet* Attributes = Zombie.GetAttributes())
	{
		Combat.Health = Attributes->GetHealth();
		const float NewAnger = FMath::Clamp(Attributes->GetAnger(), 0.f, 100.f);
		if (NewAnger > Anger.AngerLevel + 0.01f)
		{
			Anger.TimeSinceStimulus = 0.f; // something raised it since the last look
		}
		Anger.AngerLevel = NewAnger;
	}
	// The masks only ever grow on the entity (a limb does not grow back); the armour is what the actor wears now.
	Combat.SeveredLimbsMask |= Spec.SeveredLimbsMask;
	Combat.ArmorMask = Spec.ArmorMask;
	Combat.bIsCrawler = Combat.bIsCrawler || Zombie.IsCrawler();
	Combat.bDead = Combat.bDead || Zombie.IsDead();
}

// ---------------------------------------------------------------------------------------------------------------------
// Promotion and demotion

bool UMAZombieRepresentationProcessor::PromoteEntity(FMassEntityManager& EntityManager, FMassEntityHandle Entity, EMAZombieLod Lod)
{
	if (Lod == EMAZombieLod::Low || !EntityManager.IsEntityValid(Entity))
	{
		return false;
	}
	FMAZombieCombatFragment* Combat = EntityManager.GetFragmentDataPtr<FMAZombieCombatFragment>(Entity);
	FMAZombieAngerFragment* Anger = EntityManager.GetFragmentDataPtr<FMAZombieAngerFragment>(Entity);
	FTransformFragment* Transform = EntityManager.GetFragmentDataPtr<FTransformFragment>(Entity);
	if (!Combat || !Anger || !Transform)
	{
		return false;
	}

	if (FLink* Existing = Links.Find(Entity))
	{
		if (AMAZombieCharacter* Held = Existing->Actor.Get())
		{
			if (Existing->Lod != Lod)
			{
				ApplyLodMode(*Held, Lod);
				Existing->Lod = Lod;
			}
			return true;
		}
		Links.Remove(Entity); // its actor is gone
	}

	if (Combat->bDead || Combat->Health <= 0.f)
	{
		return false; // a dead zombie is not brought back to life by being looked at
	}
	UWorld* World = ResolveWorld(EntityManager);
	UMAZombiePoolSubsystem* Pool = GetPool(World);
	if (!World || !Pool || !Pool->IsActorPoolReady() || World->GetNetMode() == NM_Client)
	{
		return false;
	}

	const FTransform& Placement = Transform->GetTransform();
	const FVector Feet = Placement.GetLocation();
	const FRotator Facing(0.0, Placement.Rotator().Yaw, 0.0);

	AActor* Acquired = Pool->AcquireZombie(FTransform(Facing, Feet + FVector(0.0, 0.0, 100.0)), static_cast<int32>(Entity.Index));
	AMAZombieCharacter* Zombie = Cast<AMAZombieCharacter>(Acquired);
	if (!Zombie)
	{
		if (Acquired)
		{
			Pool->ReleaseZombie(Acquired);
		}
		return false; // empty pool (counted by the pool)
	}

	// The exact body of this entity, whichever one the actor held before (AcquireZombie picks by a zombie index, the entity has its variant).
	if (USkeletalMeshComponent* Body = Zombie->GetMesh())
	{
		if (USkeletalMesh* Variant = Pool->GetVariantMesh(Combat->PoolVariantIdx))
		{
			if (Body->GetSkeletalMeshAsset() != Variant)
			{
				Body->SetSkeletalMesh(Variant);
			}
		}
	}
	// Feet on the entity's point: the pooled capsule's half-height is whatever the last life left it at.
	Zombie->SetActorLocationAndRotation(CentreFromFeet(*Zombie, Feet), Facing, false, nullptr, ETeleportType::TeleportPhysics);

	FMAZombieSpawnSpec Spec;
	Spec.VariantSeed = Combat->PoolVariantIdx;
	Spec.Archetype = static_cast<EMAZombieClass>(Combat->ArchetypeIdx);
	Spec.Occupation = Combat->Occupation;
	Spec.SeveredLimbsMask = Combat->SeveredLimbsMask;
	Spec.ArmorMask = Combat->ArmorMask;
	Zombie->ActivateFromPool(Spec);
	if (Combat->InitialRise && !Zombie->IsCrawler() && Anger->State == EMAZombieAngerState::Dormant)
	{
		Zombie->BeginWalkerRise(Combat->InitialRise == 2);
	}
	Combat->InitialRise = 0;

	// Health and anger: what the entity had, not a fresh zombie's.
	if (UAbilitySystemComponent* Abilities = Zombie->GetAbilitySystemComponent())
	{
		if (const UMAZombieAttributeSet* Attributes = Zombie->GetAttributes())
		{
			const float Health = FMath::Clamp(Combat->Health, 1.f, FMath::Max(Attributes->GetMaxHealth(), 1.f));
			Abilities->SetNumericAttributeBase(UMAZombieAttributeSet::GetHealthAttribute(), Health);
		}
		Abilities->SetNumericAttributeBase(UMAZombieAttributeSet::GetAngerAttribute(), Anger->AngerLevel);
	}
	Zombie->SetChasing(Anger->State == EMAZombieAngerState::Hunting || Anger->State == EMAZombieAngerState::Frenzied);

	FLink& Link = Links.Add(Entity);
	Link.Actor = Zombie;
	Link.Lod = Lod;
	Link.PromotedAt = World->GetTimeSeconds();
	Link.DiedAt = -1.0;
	ApplyLodMode(*Zombie, Lod);
	UE_LOG(LogMAZombieLod, Verbose, TEXT("Entity %d -> %s actor %s (limbs 0x%02x, health %.1f)"), Entity.Index, Lod == EMAZombieLod::High ? TEXT("High") : TEXT("Medium"), *Zombie->GetName(), Combat->SeveredLimbsMask, Combat->Health);
	return true;
}

bool UMAZombieRepresentationProcessor::DemoteEntity(FMassEntityManager& EntityManager, FMassEntityHandle Entity)
{
	FLink* Link = Links.Find(Entity);
	if (!Link)
	{
		return false;
	}
	AMAZombieCharacter* Zombie = Link->Actor.Get();
	Links.Remove(Entity);
	if (!Zombie)
	{
		return false;
	}

	if (EntityManager.IsEntityValid(Entity))
	{
		FTransformFragment* Transform = EntityManager.GetFragmentDataPtr<FTransformFragment>(Entity);
		FMassVelocityFragment* Velocity = EntityManager.GetFragmentDataPtr<FMassVelocityFragment>(Entity);
		FMAZombieCombatFragment* Combat = EntityManager.GetFragmentDataPtr<FMAZombieCombatFragment>(Entity);
		FMAZombieAngerFragment* Anger = EntityManager.GetFragmentDataPtr<FMAZombieAngerFragment>(Entity);
		if (Transform && Velocity && Combat && Anger)
		{
			SyncEntityFromActor(*Zombie, *Transform, *Velocity, *Combat, *Anger);
			if (const FMAZombieMassParameters* Params = EntityManager.GetConstSharedFragmentDataPtr<FMAZombieMassParameters>(Entity))
			{
				Anger->State = Params->StateForAnger(Anger->AngerLevel);
			}
			Velocity->Value = FVector::ZeroVector; // it was standing where it stops; the next mover sets its own
		}
	}

	RestoreFullMode(*Zombie);
	Zombie->ReturnToPool();
	if (UMAZombiePoolSubsystem* Pool = GetPool(Zombie->GetWorld()))
	{
		Pool->ReleaseZombie(Zombie);
	}
	return true;
}

int32 UMAZombieRepresentationProcessor::DemoteAllActors(FMassEntityManager& EntityManager)
{
	TArray<FMassEntityHandle> Linked;
	Links.GetKeys(Linked); // copied: DemoteEntity removes from Links
	int32 Count = 0;
	for (const FMassEntityHandle Entity : Linked)
	{
		if (DemoteEntity(EntityManager, Entity))
		{
			++Count;
		}
	}
	return Count;
}

// ---------------------------------------------------------------------------------------------------------------------
// Entities without a body

void UMAZombieRepresentationProcessor::AdvanceEntity(const FMAZombieMassParameters& Params, FTransformFragment& Transform, const FMassVelocityFragment& Velocity, FMAZombieAngerFragment& Anger, float DeltaSeconds, bool bMoveOnly) const
{
	if (!Velocity.Value.IsNearlyZero())
	{
		FTransform& Placement = Transform.GetMutableTransform();
		Placement.AddToTranslation(Velocity.Value * DeltaSeconds);
		const FVector Flat(Velocity.Value.X, Velocity.Value.Y, 0.0);
		if (!Flat.IsNearlyZero())
		{
			Placement.SetRotation(Flat.ToOrientationQuat());
		}
	}
	// Anger (decay, state, forgetting) belongs to UMAZombieAngerProcessor (P056), which runs after this one.
	// Decaying it here as well made far zombies cool twice as fast.
}

// ---------------------------------------------------------------------------------------------------------------------
// The frame

void UMAZombieRepresentationProcessor::Execute(FMassEntityManager& EntityManager, FMassExecutionContext& Context)
{
	UWorld* World = Context.GetWorld();
	if (!World)
	{
		World = GetWorld();
	}
	if (!World)
	{
		return;
	}
	CachedWorld = World;

	const float DeltaSeconds = Context.GetDeltaTimeSeconds();
	ClassifyAccumulator += DeltaSeconds;
	MediumAccumulator += DeltaSeconds;
	const bool bClassify = ClassifyAccumulator >= 1.f / FMath::Max(ClassifyHz, 0.5f);
	const bool bMediumTick = MediumAccumulator >= 1.f / FMath::Max(MediumTickHz, 1.f);
	const double Now = World->GetTimeSeconds();
	if (bClassify)
	{
		ClassifyAccumulator = 0.f;
		GatherViewers(World, ViewerScratch);
	}
	if (bMediumTick)
	{
		MediumAccumulator = 0.f;
	}
	const bool bRank = bClassify && !ViewerScratch.IsEmpty() && GetPool(World) != nullptr;
	RankScratch.Reset();

	EntityQuery.ForEachEntityChunk(Context, [&](FMassExecutionContext& ChunkContext)
	{
		const TArrayView<FTransformFragment> Transforms = ChunkContext.GetMutableFragmentView<FTransformFragment>();
		const TArrayView<FMassVelocityFragment> Velocities = ChunkContext.GetMutableFragmentView<FMassVelocityFragment>();
		const TArrayView<FMAZombieCombatFragment> Combats = ChunkContext.GetMutableFragmentView<FMAZombieCombatFragment>();
		const TArrayView<FMAZombieAngerFragment> Angers = ChunkContext.GetMutableFragmentView<FMAZombieAngerFragment>();
		const FMAZombieMassParameters& Params = ChunkContext.GetConstSharedFragment<FMAZombieMassParameters>();

		for (FMassExecutionContext::FEntityIterator It = ChunkContext.CreateEntityIterator(); It; ++It)
		{
			const FMassEntityHandle Entity = ChunkContext.GetEntity(It);
			FTransformFragment& Transform = Transforms[It];
			FMassVelocityFragment& Velocity = Velocities[It];
			FMAZombieCombatFragment& Combat = Combats[It];
			FMAZombieAngerFragment& Anger = Angers[It];

			FLink* Link = Links.Find(Entity);
			AMAZombieCharacter* Zombie = Link ? Link->Actor.Get() : nullptr;
			if (Link && !Zombie)
			{
				Links.Remove(Entity); // the actor is gone (destroyed outside the pool): the entity keeps what it last had
				Link = nullptr;
			}

			if (Zombie)
			{
				const bool bActorDrives = Link->Lod == EMAZombieLod::High || Zombie->IsDead();
				if (bActorDrives)
				{
					SyncEntityFromActor(*Zombie, Transform, Velocity, Combat, Anger);
				}
				else
				{
					// Medium: the entity moves, the actor keeps its own health, wounds, armour and anger.
					const FTransformFragment Moved = Transform;
					const FMassVelocityFragment MovedVelocity = Velocity;
					SyncEntityFromActor(*Zombie, Transform, Velocity, Combat, Anger);
					Transform = Moved;
					Velocity = MovedVelocity;
					if (bAdvanceEntities)
					{
						AdvanceEntity(Params, Transform, Velocity, Anger, DeltaSeconds, /*bMoveOnly=*/true);
					}
					Anger.State = Params.StateForAnger(Anger.AngerLevel);
					if (bMediumTick)
					{
						if (UCharacterMovementComponent* Movement = Zombie->GetCharacterMovement())
						{
							Movement->Velocity = Velocity.Value; // the animation reads the speed from here
						}
						FVector Feet = Transform.GetTransform().GetLocation();
						PushMediumActor(*Zombie, Feet, FRotator(0.0, Transform.GetTransform().Rotator().Yaw, 0.0), World);
						Transform.GetMutableTransform().SetLocation(FeetOf(*Zombie)); // the ground the trace found
					}
				}
				if (Combat.bDead && Link->DiedAt < 0.0)
				{
					Link->DiedAt = Now;
				}
			}
			else if (!Combat.bDead && bAdvanceEntities)
			{
				AdvanceEntity(Params, Transform, Velocity, Anger, DeltaSeconds, /*bMoveOnly=*/false);
			}

			if (bRank && !Combat.bDead)
			{
				FRank& Rank = RankScratch.AddDefaulted_GetRef();
				Rank.Entity = Entity;
				Rank.DistCm = NearestDistanceCm(Transform.GetTransform().GetLocation(), ViewerScratch);
				Rank.Score = Rank.DistCm - AngerBiasCmPerPoint * Anger.AngerLevel;
			}
		}
	});

	if (bRank)
	{
		RunLodPass(EntityManager, Context, World, ViewerScratch, RankScratch);
	}
}

void UMAZombieRepresentationProcessor::RunLodPass(FMassEntityManager& EntityManager, FMassExecutionContext& Context, UWorld* World, const TArray<FVector>& Viewers, TArray<FRank>& Ranks)
{
	UMAZombiePoolSubsystem* Pool = GetPool(World);
	const double Now = World->GetTimeSeconds();

	// 1. Corpses: an actor that died goes back to the pool when it is far or old, and its entity is done.
	TArray<FMassEntityHandle> Linked;
	Links.GetKeys(Linked);
	for (const FMassEntityHandle Entity : Linked)
	{
		FLink* Link = Links.Find(Entity);
		AMAZombieCharacter* Zombie = Link ? Link->Actor.Get() : nullptr;
		if (!Zombie)
		{
			Links.Remove(Entity);
			continue;
		}
		if (!Zombie->IsDead())
		{
			continue;
		}
		if (Link->DiedAt < 0.0)
		{
			Link->DiedAt = Now;
		}
		if (NearestDistanceCm(Zombie->GetActorLocation(), Viewers) > MediumExitRadiusCm || Now - Link->DiedAt > CorpseLifetimeSeconds)
		{
			DemoteEntity(EntityManager, Entity); // writes bDead into the entity first
			if (bDestroyDeadEntities)
			{
				Context.Defer().DestroyEntity(Entity);
			}
		}
	}

	// 2. Who should be what. High: the best MaxHigh by score inside the (hysteretic) radius. Medium: the nearest MaxMedium of the rest.
	TArray<FRank> HighWanted;
	TArray<FRank> Rest;
	HighWanted.Reserve(Ranks.Num());
	for (const FRank& Rank : Ranks)
	{
		const FLink* Link = Links.Find(Rank.Entity);
		const bool bWasHigh = Link && Link->Actor.IsValid() && Link->Lod == EMAZombieLod::High;
		if (Rank.DistCm < (bWasHigh ? HighExitRadiusCm : HighRadiusCm))
		{
			HighWanted.Add(Rank);
		}
		else
		{
			Rest.Add(Rank);
		}
	}
	HighWanted.Sort([](const FRank& A, const FRank& B) { return A.Score < B.Score; });
	for (int32 I = MaxHigh; I < HighWanted.Num(); ++I)
	{
		Rest.Add(HighWanted[I]); // over the cap: the next tier, if it fits
	}
	HighWanted.SetNum(FMath::Min(HighWanted.Num(), MaxHigh), EAllowShrinking::No);

	TArray<FRank> MediumWanted;
	for (const FRank& Rank : Rest)
	{
		const FLink* Link = Links.Find(Rank.Entity);
		const bool bHadActor = Link && Link->Actor.IsValid();
		if (Rank.DistCm < (bHadActor ? MediumExitRadiusCm : MediumRadiusCm))
		{
			MediumWanted.Add(Rank);
		}
	}
	MediumWanted.Sort([](const FRank& A, const FRank& B) { return A.DistCm < B.DistCm; });
	MediumWanted.SetNum(FMath::Min(MediumWanted.Num(), MaxMedium), EAllowShrinking::No);

	TMap<FMassEntityHandle, EMAZombieLod> Wanted;
	Wanted.Reserve(HighWanted.Num() + MediumWanted.Num());
	for (const FRank& Rank : HighWanted) { Wanted.Add(Rank.Entity, EMAZombieLod::High); }
	for (const FRank& Rank : MediumWanted) { Wanted.Add(Rank.Entity, EMAZombieLod::Medium); }

	// 3. Demotions and mode switches first: they give actors back.
	Links.GetKeys(Linked);
	for (const FMassEntityHandle Entity : Linked)
	{
		FLink* Link = Links.Find(Entity);
		AMAZombieCharacter* Zombie = Link ? Link->Actor.Get() : nullptr;
		if (!Zombie || Zombie->IsDead())
		{
			continue; // corpses are step 1's
		}
		const EMAZombieLod* Target = Wanted.Find(Entity);
		if (!Target)
		{
			DemoteEntity(EntityManager, Entity);
		}
		else if (*Target != Link->Lod)
		{
			if (*Target == EMAZombieLod::High && Link->Lod == EMAZombieLod::Medium)
			{
				// Back to an actor-driven body: the entity's last position is where it stands already.
				ApplyLodMode(*Zombie, EMAZombieLod::High);
			}
			else
			{
				ApplyLodMode(*Zombie, EMAZombieLod::Medium);
			}
			Link->Lod = *Target;
		}
	}

	// 4. Promotions, bounded per pass. High first; Medium only from what the pending High ones leave over.
	int32 Promotions = 0;
	int32 PendingHigh = 0;
	for (const FRank& Rank : HighWanted)
	{
		if (!Links.Contains(Rank.Entity))
		{
			++PendingHigh;
		}
	}
	for (const FRank& Rank : HighWanted)
	{
		if (Promotions >= MaxPromotionsPerPass)
		{
			break;
		}
		if (!Links.Contains(Rank.Entity) && PromoteEntity(EntityManager, Rank.Entity, EMAZombieLod::High))
		{
			++Promotions;
			--PendingHigh;
		}
	}
	for (const FRank& Rank : MediumWanted)
	{
		if (Promotions >= MaxPromotionsPerPass || !Pool || Pool->GetActorPoolFree() <= PendingHigh)
		{
			break;
		}
		if (!Links.Contains(Rank.Entity) && PromoteEntity(EntityManager, Rank.Entity, EMAZombieLod::Medium))
		{
			++Promotions;
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The no-PIE check

namespace
{
	const TCHAR* LodName(EMAZombieLod Lod)
	{
		switch (Lod)
		{
		case EMAZombieLod::High: return TEXT("High");
		case EMAZombieLod::Medium: return TEXT("Medium");
		default: return TEXT("Low");
		}
	}

	FString MaskText(uint8 Mask)
	{
		static const TCHAR* Names[] = { TEXT("Head"), TEXT("LeftArm"), TEXT("RightArm"), TEXT("LeftLeg"), TEXT("RightLeg") };
		FString Out;
		for (int32 I = 0; I < 5; ++I)
		{
			if (Mask & (1u << I))
			{
				Out += (Out.IsEmpty() ? TEXT("") : TEXT("+")) + FString(Names[I]);
			}
		}
		return FString::Printf(TEXT("0x%02x[%s]"), Mask, Out.IsEmpty() ? TEXT("none") : *Out);
	}
}

FString UMAZombieRepresentationTools::RunPromotionSelfTest(const FString& PlaceholderMeshPath, int32 Seed)
{
	FString Log;
	bool bPass = true;
	auto Line = [&Log](const FString& Text)
	{
		Log += Text + TEXT("\n");
		UE_LOG(LogMAZombieLod, Display, TEXT("%s"), *Text);
	};
	auto Check = [&](bool bCondition, const FString& What)
	{
		bPass &= bCondition;
		Line(FString::Printf(TEXT("  [%s] %s"), bCondition ? TEXT("ok") : TEXT("FAIL"), *What));
	};

	if (!GEngine)
	{
		return TEXT("FAIL: no engine");
	}

	// A throw-away game world: the pool is a game-world subsystem, the editor's own world does not get one.
	FWorldContext& WorldContext = GEngine->CreateNewWorldContext(EWorldType::Game);
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("MAZombieLodTestWorld"));
	if (!World)
	{
		GEngine->DestroyWorldContext(World);
		return TEXT("FAIL: could not create a test world");
	}
	WorldContext.SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();

	TSharedRef<FMassEntityManager> Manager = MakeShared<FMassEntityManager>(World);
	Manager->Initialize(FMassEntityManagerStorageInitParams(TInPlaceType<FMassEntityManager_InitParams_Concurrent>()));
	UMAZombieRepresentationProcessor* Processor = NewObject<UMAZombieRepresentationProcessor>(World);
	Processor->CallInitialize(World, Manager);

	UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(World);
	if (!Pool)
	{
		Line(TEXT("FAIL: the test world has no UMAZombiePoolSubsystem"));
		bPass = false;
	}
	else
	{
		FMAZombiePoolConfig Config;
		Config.WorldSeed = Seed;
		Config.PoolSize = 4;
		Config.ActorPoolSize = 6;
		Config.ActorsPerFrame = 6; // all in WarmUp: this script cannot wait for ticks
		Config.ActorClass = AMAZombieCharacter::StaticClass();
		if (!PlaceholderMeshPath.IsEmpty())
		{
			const TSoftObjectPtr<USkeletalMesh> Mesh{ FSoftObjectPath(PlaceholderMeshPath) };
			Config.PlaceholderMeshesFemale.Add(Mesh);
			Config.PlaceholderMeshesMale.Add(Mesh);
		}
		if (!PlaceholderMeshPath.IsEmpty())
		{
			LoadObject<USkeletalMesh>(nullptr, *PlaceholderMeshPath); // in memory first: the pool's async request then has nothing to wait for
		}
		Pool->Configure(Config);
		Pool->WarmUp();
		for (int32 Spin = 0; Spin < 200 && !PlaceholderMeshPath.IsEmpty() && !Pool->IsMeshPoolReady(); ++Spin)
		{
			FPlatformProcess::Sleep(0.01f);
			FlushAsyncLoading();
			FTaskGraphInterface::Get().ProcessThreadUntilIdle(ENamedThreads::GameThread);
			FTSTicker::GetCoreTicker().Tick(0.05f);
			World->Tick(LEVELTICK_All, 0.05f);
		}
		Line(FString::Printf(TEXT("pool: %d actors (%d free), meshes %s, variant mesh 0 = %s"), Pool->GetActorPoolSize(), Pool->GetActorPoolFree(), Pool->IsMeshPoolReady() ? TEXT("ready") : TEXT("none"), *GetNameSafe(Pool->GetVariantMesh(0))));
	}

	if (Pool && Pool->GetActorPoolSize() > 0)
	{
		// One Shambler entity at the origin, a viewer 30 m away.
		FMAZombieMassParameters Params;
		Params.ZombieClass = EMAZombieClass::Shambler;
		Params.MaxHealth = 100.f;
		FMAZombieCombatFragment CombatInit;
		CombatInit.Health = 100.f;
		CombatInit.PoolVariantIdx = static_cast<uint16>(Pool->VariantIndexForZombie(7));
		FMAZombieAngerFragment AngerInit;
		AngerInit.AngerLevel = 60.f;
		AngerInit.State = EMAZombieAngerState::Hunting;
		const FMassEntityHandle Entity = Manager->MakeEntityBuilder()
			.Add<FTransformFragment>(FTransform(FVector(0.0, 0.0, 0.0)))
			.Add<FMassVelocityFragment>()
			.Add<FMAZombieMassTag>()
			.Add<FMAZombieCombatFragment>(CombatInit)
			.Add<FMAZombieAngerFragment>(AngerInit)
			.Add<FMAZombieMassParameters>(Params)
			.Commit();
		Check(Manager->IsEntityValid(Entity), TEXT("entity built"));

		auto State = [&](const TCHAR* Step)
		{
			const FMAZombieCombatFragment& Combat = Manager->GetFragmentDataChecked<FMAZombieCombatFragment>(Entity);
			const FMAZombieAngerFragment& AngerState = Manager->GetFragmentDataChecked<FMAZombieAngerFragment>(Entity);
			const FVector Feet = Manager->GetFragmentDataChecked<FTransformFragment>(Entity).GetTransform().GetLocation();
			const AMAZombieCharacter* Zombie = Processor->GetActorOf(Entity);
			Line(FString::Printf(TEXT("%-34s lod=%-6s entity: limbs=%s crawler=%d health=%.1f anger=%.1f feet=(%.0f,%.0f,%.0f) variant=%d | actor: %s"),
				Step, LodName(Processor->GetLodOf(Entity)), *MaskText(Combat.SeveredLimbsMask), Combat.bIsCrawler ? 1 : 0, Combat.Health, AngerState.AngerLevel, Feet.X, Feet.Y, Feet.Z, Combat.PoolVariantIdx,
				Zombie ? *FString::Printf(TEXT("%s limbs=%s crawler=%d health=%.1f capsuleHalf=%.1f"), *Zombie->GetName(), *MaskText(Zombie->GetSpawnSpec().SeveredLimbsMask), Zombie->IsCrawler() ? 1 : 0,
					Zombie->GetAttributes() ? Zombie->GetAttributes()->GetHealth() : -1.f, Zombie->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()) : TEXT("none (Mass only)")));
		};
		auto Pass = [&](float ViewerDistanceCm)
		{
			Processor->SetViewerOverride({ FVector(ViewerDistanceCm, 0.0, 0.0) });
			Processor->RequestImmediatePass();
			UE::Mass::FProcessingContext Context(Manager, 0.1f);
			UE::Mass::Executor::Run(*Processor, Context);
		};
		const uint8 LeftLegBit = FMAZombieSpawnSpec::LimbBit(EMAZombieLimb::LeftLeg);

		Line(TEXT("--- 1. viewer 30 m away: promote to High"));
		Pass(3000.f);
		State(TEXT("after promotion"));
		Check(Processor->GetLodOf(Entity) == EMAZombieLod::High && Processor->GetActorOf(Entity) != nullptr, TEXT("entity is High with an actor"));
		Check(Pool->GetActorPoolFree() == Pool->GetActorPoolSize() - 1, TEXT("one pooled actor in use"));

		Line(TEXT("--- 2. shoot the left leg (calf_l) until it comes off"));
		AMAZombieCharacter* Zombie = Processor->GetActorOf(Entity);
		bool bForced = false;
		if (Zombie && Zombie->GetDamageComponent())
		{
			for (int32 Hit = 0; Hit < 60 && !Zombie->IsLimbSevered(EMAZombieLimb::LeftLeg) && !Zombie->IsDead(); ++Hit)
			{
				Zombie->GetDamageComponent()->ApplyZombieDamage(8.f, TEXT("calf_l"), FVector(1, 0, 0), Zombie->GetActorLocation(), EMAZombieHitKind::Bullet);
			}
			if (!Zombie->IsLimbSevered(EMAZombieLimb::LeftLeg))
			{
				bForced = true;
				Zombie->SeverLimb(EMAZombieLimb::LeftLeg);
			}
		}
		Line(bForced ? TEXT("(the damage did not reach the limb threshold before the zombie went down: SeverLimb was called directly)") : TEXT("(the leg came off by damage)"));
		Pass(3000.f); // the per-frame sync copies the actor into the entity
		State(TEXT("after leg shot off, 30 m"));
		Check(Zombie && Zombie->IsLimbSevered(EMAZombieLimb::LeftLeg) && Zombie->IsCrawler(), TEXT("actor: leg severed, crawler"));
		if (Zombie && Zombie->GetMesh() && Zombie->GetMesh()->GetSkeletalMeshAsset())
		{
			Line(FString::Printf(TEXT("  body %s: thigh_l hidden = %d"), *GetNameSafe(Zombie->GetMesh()->GetSkeletalMeshAsset()), Zombie->GetMesh()->IsBoneHiddenByName(TEXT("thigh_l")) ? 1 : 0));
		}
		const float HealthAfterShots = Manager->GetFragmentDataChecked<FMAZombieCombatFragment>(Entity).Health;
		Check((Manager->GetFragmentDataChecked<FMAZombieCombatFragment>(Entity).SeveredLimbsMask & LeftLegBit) != 0 && Manager->GetFragmentDataChecked<FMAZombieCombatFragment>(Entity).bIsCrawler, TEXT("entity mirrors it (mask, crawler)"));
		Check(HealthAfterShots < 100.f, TEXT("entity health dropped with the shots"));

		Line(TEXT("--- 3. sprint 100 m away: demote to Mass only"));
		Pass(13000.f);
		State(TEXT("after demotion, 130 m"));
		Check(Processor->GetLodOf(Entity) == EMAZombieLod::Low && Processor->GetActorOf(Entity) == nullptr, TEXT("entity is Low, no actor"));
		Check(Pool->GetActorPoolFree() == Pool->GetActorPoolSize(), TEXT("the actor is back in the pool"));
		{
			const FMAZombieCombatFragment& Combat = Manager->GetFragmentDataChecked<FMAZombieCombatFragment>(Entity);
			Check((Combat.SeveredLimbsMask & LeftLegBit) != 0 && Combat.bIsCrawler, TEXT("leg still gone, still a crawler"));
			Check(FMath::IsNearlyEqual(Combat.Health, HealthAfterShots, 0.01f), TEXT("health unchanged"));
		}

		Line(TEXT("--- 4. come back to 30 m: promote again"));
		Pass(3000.f);
		State(TEXT("after re-promotion"));
		AMAZombieCharacter* Again = Processor->GetActorOf(Entity);
		Check(Again && Again->IsLimbSevered(EMAZombieLimb::LeftLeg) && Again->IsCrawler(), TEXT("actor again: legless crawler"));
		if (Again && Again->GetMesh() && Again->GetMesh()->GetSkeletalMeshAsset())
		{
			const bool bHidden = Again->GetMesh()->IsBoneHiddenByName(TEXT("thigh_l"));
			Line(FString::Printf(TEXT("  re-promoted body %s (variant %d): thigh_l hidden = %d"), *GetNameSafe(Again->GetMesh()->GetSkeletalMeshAsset()), Manager->GetFragmentDataChecked<FMAZombieCombatFragment>(Entity).PoolVariantIdx, bHidden ? 1 : 0));
			Check(bHidden, TEXT("the severed leg's bone is hidden again on the pooled body"));
		}
		Check(Again && Again->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() <= Again->CrawlerHalfHeightCm + 0.1f, TEXT("capsule is the crawler's"));
		Check(Again && Again->GetAttributes() && FMath::IsNearlyEqual(Again->GetAttributes()->GetHealth(), HealthAfterShots, 0.01f), TEXT("actor health = the entity's"));
		Check(Again && Again->GetAttributes() && Again->GetAttributes()->GetAnger() > 1.f, TEXT("anger carried over"));
		{
			const FVector Feet = Manager->GetFragmentDataChecked<FTransformFragment>(Entity).GetTransform().GetLocation();
			Check(FMath::Abs(Feet.Z) < 2.0, FString::Printf(TEXT("feet did not sink over two round trips (z = %.2f)"), Feet.Z));
		}

		Line(TEXT("--- 5. 60 m away: Medium (throttled copy), then demote"));
		Pass(6000.f);
		State(TEXT("at 60 m"));
		Check(Processor->GetLodOf(Entity) == EMAZombieLod::Medium && Processor->GetActorOf(Entity) != nullptr, TEXT("entity is Medium with an actor"));
		Check(Processor->GetActorOf(Entity) && Processor->GetActorOf(Entity)->IsLimbSevered(EMAZombieLimb::LeftLeg), TEXT("Medium actor is still legless"));
		Pass(13000.f);
		State(TEXT("far again"));
		Check(Processor->GetLodOf(Entity) == EMAZombieLod::Low, TEXT("back to Low"));
		Line(TEXT("--- 6. second promotion after Medium: High"));
		Pass(2000.f);
		State(TEXT("back at 20 m"));
		Check(Processor->GetActorOf(Entity) && Processor->GetActorOf(Entity)->IsCrawler() && Processor->GetActorOf(Entity)->IsLimbSevered(EMAZombieLimb::LeftLeg), TEXT("still a legless crawler"));
		Pass(13000.f);
	}

	Processor->ConditionalBeginDestroy();
	Manager->Deinitialize();
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);

	Log = FString::Printf(TEXT("%s: P052 promotion self-test\n"), bPass ? TEXT("PASS") : TEXT("FAIL")) + Log;
	UE_LOG(LogMAZombieLod, Display, TEXT("P052 promotion self-test: %s"), bPass ? TEXT("PASS") : TEXT("FAIL"));
	return Log;
}
