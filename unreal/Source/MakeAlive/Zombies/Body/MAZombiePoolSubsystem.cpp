#include "Zombies/Body/MAZombiePoolSubsystem.h"

#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "MuCO/CustomizableObject.h"
#include "MuCO/CustomizableObjectInstance.h"
#include "TimerManager.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Data/MADataRegistry.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAZombiePool, Log, All);

namespace
{
	/** Neutral cloth dyes (blacks, greys, off-whites, brown/tan/khaki: the S118 palettes). */
	const FLinearColor GZombieTints[] = {
		FLinearColor(0.045f, 0.045f, 0.05f, 1.f),
		FLinearColor(0.12f, 0.12f, 0.125f, 1.f),
		FLinearColor(0.30f, 0.30f, 0.30f, 1.f),
		FLinearColor(0.65f, 0.63f, 0.58f, 1.f),
		FLinearColor(0.22f, 0.15f, 0.10f, 1.f),
		FLinearColor(0.45f, 0.36f, 0.25f, 1.f),
		FLinearColor(0.40f, 0.38f, 0.27f, 1.f),
	};

	constexpr int32 KTintCount = UE_ARRAY_COUNT(GZombieTints);
	constexpr int32 KLimbCount = 5;
	constexpr int32 KSlotSpacingCm = 300;
}

bool UMAZombiePoolSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && Super::ShouldCreateSubsystem(Outer);
}

void UMAZombiePoolSubsystem::Deinitialize()
{
	bDeinitialized = true;
	if (PlaceholderHandle.IsValid())
	{
		PlaceholderHandle->CancelHandle();
		PlaceholderHandle.Reset();
	}
	JobQueue.Reset();
	bJobRunning = false;
	ActiveActors.Reset();
	ActiveVariantIndices.Reset();
	PoolActors.Reset(); // the world destroys the actors itself
	Super::Deinitialize();
}

void UMAZombiePoolSubsystem::Configure(const FMAZombiePoolConfig& InConfig)
{
	if (bWarmUpStarted)
	{
		UE_LOG(LogMAZombiePool, Warning, TEXT("Configure ignored: the warm-up has already started"));
		return;
	}
	Config = InConfig;
	Config.PoolSize = FMath::Clamp(Config.PoolSize, 1, 64);
	Config.ActorPoolSize = FMath::Clamp(Config.ActorPoolSize, 0, 128);
	Config.ActorsPerFrame = FMath::Max(1, Config.ActorsPerFrame);
	bConfigured = true;
}

// ---- Variants: a pure function of (WorldSeed, Index) -------------------------------------------------------------------

FMAZombieVariant UMAZombiePoolSubsystem::RollVariant(int32 Index) const
{
	FRandomStream Random = UMAZombieArchetypeData::MakeSeedStream(Config.WorldSeed, Index);
	const UMAZombieArchetypeData* Archetype = MAData::FindZombie(Config.ArchetypeClass);

	FMAZombieVariant V;
	V.Index = Index;
	V.bMale = (Index % 2) == 1; // half and half, whatever the seed

	// Every value below is always drawn, in this order, so adding a source or an archetype never moves the rest of the stream.
	// Occupation: the archetype's own weights when they give a choice, otherwise even over the five (the pool wants variety).
	int32 NonZero = 0;
	if (Archetype)
	{
		const FMAZombieOccupationPool& P = Archetype->OccupationPool;
		NonZero = (P.Civilian > 0.f) + (P.Office > 0.f) + (P.Work > 0.f) + (P.Security > 0.f) + (P.Medical > 0.f);
	}
	const EMAZombieOccupation FromArchetype = Archetype ? Archetype->RollOccupation(Random) : EMAZombieOccupation::Civilian; // 1 draw
	const EMAZombieOccupation Uniform = static_cast<EMAZombieOccupation>(Random.RandRange(0, 4));                          // 1 draw
	V.Occupation = NonZero >= 2 ? FromArchetype : Uniform;

	const float PreSeveredChance = (Archetype && Archetype->PreSeveredSpawnChance > 0.f) ? Archetype->PreSeveredSpawnChance : Config.FallbackPreSeveredChance;
	V.bPreSevered = Random.FRand() < PreSeveredChance;                                  // 1 draw
	V.SeveredLimb = static_cast<EMAZombieLimb>(Random.RandRange(0, KLimbCount - 1));    // 1 draw
	Random.FRand();                                                                     // 1 draw (was the dirt; Nez 12-15: none)
	const float BloodRoll = Random.FRand();                                             // 1 draw
	const float Tear = 0.2f + 0.8f * Random.FRand();                                    // 1 draw
	const int32 TintIndex = Random.RandRange(0, KTintCount - 1);      // 1 draw
	const float Build = Random.FRand();                                                 // 1 draw
	const float GauntJitter = (Random.FRand() - 0.5f) * 0.2f;                           // 1 draw

	V.Gaunt = FMath::Clamp((Archetype ? Archetype->GauntMorphWeight : 0.7f) + GauntJitter, 0.f, 1.f);

	FMutableWardrobeLook Look = Config.OccupationLooks.FindRef(V.Occupation);
	Look.Dirt = 0.f;
	Look.Blood = BloodRoll * BloodRoll * (V.bPreSevered ? 1.f : 0.6f); // the cut ones are the bloodier
	Look.TearMaskStrength = Tear;
	Look.FabricTint = GZombieTints[TintIndex];
	Look.BodyBuild = Build;
	if (V.bPreSevered)
	{
		Look.CutHead = V.SeveredLimb == EMAZombieLimb::Head;
		Look.CutArmL = V.SeveredLimb == EMAZombieLimb::LeftArm;
		Look.CutArmR = V.SeveredLimb == EMAZombieLimb::RightArm;
		Look.CutLegL = V.SeveredLimb == EMAZombieLimb::LeftLeg;
		Look.CutLegR = V.SeveredLimb == EMAZombieLimb::RightLeg;
	}
	V.Look = Look;
	return V;
}

int32 UMAZombiePoolSubsystem::VariantIndexForZombie(int32 ZombieIndex) const
{
	FRandomStream Random = UMAZombieArchetypeData::MakeSeedStream(Config.WorldSeed ^ 0x2F1A7C35, ZombieIndex);
	return Random.RandRange(0, FMath::Max(Config.PoolSize, 1) - 1);
}

const FMAZombieVariant& UMAZombiePoolSubsystem::GetVariant(int32 VariantIndex) const
{
	static const FMAZombieVariant Empty;
	return Variants.IsValidIndex(VariantIndex) ? Variants[VariantIndex] : Empty;
}

USkeletalMesh* UMAZombiePoolSubsystem::GetVariantMesh(int32 VariantIndex) const
{
	if (Variants.IsEmpty())
	{
		return nullptr;
	}
	const int32 Wrapped = ((VariantIndex % Variants.Num()) + Variants.Num()) % Variants.Num();
	return Variants[Wrapped].Mesh;
}

UCustomizableObject* UMAZombiePoolSubsystem::ObjectFor(bool bMale) const
{
	return bMale ? LoadedObjectMale.Get() : LoadedObjectFemale.Get();
}

void UMAZombiePoolSubsystem::ApplyToInstance(UCustomizableObjectInstance* Instance, const FMAZombieVariant& Variant, const FMutableWardrobeLook& Look) const
{
	namespace N = MutableWardrobeNames;
	UCustomizableObject* CO = Instance->GetCustomizableObject();
	auto Slot = [&](const TCHAR* Name, const FString& Option) { if (CO->ContainsParameter(Name)) Instance->SetEnumParameterSelectedOption(Name, Option); };
	auto Amount = [&](const TCHAR* Name, float Value) { if (CO->ContainsParameter(Name)) Instance->SetFloatParameterSelectedOption(Name, Value); };
	auto Tint = [&](const TCHAR* Name, const FLinearColor& Value) { if (CO->ContainsParameter(Name)) Instance->SetColorParameterSelectedOption(Name, Value); };
	auto Flag = [&](const TCHAR* Name, bool bOn) { if (CO->ContainsParameter(Name)) Instance->SetEnumParameterSelectedOption(Name, bOn ? TEXT("On") : TEXT("None")); };

	Slot(N::InnerTop, Look.InnerTop);
	Slot(N::OuterLayer, Look.OuterLayer);
	Slot(N::Bottoms, Look.Bottoms);
	Slot(N::Footwear, Look.Footwear);
	Slot(N::Headwear, Look.Headwear);
	Amount(N::Dirt, Look.Dirt);
	Amount(N::Blood, Look.Blood);
	Amount(N::Tear, Look.TearMaskStrength);
	Amount(N::BodyBuild, Look.BodyBuild);
	Tint(N::Tint, Look.FabricTint);
	Tint(TEXT("TintOuterLayer"), Look.TintOuterLayer);
	Tint(TEXT("TintBottoms"), Look.TintBottoms);
	Tint(TEXT("TintFootwear"), Look.TintFootwear);
	Flag(TEXT("Cut_Head"), Look.CutHead);
	Flag(TEXT("Cut_ArmL"), Look.CutArmL);
	Flag(TEXT("Cut_ArmR"), Look.CutArmR);
	Flag(TEXT("Cut_LegL"), Look.CutLegL);
	Flag(TEXT("Cut_LegR"), Look.CutLegR);
	// P036/P037's gaunt body morph; the CO (P042) names it. Assumed name: "GauntMorph".
	Amount(TEXT("GauntMorph"), Variant.Gaunt);
}

// ---- Warm-up -------------------------------------------------------------------------------------------------------

void UMAZombiePoolSubsystem::WarmUp()
{
	UWorld* World = GetWorld();
	if (bWarmUpStarted || !World)
	{
		return;
	}
	bWarmUpStarted = true;
	WarmUpStartedAt = FPlatformTime::Seconds();
	if (!bConfigured)
	{
		UE_LOG(LogMAZombiePool, Warning, TEXT("WarmUp without Configure: no source, no actor class"));
	}

	Variants.Reset();
	for (int32 I = 0; I < Config.PoolSize; ++I)
	{
		Variants.Add(RollVariant(I));
	}

	// Meshes are only for what is drawn: a dedicated server keeps the descriptions and skips the builds.
	const bool bCosmetic = World->GetNetMode() != NM_DedicatedServer;
	const bool bMutable = !Config.ObjectFemale.IsNull() || !Config.ObjectMale.IsNull();
	if (!bCosmetic)
	{
		bMeshPoolReady = true;
		bSeverCacheReady = true;
		OnMeshPoolReady.Broadcast();
	}
	else if (bMutable)
	{
		StartMutablePool();
	}
	else
	{
		BuildPlaceholderPool();
	}

	// Actors: only where the server's actors are spawned (a client gets the replicated ones).
	if (!Config.ActorClass || Config.ActorPoolSize <= 0 || World->GetNetMode() == NM_Client)
	{
		bActorPoolReady = true;
		OnActorPoolReady.Broadcast();
	}
	else
	{
		SpawnActorBatch();
	}
}

void UMAZombiePoolSubsystem::BuildPlaceholderPool()
{
	TArray<FSoftObjectPath> Paths;
	for (const TSoftObjectPtr<USkeletalMesh>& Soft : Config.PlaceholderMeshesFemale) { if (!Soft.IsNull()) Paths.AddUnique(Soft.ToSoftObjectPath()); }
	for (const TSoftObjectPtr<USkeletalMesh>& Soft : Config.PlaceholderMeshesMale) { if (!Soft.IsNull()) Paths.AddUnique(Soft.ToSoftObjectPath()); }
	if (Paths.IsEmpty())
	{
		UE_LOG(LogMAZombiePool, Error, TEXT("No Customizable Object and no placeholder meshes: the mesh pool stays empty"));
		return;
	}

	auto Assign = [this]()
	{
		if (bDeinitialized)
		{
			return;
		}
		int32 Missing = 0;
		for (FMAZombieVariant& V : Variants)
		{
			const TArray<TSoftObjectPtr<USkeletalMesh>>& List = V.bMale ? Config.PlaceholderMeshesMale : Config.PlaceholderMeshesFemale;
			const TArray<TSoftObjectPtr<USkeletalMesh>>& Other = V.bMale ? Config.PlaceholderMeshesFemale : Config.PlaceholderMeshesMale;
			const TArray<TSoftObjectPtr<USkeletalMesh>>& Use = List.IsEmpty() ? Other : List; // one list only: both sexes use it
			if (Use.IsEmpty())
			{
				++Missing;
				continue;
			}
			const int32 Pick = static_cast<int32>((static_cast<uint32>(V.Index / 2) + GetTypeHash(Config.WorldSeed)) % static_cast<uint32>(Use.Num()));
			V.Mesh = Use[Pick].Get();
			Missing += V.Mesh ? 0 : 1;
			if (V.Mesh)
			{
				LoadedPlaceholders.AddUnique(V.Mesh);
			}
		}
		MeshPoolBuildSec = static_cast<float>(FPlatformTime::Seconds() - WarmUpStartedAt);
		const int32 Unfilled = FillFallbackMeshes(); // FLASH-06: a variant without a placeholder borrows another's, the pool still settles
		bMeshPoolReady = true;
		bSeverCacheReady = true; // placeholders have no cut meshes: GetSeveredVariantMesh hands back the uncut one
		UE_LOG(LogMAZombiePool, Log, TEXT("Mesh pool (placeholders): %d variants, %d without a mesh of their own, %d with none at all, %.3f s"), Variants.Num(), Missing, Unfilled, MeshPoolBuildSec);
		RefreshActiveActorMeshes();
		OnMeshPoolReady.Broadcast();
	};

	PlaceholderHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths, FStreamableDelegate::CreateWeakLambda(this, Assign));
}

void UMAZombiePoolSubsystem::StartMutablePool()
{
	// The Customizable Objects load once, here, not during play.
	LoadedObjectFemale = Config.ObjectFemale.IsNull() ? nullptr : Config.ObjectFemale.LoadSynchronous();
	LoadedObjectMale = Config.ObjectMale.IsNull() ? nullptr : Config.ObjectMale.LoadSynchronous();

	BaseJobsLeft = Variants.Num();
	BaseFailures = 0;
	for (const FMAZombieVariant& V : Variants)
	{
		FMeshJob Job;
		Job.VariantIndex = V.Index;
		EnqueueJob(Job, false);
	}
	PumpJobs();
}

void UMAZombiePoolSubsystem::EnqueueJob(const FMeshJob& Job, bool bFront)
{
	if (bFront)
	{
		JobQueue.Insert(Job, 0);
	}
	else
	{
		JobQueue.Add(Job);
	}
}

void UMAZombiePoolSubsystem::PumpJobs()
{
	UWorld* World = GetWorld();
	if (bDeinitialized || !World || bJobRunning || JobQueue.IsEmpty())
	{
		return;
	}
	const FMeshJob Job = JobQueue[0];
	JobQueue.RemoveAt(0);
	const FMAZombieVariant& Variant = Variants[Job.VariantIndex];

	UCustomizableObject* CO = ObjectFor(Variant.bMale);
	if (!CO || !CO->IsCompiled())
	{
		UE_LOG(LogMAZombiePool, Warning, TEXT("Variant %d: Customizable Object for %s is %s"), Job.VariantIndex, Variant.bMale ? TEXT("male") : TEXT("female"), CO ? TEXT("not compiled") : TEXT("not set"));
		FinishJob(Job, nullptr, false);
		return;
	}

	FMutableWardrobeLook Look = Variant.Look;
	switch (static_cast<EMAZombieLimb>(Job.LimbIndex))
	{
	case EMAZombieLimb::Head: Look.CutHead = true; break;
	case EMAZombieLimb::LeftArm: Look.CutArmL = true; break;
	case EMAZombieLimb::RightArm: Look.CutArmR = true; break;
	case EMAZombieLimb::LeftLeg: Look.CutLegL = true; break;
	case EMAZombieLimb::RightLeg: Look.CutLegR = true; break;
	default: break;
	}

	UCustomizableObjectInstance* Instance = CO->CreateInstance();
	if (!Instance)
	{
		FinishJob(Job, nullptr, false);
		return;
	}
	Instances.Add(Instance);
	ApplyToInstance(Instance, Variant, Look);

	bJobRunning = true;
	const FName ComponentName = Config.MeshComponentName;
	const TWeakObjectPtr<UCustomizableObjectInstance> WeakInstance = Instance;
	FInstanceUpdateNativeDelegate Done;
	Done.AddWeakLambda(this, [this, Job, WeakInstance, ComponentName](const FUpdateContext& Result)
	{
		const bool bOk = Result.UpdateResult == EUpdateResult::Success || Result.UpdateResult == EUpdateResult::Warning;
		USkeletalMesh* Mesh = (bOk && WeakInstance.IsValid()) ? WeakInstance->GetSkeletalMeshComponentSkeletalMesh(ComponentName) : nullptr;
		FinishJob(Job, Mesh, Mesh != nullptr);
	});
	// The base pool and what play asks for are urgent; the warm-up's sever cache can wait its turn on Mutable's threads.
	Instance->UpdateSkeletalMeshAsyncResult(Done, true, !Job.bPrewarm);
}

void UMAZombiePoolSubsystem::FinishJob(const FMeshJob& Job, USkeletalMesh* Mesh, bool bOk)
{
	bJobRunning = false;
	if (bDeinitialized)
	{
		return;
	}
	if (!Variants.IsValidIndex(Job.VariantIndex))
	{
		return;
	}
	if (Job.LimbIndex == INDEX_NONE)
	{
		Variants[Job.VariantIndex].Mesh = Mesh;
		--BaseJobsLeft;
		BaseFailures += bOk ? 0 : 1;
		if (!bOk)
		{
			UE_LOG(LogMAZombiePool, Error, TEXT("Variant %d: the mesh update failed"), Job.VariantIndex);
		}
		CheckMeshPoolDone();
	}
	else
	{
		if (bOk)
		{
			SeverCache.Add(SeverKey(Job.VariantIndex, Job.LimbIndex), Mesh);
			OnSeverMeshReady.Broadcast(Job.VariantIndex, static_cast<EMAZombieLimb>(Job.LimbIndex));
		}
		else
		{
			SeverQueued.Remove(SeverKey(Job.VariantIndex, Job.LimbIndex)); // asked for again later, it tries again
		}
		if (Job.bPrewarm && --SeverPrewarmLeft <= 0 && !bSeverCacheReady)
		{
			bSeverCacheReady = true;
			UE_LOG(LogMAZombiePool, Log, TEXT("Sever cache built: %d meshes, %.3f s after the warm-up began"), SeverCache.Num(), FPlatformTime::Seconds() - WarmUpStartedAt);
		}
	}

	// The next job starts on the next tick, never inside the callback (an update that needs no work may call back at once).
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this]() { PumpJobs(); }));
	}
}

void UMAZombiePoolSubsystem::CheckMeshPoolDone()
{
	if (BaseJobsLeft > 0 || bMeshPoolReady)
	{
		return;
	}
	MeshPoolBuildSec = static_cast<float>(FPlatformTime::Seconds() - WarmUpStartedAt);
	// FLASH-06: the pool is settled once every base job has finished, failures included. A failed variant borrows
	// another variant's body (FillFallbackMeshes), so a missing Customizable Object or one failed update no longer
	// blocks the sever cache, the actors' meshes or OnMeshPoolReady for good.
	const int32 Unfilled = FillFallbackMeshes();
	bMeshPoolReady = true;
	UE_LOG(LogMAZombiePool, Log, TEXT("Mesh pool (Mutable): %d variants, %d failed (%d with no mesh at all), %.3f s"), Variants.Num(), BaseFailures, Unfilled, MeshPoolBuildSec);
	if (Unfilled == Variants.Num() && !Variants.IsEmpty())
	{
		UE_LOG(LogMAZombiePool, Error, TEXT("Mesh pool (Mutable): no variant built; zombies will have no body mesh"));
	}
	QueueSeverPrewarm();
	RefreshActiveActorMeshes();
	OnMeshPoolReady.Broadcast();
}

int32 UMAZombiePoolSubsystem::FillFallbackMeshes()
{
	TArray<int32> Good;
	for (FMAZombieVariant& V : Variants)
	{
		V.bMeshFallback = V.Mesh == nullptr;
		if (!V.bMeshFallback)
		{
			Good.Add(V.Index);
		}
	}
	int32 Unfilled = 0;
	for (FMAZombieVariant& V : Variants)
	{
		if (!V.bMeshFallback)
		{
			continue;
		}
		TArray<int32> SameSex;
		for (const int32 G : Good)
		{
			if (Variants[G].bMale == V.bMale)
			{
				SameSex.Add(G);
			}
		}
		const TArray<int32>& From = SameSex.IsEmpty() ? Good : SameSex;
		if (From.IsEmpty())
		{
			++Unfilled;
			continue;
		}
		V.Mesh = Variants[From[(V.Index / 2) % From.Num()]].Mesh; // deterministic: the same pool gives the same stand-in
	}
	return Unfilled;
}

void UMAZombiePoolSubsystem::QueueSeverPrewarm()
{
	SeverPrewarmLeft = 0;
	for (const FMAZombieVariant& V : Variants)
	{
		if (V.bMeshFallback)
		{
			continue; // its own build failed: a cut build would fail too (GetSeveredVariantMesh hands back the borrowed uncut body)
		}
		for (int32 Limb = 0; Limb < KLimbCount; ++Limb)
		{
			if ((Config.SeverPrewarmLimbMask & (1 << Limb)) == 0)
			{
				continue;
			}
			const int64 Key = SeverKey(V.Index, Limb);
			if (V.bPreSevered && static_cast<int32>(V.SeveredLimb) == Limb)
			{
				SeverCache.Add(Key, V.Mesh); // already cut: the variant's own mesh
				continue;
			}
			if (SeverQueued.Contains(Key))
			{
				continue;
			}
			SeverQueued.Add(Key);
			FMeshJob Job;
			Job.VariantIndex = V.Index;
			Job.LimbIndex = Limb;
			Job.bPrewarm = true;
			EnqueueJob(Job, false);
			++SeverPrewarmLeft;
		}
	}
	bSeverCacheReady = SeverPrewarmLeft == 0;
}

USkeletalMesh* UMAZombiePoolSubsystem::GetSeveredVariantMesh(int32 VariantIndex, EMAZombieLimb Limb)
{
	if (Variants.IsEmpty())
	{
		return nullptr;
	}
	const int32 Index = ((VariantIndex % Variants.Num()) + Variants.Num()) % Variants.Num();
	const int32 LimbIndex = static_cast<int32>(Limb);
	const FMAZombieVariant& V = Variants[Index];
	if (!LoadedObjectFemale && !LoadedObjectMale) // placeholders: no cut meshes exist
	{
		return V.Mesh;
	}
	if ((V.bPreSevered && V.SeveredLimb == Limb) || V.bMeshFallback)
	{
		return V.Mesh;
	}
	const int64 Key = SeverKey(Index, LimbIndex);
	if (const TObjectPtr<USkeletalMesh>* Found = SeverCache.Find(Key))
	{
		return Found->Get();
	}
	if (!SeverQueued.Contains(Key) && bMeshPoolReady)
	{
		SeverQueued.Add(Key);
		FMeshJob Job;
		Job.VariantIndex = Index;
		Job.LimbIndex = LimbIndex;
		EnqueueJob(Job, true);
		PumpJobs();
	}
	return nullptr;
}

// ---- Actor pool ----------------------------------------------------------------------------------------------------

void UMAZombiePoolSubsystem::SpawnActorBatch()
{
	UWorld* World = GetWorld();
	if (bDeinitialized || !World || !Config.ActorClass)
	{
		return;
	}
	for (int32 N = 0; N < Config.ActorsPerFrame && PoolActors.Num() < Config.ActorPoolSize; ++N)
	{
		const int32 Slot = PoolActors.Num();
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		const FVector Park = Config.ParkLocation + FVector(Slot * KSlotSpacingCm, 0.0, 0.0);
		AActor* Actor = World->SpawnActor<AActor>(Config.ActorClass, FTransform(FRotator::ZeroRotator, Park), Params);
		if (!Actor)
		{
			UE_LOG(LogMAZombiePool, Error, TEXT("Actor pool: could not spawn %s (stopping after %d actors)"), *GetNameSafe(Config.ActorClass), PoolActors.Num());
			if (PoolActors.Num() > 0)
			{
				bActorPoolReady = true;
				OnActorPoolReady.Broadcast();
			}
			return; // do not retry a broken class or world every tick
		}
		ParkActor(Actor);
		PoolActors.Add(Actor);
	}

	if (PoolActors.Num() < Config.ActorPoolSize)
	{
		World->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this]() { SpawnActorBatch(); }));
		return;
	}
	bActorPoolReady = true;
	UE_LOG(LogMAZombiePool, Log, TEXT("Actor pool: %d parked %s"), PoolActors.Num(), *GetNameSafe(Config.ActorClass));
	OnActorPoolReady.Broadcast();
}

void UMAZombiePoolSubsystem::ParkActor(AActor* Actor) const
{
	if (ACharacter* Character = Cast<ACharacter>(Actor))
	{
		if (UCharacterMovementComponent* Movement = Character->GetCharacterMovement())
		{
			Movement->StopMovementImmediately();
			Movement->DisableMovement();
		}
	}
	Actor->SetActorHiddenInGame(true);
	Actor->SetActorEnableCollision(false);
	Actor->SetActorTickEnabled(false);
	TInlineComponentArray<UActorComponent*> Components(Actor);
	for (UActorComponent* Component : Components)
	{
		if (Component->PrimaryComponentTick.bCanEverTick)
		{
			Component->SetComponentTickEnabled(false);
		}
	}
}

void UMAZombiePoolSubsystem::UnparkActor(AActor* Actor, const FTransform& Where) const
{
	Actor->SetActorTransform(Where, false, nullptr, ETeleportType::TeleportPhysics);
	Actor->SetActorEnableCollision(true);
	Actor->SetActorHiddenInGame(false);
	Actor->SetActorTickEnabled(true);
	TInlineComponentArray<UActorComponent*> Components(Actor);
	for (UActorComponent* Component : Components)
	{
		if (Component->PrimaryComponentTick.bCanEverTick && Component->PrimaryComponentTick.bStartWithTickEnabled)
		{
			Component->SetComponentTickEnabled(true);
		}
	}
	if (ACharacter* Character = Cast<ACharacter>(Actor))
	{
		if (UCharacterMovementComponent* Movement = Character->GetCharacterMovement())
		{
			Movement->SetMovementMode(MOVE_Walking);
		}
	}
}

void UMAZombiePoolSubsystem::ApplyVariantMesh(AActor* Actor, int32 VariantIndex) const
{
	if (!IsValid(Actor))
	{
		return;
	}
	USkeletalMesh* Mesh = GetVariantMesh(VariantIndex);
	if (!Mesh && (!bMeshPoolReady || Actor->GetNetMode() == NM_DedicatedServer))
	{
		return; // mesh pool not ready yet (RefreshActiveActorMeshes dresses it once it is), or a dedicated server that builds no meshes and keeps the actor's own for traces
	}
	USkeletalMeshComponent* Body = nullptr;
	if (const ACharacter* Character = Cast<ACharacter>(Actor))
	{
		Body = Character->GetMesh();
	}
	if (!Body)
	{
		Body = Actor->FindComponentByClass<USkeletalMeshComponent>();
	}
	// FLASH-06: a settled pool with no mesh for this variant (nothing built at all) clears the body instead of leaving
	// the previous zombie's mesh on a reused actor.
	if (Body && Body->GetSkeletalMeshAsset() != Mesh)
	{
		Body->SetSkeletalMesh(Mesh);
	}
}

void UMAZombiePoolSubsystem::RefreshActiveActorMeshes()
{
	if (!IsMeshPoolReady())
	{
		return;
	}
	for (auto It = ActiveVariantIndices.CreateIterator(); It; ++It)
	{
		AActor* Actor = It.Key().Get();
		if (!IsValid(Actor))
		{
			It.RemoveCurrent();
			continue;
		}
		int32 VariantIndex = It.Value();
		if (const AMAZombieCharacter* Zombie = Cast<AMAZombieCharacter>(Actor))
		{
			// A promoted/reanimated zombie already carries its exact entity variant; the acquired index is only the fallback.
			if (Zombie->IsActivated())
			{
				VariantIndex = static_cast<int32>(Zombie->GetSpawnSpec().VariantSeed);
			}
		}
		ApplyVariantMesh(Actor, VariantIndex);
	}
}

AActor* UMAZombiePoolSubsystem::AcquireZombie(const FTransform& Where, int32 ZombieIndex)
{
	if (bDeinitialized)
	{
		return nullptr;
	}
	const int32 Count = PoolActors.Num();
	const int32 VariantIndex = VariantIndexForZombie(ZombieIndex);
	for (int32 K = 0; K < Count; ++K)
	{
		const int32 Slot = (RingNext + K) % Count;
		AActor* Actor = PoolActors[Slot];
		if (!IsValid(Actor) || ActiveActors.Contains(Actor))
		{
			continue;
		}
		RingNext = (Slot + 1) % Count;

		// The mesh first, so the zombie is never seen with the last one's body. If the pool is still
		// loading, the variant is remembered and refreshed when the mesh pool becomes ready.
		ApplyVariantMesh(Actor, VariantIndex);
		UnparkActor(Actor, Where);
		ActiveActors.Add(Actor);
		ActiveVariantIndices.Add(TWeakObjectPtr<AActor>(Actor), VariantIndex);
		OnZombieAcquired.Broadcast(Actor);
		return Actor;
	}

	++ActorPoolMisses;
	UE_LOG(LogMAZombiePool, Warning, TEXT("Actor pool empty (%d actors, %d misses, warm-up %s/%s): no zombie spawned in play"),
		Count, ActorPoolMisses, bActorPoolReady ? TEXT("ready") : TEXT("warming"), bMeshPoolReady ? TEXT("ready") : TEXT("warming"));
	return nullptr;
}

bool UMAZombiePoolSubsystem::ReleaseZombie(AActor* Zombie)
{
	if (bDeinitialized || !Zombie)
	{
		return false;
	}
	const int32 Slot = PoolActors.Find(Zombie);
	if (Slot == INDEX_NONE || !IsValid(Zombie) || !ActiveActors.Contains(Zombie))
	{
		return false;
	}
	OnZombieReleased.Broadcast(Zombie);
	ActiveActors.Remove(Zombie);
	ActiveVariantIndices.Remove(TWeakObjectPtr<AActor>(Zombie));
	ParkActor(Zombie);
	Zombie->SetActorLocation(Config.ParkLocation + FVector(Slot * KSlotSpacingCm, 0.0, 0.0), false, nullptr, ETeleportType::TeleportPhysics);
	return true;
}

int32 UMAZombiePoolSubsystem::GetActorPoolFree() const
{
	int32 Free = 0;
	for (const TObjectPtr<AActor>& Pooled : PoolActors)
	{
		AActor* Actor = Pooled;
		Free += (IsValid(Actor) && !ActiveActors.Contains(Actor)) ? 1 : 0;
	}
	return Free;
}
