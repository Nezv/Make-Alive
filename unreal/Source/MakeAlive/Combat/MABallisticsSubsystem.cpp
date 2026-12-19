#include "Combat/MABallisticsSubsystem.h"

#include "Data/MADataRegistry.h"
#include "Data/MAWeaponData.h"
#include "Physics/MAPhysicalHitReactionComponent.h"
#include "Physics/MAPhysicsClutterActor.h"
#include "Physics/MAPhysicsTypes.h"
#include "Physics/MARagdollComponent.h"
#include "Zombies/Body/MAZombieDamageComponent.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Zombies/Body/MAZombieHitRewindSubsystem.h"
#include "City/Interactables/MABreakableWindowActor.h"
#include "Components/DecalComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Controller.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Misc/PackageName.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "NightGunsEvents.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "UObject/UnrealType.h"

DEFINE_LOG_CATEGORY_STATIC(LogMABallistics, Log, All);

FMAAnyBulletImpactNoise UMABallisticsSubsystem::OnAnyBulletImpactNoise;

static TAutoConsoleVariable<int32> CVarBallistics(TEXT("MA.Ballistics"), 1,
	TEXT("1: surface ballistics (penetration, ricochet, surface decals and bursts, pushes). 0: NightGuns' own impact look only."), ECVF_Default);
static TAutoConsoleVariable<int32> CVarBallisticsLog(TEXT("MA.Ballistics.Log"), 0,
	TEXT("1: log every bullet hit the subsystem follows (surface, penetration, ricochet)."), ECVF_Default);

namespace
{
	constexpr int32 MaxSegments = 8; // hits one round can make, all kinds
	constexpr float StepOffCm = 0.5f; // a round restarts this far past a face, so it does not hit it again

	/** What the seeder (tools/P015_Physics_WaveOne/physics/seed_physical_materials.py) writes, for when DA_SurfaceImpacts is not there. */
	FMASurfaceImpactEntry BuiltIn(EMASurfaceType Surface, float Pen, float Ricochet, float Loud, float DecalCm, float Spark, float Splinter, float Blood)
	{
		FMASurfaceImpactEntry E;
		E.Surface = Surface;
		E.PenetrationThicknessCm = Pen;
		E.RicochetAngleDeg = Ricochet;
		E.ImpactLoudnessDb = Loud;
		E.DecalSizeCm = DecalCm;
		E.SparkAmount = Spark;
		E.SplinterAmount = Splinter;
		E.BloodAmount = Blood;
		return E;
	}

	bool RicochetsOff(EMASurfaceType Surface)
	{
		return !(Surface == EMASurfaceType::Metal || Surface == EMASurfaceType::Concrete || Surface == EMASurfaceType::Asphalt);
	}

	/** Spawns a Niagara system using the engine's component pool (direct link, no reflection). */
	UNiagaraComponent* SpawnNiagaraPooled(UObject* World, UObject* System, const FVector& At, const FRotator& Rotation)
	{
		UNiagaraSystem* NiagaraAsset = Cast<UNiagaraSystem>(System);
		if (!NiagaraAsset || !World)
		{
			return nullptr;
		}
		return UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			World,
			NiagaraAsset,
			At,
			Rotation,
			FVector::OneVector,
			/*bAutoDestroy=*/true,
			/*bAutoActivate=*/true,
			ENCPoolMethod::AutoRelease,
			/*bPreCullCheck=*/true);
	}

	/** Direct UNiagaraComponent::SetVariableFloat call: the burst's "Amount" user parameter, if the system has one. */
	void SetNiagaraFloat(UObject* Component, FName Name, float Value)
	{
		if (UNiagaraComponent* NiagaraComp = Cast<UNiagaraComponent>(Component))
		{
			NiagaraComp->SetVariableFloat(Name, Value);
		}
	}

	UObject* LoadIfThere(const FSoftObjectPath& Path)
	{
		if (Path.IsNull() || !FPackageName::DoesPackageExist(Path.GetLongPackageName()))
		{
			return nullptr;
		}
		return Path.TryLoad();
	}
}

// ==== World ========================================================================================================

bool UMABallisticsSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && Super::ShouldCreateSubsystem(Outer);
}

bool UMABallisticsSubsystem::IsCosmeticWorld() const
{
	return GetWorld() && GetWorld()->GetNetMode() != NM_DedicatedServer;
}

bool UMABallisticsSubsystem::IsAuthorityWorld() const
{
	return GetWorld() && GetWorld()->GetNetMode() != NM_Client;
}

void UMABallisticsSubsystem::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	LoadSurfaces();
	if (IsCosmeticWorld())
	{
		EnsureHost();
	}
	UE_LOG(LogMABallistics, Display, TEXT("BALLISTICS ready: %d surfaces (%s), decal ring %d, bursts <= %d/s"), Table.Num(),
		Data ? TEXT("DA_SurfaceImpacts") : TEXT("built-in numbers"), MaxDecals, MaxBurstsPerSecond);
}

void UMABallisticsSubsystem::Deinitialize()
{
	UE_LOG(LogMABallistics, Display, TEXT("BALLISTICS rounds %d, decals placed %d (ring %d of %d), bursts %d (%d skipped by the budget)"),
		RoundsFollowed, DecalsPlaced, DecalsInUse, MaxDecals, BurstsSpawned, BurstsSkipped);
	for (UDecalComponent* Decal : DecalRing)
	{
		if (Decal)
		{
			Decal->DestroyComponent();
		}
	}
	DecalRing.Reset();
	if (Host)
	{
		Host->Destroy();
		Host = nullptr;
	}
	HostRoot = nullptr;
	Table.Reset();
	Keep.Reset();
	Data = nullptr;
	Super::Deinitialize();
}

void UMABallisticsSubsystem::EnsureHost()
{
	if (Host || !GetWorld())
	{
		return;
	}
	FActorSpawnParameters Spawn;
	Spawn.ObjectFlags |= RF_Transient;
	Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Host = GetWorld()->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity, Spawn);
	if (!Host)
	{
		return;
	}
	HostRoot = NewObject<USceneComponent>(Host, TEXT("BallisticsRoot"), RF_Transient);
	Host->SetRootComponent(HostRoot);
	HostRoot->RegisterComponent();
#if WITH_EDITOR
	Host->SetActorLabel(TEXT("MABallisticsHost"));
#endif
}

void UMABallisticsSubsystem::LoadSurfaces()
{
	Table.Reset();
	Keep.Reset();
	const TSoftObjectPtr<UMASurfaceImpactData> Soft{ FSoftObjectPath(TEXT("/Game/Authored/Physics/DA_SurfaceImpacts.DA_SurfaceImpacts")) };
	Data = FPackageName::DoesPackageExist(Soft.ToSoftObjectPath().GetLongPackageName()) ? Soft.LoadSynchronous() : nullptr;
	if (Data)
	{
		Keep.Add(Data);
	}
	else
	{
		UE_LOG(LogMABallistics, Warning, TEXT("BALLISTICS: DA_SurfaceImpacts is not there: built-in thicknesses and angles, no decals or bursts"));
	}

	using S = EMASurfaceType;
	// The same numbers as the seeder's table.
	const FMASurfaceImpactEntry Defaults[] = {
		BuiltIn(S::Default, 0.f, 0.f, 60.f, 6.f, 0.f, 0.f, 0.f),   BuiltIn(S::Flesh, 30.f, 0.f, 55.f, 12.f, 0.f, 0.f, 1.f),
		BuiltIn(S::HeadBone, 8.f, 0.f, 62.f, 14.f, 0.f, 0.f, 1.5f), BuiltIn(S::Wood, 6.f, 8.f, 65.f, 7.f, 0.f, 1.f, 0.f),
		BuiltIn(S::Metal, 0.5f, 20.f, 80.f, 5.f, 1.5f, 0.f, 0.f),  BuiltIn(S::Concrete, 0.f, 12.f, 72.f, 8.f, 0.3f, 0.f, 0.f),
		BuiltIn(S::Asphalt, 0.f, 10.f, 70.f, 8.f, 0.2f, 0.f, 0.f), BuiltIn(S::Glass, 0.6f, 5.f, 78.f, 10.f, 0.f, 0.f, 0.f),
		BuiltIn(S::DirtGrass, 15.f, 0.f, 52.f, 8.f, 0.f, 0.f, 0.f), BuiltIn(S::Water, 30.f, 3.f, 55.f, 10.f, 0.f, 0.f, 0.f),
	};
	// Dust and splash systems are not fields of the entry: the Spark slot of Concrete, Asphalt, DirtGrass and Water holds them
	// (NS_Spark_<Name> in the seeder), and these conventional assets stand in when that slot is empty.
	auto Conventional = [](EMASurfaceType Surface) -> FSoftObjectPath
	{
		switch (Surface)
		{
		case EMASurfaceType::Concrete:
		case EMASurfaceType::Asphalt: return FSoftObjectPath(TEXT("/Game/Authored/Physics/FX/NS_Dust_Concrete.NS_Dust_Concrete"));
		case EMASurfaceType::DirtGrass: return FSoftObjectPath(TEXT("/Game/Authored/Physics/FX/NS_Dust_Dirt.NS_Dust_Dirt"));
		case EMASurfaceType::Water: return FSoftObjectPath(TEXT("/Game/Authored/Physics/FX/NS_Splash_Water.NS_Splash_Water"));
		default: return FSoftObjectPath();
		}
	};

	for (const FMASurfaceImpactEntry& Built : Defaults)
	{
		FResolved R;
		R.Entry = Built;
		if (Data)
		{
			if (const FMASurfaceImpactEntry* Authored = Data->FindEntry(Built.Surface))
			{
				R.Entry = *Authored;
			}
		}
		R.Decal = R.Entry.DecalMaterial.IsNull() ? nullptr : R.Entry.DecalMaterial.LoadSynchronous();
		R.Spark = R.Entry.SparkSystem.IsNull() ? LoadIfThere(Conventional(Built.Surface)) : R.Entry.SparkSystem.LoadSynchronous();
		R.Splinter = R.Entry.SplinterSystem.IsNull() ? nullptr : R.Entry.SplinterSystem.LoadSynchronous();
		R.Blood = R.Entry.BloodSystem.IsNull() ? nullptr : R.Entry.BloodSystem.LoadSynchronous();
		if (R.Spark && R.Entry.SparkAmount <= 0.f && Conventional(Built.Surface).IsValid())
		{
			R.Entry.SparkAmount = 1.f; // dust and splash have no amount of their own in the seeded numbers
		}
		for (UObject* Asset : { (UObject*)R.Decal, R.Spark, R.Splinter, R.Blood })
		{
			if (Asset)
			{
				Keep.Add(Asset);
			}
		}
		Table.Add(static_cast<uint8>(Built.Surface), R);
	}
	Fallback = Table.FindChecked(static_cast<uint8>(EMASurfaceType::Default));
}

const UMABallisticsSubsystem::FResolved& UMABallisticsSubsystem::Resolved(EMASurfaceType Surface) const
{
	const FResolved* Found = Table.Find(static_cast<uint8>(Surface));
	return Found ? *Found : Fallback;
}

EMASurfaceType UMABallisticsSubsystem::SurfaceOf(const UPhysicalMaterial* Material) const
{
	if (!Material)
	{
		return EMASurfaceType::Default;
	}
	// The seeder names SurfaceType1..9 after the enum's Flesh..Water, in the same order.
	const int32 Type = static_cast<int32>(Material->SurfaceType.GetValue());
	if (Type >= 1 && Type <= static_cast<int32>(EMASurfaceType::Water))
	{
		return static_cast<EMASurfaceType>(Type);
	}
	return Data ? Data->GetSurfaceOfPhysicalMaterial(Material) : EMASurfaceType::Default;
}

// ==== The round ====================================================================================================

FMABulletResult UMABallisticsSubsystem::FireBullet(const FMABulletParams& Params)
{
	if (CVarBallistics.GetValueOnGameThread() == 0)
	{
		return FMABulletResult();
	}
	return Follow(Params, nullptr, false);
}

void UMABallisticsSubsystem::HandleGunImpact(const FNightGunEvent& Event)
{
	if (Event.Type != ENightGunEvent::Impact || CVarBallistics.GetValueOnGameThread() == 0 || !GetWorld())
	{
		return;
	}
	AActor* Shooter = Event.Shooter.Get();
	const FVector ImpactPoint = Event.Transform.GetLocation();
	FVector Origin = ImpactPoint;
	if (Shooter)
	{
		FRotator Ignored;
		Shooter->GetActorEyesViewPoint(Origin, Ignored);
	}
	FVector Dir = (ImpactPoint - Origin).GetSafeNormal();
	if (Dir.IsNearlyZero())
	{
		Dir = -Event.Transform.GetRotation().GetForwardVector(); // the event's X is the surface normal
	}
	const UMAWeaponData* Weapon = MAData::FindWeapon(Event.GunId);
	FMABulletParams Params;
	Params.Shooter = Shooter;
	Params.Origin = Origin;
	Params.Direction = Dir;
	Params.RangeCm = Weapon && Weapon->RangeMeters > 0.f ? Weapon->RangeMeters * 100.f : 10000.f;
	Params.Damage = Weapon ? Weapon->BaseDamage : 20.f;
	Params.Push = Weapon ? Weapon->ImpulsePush : 0.7f;
	Params.GunId = Event.GunId;
	Params.bCanPenetrateFlesh = Weapon && (Weapon->CasingType == EMAWeaponCasing::Rifle || Weapon->CasingType == EMAWeaponCasing::Sniper);
	// NightGuns damaged and pushed the first thing its Visibility trace met: that one is not hit twice.
	Follow(Params, Event.HitActor.Get(), true);
}

bool UMABallisticsSubsystem::CanWeaponPenetrateFlesh(const FMABulletParams& Params) const
{
	if (Params.bCanPenetrateFlesh)
	{
		return true;
	}
	if (!Params.GunId.IsNone())
	{
		if (const UMAWeaponData* Weapon = MAData::FindWeapon(Params.GunId))
		{
			return Weapon->CasingType == EMAWeaponCasing::Rifle || Weapon->CasingType == EMAWeaponCasing::Sniper;
		}
	}
	return false;
}

bool UMABallisticsSubsystem::CanPenetrate(EMASurfaceType Surface, const FResolved& Surf, bool bAllowFlesh, float& OutMaxCm) const
{
	if (Surface == EMASurfaceType::Glass)
	{
		OutMaxCm = FMath::Max(Surf.Entry.PenetrationThicknessCm, MinGlassPenetrationCm);
		return true;
	}
	if (Surface == EMASurfaceType::Wood)
	{
		OutMaxCm = Surf.Entry.PenetrationThicknessCm;
		return OutMaxCm > 0.f;
	}
	if (bAllowFlesh && (Surface == EMASurfaceType::Flesh || Surface == EMASurfaceType::HeadBone))
	{
		// DA_SurfaceImpacts defaults: Flesh = 30 cm, HeadBone = 8 cm (sniper/rifle over-penetration through heads/limbs).
		OutMaxCm = FMath::Max(Surf.Entry.PenetrationThicknessCm, Surface == EMASurfaceType::HeadBone ? 12.f : 35.f);
		return true;
	}
	OutMaxCm = 0.f;
	return false;
}

void UMABallisticsSubsystem::RefreshZombieBonesAlongRay(const FVector& Start, const FVector& End, const AActor* IgnoredActor) const
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	// Broad-phase sweep against zombie outer capsules only (never evaluates meshes the ray misses).
	TArray<FHitResult> CapsuleHits;
	FCollisionQueryParams BroadParams(SCENE_QUERY_STAT(MABulletBroadPhase), false, IgnoredActor);
	FCollisionObjectQueryParams ObjParams;
	ObjParams.AddObjectTypesToQuery(MAPhysics::ECC_Zombie);
	if (!World->LineTraceMultiByObjectType(CapsuleHits, Start, End, ObjParams, BroadParams))
	{
		return;
	}
	for (const FHitResult& CHit : CapsuleHits)
	{
		if (AMAZombieCharacter* Zombie = Cast<AMAZombieCharacter>(CHit.GetActor()))
		{
			Zombie->EnsureFreshBonesForTrace();
		}
	}
}

bool UMABallisticsSubsystem::MeasureThickness(const FHitResult& Hit, const FVector& Dir, float MaxCm, FHitResult& OutExit) const
{
	UPrimitiveComponent* Comp = Hit.GetComponent();
	if (!Comp || MaxCm <= 0.f)
	{
		return false;
	}
	// From beyond the thickest crossable wall back to the entry: the first face the component shows that way is its exit.
	const FVector Far = Hit.ImpactPoint + Dir * (MaxCm + StepOffCm);
	FCollisionQueryParams Query(SCENE_QUERY_STAT(MABulletThickness), false);
	Query.bReturnPhysicalMaterial = true;
	FHitResult Back;
	if (!Comp->LineTraceComponent(Back, Far, Hit.ImpactPoint + Dir * 0.05f, Query) || Back.bStartPenetrating || Back.Distance < 0.01f)
	{
		return false; // nothing seen from outside, or Far is still inside the solid: it is thicker than a round crosses
	}
	if (FVector::DotProduct(Back.ImpactNormal, Dir) < 0.f)
	{
		return false; // a face that looks back at the round: Far is inside, this is the entry face again
	}
	OutExit = Back;
	return true;
}

FMABulletResult UMABallisticsSubsystem::Follow(const FMABulletParams& Params, const AActor* SkipDamageOn, bool bFirstHitPushed)
{
	FMABulletResult Result;
	UWorld* World = GetWorld();
	if (!World || Params.Direction.IsNearlyZero())
	{
		return Result;
	}
	++RoundsFollowed;
	const bool bLog = CVarBallisticsLog.GetValueOnGameThread() != 0;
	const bool bAllowFleshPen = CanWeaponPenetrateFlesh(Params);
	FVector Pos = Params.Origin;
	FVector Dir = Params.Direction.GetSafeNormal();
	float Remaining = Params.RangeCm;
	float Damage = Params.Damage;
	int32 Penetrations = 0, Ricochets = 0;
	Result.EndPoint = Pos + Dir * Remaining;

	FCollisionQueryParams Query(SCENE_QUERY_STAT(MABulletFollow), false, Params.Shooter);
	Query.bReturnPhysicalMaterial = true;
	TArray<TObjectPtr<AActor>> RewindIgnored;

	// Broad-phase outer-capsule check: force bone refresh only on zombies whose outer capsule the ray actually intersects.
	if (Params.ClientShotTime < 0.0)
	{
		RefreshZombieBonesAlongRay(Pos, Pos + Dir * Remaining, Params.Shooter);
	}

	for (int32 Segment = 0; Segment < MaxSegments && Remaining > 1.f; ++Segment)
	{
		FHitResult Hit;
		const FVector End = Pos + Dir * Remaining;
		const bool bWorldHit = World->LineTraceSingleByChannel(Hit, Pos, End, MAPhysics::ECC_Bullet, Query);

		// Optional server-side analytical hitbox rewind: compare rewound zombie hit distance against the live trace.
		bool bUsedRewind = false;
		if (IsAuthorityWorld() && Params.ClientShotTime >= 0.0)
		{
			if (const UMAZombieHitRewindSubsystem* Rewind = UMAZombieHitRewindSubsystem::Get(World))
			{
				const float MaxCheckDist = bWorldHit ? Hit.Distance : Remaining;
				FMARewindHitResult RewindHit;
				if (Rewind->TraceRewound(Pos, Dir, MaxCheckDist, Params.ClientShotTime, Params.Shooter, RewindIgnored, RewindHit) && RewindHit.Zombie)
				{
					Hit = FHitResult();
					Hit.bBlockingHit = true;
					Hit.Distance = RewindHit.DistanceCm;
					Hit.Location = RewindHit.ImpactPoint;
					Hit.ImpactPoint = RewindHit.ImpactPoint;
					Hit.Normal = RewindHit.ImpactNormal;
					Hit.ImpactNormal = RewindHit.ImpactNormal;
					Hit.BoneName = RewindHit.BoneName;
					Hit.HitObjectHandle = FActorInstanceHandle(RewindHit.Zombie);
					Hit.Component = RewindHit.Zombie->GetMesh();
					bUsedRewind = true;
				}
			}
		}

		if (!bWorldHit && !bUsedRewind)
		{
			Result.EndPoint = End;
			break;
		}
		++Result.Hits;
		Result.EndPoint = Hit.ImpactPoint;
		Remaining -= Hit.Distance;
		AActor* HitActor = Hit.GetActor();
		EMASurfaceType Surface = SurfaceOf(Hit.PhysMaterial.Get());
		if (bUsedRewind && Surface == EMASurfaceType::Default)
		{
			Surface = Hit.BoneName == FName(TEXT("head")) ? EMASurfaceType::HeadBone : EMASurfaceType::Flesh;
		}
		const FResolved& Surf = Resolved(Surface);
		if (Segment == 0)
		{
			Result.FirstActor = HitActor;
			Result.FirstSurface = Surface;
		}
		const bool bFirstOfNightGuns = Segment == 0 && bFirstHitPushed;
		const FVector Normal = Hit.ImpactNormal.GetSafeNormal();

		// ---- Cue: hole, burst, and the noise (NightGuns made the first hole itself, so only a data-driven decal repeats it)
		if (IsCosmeticWorld())
		{
			PlaceDecal(Surf, Hit.ImpactPoint, Normal, Hit.GetComponent());
			Burst(Surf, Surface, Hit.ImpactPoint, Normal);
		}
		if (IsAuthorityWorld())
		{
			OnBulletImpactNoise.Broadcast(Hit.ImpactPoint, Surface, Surf.Entry.ImpactLoudnessDb);
			OnAnyBulletImpactNoise.Broadcast(Hit.ImpactPoint, Surface, Surf.Entry.ImpactLoudnessDb);
		}

		// ---- A breakable pane breaks and the round goes on, slowed
		if (AMABreakableWindowActor* Window = Cast<AMABreakableWindowActor>(HitActor))
		{
			float Scale = Window->BulletSpeedRetention;
			if (IsAuthorityWorld())
			{
				Window->Break(Hit.ImpactPoint, Dir, EMAGlassBreakCause::Bullet, Params.Shooter);
			}
			Damage *= Scale;
			Query.AddIgnoredActor(Window);
			Pos = Hit.ImpactPoint + Dir * StepOffCm;
			if (bLog) { UE_LOG(LogMABallistics, Display, TEXT("BALLISTICS pane %s: breaks, damage %.1f"), *GetNameSafe(Window), Damage); }
			if (Scale < Window->MinPenetrationSpeedScale)
			{
				break;
			}
			continue;
		}

		// ---- Damage and pushes
		ApplyHit(Hit, Params, Dir, Damage, HitActor == SkipDamageOn && Segment == 0, bFirstOfNightGuns);

		// ---- Ricochet: a shallow angle on a hard surface
		const float AngleToSurface = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp<float>(FMath::Abs(FVector::DotProduct(Dir, Normal)), 0.f, 1.f)));
		if (!RicochetsOff(Surface) && Surf.Entry.RicochetAngleDeg > 0.f && AngleToSurface <= Surf.Entry.RicochetAngleDeg && Ricochets < MaxRicochets)
		{
			FVector Bounce = Dir - 2.f * FVector::DotProduct(Dir, Normal) * Normal;
			if (RicochetScatterDeg > 0.f)
			{
				Bounce = FMath::VRandCone(Bounce.GetSafeNormal(), FMath::DegreesToRadians(RicochetScatterDeg));
			}
			// Never into the surface it left.
			Bounce = (Bounce + Normal * FMath::Max(0.f, 0.05f - FVector::DotProduct(Bounce, Normal))).GetSafeNormal();
			if (IsCosmeticWorld() && Surf.Spark)
			{
				Burst(Surf, Surface, Hit.ImpactPoint, Normal); // a ricochet throws a second, brighter spray
			}
			Dir = Bounce;
			Pos = Hit.ImpactPoint + Normal * StepOffCm;
			Damage *= ResidualAfterRicochet;
			++Ricochets;
			if (bLog) { UE_LOG(LogMABallistics, Display, TEXT("BALLISTICS ricochet off %s at %.1f deg: damage %.1f"), *UEnum::GetValueAsString(Surface), AngleToSurface, Damage); }
			continue;
		}

		// ---- Penetration: thin glass, thin wood, and flesh/head bone for rifles/snipers
		float MaxCm = 0.f;
		const bool bFleshSurface = (Surface == EMASurfaceType::Flesh || Surface == EMASurfaceType::HeadBone);
		if (Penetrations < MaxPenetrations && CanPenetrate(Surface, Surf, bAllowFleshPen, MaxCm))
		{
			FHitResult Exit;
			const bool bMeasuredExit = MeasureThickness(Hit, Dir, MaxCm, Exit);
			if (bMeasuredExit || (bFleshSurface && Cast<USkeletalMeshComponent>(Hit.GetComponent())))
			{
				const EMASurfaceType ExitSurface = bMeasuredExit ? SurfaceOf(Exit.PhysMaterial.Get()) : Surface;
				const FVector ExitPoint = bMeasuredExit ? FVector(Exit.ImpactPoint) : (Hit.ImpactPoint + Dir * FMath::Min(MaxCm, 18.f));
				const FVector ExitNormal = bMeasuredExit ? Exit.ImpactNormal.GetSafeNormal() : Dir;
				if (IsCosmeticWorld())
				{
					const FResolved& ExitSurf = Resolved(ExitSurface);
					PlaceDecal(ExitSurf, ExitPoint, ExitNormal, bMeasuredExit ? Exit.GetComponent() : nullptr);
					Burst(ExitSurf, ExitSurface, ExitPoint, ExitNormal);
				}
				const float Retain = (Surface == EMASurfaceType::HeadBone)
					? ResidualAfterHeadBonePenetration
					: (Surface == EMASurfaceType::Flesh ? ResidualAfterFleshPenetration : ResidualAfterPenetration);
				Damage *= Retain;
				Query.AddIgnoredComponent(Hit.GetComponent());
				if (bFleshSurface && HitActor)
				{
					Query.AddIgnoredActor(HitActor);
					RewindIgnored.Add(HitActor);
				}
				Pos = (bMeasuredExit ? ExitPoint : Hit.ImpactPoint) + Dir * StepOffCm;
				Remaining = FMath::Max(0.f, Remaining - FVector::Dist(Hit.ImpactPoint, Pos));
				++Penetrations;
				if (bLog) { UE_LOG(LogMABallistics, Display, TEXT("BALLISTICS through %s (%.1f cm): damage %.1f"), *UEnum::GetValueAsString(Surface), FVector::Dist(Hit.ImpactPoint, ExitPoint), Damage); }
				continue;
			}
		}

		if (bLog) { UE_LOG(LogMABallistics, Display, TEXT("BALLISTICS stopped by %s on %s"), *UEnum::GetValueAsString(Surface), *GetNameSafe(HitActor)); }
		break;
	}
	Result.Penetrations = Penetrations;
	Result.Ricochets = Ricochets;
	Result.DamageLeft = Damage;
	return Result;
}

void UMABallisticsSubsystem::ApplyHit(const FHitResult& Hit, const FMABulletParams& Params, const FVector& Dir, float Damage, bool bSkipDamage, bool bSkipBodyImpulse) const
{
	AActor* Target = Hit.GetActor();
	if (!Target || !IsAuthorityWorld())
	{
		return;
	}
	if (!bSkipDamage && Damage > 0.f)
	{
		AController* Culprit = Cast<APawn>(Params.Shooter) ? Cast<APawn>(Params.Shooter)->GetController() : nullptr;
		// The engine's point-damage event carries Hit.ImpactPoint and Hit.BoneName to a zombie's UMAZombieDamageComponent (P046).
		UGameplayStatics::ApplyPointDamage(Target, Damage, Dir, Hit, Culprit, Params.Shooter, nullptr);
	}

	const float PushScale = FMath::Clamp(Damage / FMath::Max(1.f, Params.Damage), 0.f, 1.f) * Params.Push;
	if (PushScale <= 0.f)
	{
		return;
	}
	if (AMAPhysicsClutterActor* Clutter = Cast<AMAPhysicsClutterActor>(Target))
	{
		Clutter->Kick(Dir * ClutterSpeedPerPush * PushScale, Hit.ImpactPoint);
		return;
	}
	// A zombie's damage component (P046) took the point damage above with this hit's bone and impact point: zone, headshot, armour, limbs,
	// the exact wound (P048), the stagger and the knockdown are its job. Here a zombie only gets the body push of a ragdoll that is
	// already moving (a corpse, or one knocked down), never a second flinch.
	const bool bZombie = UMAZombieDamageComponent::FindOn(Target) != nullptr;
	const FVector Impulse = Dir * ImpulsePerPush * PushScale;
	if (UMARagdollComponent* Ragdoll = Target->FindComponentByClass<UMARagdollComponent>())
	{
		// A corpse in motion takes the shove on the bone it was shot on; a frozen one stays put.
		if (Ragdoll->IsRagdolling() && !Ragdoll->IsFrozen())
		{
			if (USkeletalMeshComponent* Mesh = Ragdoll->GetTargetMesh())
			{
				Mesh->AddImpulseAtLocation(Impulse, Hit.ImpactPoint, Hit.BoneName);
			}
		}
		else if (!Ragdoll->IsRagdolling() && !bZombie)
		{
			if (UMAPhysicalHitReactionComponent* Flinch = Target->FindComponentByClass<UMAPhysicalHitReactionComponent>())
			{
				Flinch->ReactToHit(Hit.BoneName, Impulse);
			}
		}
		return;
	}
	if (bZombie)
	{
		return;
	}
	if (UMAPhysicalHitReactionComponent* Flinch = Target->FindComponentByClass<UMAPhysicalHitReactionComponent>())
	{
		Flinch->ReactToHit(Hit.BoneName, Impulse);
		return;
	}
	// A loose body: NightGuns pushed the first one itself, a round that came through a door pushes what lies behind it.
	if (!bSkipBodyImpulse)
	{
		if (UPrimitiveComponent* Body = Hit.GetComponent(); Body && Body->IsSimulatingPhysics())
		{
			Body->AddImpulseAtLocation(Impulse, Hit.ImpactPoint, Hit.BoneName);
		}
	}
}

// ==== Cue ==========================================================================================================

void UMABallisticsSubsystem::PlaceDecal(const FResolved& Surf, const FVector& At, const FVector& Normal, UPrimitiveComponent* OnComponent)
{
	if (!Surf.Decal || !HostRoot || Cast<USkeletalMeshComponent>(OnComponent))
	{
		return; // no hole authored for it, or a body: blood is a burst, not a hole in a skin mesh
	}
	UDecalComponent* Decal = nullptr;
	if (DecalRing.Num() < MaxDecals)
	{
		Decal = NewObject<UDecalComponent>(Host, NAME_None, RF_Transient);
		Decal->SetupAttachment(HostRoot);
		Decal->SetFadeScreenSize(0.002f); // a hole too small on screen is not drawn
		Decal->RegisterComponent();
		DecalRing.Add(Decal);
		DecalNext = DecalRing.Num() % MaxDecals;
		++DecalsInUse;
	}
	else
	{
		Decal = DecalRing[DecalNext];
		DecalNext = (DecalNext + 1) % MaxDecals;
		if (!Decal || !IsValid(Decal)) // a slot whose component died with the thing it was stuck on
		{
			Decal = NewObject<UDecalComponent>(Host, NAME_None, RF_Transient);
			Decal->SetupAttachment(HostRoot);
			Decal->SetFadeScreenSize(0.002f);
			Decal->RegisterComponent();
			DecalRing[(DecalNext + MaxDecals - 1) % MaxDecals] = Decal;
		}
	}
	++DecalsPlaced;

	Decal->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
	FRotator Facing = (-Normal).Rotation(); // a decal projects along its X: into the surface
	Facing.Roll = FMath::FRandRange(0.f, 360.f);
	const float Half = FMath::Max(0.5f, Surf.Entry.DecalSizeCm * 0.5f) * FMath::FRandRange(0.85f, 1.15f);
	Decal->SetDecalMaterial(Surf.Decal);
	Decal->DecalSize = FVector(6.f, Half, Half);
	Decal->SetWorldLocationAndRotation(At + Normal * 0.2f, Facing);
	Decal->SetVisibility(true);
	Decal->MarkRenderStateDirty();
	// A hole in something that moves (a door leaf, a crate) goes with it.
	if (OnComponent && OnComponent->Mobility == EComponentMobility::Movable && OnComponent->GetOwner() != Host)
	{
		Decal->AttachToComponent(OnComponent, FAttachmentTransformRules::KeepWorldTransform);
	}
	else
	{
		Decal->AttachToComponent(HostRoot, FAttachmentTransformRules::KeepWorldTransform);
	}
}

bool UMABallisticsSubsystem::BurstBudget()
{
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	if (Now - BudgetWindowStart >= 1.0)
	{
		BudgetWindowStart = Now;
		BudgetUsed = 0;
	}
	if (BudgetUsed >= MaxBurstsPerSecond)
	{
		++BurstsSkipped;
		return false;
	}
	++BudgetUsed;
	return true;
}

void UMABallisticsSubsystem::Burst(const FResolved& Surf, EMASurfaceType Surface, const FVector& At, const FVector& Normal)
{
	struct FKind { UObject* System; float Amount; };
	const FKind Kinds[] = { { Surf.Spark, Surf.Entry.SparkAmount }, { Surf.Splinter, Surf.Entry.SplinterAmount }, { Surf.Blood, Surf.Entry.BloodAmount } };
	for (const FKind& Kind : Kinds)
	{
		if (!Kind.System || Kind.Amount <= 0.f || !BurstBudget())
		{
			continue;
		}
		// X along the normal: the burst leaves the surface.
		if (UObject* Spawned = SpawnNiagaraPooled(GetWorld(), Kind.System, At + Normal * 1.f, Normal.Rotation()))
		{
			SetNiagaraFloat(Spawned, TEXT("Amount"), Kind.Amount);
			++BurstsSpawned;
		}
	}
	(void)Surface;
}
