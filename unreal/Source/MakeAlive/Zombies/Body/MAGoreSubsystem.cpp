#include "Zombies/Body/MAGoreSubsystem.h"

#include "Components/DecalComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInterface.h"
#include "Particles/ParticleSystemComponent.h"
#include "TimerManager.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Creation/MutableWardrobe.h"
#include "Zombies/Body/MAZombieCharacter.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAGore, Log, All);

namespace
{
	TAutoConsoleVariable<int32> CVarGore(TEXT("MA.Gore"), 1, TEXT("P048: 1 = blood bursts, wound decals, puddles and survivor splatter, 0 = none."), ECVF_Default);

	/** Niagara is not linked into this module: the engine's pooled spawn function is called by name, skipped if the plugin is not there. */
	UObject* SpawnNiagaraPooled(UObject* World, UObject* System, const FVector& At, const FRotator& Rotation)
	{
		if (!System)
		{
			return nullptr;
		}
		UClass* Library = FindObject<UClass>(nullptr, TEXT("/Script/Niagara.NiagaraFunctionLibrary"));
		UFunction* Function = Library ? Library->FindFunctionByName(TEXT("SpawnSystemAtLocation")) : nullptr;
		if (!Function)
		{
			return nullptr;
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
		UObject* Spawned = nullptr;
		if (FObjectProperty* Return = CastField<FObjectProperty>(Function->GetReturnProperty()))
		{
			Spawned = Return->GetObjectPropertyValue(Return->ContainerPtrToValuePtr<void>(Params));
		}
		Function->DestroyStruct(Params);
		FMemory::Free(Params);
		return Spawned;
	}

	/** UNiagaraComponent::SetVariableFloat(Name, Value), by name. */
	void SetNiagaraFloat(UObject* Component, FName Name, float Value)
	{
		UFunction* Function = Component ? Component->FindFunction(TEXT("SetVariableFloat")) : nullptr;
		if (!Function || Function->ParmsSize < static_cast<int32>(sizeof(FName) + sizeof(float)))
		{
			return;
		}
		uint8* Params = static_cast<uint8*>(FMemory::Malloc(Function->ParmsSize, 16));
		FMemory::Memzero(Params, Function->ParmsSize);
		Function->InitializeStruct(Params);
		if (FNameProperty* N = CastField<FNameProperty>(Function->FindPropertyByName(TEXT("InVariableName"))))
		{
			N->SetPropertyValue(N->ContainerPtrToValuePtr<void>(Params), Name);
		}
		if (FFloatProperty* V = CastField<FFloatProperty>(Function->FindPropertyByName(TEXT("InValue"))))
		{
			V->SetPropertyValue(V->ContainerPtrToValuePtr<void>(Params), Value);
		}
		Component->ProcessEvent(Function, Params);
		Function->DestroyStruct(Params);
		FMemory::Free(Params);
	}

	/** Where a zone's hit lands on the body (the bone the zone is named after). */
	FName ZoneBone(EMAZombieHitZone Zone)
	{
		switch (Zone)
		{
		case EMAZombieHitZone::Head: return FName(TEXT("head"));
		case EMAZombieHitZone::ArmL: return FName(TEXT("lowerarm_l"));
		case EMAZombieHitZone::ArmR: return FName(TEXT("lowerarm_r"));
		case EMAZombieHitZone::LegL: return FName(TEXT("calf_l"));
		case EMAZombieHitZone::LegR: return FName(TEXT("calf_r"));
		default: return FName(TEXT("spine_03"));
		}
	}

	bool FxAlive(const TWeakObjectPtr<UObject>& Fx)
	{
		const UActorComponent* Component = Cast<UActorComponent>(Fx.Get());
		return Component && Component->IsActive();
	}
}

// ---- Proxy ---------------------------------------------------------------------------------------------------------

void UMAGoreZombieProxy::Bind(UMAGoreSubsystem* InOwner, AMAZombieCharacter* InZombie)
{
	Owner = InOwner;
	Zombie = InZombie;
	InZombie->OnLimbSevered.AddUniqueDynamic(this, &UMAGoreZombieProxy::HandleLimbSevered);
	InZombie->OnDied.AddUniqueDynamic(this, &UMAGoreZombieProxy::HandleDied);
	if (UMAZombieDamageComponent* Damage = InZombie->GetDamageComponent())
	{
		Damage->OnZoneHit.AddUniqueDynamic(this, &UMAGoreZombieProxy::HandleZoneHit);
	}
}

void UMAGoreZombieProxy::Unbind()
{
	if (AMAZombieCharacter* Z = Zombie.Get())
	{
		Z->OnLimbSevered.RemoveDynamic(this, &UMAGoreZombieProxy::HandleLimbSevered);
		Z->OnDied.RemoveDynamic(this, &UMAGoreZombieProxy::HandleDied);
		if (UMAZombieDamageComponent* Damage = Z->GetDamageComponent())
		{
			Damage->OnZoneHit.RemoveDynamic(this, &UMAGoreZombieProxy::HandleZoneHit);
		}
	}
	Zombie.Reset();
}

void UMAGoreZombieProxy::HandleLimbSevered(EMAZombieLimb Limb, FName Bone)
{
	if (UMAGoreSubsystem* Gore = Owner.Get())
	{
		Gore->NotifyLimbSevered(Zombie.Get(), Limb, Bone);
	}
}

void UMAGoreZombieProxy::HandleDied(AMAZombieCharacter* DeadZombie)
{
	if (UMAGoreSubsystem* Gore = Owner.Get())
	{
		Gore->NotifyZombieDied(DeadZombie ? DeadZombie : Zombie.Get());
	}
}

void UMAGoreZombieProxy::HandleZoneHit(EMAZombieHitZone Zone, float HealthDamage, bool bArmorDeflected)
{
	AMAZombieCharacter* Z = Zombie.Get();
	UMAGoreSubsystem* Gore = Owner.Get();
	if (!Z || !Gore || HealthDamage <= 0.f || bArmorDeflected)
	{
		return;
	}
	if (const UMAZombieDamageComponent* Damage = Z->GetDamageComponent(); Damage && Damage->WoundWasReported())
	{
		return; // the damage component gave NotifyBulletWound the real impact point for this hit (P049)
	}
	// OnZoneHit carries no impact point: the zone's bone stands in for it, and the round is taken to come from the nearest
	// survivor (a shot is usually the nearest survivor's). NotifyBulletWound has the exact version for a caller that knows it.
	const USkeletalMeshComponent* Body = Z->GetMesh();
	const FVector At = Body ? Body->GetSocketLocation(ZoneBone(Zone)) : Z->GetActorLocation();
	FVector Direction = -Z->GetActorForwardVector();
	float Best = TNumericLimits<float>::Max();
	for (TActorIterator<ASurvivorCharacter> It(Z->GetWorld()); It; ++It)
	{
		const float D = FVector::DistSquared(It->GetActorLocation(), Z->GetActorLocation());
		if (D < Best)
		{
			Best = D;
			Direction = (Z->GetActorLocation() - It->GetActorLocation()).GetSafeNormal();
		}
	}
	Gore->NotifyBulletWound(Z, At, Direction, Zone == EMAZombieHitZone::Head);
}

// ---- Subsystem -----------------------------------------------------------------------------------------------------

bool UMAGoreSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && World->GetNetMode() != NM_DedicatedServer && Super::ShouldCreateSubsystem(Outer);
}

bool UMAGoreSubsystem::IsCosmeticWorld() const
{
	return GetWorld() && GetWorld()->GetNetMode() != NM_DedicatedServer && CVarGore.GetValueOnGameThread() != 0;
}

TStatId UMAGoreSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMAGoreSubsystem, STATGROUP_Tickables);
}

bool UMAGoreSubsystem::IsTickable() const
{
	return bReady && (Fountains.Num() > 0 || Puddles.Num() > 0);
}

void UMAGoreSubsystem::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	WoundRing.Cap = MaxDecals;
	PuddleRing.Cap = MaxPuddles;
	SpawnHandle = World.AddOnActorSpawnedHandler(FOnActorSpawned::FDelegate::CreateUObject(this, &UMAGoreSubsystem::OnZombieSpawned));
	for (TActorIterator<AMAZombieCharacter> It(&World); It; ++It)
	{
		BindZombie(*It);
	}
	bReady = true;
	UE_LOG(LogMAGore, Display, TEXT("GORE ready: <= %d emitters, %d wound decals, %d puddles; systems %s, decal materials %s"), MaxLiveEmitters, MaxDecals, MaxPuddles,
		(BulletWoundPuff.IsNull() && HeadshotMist.IsNull() && ArterialFountain.IsNull()) ? TEXT("not set") : TEXT("set"),
		(WoundDecalMaterial.IsNull() && PuddleDecalMaterial.IsNull()) ? TEXT("not set") : TEXT("set"));
}

void UMAGoreSubsystem::Deinitialize()
{
	if (UWorld* World = GetWorld())
	{
		World->RemoveOnActorSpawnedHandler(SpawnHandle);
	}
	for (UMAGoreZombieProxy* Proxy : Proxies)
	{
		if (Proxy)
		{
			Proxy->Unbind();
		}
	}
	Proxies.Reset();
	Fountains.Reset();
	Puddles.Reset();
	LiveFx.Reset();
	if (Host)
	{
		Host->Destroy();
		Host = nullptr;
	}
	WoundRing = FMAGoreDecalRing();
	PuddleRing = FMAGoreDecalRing();
	bReady = false;
	Super::Deinitialize();
}

void UMAGoreSubsystem::Configure(TSoftObjectPtr<UObject> InBulletWoundPuff, TSoftObjectPtr<UObject> InHeadshotMist, TSoftObjectPtr<UObject> InArterialFountain,
	TSoftObjectPtr<UMaterialInterface> InWoundDecal, TSoftObjectPtr<UMaterialInterface> InPuddleDecal)
{
	BulletWoundPuff = InBulletWoundPuff;
	HeadshotMist = InHeadshotMist;
	ArterialFountain = InArterialFountain;
	WoundDecalMaterial = InWoundDecal;
	PuddleDecalMaterial = InPuddleDecal;
}

void UMAGoreSubsystem::OnZombieSpawned(AActor* Actor)
{
	if (AMAZombieCharacter* Zombie = Cast<AMAZombieCharacter>(Actor))
	{
		BindZombie(Zombie);
	}
}

void UMAGoreSubsystem::BindZombie(AMAZombieCharacter* Zombie)
{
	if (!Zombie)
	{
		return;
	}
	PruneProxies();
	for (const UMAGoreZombieProxy* Existing : Proxies)
	{
		if (Existing && Existing->Zombie.Get() == Zombie)
		{
			return;
		}
	}
	UMAGoreZombieProxy* Proxy = NewObject<UMAGoreZombieProxy>(this);
	Proxy->Bind(this, Zombie);
	Proxies.Add(Proxy);
}

void UMAGoreSubsystem::PruneProxies()
{
	Proxies.RemoveAllSwap([](const UMAGoreZombieProxy* Proxy) { return !Proxy || !Proxy->Zombie.IsValid(); });
}

// ---- Emitters ------------------------------------------------------------------------------------------------------

int32 UMAGoreSubsystem::GetLiveEmitters()
{
	LiveFx.RemoveAllSwap([](const TWeakObjectPtr<UObject>& Fx) { return !FxAlive(Fx); });
	return LiveFx.Num();
}

UObject* UMAGoreSubsystem::SpawnFx(const TSoftObjectPtr<UObject>& System, const FVector& At, const FRotator& Rotation, bool bEvictOldest)
{
	if (System.IsNull() || !IsCosmeticWorld())
	{
		return nullptr;
	}
	if (GetLiveEmitters() >= MaxLiveEmitters)
	{
		if (!bEvictOldest)
		{
			++EmittersRefused;
			return nullptr;
		}
		// Remove, keep order: the oldest goes first.
		if (UFXSystemComponent* Oldest = Cast<UFXSystemComponent>(LiveFx[0].Get()))
		{
			Oldest->DeactivateImmediate();
		}
		LiveFx.RemoveAt(0);
	}
	UObject* Asset = System.Get();
	if (!Asset)
	{
		Asset = System.LoadSynchronous();
	}
	UObject* Spawned = SpawnNiagaraPooled(GetWorld(), Asset, At, Rotation);
	if (!Spawned)
	{
		return nullptr;
	}
	LiveFx.Add(Spawned);
	++EmittersSpawned;
	return Spawned;
}

void UMAGoreSubsystem::NotifyBulletWound(AMAZombieCharacter* Zombie, FVector Location, FVector TravelDirection, bool bHeadshot)
{
	if (!Zombie || !IsCosmeticWorld())
	{
		return;
	}
	const FVector Direction = TravelDirection.GetSafeNormal();
	// The puff and the mist spray out the way the round went.
	SpawnFx(bHeadshot ? HeadshotMist : BulletWoundPuff, Location, Direction.IsNearlyZero() ? FRotator::ZeroRotator : Direction.Rotation(), false);

	// The exit wound: the first surface within 3.5 m behind the hit.
	FHitResult Surface;
	if (!Direction.IsNearlyZero() && TraceSurface(Location, Direction, ExitWoundRange, Zombie, Surface))
	{
		// The farther it travelled, the thinner the spray: 1.0 at the wound, 0.45 at the end of the range.
		const float Scale = FMath::Lerp(1.f, 0.45f, FMath::Clamp(Surface.Distance / ExitWoundRange, 0.f, 1.f)) * (bHeadshot ? 1.25f : 1.f);
		StampWoundDecal(Surface.ImpactPoint, Surface.ImpactNormal, Scale);
	}
}

void UMAGoreSubsystem::NotifyLimbSevered(AMAZombieCharacter* Zombie, EMAZombieLimb Limb, FName Bone)
{
	if (!Zombie || !IsCosmeticWorld())
	{
		return;
	}
	USkeletalMeshComponent* Body = Zombie->GetMesh();
	const FVector Stump = (Body && Body->DoesSocketExist(Bone)) ? Body->GetSocketLocation(Bone) : Zombie->GetActorLocation();

	if (UObject* Fx = SpawnFx(ArterialFountain, Stump, Zombie->GetActorUpVector().Rotation(), true))
	{
		// Rides the body (the stump moves with the crawler's fall), pulsed in Tick for FountainSeconds.
		if (USceneComponent* Scene = Cast<USceneComponent>(Fx); Scene && Body)
		{
			Scene->AttachToComponent(Body, FAttachmentTransformRules::SnapToTargetNotIncludingScale, Bone);
		}
		FFountain Fountain;
		Fountain.Fx = Fx;
		Fountain.Start = GetWorld()->GetTimeSeconds();
		Fountains.Add(Fountain);
	}

	// A spatter on the floor under the stump.
	FHitResult Floor;
	if (TraceSurface(Stump, FVector::DownVector, 220.f, Zombie, Floor))
	{
		StampWoundDecal(Floor.ImpactPoint, Floor.ImpactNormal, 1.1f);
	}

	SplatterSurvivorsNear(Zombie->GetActorLocation());
	UE_LOG(LogMAGore, Verbose, TEXT("GORE sever %d at %s: emitters %d, wound decals %d"), static_cast<int32>(Limb), *Bone.ToString(), LiveFx.Num(), WoundRing.InUse);
}

void UMAGoreSubsystem::NotifyZombieDied(AMAZombieCharacter* Zombie)
{
	if (!Zombie || !IsCosmeticWorld())
	{
		return;
	}
	SplatterSurvivorsNear(Zombie->GetActorLocation());
	CheckSettled(Zombie, GetWorld()->GetTimeSeconds());
}

// ---- Decals --------------------------------------------------------------------------------------------------------

bool UMAGoreSubsystem::TraceSurface(const FVector& From, const FVector& Direction, float Range, const AActor* Ignore, FHitResult& OutHit) const
{
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MAGoreTrace), false, Ignore);
	return GetWorld() && GetWorld()->LineTraceSingleByChannel(OutHit, From, From + Direction * Range, ECC_Visibility, Params) && OutHit.bBlockingHit;
}

void UMAGoreSubsystem::EnsureHost()
{
	if (Host || !GetWorld())
	{
		return;
	}
	FActorSpawnParameters Spawn;
	Spawn.ObjectFlags |= RF_Transient;
	Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Host = GetWorld()->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity, Spawn);
	if (Host)
	{
		USceneComponent* Root = NewObject<USceneComponent>(Host, TEXT("GoreRoot"));
		Host->SetRootComponent(Root);
		Root->RegisterComponent();
		Host->SetActorEnableCollision(false);
#if WITH_EDITOR
		Host->SetActorLabel(TEXT("GoreDecals"));
#endif
	}
}

UDecalComponent* UMAGoreSubsystem::TakeFromRing(FMAGoreDecalRing& Ring, int32 Cap)
{
	EnsureHost();
	if (!Host || Cap <= 0)
	{
		return nullptr;
	}
	UDecalComponent* Decal = nullptr;
	if (Ring.Decals.Num() < Cap)
	{
		Decal = NewObject<UDecalComponent>(Host);
		Decal->SetupAttachment(Host->GetRootComponent());
		Decal->SetMobility(EComponentMobility::Movable);
		Decal->SetFadeScreenSize(0.002f);
		Decal->RegisterComponent();
		Ring.Decals.Add(Decal);
	}
	else
	{
		// The ring is full: the oldest decal is taken over (and is no longer a growing puddle).
		Decal = Ring.Decals[Ring.Next];
	}
	Ring.Next = (Ring.Next + 1) % Cap;
	Ring.InUse = FMath::Min(Ring.InUse + 1, Cap);
	return Decal;
}

void UMAGoreSubsystem::StampWoundDecal(const FVector& At, const FVector& Normal, float Scale)
{
	if (WoundDecalMaterial.IsNull())
	{
		return;
	}
	UMaterialInterface* Material = WoundDecalMaterial.Get() ? WoundDecalMaterial.Get() : WoundDecalMaterial.LoadSynchronous();
	if (!Material)
	{
		return;
	}
	UDecalComponent* Decal = TakeFromRing(WoundRing, MaxDecals);
	if (!Decal)
	{
		return;
	}
	// The decal projects along its X axis: that is into the surface. A random turn about the normal keeps the splats apart.
	const FQuat Aim = FRotationMatrix::MakeFromX(-Normal.GetSafeNormal()).ToQuat() * FQuat(FVector::XAxisVector, FMath::FRandRange(0.f, TWO_PI));
	const float Size = Scale * FMath::FRandRange(0.7f, 1.3f);
	Decal->SetDecalMaterial(Material);
	Decal->DecalSize = FVector(WoundDecalSize.X, WoundDecalSize.Y * Size, WoundDecalSize.Z * Size);
	Decal->SetWorldLocationAndRotation(At + Normal.GetSafeNormal() * 0.5f, Aim.Rotator());
	Decal->SetVisibility(true);
	Decal->MarkRenderStateDirty();
	++DecalsStamped;
}

void UMAGoreSubsystem::CheckSettled(TWeakObjectPtr<AMAZombieCharacter> Zombie, double DeathTime)
{
	UWorld* World = GetWorld();
	AMAZombieCharacter* Z = Zombie.Get();
	if (!World || !Z)
	{
		return;
	}
	const double Age = World->GetTimeSeconds() - DeathTime;
	USkeletalMeshComponent* Body = Z->GetMesh();
	const bool bStill = !Body || Body->GetPhysicsLinearVelocity(FName(TEXT("pelvis"))).SizeSquared() < 15.f * 15.f;
	if ((Age >= 0.8 && bStill) || Age >= SettleTimeoutSeconds)
	{
		BeginPuddle(Z);
		return;
	}
	FTimerHandle Handle;
	World->GetTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(this, [this, Zombie, DeathTime]() { CheckSettled(Zombie, DeathTime); }), 0.4f, false);
}

void UMAGoreSubsystem::BeginPuddle(AMAZombieCharacter* Zombie)
{
	if (PuddleDecalMaterial.IsNull() || !Zombie)
	{
		return;
	}
	UMaterialInterface* Material = PuddleDecalMaterial.Get() ? PuddleDecalMaterial.Get() : PuddleDecalMaterial.LoadSynchronous();
	USkeletalMeshComponent* Body = Zombie->GetMesh();
	const FVector Centre = (Body && Body->DoesSocketExist(TEXT("pelvis"))) ? Body->GetSocketLocation(TEXT("pelvis")) : Zombie->GetActorLocation();
	FHitResult Floor;
	if (!Material || !TraceSurface(Centre + FVector(0.f, 0.f, 30.f), FVector::DownVector, 230.f, Zombie, Floor))
	{
		return;
	}
	UDecalComponent* Decal = TakeFromRing(PuddleRing, MaxPuddles);
	if (!Decal)
	{
		return;
	}
	Puddles.RemoveAllSwap([Decal](const FPuddle& P) { return P.Decal.Get() == Decal; });
	const float Radius = PuddleRadius * FMath::FRandRange(0.8f, 1.15f);
	Decal->SetDecalMaterial(Material);
	Decal->DecalSize = FVector(20.f, Radius * 0.12f, Radius * 0.12f);
	Decal->SetWorldLocationAndRotation(Floor.ImpactPoint + Floor.ImpactNormal * 0.4f, FRotator(-90.f, FMath::FRandRange(0.f, 360.f), 0.f));
	Decal->SetVisibility(true);
	Decal->MarkRenderStateDirty();
	FPuddle Puddle;
	Puddle.Decal = Decal;
	Puddle.Start = GetWorld()->GetTimeSeconds();
	Puddle.Radius = Radius;
	Puddles.Add(Puddle);
	++DecalsStamped;
}

// ---- Tick: fountain pulses and puddle growth -------------------------------------------------------------------------

void UMAGoreSubsystem::Tick(float DeltaTime)
{
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;

	for (int32 i = Fountains.Num() - 1; i >= 0; --i)
	{
		FFountain& F = Fountains[i];
		const float T = static_cast<float>(Now - F.Start);
		UObject* Fx = F.Fx.Get();
		if (!Fx || T >= FountainSeconds)
		{
			if (UActorComponent* Component = Cast<UActorComponent>(Fx))
			{
				SetNiagaraFloat(Fx, TEXT("Rate"), 0.f);
				Component->Deactivate();
			}
			Fountains.RemoveAtSwap(i);
			continue;
		}
		// A heartbeat: about three spurts that weaken as the pressure drops.
		const float Spurt = 0.5f + 0.5f * FMath::Sin(T * TWO_PI * 2.6f);
		const float Fade = 1.f - T / FountainSeconds;
		SetNiagaraFloat(Fx, TEXT("Rate"), Spurt * (0.4f + 0.6f * Fade));
		SetNiagaraFloat(Fx, TEXT("Intensity"), Fade);
	}

	for (int32 i = Puddles.Num() - 1; i >= 0; --i)
	{
		FPuddle& P = Puddles[i];
		UDecalComponent* Decal = P.Decal.Get();
		if (!Decal)
		{
			Puddles.RemoveAtSwap(i);
			continue;
		}
		const float Alpha = FMath::Clamp(static_cast<float>(Now - P.Start) / PuddleGrowSeconds, 0.f, 1.f);
		// Ease out: quick at first, then a slow creep.
		const float Eased = 1.f - FMath::Square(1.f - Alpha);
		const float R = P.Radius * FMath::Lerp(0.12f, 1.f, Eased);
		Decal->DecalSize = FVector(20.f, R, R);
		Decal->MarkRenderStateDirty();
		if (Alpha >= 1.f)
		{
			Puddles.RemoveAtSwap(i);
		}
	}
}

// ---- Survivors -----------------------------------------------------------------------------------------------------

float UMAGoreSubsystem::AddSurvivorBlood(ASurvivorCharacter* Survivor, float Amount)
{
	UMutableWardrobeComponent* Wardrobe = Survivor ? Survivor->FindComponentByClass<UMutableWardrobeComponent>() : nullptr;
	if (!Wardrobe)
	{
		return 0.f;
	}
	Wardrobe->Look.Blood = FMath::Clamp(Wardrobe->Look.Blood + Amount, 0.f, 1.f);
	if (Wardrobe->IsBuilt())
	{
		Wardrobe->SetAmount(MutableWardrobeNames::Blood, Wardrobe->Look.Blood);
	}
	return Wardrobe->Look.Blood;
}

int32 UMAGoreSubsystem::SplatterSurvivorsNear(FVector Location)
{
	if (!GetWorld() || !IsCosmeticWorld())
	{
		return 0;
	}
	int32 Count = 0;
	for (TActorIterator<ASurvivorCharacter> It(GetWorld()); It; ++It)
	{
		if (FVector::DistSquared(It->GetActorLocation(), Location) <= FMath::Square(SplatterRange))
		{
			AddSurvivorBlood(*It, SplatterPerEvent);
			++Count;
		}
	}
	SurvivorsSplattered += Count;
	return Count;
}
