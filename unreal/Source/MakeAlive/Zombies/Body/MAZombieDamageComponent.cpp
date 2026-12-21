#include "Zombies/Body/MAZombieDamageComponent.h"

#include "AbilitySystemComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "GameFramework/DamageType.h"
#include "GameplayEffectTypes.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "StreetAcousticsSubsystem.h"
#include "Zombies/Body/MAZombieAttributeSet.h"
#include "Zombies/Body/MAGoreSubsystem.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Zombies/Body/MAZombieDismemberComponent.h"
#include "Sound/SoundBase.h"
#include "Physics/MAPhysicalHitReactionComponent.h"
#include "Physics/MAPhysicsClutterActor.h"
#include "Data/MAZombieData.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAZombieDamage, Log, All);

static TAutoConsoleVariable<int32> CVarZombieHitLog(TEXT("MA.Zombie.HitLog"), 0,
	TEXT("1: log every hit a zombie's damage component handles (bone, zone, raw and final damage, armour)."), ECVF_Default);

namespace
{
	constexpr int32 KZoneCount = 6;

	/** Spawns a Niagara system using the engine's component pool (direct link, no reflection). */
	UNiagaraComponent* SpawnNiagaraPooledAt(UObject* World, UObject* System, const FVector& At, const FRotator& Rotation)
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

	bool StartsWithAny(const FString& Name, std::initializer_list<const TCHAR*> Prefixes)
	{
		for (const TCHAR* Prefix : Prefixes)
		{
			if (Name.StartsWith(Prefix))
			{
				return true;
			}
		}
		return false;
	}

	bool ContainsAny(const FString& Name, std::initializer_list<const TCHAR*> Parts)
	{
		for (const TCHAR* Part : Parts)
		{
			if (Name.Contains(Part))
			{
				return true;
			}
		}
		return false;
	}
}

UMAZombieDamageComponent::UMAZombieDamageComponent()
{
	PrimaryComponentTick.bCanEverTick = false; // poise recovers lazily from a timestamp: 20 zombies cost nothing between hits
	SetIsReplicatedByDefault(true);            // the armour ping is a multicast
}

AMAZombieCharacter* UMAZombieDamageComponent::GetZombie() const
{
	return Cast<AMAZombieCharacter>(GetOwner());
}

void UMAZombieDamageComponent::BeginPlay()
{
	Super::BeginPlay();

	AActor* Owner = GetOwner();
	if (Owner && Owner->HasAuthority() && Cast<AMAZombieCharacter>(Owner) && !bBound)
	{
		Owner->OnTakePointDamage.AddDynamic(this, &UMAZombieDamageComponent::HandlePointDamage);
		Owner->OnTakeRadialDamage.AddDynamic(this, &UMAZombieDamageComponent::HandleRadialDamage);
		bBound = true;
	}
	if (GetNetMode() != NM_DedicatedServer)
	{
		TArray<FSoftObjectPath> ToLoad;
		if (!HelmetClangSound.IsNull())
		{
			ToLoad.Add(HelmetClangSound.ToSoftObjectPath());
		}
		if (!VestHitSound.IsNull())
		{
			ToLoad.Add(VestHitSound.ToSoftObjectPath());
		}
		if (!ArmorSparkSystem.IsNull())
		{
			ToLoad.Add(ArmorSparkSystem.ToSoftObjectPath());
		}
		if (ToLoad.Num() > 0)
		{
			ArmorAssetLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(ToLoad);
		}
	}
}

void UMAZombieDamageComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	if (ArmorAssetLoadHandle.IsValid())
	{
		ArmorAssetLoadHandle->ReleaseHandle();
		ArmorAssetLoadHandle.Reset();
	}
	if (bBound)
	{
		if (AActor* Owner = GetOwner())
		{
			Owner->OnTakePointDamage.RemoveDynamic(this, &UMAZombieDamageComponent::HandlePointDamage);
			Owner->OnTakeRadialDamage.RemoveDynamic(this, &UMAZombieDamageComponent::HandleRadialDamage);
		}
		bBound = false;
	}
	Super::EndPlay(Reason);
}

// ---------------------------------------------------------------------------------------------------------------------
// Zones

EMAZombieHitZone UMAZombieDamageComponent::ZoneFromBoneName(FName Bone)
{
	if (Bone.IsNone())
	{
		return EMAZombieHitZone::Torso;
	}
	const FString Name = Bone.ToString().ToLower();

	// The head: the head bone, the face rig (FACIAL_C_Jaw, FACIAL_L_Eye...), eyes, teeth, tongue, jaw.
	if (StartsWithAny(Name, { TEXT("head"), TEXT("facial"), TEXT("face"), TEXT("eye"), TEXT("teeth"), TEXT("tooth"), TEXT("tongue"), TEXT("jaw") }))
	{
		return EMAZombieHitZone::Head;
	}

	// Side: thumb_01_l, upperarm_twist_01_r, calf_correctiveRoot_l, ik_foot_l, ball_r...
	const bool bLeft = Name.EndsWith(TEXT("_l")) || Name.Contains(TEXT("_l_"));
	const bool bRight = Name.EndsWith(TEXT("_r")) || Name.Contains(TEXT("_r_"));

	const bool bArm = ContainsAny(Name, { TEXT("upperarm"), TEXT("lowerarm"), TEXT("forearm"), TEXT("hand") })
		|| StartsWithAny(Name, { TEXT("thumb"), TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky"), TEXT("wrist"), TEXT("weapon") });
	if (bArm)
	{
		if (bLeft != bRight)
		{
			return bLeft ? EMAZombieHitZone::ArmL : EMAZombieHitZone::ArmR;
		}
		return EMAZombieHitZone::Torso;
	}

	const bool bLeg = ContainsAny(Name, { TEXT("thigh"), TEXT("calf"), TEXT("foot"), TEXT("toe") }) || Name.StartsWith(TEXT("ball"));
	if (bLeg)
	{
		if (bLeft != bRight)
		{
			return bLeft ? EMAZombieHitZone::LegL : EMAZombieHitZone::LegR;
		}
		return EMAZombieHitZone::Torso;
	}

	return EMAZombieHitZone::Torso; // pelvis, spine_*, clavicle_*, neck_*, root and anything unknown
}

EMAZombieHitZone UMAZombieDamageComponent::ClassifyBone(FName Bone) const
{
	if (Bone.IsNone())
	{
		return EMAZombieHitZone::Torso;
	}
	const EMAZombieHitZone ByName = ZoneFromBoneName(Bone);
	if (ByName != EMAZombieHitZone::Torso)
	{
		return ByName;
	}
	if (bNeckCountsAsHead && Bone.ToString().StartsWith(TEXT("neck"), ESearchCase::IgnoreCase))
	{
		return EMAZombieHitZone::Head;
	}

	// A bone the names do not know: the zone of the limb it hangs on (the same roots as the pawn's own severing).
	const AMAZombieCharacter* Zombie = GetZombie();
	const USkeletalMeshComponent* Body = Zombie ? Zombie->GetMesh() : nullptr;
	if (Body && Body->GetBoneIndex(Bone) != INDEX_NONE)
	{
		struct FRoot { const TCHAR* Bone; EMAZombieHitZone Zone; };
		static const FRoot Roots[] = {
			{ TEXT("head"),      EMAZombieHitZone::Head },
			{ TEXT("upperarm_l"), EMAZombieHitZone::ArmL },
			{ TEXT("upperarm_r"), EMAZombieHitZone::ArmR },
			{ TEXT("thigh_l"),   EMAZombieHitZone::LegL },
			{ TEXT("thigh_r"),   EMAZombieHitZone::LegR },
		};
		for (const FRoot& Root : Roots)
		{
			const FName RootName(Root.Bone);
			if (Bone == RootName || Body->BoneIsChildOf(Bone, RootName))
			{
				return Root.Zone;
			}
		}
	}
	return EMAZombieHitZone::Torso;
}

bool UMAZombieDamageComponent::LimbOfZone(EMAZombieHitZone Zone, EMAZombieLimb& OutLimb)
{
	switch (Zone)
	{
	case EMAZombieHitZone::Head: OutLimb = EMAZombieLimb::Head;     return true;
	case EMAZombieHitZone::ArmL: OutLimb = EMAZombieLimb::LeftArm;  return true;
	case EMAZombieHitZone::ArmR: OutLimb = EMAZombieLimb::RightArm; return true;
	case EMAZombieHitZone::LegL: OutLimb = EMAZombieLimb::LeftLeg;  return true;
	case EMAZombieHitZone::LegR: OutLimb = EMAZombieLimb::RightLeg; return true;
	default: break;
	}
	return false;
}

float UMAZombieDamageComponent::PoiseFactor(EMAZombieHitZone Zone) const
{
	switch (Zone)
	{
	case EMAZombieHitZone::Head:  return PoiseFactorHead;
	case EMAZombieHitZone::Torso: return PoiseFactorTorso;
	case EMAZombieHitZone::ArmL:
	case EMAZombieHitZone::ArmR:  return PoiseFactorArm;
	case EMAZombieHitZone::LegL:
	case EMAZombieHitZone::LegR:  return PoiseFactorLeg;
	}
	return 1.f;
}

float UMAZombieDamageComponent::RecoveredPoise(double Now) const
{
	return FMath::Max(0.f, Poise - PoiseRecoveryPerSecond * static_cast<float>(FMath::Max(0.0, Now - PoiseTime)));
}

float UMAZombieDamageComponent::GetPoise() const
{
	const UWorld* World = GetWorld();
	return World ? RecoveredPoise(World->GetTimeSeconds()) : Poise;
}

void UMAZombieDamageComponent::ResetForPool()
{
	for (float& Damage : ZoneDamage)
	{
		Damage = 0.f;
	}
	HeadRawDamage = 0.f;
	NeckDamage = 0.f;
	HeadKillTime = -1.0;
	HelmetDurability = -1.f;
	Poise = 0.f;
	PoiseTime = 0.0;
	bDirty = false;
}

// ---------------------------------------------------------------------------------------------------------------------
// Engine damage events

void UMAZombieDamageComponent::HandlePointDamage(AActor* DamagedActor, float Damage, AController* InstigatedBy, FVector HitLocation, UPrimitiveComponent* HitComponent, FName BoneName, FVector ShotFromDirection, const UDamageType* DamageType, AActor* DamageCauser)
{
	if (DamagedActor != GetOwner() || Damage <= 0.f)
	{
		return;
	}
	// The project passes the round's travel direction as "HitFromDirection" (UMABallisticsSubsystem::ApplyHit does).
	const bool bMelee = DamageType && MeleeDamageType && DamageType->IsA(MeleeDamageType.Get());
	ApplyZombieDamage(Damage, BoneName, ShotFromDirection, HitLocation, bMelee ? EMAZombieHitKind::Melee : EMAZombieHitKind::Bullet, DamageCauser);
}

void UMAZombieDamageComponent::HandleRadialDamage(AActor* DamagedActor, float Damage, const UDamageType* DamageType, FVector Origin, const FHitResult& HitInfo, AController* InstigatedBy, AActor* DamageCauser)
{
	if (DamagedActor != GetOwner() || Damage <= 0.f)
	{
		return;
	}
	const FVector Centre = DamagedActor->GetActorLocation();
	const FVector Away = (Centre - Origin).GetSafeNormal();
	const FVector Point = HitInfo.ImpactPoint.IsNearlyZero() ? Centre : FVector(HitInfo.ImpactPoint);
	ApplyZombieDamage(Damage, NAME_None, Away, Point, EMAZombieHitKind::Blast, DamageCauser);
}

// ---------------------------------------------------------------------------------------------------------------------
// The hit

float UMAZombieDamageComponent::ApplyZombieDamage(float Damage, FName Bone, FVector TravelDirection, FVector ImpactPoint, EMAZombieHitKind Kind, AActor* Causer)
{
	AMAZombieCharacter* Zombie = GetZombie();
	if (!Zombie || !Zombie->HasAuthority() || Damage <= 0.f)
	{
		return 0.f;
	}
	if (Zombie->IsDead())
	{
		// P047 W2: the rest of the volley that killed it with a headshot can still pop the head (a shotgun's pellets).
		const UWorld* DeadWorld = GetWorld();
		if (Kind == EMAZombieHitKind::Bullet && HeadKillTime >= 0.0 && DeadWorld && !Zombie->HasHelmetOn()
			&& !Zombie->IsLimbSevered(EMAZombieLimb::Head) && ClassifyBone(Bone) == EMAZombieHitZone::Head
			&& DeadWorld->GetTimeSeconds() - HeadKillTime <= HeadPopAfterDeathSeconds)
		{
			HeadRawDamage += Damage;
			if (Damage >= HeadPopSingleHitDamage || HeadRawDamage >= HeadPopAccumulatedDamage)
			{
				const FVector Push = TravelDirection.GetSafeNormal() * FMath::Clamp(Damage * ImpulsePerDamage, MinImpulse, MaxImpulse);
				if (UMAZombieDismemberComponent* Dismember = UMAZombieDismemberComponent::Get(Zombie))
				{
					Dismember->SetHeadLoss(EMAHeadLoss::Exploded);
				}
				Zombie->SeverLimb(EMAZombieLimb::Head, Push);
				HeadKillTime = -1.0;
			}
		}
		return 0.f;
	}
	UAbilitySystemComponent* Abilities = Zombie->GetAbilitySystemComponent();
	UMAZombieAttributeSet* Attributes = Zombie->GetAttributes();
	UWorld* World = GetWorld();
	if (!Abilities || !Attributes || !World)
	{
		return 0.f;
	}

	// A pooled zombie that is whole again is a new zombie: its old limb damage, head meter and helmet wear are gone.
	if (bDirty && Attributes->GetHealth() >= Attributes->GetMaxHealth() - KINDA_SMALL_NUMBER)
	{
		ResetForPool();
	}
	bDirty = true;

	const UMAZombieArchetypeData* Data = Zombie->GetArchetypeData();
	const EMAZombieHitZone Zone = ClassifyBone(Bone);
	const int32 ZoneIndex = static_cast<int32>(Zone);
	const double Now = World->GetTimeSeconds();

	FVector Direction = TravelDirection.GetSafeNormal();
	if (Direction.IsNearlyZero())
	{
		Direction = -Zombie->GetActorForwardVector();
	}
	const FVector Impulse = Direction * FMath::Clamp(Damage * ImpulsePerDamage, MinImpulse, MaxImpulse);

	const bool bBlast = Kind == EMAZombieHitKind::Blast;
	const bool bHelmeted = Zombie->HasHelmetOn();
	const bool bVested = (Zombie->GetSpawnSpec().ArmorMask & static_cast<uint8>(EMAZombieArmorSlot::Vest)) != 0;

	// ---- What the zone and the armour do to the damage
	float Final = Damage;
	bool bDeflected = false;
	bool bHelmetHit = false;
	bool bPopHelmet = false;
	bool bPopHead = false;

	if (Zone == EMAZombieHitZone::Head)
	{
		if (bBlast)
		{
			// A blast has no aim: no headshot multiplier and no helmet.
		}
		else if (bHelmeted)
		{
			Final *= HelmetHealthScale;
			bDeflected = true;
			bHelmetHit = true;
			if (HelmetDurability < 0.f)
			{
				HelmetDurability = HelmetMaxDurability;
			}
			HelmetDurability -= Damage;
			bPopHelmet = HelmetDurability <= 0.f;
		}
		else
		{
			Final *= Data ? Data->HeadshotMultiplier : 3.5f;
			if (Kind == EMAZombieHitKind::Bullet && !Zombie->IsLimbSevered(EMAZombieLimb::Head))
			{
				HeadRawDamage += Damage;
				bPopHead = Damage >= HeadPopSingleHitDamage || HeadRawDamage >= HeadPopAccumulatedDamage;
			}
		}
	}
	else if (Zone == EMAZombieHitZone::Torso)
	{
		if (bVested && !bBlast)
		{
			Final *= 1.f - (Kind == EMAZombieHitKind::Melee ? VestMeleeReduction : VestBulletReduction);
			bDeflected = true;
		}
	}
	else
	{
		Final *= LimbHealthScale;
	}

	// ---- Health
	const float Before = Attributes->GetHealth();
	Abilities->ApplyModToAttribute(UMAZombieAttributeSet::GetHealthAttribute(), EGameplayModOp::Additive, -Final);
	const float Taken = Before - Attributes->GetHealth();

	if (CVarZombieHitLog.GetValueOnGameThread() != 0)
	{
		UE_LOG(LogMAZombieDamage, Log, TEXT("%s: bone %s -> zone %d, raw %.1f, final %.1f, taken %.1f%s%s"), *GetNameSafe(Zombie), *Bone.ToString(), ZoneIndex, Damage, Final, Taken,
			bDeflected ? (bHelmetHit ? TEXT(", helmet") : TEXT(", vest")) : TEXT(""), bPopHead ? TEXT(", head pops") : TEXT(""));
	}
	// The exact wound (P048): the real impact point and the way the round went. Gore's zone-hit listener checks WoundWasReported()
	// and keeps out of it, so one hit makes one wound. Armour (a ping, no blood) and blasts leave it to that listener.
	bWoundReported = false;
	if (Kind == EMAZombieHitKind::Bullet && !bDeflected && Taken > 0.f)
	{
		if (UMAGoreSubsystem* Gore = UMAGoreSubsystem::Get(World))
		{
			Gore->NotifyBulletWound(Zombie, ImpactPoint, Direction, Zone == EMAZombieHitZone::Head);
			bWoundReported = true;
		}
	}
	OnZoneHit.Broadcast(Zone, Taken, bDeflected);

	if (bDeflected && Kind != EMAZombieHitKind::Blast)
	{
		// The round's normal: back along its path.
		Multicast_ArmorPing(FVector_NetQuantize10(ImpactPoint), FVector_NetQuantizeNormal(-Direction), bHelmetHit);
	}
	if (bPopHelmet)
	{
		PopHelmet(Direction, ImpactPoint, Impulse);
	}

	// ---- Limbs: what the zone has taken against the archetype's threshold; the head also pops by the head meter
	// P047 W2 (Zombie.md, "Dismemberment & Gore"): how the head goes. A pop bursts it; a melee blow or the neck's own meter cuts
	// it off at the neck; a bullet at the threshold that does not pop it kills and leaves it on (bHeadshotKillsAtThreshold).
	UMAZombieDismemberComponent* Dismember = UMAZombieDismemberComponent::Get(Zombie);
	const bool bNeckBone = Bone.ToString().StartsWith(TEXT("neck"), ESearchCase::IgnoreCase);
	EMAZombieLimb Limb = EMAZombieLimb::Head;
	if (LimbOfZone(Zone, Limb) && !Zombie->IsLimbSevered(Limb))
	{
		ZoneDamage[ZoneIndex] += Final;
		const float Threshold = Data ? Data->GetLimbThreshold(Limb) : 50.f;
		if (bPopHead || ZoneDamage[ZoneIndex] >= Threshold)
		{
			const bool bHead = Limb == EMAZombieLimb::Head;
			const bool bCutAtNeck = bNeckBone || Kind == EMAZombieHitKind::Melee || !bHeadshotKillsAtThreshold;
			if (bHead && !bPopHead && !bCutAtNeck)
			{
				HeadKillTime = Now; // dead with its head on; the rest of the volley may still pop it
				Zombie->Die(Bone, Impulse); // zeroes the health
				return Taken;
			}
			if (bHead && Dismember)
			{
				Dismember->SetHeadLoss(bPopHead ? EMAHeadLoss::Exploded : EMAHeadLoss::Decapitated);
			}
			Zombie->SeverLimb(Limb, Impulse); // a head kills it from here
		}
	}
	else if (bNeckBone && NeckSeverThresholdScale > 0.f && !Zombie->IsLimbSevered(EMAZombieLimb::Head))
	{
		// The neck as the torso's zone: its own meter against the head's threshold.
		NeckDamage += Final;
		const float Threshold = (Data ? Data->GetLimbThreshold(EMAZombieLimb::Head) : 50.f) * NeckSeverThresholdScale;
		if (NeckDamage >= Threshold)
		{
			if (Dismember)
			{
				Dismember->SetHeadLoss(EMAHeadLoss::Decapitated);
			}
			Zombie->SeverLimb(EMAZombieLimb::Head, Impulse);
		}
	}

	if (Zombie->IsDead())
	{
		Zombie->Die(Bone, Impulse); // the health ran out (a no-op when the head's severing already started the ragdoll)
		return Taken;
	}

	// ---- Poise: a stagger in the direction the round was going, a knockdown when it has all piled up
	Poise = RecoveredPoise(Now) + Damage * PoiseFactor(Zone) * (bDeflected ? ArmorPoiseScale : 1.f);
	PoiseTime = Now;
	const float Stagger = Data ? Data->PoiseStaggerThreshold : 30.f;
	const bool bBlastKnock = bBlast && Damage >= BlastKnockdownDamage;
	const bool bPoiseKnock = Stagger > 0.f && Poise >= Stagger * KnockdownPoiseMultiplier;
	if ((bBlastKnock || bPoiseKnock) && !Zombie->IsCrawler() && !Zombie->IsKnockedDown() && !Zombie->IsGettingUp())
	{
		// A heavy blast or a shotgun volley: into a short ragdoll on the floor, up again after the pawn's KnockdownSeconds.
		const FVector Shove = Impulse * KnockdownImpulseScale;
		if (Zombie->KnockDown(Bone, Shove))
		{
			OnKnockdown.Broadcast(Bone, Shove);
			Poise = 0.f;
		}
	}
	else if (Poise >= Stagger && !Zombie->IsKnockedDown())
	{
		if (UMAPhysicalHitReactionComponent* Reaction = Zombie->GetHitReaction())
		{
			Reaction->ReactToHit(Bone, Impulse);
			Poise = Stagger * 0.25f; // staggered: a quarter of the threshold is left, so a second hit soon after tips it again
		}
	}
	Zombie->ReactToZoneHit(Zone, Bone, Impulse, Damage, Taken, bDeflected, Kind); // P321 HR hook (Zombie.md, "Hit Reactions & Crawler")
	return Taken;
}

int32 UMAZombieDamageComponent::AddPoiseDamage(float Points, FName Bone, FVector Direction)
{
	AMAZombieCharacter* Zombie = GetZombie();
	UWorld* World = GetWorld();
	if (!Zombie || !World || !Zombie->HasAuthority() || Points <= 0.f || Zombie->IsDead() || Zombie->IsKnockedDown() || Zombie->IsGettingUp())
	{
		return 0;
	}
	const UMAZombieArchetypeData* Data = Zombie->GetArchetypeData();
	const float Stagger = Data ? Data->PoiseStaggerThreshold : 30.f;
	const FVector Facing = Direction.GetSafeNormal().IsNearlyZero() ? -Zombie->GetActorForwardVector() : Direction.GetSafeNormal();
	Poise = RecoveredPoise(World->GetTimeSeconds()) + Points;
	PoiseTime = World->GetTimeSeconds();
	const FVector Impulse = Facing * FMath::Clamp(Points * ImpulsePerDamage, MinImpulse, MaxImpulse);
	if (Stagger > 0.f && Poise >= Stagger * KnockdownPoiseMultiplier && !Zombie->IsCrawler())
	{
		const FVector Shove = Impulse * KnockdownImpulseScale;
		if (Zombie->KnockDown(Bone, Shove))
		{
			OnKnockdown.Broadcast(Bone, Shove);
			Poise = 0.f;
			return 2;
		}
	}
	if (Poise >= Stagger)
	{
		if (UMAPhysicalHitReactionComponent* Reaction = Zombie->GetHitReaction())
		{
			Reaction->ReactToHit(Bone, Impulse);
			Poise = Stagger * 0.25f;
			return 1;
		}
	}
	return 0;
}

// ---------------------------------------------------------------------------------------------------------------------
// Armour

void UMAZombieDamageComponent::Multicast_ArmorPing_Implementation(FVector_NetQuantize10 Location, FVector_NetQuantizeNormal Normal, bool bHelmet)
{
	const FVector At(Location);
	const FVector Facing(Normal);
	OnArmorPing.Broadcast(At, Facing, bHelmet);

	UWorld* World = GetWorld();
	if (!World || GetNetMode() == NM_DedicatedServer)
	{
		return; // nobody to hear or see it
	}
	const TSoftObjectPtr<USoundBase>& Sound = bHelmet ? HelmetClangSound : VestHitSound;
	if (USoundBase* Loaded = Sound.Get())
	{
		const float Pitch = FMath::FRandRange(0.92f, 1.08f);
		if (UStreetAcousticsSubsystem* Acoustics = World->GetSubsystem<UStreetAcousticsSubsystem>())
		{
			Acoustics->PlaySpatialSound(Loaded, At, 1.f, Pitch, 120.f, 3500.f);
		}
		else
		{
			UGameplayStatics::PlaySoundAtLocation(World, Loaded, At, 1.f, Pitch);
		}
	}
	if (bHelmet)
	{
		if (UObject* Spark = ArmorSparkSystem.Get())
		{
			SpawnNiagaraPooledAt(World, Spark, At, Facing.Rotation());
		}
	}
}

void UMAZombieDamageComponent::PopHelmet(const FVector& TravelDirection, const FVector& ImpactPoint, const FVector& Impulse)
{
	AMAZombieCharacter* Zombie = GetZombie();
	if (!Zombie || !Zombie->HasHelmetOn())
	{
		return;
	}
	const bool bClutter = bPopHelmetAsClutterActor && SpawnHelmetClutter(TravelDirection, ImpactPoint);
	if (bClutter)
	{
		Zombie->MarkHelmetHandledByDamage(); // the clutter actor falls: the pawn's own helmet is parked, not dropped
	}
	Zombie->DetachHelmet(Impulse); // clears the armour mask (the clients' copy)
	OnHelmetPopped.Broadcast();
}

bool UMAZombieDamageComponent::SpawnHelmetClutter(const FVector& TravelDirection, const FVector& ImpactPoint)
{
	AMAZombieCharacter* Zombie = GetZombie();
	UWorld* World = GetWorld();
	USkeletalMeshComponent* Body = Zombie ? Zombie->GetMesh() : nullptr;
	if (!Zombie || !World || !Body)
	{
		return false;
	}
	UStaticMesh* Shape = Zombie->HelmetMesh.Get();
	if (!Shape && !Zombie->HelmetMesh.IsNull())
	{
		Shape = Zombie->HelmetMesh.LoadSynchronous();
	}
	if (!Shape)
	{
		return false; // SM_ZombieHelmet_Security is not built (P040): nothing to fly
	}

	const FTransform HeadSocket = Body->GetSocketTransform(Zombie->HelmetSocket, RTS_World);
	const FTransform At = Zombie->HelmetRelativeTransform * HeadSocket;

	UClass* SpawnClass = HelmetClutterClass ? HelmetClutterClass.Get() : AMAPhysicsClutterActor::StaticClass();
	AMAPhysicsClutterActor* Prop = World->SpawnActorDeferred<AMAPhysicsClutterActor>(SpawnClass, At, nullptr, Zombie->GetInstigator(), ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!Prop)
	{
		return false;
	}
	if (Prop->MeshVariants.IsEmpty())
	{
		Prop->MeshVariants.Add(Shape);
	}
	Prop->MassKgOverride = HelmetMassKg;
	Prop->FinishSpawning(At);

	if (UStaticMeshComponent* PropMesh = Prop->GetClutterMesh())
	{
		if (!PropMesh->GetStaticMesh())
		{
			PropMesh->SetStaticMesh(Shape); // the server's copy; a Blueprint child with MeshVariants shows it on clients too
		}
	}
	Prop->SetLifeSpan(HelmetClutterLifeSeconds);

	const FVector Velocity = TravelDirection * HelmetPopSpeedCmS * 0.6f + FVector(0.f, 0.f, HelmetPopSpeedCmS * 0.7f);
	Prop->Kick(Velocity, ImpactPoint); // off-centre: it tumbles
	return true;
}
