#include "Zombies/Body/MAZombieDamageComponent.h"

#include "AbilitySystemComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "GameFramework/DamageType.h"
#include "GameplayEffectTypes.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Zombies/Body/MAZombieAttributeSet.h"
#include "Zombies/Body/MAGoreSubsystem.h"
#include "Zombies/Body/MAZombieCharacter.h"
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

	/** Niagara is not linked into this module: the engine's pooled spawn function is called by name, skipped if the plugin is not there (the same call as the ballistics subsystem's bursts). */
	UObject* SpawnNiagaraPooledAt(UObject* World, UObject* System, const FVector& At, const FRotator& Rotation)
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
		const FVector OneScale = FVector::OneVector;
		SetObject(TEXT("WorldContextObject"), World);
		SetObject(TEXT("SystemTemplate"), System);
		SetStruct(TEXT("Location"), At);
		SetStruct(TEXT("Rotation"), Rotation);
		SetStruct(TEXT("Scale"), OneScale);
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
}

void UMAZombieDamageComponent::EndPlay(const EEndPlayReason::Type Reason)
{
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
	if (!Zombie || !Zombie->HasAuthority() || Damage <= 0.f || Zombie->IsDead())
	{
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
	EMAZombieLimb Limb = EMAZombieLimb::Head;
	if (LimbOfZone(Zone, Limb) && !Zombie->IsLimbSevered(Limb))
	{
		ZoneDamage[ZoneIndex] += Final;
		const float Threshold = Data ? Data->GetLimbThreshold(Limb) : 50.f;
		if (bPopHead || ZoneDamage[ZoneIndex] >= Threshold)
		{
			Zombie->SeverLimb(Limb, Impulse); // a head kills it from here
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
	if (!Sound.IsNull())
	{
		if (USoundBase* Loaded = Sound.LoadSynchronous())
		{
			UGameplayStatics::PlaySoundAtLocation(World, Loaded, At, 1.f, FMath::FRandRange(0.92f, 1.08f));
		}
	}
	if (bHelmet && !ArmorSparkSystem.IsNull())
	{
		SpawnNiagaraPooledAt(World, ArmorSparkSystem.LoadSynchronous(), At, Facing.Rotation());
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
