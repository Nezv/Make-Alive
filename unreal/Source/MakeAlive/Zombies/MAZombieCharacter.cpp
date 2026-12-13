#include "MAZombieCharacter.h"

#include "AbilitySystemComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "../Data/MADataRegistry.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameplayEffect.h"
#include "GameplayEffectTypes.h"
#include "MAZombieAttributeSet.h"
#include "Net/UnrealNetwork.h"
#include "../Physics/MAFootstepComponent.h"
#include "../Physics/MAPhysicalHitReactionComponent.h"
#include "../Physics/MAPhysicsTypes.h"
#include "../Physics/MARagdollComponent.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "TimerManager.h"
#include "MAZombiePoolSubsystem.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAZombie, Log, All);

namespace
{
	constexpr float KStandMaxStepCm = 40.f;
	constexpr int32 KLimbCount = 5;
	constexpr uint8 KAllLimbBits = 0x1F;
	constexpr uint8 KAllArmorBits = 0x03; // helmet and vest
}

AMAZombieCharacter::AMAZombieCharacter()
{
	// The actor itself never ticks: the movement, the animation and the few components that need it tick on their own.
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = true;
	SetReplicateMovement(true);
	// Twenty of them at once: a low rate, a short reach. (A zombie 80 m away is not drawn anyway.)
	SetNetUpdateFrequency(20.f);
	SetMinNetUpdateFrequency(4.f);
	SetNetCullDistanceSquared(FMath::Square(8000.f));

	// The pool's actors get an AI controller when they are spawned; the brain (a later thread) is what it runs.
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
	bUseControllerRotationYaw = false;

	UCapsuleComponent* Capsule = GetCapsuleComponent();
	Capsule->InitCapsuleSize(CapsuleRadiusCm, StandHalfHeightCm);
	Capsule->SetCollisionProfileName(MAPhysics::Profile::ZombieCapsule);

	// The hitbox: bullets and melee traces hit the mesh's physics bodies (PA_MetaHuman_Human), the capsule lets them through.
	USkeletalMeshComponent* Body = GetMesh();
	Body->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -StandHalfHeightCm), FRotator(0.f, -90.f, 0.f));
	Body->SetCollisionProfileName(MAPhysics::Profile::HitboxMesh);
	Body->SetGenerateOverlapEvents(false);
	// A hit on a distant zombie is traced against its bodies, so they must follow the pose even when nobody sees it; the update
	// rate optimisation keeps that cheap for the crowd.
	Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Body->bEnableUpdateRateOptimizations = true;

	UCharacterMovementComponent* Movement = GetCharacterMovement();
	Movement->bRunPhysicsWithNoController = true;
	Movement->bOrientRotationToMovement = true;
	Movement->RotationRate = FRotator(0.f, 180.f, 0.f);
	Movement->MaxWalkSpeed = 90.f;
	Movement->MaxAcceleration = 600.f;
	Movement->BrakingDecelerationWalking = 800.f;
	Movement->MaxStepHeight = KStandMaxStepCm;
	Movement->NavAgentProps.bCanCrouch = false;

	AbilitySystem = CreateDefaultSubobject<UAbilitySystemComponent>(TEXT("AbilitySystem"));
	AbilitySystem->SetIsReplicated(true);
	// Minimal: no gameplay effect goes to any client; the attribute set's own replicated properties carry the numbers.
	AbilitySystem->SetReplicationMode(EGameplayEffectReplicationMode::Minimal);
	Attributes = CreateDefaultSubobject<UMAZombieAttributeSet>(TEXT("Attributes"));

	Ragdoll = CreateDefaultSubobject<UMARagdollComponent>(TEXT("Ragdoll"));
	Ragdoll->bStopOwnerTickOnFreeze = true; // 40 corpses must cost nothing
	HitReaction = CreateDefaultSubobject<UMAPhysicalHitReactionComponent>(TEXT("HitReaction"));
	Footsteps = CreateDefaultSubobject<UMAFootstepComponent>(TEXT("Footsteps"));

	Helmet = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Helmet"));
	Helmet->SetupAttachment(Body);
	Helmet->SetVisibility(false);
	Helmet->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Helmet->SetGenerateOverlapEvents(false);
	Helmet->SetCanEverAffectNavigation(false);
	Helmet->PrimaryComponentTick.bCanEverTick = false;
}

void AMAZombieCharacter::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMAZombieCharacter, VariantSeed);
	DOREPLIFETIME(AMAZombieCharacter, Archetype);
	DOREPLIFETIME(AMAZombieCharacter, Occupation);
	DOREPLIFETIME(AMAZombieCharacter, SeveredLimbsMask);
	DOREPLIFETIME(AMAZombieCharacter, ArmorMask);
	DOREPLIFETIME(AMAZombieCharacter, bInPool);
}

UAbilitySystemComponent* AMAZombieCharacter::GetAbilitySystemComponent() const
{
	return AbilitySystem;
}

void AMAZombieCharacter::BeginPlay()
{
	Super::BeginPlay();

	if (AbilitySystem)
	{
		AbilitySystem->InitAbilityActorInfo(this, this);
	}

	// MA_HitboxMesh is meant to block Bullet and Melee; make sure the mesh does even if the profile in the ini does not list Melee
	// (its channel defaults to Ignore).
	USkeletalMeshComponent* Body = GetMesh();
	for (const ECollisionChannel Channel : { MAPhysics::ECC_Bullet, MAPhysics::ECC_Melee })
	{
		if (Body->GetCollisionResponseToChannel(Channel) != ECR_Block)
		{
			Body->SetCollisionResponseToChannel(Channel, ECR_Block);
		}
	}

	// Whatever was replicated before the first frame (or the defaults, for a zombie that nobody activated).
	ApplyIdentity();
	ApplySeveredLimbs(/*bQuiet=*/true);
	ApplyArmor();
}

void AMAZombieCharacter::EndPlay(const EEndPlayReason::Type Reason)
{
	ClearHelmetTimer();
	Super::EndPlay(Reason);
}

// ---------------------------------------------------------------------------------------------------------------------
// Pool

void AMAZombieCharacter::ActivateFromPool(const FMAZombieSpawnSpec& Spec)
{
	if (!HasAuthority())
	{
		UE_LOG(LogMAZombie, Warning, TEXT("%s: ActivateFromPool is for the authority only."), *GetName());
		return;
	}

	bInPool = false;
	ResetToClean(); // ragdoll, hit reaction, helmet, hidden bones, capsule, attributes: nothing of the last life stays

	VariantSeed = Spec.VariantSeed;
	Archetype = Spec.Archetype;
	Occupation = Spec.Occupation;
	SeveredLimbsMask = static_cast<uint8>(Spec.SeveredLimbsMask & KAllLimbBits);
	ArmorMask = static_cast<uint8>(Spec.ArmorMask & KAllArmorBits);
	if (const UMAZombieArchetypeData* Data = GetArchetypeData())
	{
		ArmorMask |= static_cast<uint8>(Data->ArmorSlotMask & KAllArmorBits); // what its class always wears
	}

	bActivated = true;
	ApplyIdentity();                    // attributes from the archetype, the look, the posture and the speed
	ApplySeveredLimbs(/*bQuiet=*/true); // already gone at spawn: no gibs, no sound
	ApplyArmor();

	if (Footsteps)
	{
		Footsteps->SetFootstepsEnabled(true);
	}
	if (UCharacterMovementComponent* Movement = GetCharacterMovement())
	{
		if (Movement->MovementMode == MOVE_None)
		{
			Movement->SetMovementMode(MOVE_Walking);
		}
	}
	ForceNetUpdate();
}

void AMAZombieCharacter::ReturnToPool()
{
	if (!HasAuthority())
	{
		UE_LOG(LogMAZombie, Warning, TEXT("%s: ReturnToPool is for the authority only."), *GetName());
		return;
	}

	bInPool = true; // goes out with the cleared masks below: clients undo the limbs and the helmet without any show
	ResetToClean();
	bActivated = false;

	if (Footsteps)
	{
		Footsteps->SetFootstepsEnabled(false);
	}
	if (UCharacterMovementComponent* Movement = GetCharacterMovement())
	{
		Movement->StopMovementImmediately();
	}
	ForceNetUpdate();
}

void AMAZombieCharacter::SeedAttributes()
{
	if (!AbilitySystem || !Attributes || !HasAuthority())
	{
		return;
	}
	const UMAZombieArchetypeData* Data = GetArchetypeData();
	// Through the ability system (not Init*): its aggregators then agree with the new base values. MaxHealth first, Health clamps to it.
	const float Max = Data ? Data->MaxHealth : 100.f;
	AbilitySystem->SetNumericAttributeBase(UMAZombieAttributeSet::GetMaxHealthAttribute(), Max);
	AbilitySystem->SetNumericAttributeBase(UMAZombieAttributeSet::GetHealthAttribute(), Max);
	AbilitySystem->SetNumericAttributeBase(UMAZombieAttributeSet::GetMoveSpeedAttribute(), Data ? Data->WalkSpeed : 90.f);
	AbilitySystem->SetNumericAttributeBase(UMAZombieAttributeSet::GetAngerAttribute(), 0.f);
	AbilitySystem->SetNumericAttributeBase(UMAZombieAttributeSet::GetBiteDamageAttribute(), Data ? Data->BiteDamage : 15.f);
	AbilitySystem->SetNumericAttributeBase(UMAZombieAttributeSet::GetClawDamageAttribute(), Data ? Data->ClawDamage : 10.f);
}

void AMAZombieCharacter::ResetToClean()
{
	ClearHelmetTimer();
	ParkHelmet();

	if (Ragdoll && Ragdoll->IsRagdolling())
	{
		Ragdoll->ResetRagdoll(); // mesh back on the capsule, collision, movement walking, replicated to the clients
	}
	if (HitReaction)
	{
		HitReaction->CancelReaction();
	}
	if (AbilitySystem)
	{
		AbilitySystem->CancelAllAbilities();
		for (const FActiveGameplayEffectHandle& Handle : AbilitySystem->GetActiveGameplayEffects().GetAllActiveEffectHandles())
		{
			AbilitySystem->RemoveActiveGameplayEffect(Handle);
		}
	}

	for (float& Damage : LimbDamage)
	{
		Damage = 0.f;
	}
	SeveredLimbsMask = 0;
	ArmorMask = 0;
	AppliedArmorMask = 0; // the helmet was parked above: nothing to take off
	bChasing = false;
	bActivated = false;

	ApplySeveredLimbs(/*bQuiet=*/true); // every bone visible again
	SeedAttributes();
	ApplyPosture(/*bMoveActor=*/true);  // standing: the capsule back to full height with the feet where they were
	RefreshMoveSpeed();
}

// ---------------------------------------------------------------------------------------------------------------------
// State

const UMAZombieArchetypeData* AMAZombieCharacter::GetArchetypeData() const
{
	return MAData::FindZombie(Archetype);
}

FMAZombieSpawnSpec AMAZombieCharacter::GetSpawnSpec() const
{
	FMAZombieSpawnSpec Spec;
	Spec.VariantSeed = VariantSeed;
	Spec.Archetype = Archetype;
	Spec.Occupation = Occupation;
	Spec.SeveredLimbsMask = SeveredLimbsMask;
	Spec.ArmorMask = ArmorMask;
	return Spec;
}

bool AMAZombieCharacter::IsDead() const
{
	return (Ragdoll && Ragdoll->IsRagdolling()) || (Attributes && Attributes->GetHealth() <= 0.f);
}

float AMAZombieCharacter::GetHunchPitchDegrees() const
{
	const UMAZombieArchetypeData* Data = GetArchetypeData();
	return Data ? Data->HunchPitchDegrees : 20.f;
}

float AMAZombieCharacter::GetGauntMorphWeight() const
{
	const UMAZombieArchetypeData* Data = GetArchetypeData();
	return Data ? Data->GauntMorphWeight : 0.7f;
}

void AMAZombieCharacter::SetChasing(bool bChase)
{
	if (bChasing != bChase)
	{
		bChasing = bChase;
		RefreshMoveSpeed();
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Replication callbacks and the state they apply (the same code on every machine)

void AMAZombieCharacter::OnRep_Identity()
{
	ApplyIdentity();
}

void AMAZombieCharacter::OnRep_SeveredLimbs()
{
	ApplySeveredLimbs(/*bQuiet=*/bInPool || !HasActorBegunPlay()); // the initial bunch is not an event
}

void AMAZombieCharacter::OnRep_Armor()
{
	ApplyArmor();
}

void AMAZombieCharacter::ApplyIdentity()
{
	SeedAttributes(); // authority only (it returns on a client, whose attributes replicate)
	ChooseVariantMesh();
	ApplyBodyLook();
	// The bones of the severed limbs are hidden on the mesh just chosen (quietly: those limbs came off before this body was shown);
	// this also settles the posture and the speed.
	ApplySeveredLimbs(/*bQuiet=*/true);
}

void AMAZombieCharacter::ChooseVariantMesh()
{
	// The authority's pool has already put the variant's mesh on (AcquireZombie); a client picks it from its own pool by the same index.
	if (HasAuthority())
	{
		return;
	}
	const UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(GetWorld());
	if (!Pool || !Pool->IsMeshPoolReady())
	{
		return;
	}
	USkeletalMesh* VariantMesh = Pool->GetVariantMesh(VariantSeed);
	if (VariantMesh && GetMesh()->GetSkeletalMeshAsset() != VariantMesh)
	{
		GetMesh()->SetSkeletalMesh(VariantMesh);
	}
}

void AMAZombieCharacter::ApplyBodyLook()
{
	USkeletalMeshComponent* Body = GetMesh();
	USkeletalMesh* Asset = Body ? Body->GetSkeletalMeshAsset() : nullptr;
	if (!Asset)
	{
		return;
	}

	// P037's gaunt morph: ribs, collarbones and tendons (ref_body_zombie.jpg). Meshes without the target are left as they are.
	if (!GauntMorphName.IsNone() && Asset->FindMorphTarget(GauntMorphName))
	{
		Body->SetMorphTarget(GauntMorphName, GetGauntMorphWeight());
	}

	// The ragdoll needs PA_MetaHuman_Human: the mesh brings it when P019 assigned it; otherwise the one of its sex.
	if (!Body->GetPhysicsAsset())
	{
		bool bMale = false;
		if (const UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(GetWorld()))
		{
			bMale = Pool->GetVariant(VariantSeed).bMale;
		}
		const TSoftObjectPtr<UPhysicsAsset>& Wanted = bMale ? PhysicsAssetMale : PhysicsAssetFemale;
		if (UPhysicsAsset* Physics = Wanted.IsNull() ? nullptr : Wanted.LoadSynchronous())
		{
			Body->SetPhysicsAsset(Physics, /*bForceReInit=*/true);
		}
	}
}

// ---- Posture and speed ----------------------------------------------------------------------------------------------

void AMAZombieCharacter::ApplyPosture(bool bMoveActor)
{
	const bool bLegGone = IsLimbSevered(EMAZombieLimb::LeftLeg) || IsLimbSevered(EMAZombieLimb::RightLeg);
	bIsCrawler = bLegGone || Archetype == EMAZombieClass::Crawler;

	float Target;
	if (bIsCrawler)
	{
		Target = CrawlerHalfHeightCm;
	}
	else
	{
		// The hunch of ref_body_zombie lowers the head, so the capsule is a little shorter than the survivor's.
		Target = StandHalfHeightCm - GetHunchPitchDegrees() * HunchHalfHeightCmPerDegree;
		Target = FMath::Max(Target, CrawlerHalfHeightCm + 10.f);
	}
	Target = FMath::Max(Target, CapsuleRadiusCm); // a capsule is never flatter than a ball

	UCapsuleComponent* Capsule = GetCapsuleComponent();
	const float Old = Capsule->GetUnscaledCapsuleHalfHeight();
	if (!FMath::IsNearlyEqual(Old, Target, 0.05f) || !FMath::IsNearlyEqual(Capsule->GetUnscaledCapsuleRadius(), CapsuleRadiusCm, 0.05f))
	{
		Capsule->SetCapsuleSize(CapsuleRadiusCm, Target, /*bUpdateOverlaps=*/true);
		if (bMoveActor && HasAuthority())
		{
			// The capsule's centre moves by the change of half-height: the feet stay on the floor (up when it grows, down when it shrinks).
			AddActorWorldOffset(FVector(0.f, 0.f, Target - Old), false, nullptr, ETeleportType::TeleportPhysics);
		}
	}

	// A dead body's mesh is not on the capsule: leave it to the ragdoll component.
	USkeletalMeshComponent* Body = GetMesh();
	if (Body && Body->GetAttachParent() == Capsule)
	{
		Body->SetRelativeLocation(FVector(0.f, 0.f, -Target));
	}

	if (UCharacterMovementComponent* Movement = GetCharacterMovement())
	{
		Movement->MaxStepHeight = bIsCrawler ? CrawlerMaxStepHeightCm : KStandMaxStepCm;
	}
	if (Footsteps)
	{
		// A shamble is always a Walk step, a crawl is a quiet one.
		Footsteps->SetGaitOverride(bIsCrawler ? EMAFootstepGait::Crouch : EMAFootstepGait::Walk);
	}
}

float AMAZombieCharacter::ComputeMoveSpeed() const
{
	const UMAZombieArchetypeData* Data = GetArchetypeData();
	const float Walk = Data ? Data->WalkSpeed : 90.f;
	const float Chase = Data ? Data->ChaseSpeed : 180.f;
	const float Base = bChasing ? Chase : Walk;

	const int32 LegsGone = (IsLimbSevered(EMAZombieLimb::LeftLeg) ? 1 : 0) + (IsLimbSevered(EMAZombieLimb::RightLeg) ? 1 : 0);
	float Scale = 1.f;
	if (LegsGone >= 2)
	{
		Scale = BothLegsLossSpeedScale;
	}
	else if (LegsGone == 1 && Archetype != EMAZombieClass::Crawler)
	{
		Scale = LegLossSpeedScale; // the Crawler class already moves at crawl speed
	}
	return Base * Scale;
}

void AMAZombieCharacter::RefreshMoveSpeed()
{
	const float Speed = ComputeMoveSpeed();
	if (UCharacterMovementComponent* Movement = GetCharacterMovement())
	{
		Movement->MaxWalkSpeed = Speed;
		Movement->MaxWalkSpeedCrouched = Speed;
	}
	if (HasAuthority() && AbilitySystem && Attributes)
	{
		AbilitySystem->SetNumericAttributeBase(UMAZombieAttributeSet::GetMoveSpeedAttribute(), Speed);
	}
}

// ---- Limbs ----------------------------------------------------------------------------------------------------------

FName AMAZombieCharacter::LimbRootBone(EMAZombieLimb Limb)
{
	switch (Limb)
	{
	case EMAZombieLimb::Head:     return FName(TEXT("head"));
	case EMAZombieLimb::LeftArm:  return FName(TEXT("upperarm_l"));
	case EMAZombieLimb::RightArm: return FName(TEXT("upperarm_r"));
	case EMAZombieLimb::LeftLeg:  return FName(TEXT("thigh_l"));
	case EMAZombieLimb::RightLeg: return FName(TEXT("thigh_r"));
	}
	return NAME_None;
}

bool AMAZombieCharacter::LimbFromBone(FName Bone, EMAZombieLimb& OutLimb) const
{
	const USkeletalMeshComponent* Body = GetMesh();
	if (Bone.IsNone() || !Body)
	{
		return false;
	}
	for (int32 I = 0; I < KLimbCount; ++I)
	{
		const EMAZombieLimb Limb = static_cast<EMAZombieLimb>(I);
		const FName Root = LimbRootBone(Limb);
		if (Bone == Root || Body->BoneIsChildOf(Bone, Root))
		{
			OutLimb = Limb;
			return true;
		}
	}
	return false;
}

void AMAZombieCharacter::ApplySeveredLimbs(bool bQuiet)
{
	USkeletalMeshComponent* Body = GetMesh();
	USkeletalMesh* Asset = Body ? Body->GetSkeletalMeshAsset() : nullptr;

	if (!Asset)
	{
		// No body yet (the replicated mask came before the mesh): ApplyIdentity catches up once the mesh is on.
		ApplyPosture(/*bMoveActor=*/true);
		RefreshMoveSpeed();
		return;
	}

	// A new mesh has every bone visible again: catch up from nothing (and say nothing: those limbs came off long ago).
	if (HiddenOnMesh.Get() != Asset)
	{
		HiddenOnMesh = Asset;
		AppliedSeveredMask = 0;
		bQuiet = true;
	}

	const uint8 Added = static_cast<uint8>(SeveredLimbsMask & ~AppliedSeveredMask);
	const uint8 Removed = static_cast<uint8>(AppliedSeveredMask & ~SeveredLimbsMask);
	AppliedSeveredMask = SeveredLimbsMask;

	for (int32 I = 0; I < KLimbCount; ++I)
	{
		const EMAZombieLimb Limb = static_cast<EMAZombieLimb>(I);
		const uint8 Bit = FMAZombieSpawnSpec::LimbBit(Limb);
		const FName Bone = LimbRootBone(Limb);
		if (Added & Bit)
		{
			if (Asset && Body->GetBoneIndex(Bone) != INDEX_NONE)
			{
				// The body stays in the physics asset (PBO_None): the ragdoll of a limbless corpse is still one piece.
				Body->HideBoneByName(Bone, PBO_None);
			}
			if (!bQuiet)
			{
				OnLimbSevered.Broadcast(Limb, Bone);
			}
		}
		else if ((Removed & Bit) && Asset && Body->GetBoneIndex(Bone) != INDEX_NONE)
		{
			Body->UnHideBoneByName(Bone);
		}
	}

	ApplyPosture(/*bMoveActor=*/true); // a lost leg makes it a crawler
	RefreshMoveSpeed();
}

void AMAZombieCharacter::SeverLimb(EMAZombieLimb Limb, FVector ImpulseVector)
{
	if (!HasAuthority() || IsLimbSevered(Limb))
	{
		return;
	}
	SeveredLimbsMask |= FMAZombieSpawnSpec::LimbBit(Limb);
	ApplySeveredLimbs(/*bQuiet=*/false); // the authority's own copy (replication calls it on the clients)
	ForceNetUpdate();

	if (Limb == EMAZombieLimb::Head)
	{
		DetachHelmet(ImpulseVector);
		Die(LimbRootBone(Limb), ImpulseVector);
	}
}

// ---- Armour ---------------------------------------------------------------------------------------------------------

void AMAZombieCharacter::ApplyArmor()
{
	const uint8 HelmetBit = static_cast<uint8>(EMAZombieArmorSlot::Helmet);
	const bool bWanted = (ArmorMask & HelmetBit) != 0;
	const bool bHad = (AppliedArmorMask & HelmetBit) != 0;
	AppliedArmorMask = ArmorMask;

	if (bWanted)
	{
		if (!bHad)
		{
			AttachHelmet();
		}
	}
	else if (bHad)
	{
		// Off the head. Falling is only worth a body where somebody could see it.
		if (!bInPool && GetNetMode() != NM_DedicatedServer && GetWorld() && WasRecentlyRendered(1.f))
		{
			LooseHelmetNow(PendingHelmetPush);
		}
		else
		{
			ParkHelmet();
		}
	}
	PendingHelmetPush = FVector::ZeroVector;
}

void AMAZombieCharacter::AttachHelmet()
{
	if (!Helmet || GetNetMode() == NM_DedicatedServer)
	{
		return; // nothing to draw on a dedicated server: the mask alone says the zombie is armoured
	}
	ClearHelmetTimer();

	UStaticMesh* Shape = HelmetMesh.Get();
	if (!Shape && !HelmetMesh.IsNull() && !bHelmetLoadTried)
	{
		bHelmetLoadTried = true; // SM_ZombieHelmet_Security may not exist yet (P040): look once, stay bare-headed
		Shape = HelmetMesh.LoadSynchronous();
	}
	if (!Shape)
	{
		Helmet->SetVisibility(false);
		return;
	}

	Helmet->SetSimulatePhysics(false);
	Helmet->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Helmet->SetStaticMesh(Shape);
	Helmet->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, HelmetSocket);
	Helmet->SetRelativeTransform(HelmetRelativeTransform);
	Helmet->SetVisibility(true);
}

void AMAZombieCharacter::LooseHelmetNow(const FVector& Push)
{
	if (!Helmet || !Helmet->GetStaticMesh() || !Helmet->IsVisible())
	{
		return;
	}
	Helmet->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
	// It falls on the world and nothing else: it must not shove the zombie or the survivors.
	Helmet->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Helmet->SetCollisionObjectType(ECC_PhysicsBody);
	Helmet->SetCollisionResponseToAllChannels(ECR_Ignore);
	Helmet->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
	Helmet->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	Helmet->SetSimulatePhysics(true);
	Helmet->SetPhysicsLinearVelocity(GetVelocity() + FVector(0.f, 0.f, 180.f) + Push);

	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().SetTimer(HelmetTimer, this, &AMAZombieCharacter::ParkHelmet, LooseHelmetSeconds, false);
	}
}

void AMAZombieCharacter::ParkHelmet()
{
	if (!Helmet)
	{
		return;
	}
	// Hidden again and back on the head's socket, so a zombie that moves (or is parked) takes it along.
	Helmet->SetSimulatePhysics(false);
	Helmet->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Helmet->SetVisibility(false);
	Helmet->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, HelmetSocket);
	Helmet->SetRelativeTransform(HelmetRelativeTransform);
}

void AMAZombieCharacter::ClearHelmetTimer()
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(HelmetTimer);
	}
}

void AMAZombieCharacter::DetachHelmet(FVector ImpulseVector)
{
	if (!HasAuthority() || !HasHelmetOn())
	{
		return;
	}
	PendingHelmetPush = ImpulseVector.GetSafeNormal() * 120.f; // clients drop it without the sideways push
	ArmorMask &= static_cast<uint8>(~static_cast<uint8>(EMAZombieArmorSlot::Helmet));
	ApplyArmor();
	ForceNetUpdate();
}

// ---------------------------------------------------------------------------------------------------------------------
// Damage

float AMAZombieCharacter::ApplyZombieHit(float Damage, FName HitBone, FVector ImpulseVector)
{
	if (!HasAuthority() || !AbilitySystem || !Attributes || Damage <= 0.f || IsDead())
	{
		return 0.f;
	}
	const UMAZombieArchetypeData* Data = GetArchetypeData();

	EMAZombieLimb Limb = EMAZombieLimb::Head;
	const bool bOnLimb = LimbFromBone(HitBone, Limb);
	const bool bHead = bOnLimb && Limb == EMAZombieLimb::Head;
	const bool bHelmeted = bHead && HasHelmetOn();

	float Multiplier = 1.f;
	if (bHelmeted)
	{
		Multiplier = HelmetDamageScale; // no headshot bonus through a helmet
	}
	else if (bHead)
	{
		Multiplier = Data ? Data->HeadshotMultiplier : 3.f;
	}
	const float Dealt = Damage * Multiplier;

	const float Before = Attributes->GetHealth();
	AbilitySystem->ApplyModToAttribute(UMAZombieAttributeSet::GetHealthAttribute(), EGameplayModOp::Additive, -Dealt);
	const float Taken = Before - Attributes->GetHealth();

	if (bHelmeted && Damage >= HelmetDetachDamage)
	{
		DetachHelmet(ImpulseVector);
	}

	if (bOnLimb && !IsLimbSevered(Limb))
	{
		const int32 Index = static_cast<int32>(Limb);
		LimbDamage[Index] += Dealt;
		const float Threshold = Data ? Data->GetLimbThreshold(Limb) : 50.f;
		if (LimbDamage[Index] >= Threshold)
		{
			SeverLimb(Limb, ImpulseVector); // a head kills it from here
		}
	}

	if (IsDead())
	{
		if (!(Ragdoll && Ragdoll->IsRagdolling()))
		{
			Die(HitBone, ImpulseVector); // the health ran out
		}
		return Taken;
	}

	const float Poise = Data ? Data->PoiseStaggerThreshold : 30.f;
	if (HitReaction && Damage >= Poise)
	{
		HitReaction->ReactToHit(HitBone, ImpulseVector);
	}
	return Taken;
}

void AMAZombieCharacter::Die(FName HitBone, FVector ImpulseVector)
{
	if (!HasAuthority() || (Ragdoll && Ragdoll->IsRagdolling()))
	{
		return;
	}
	if (AbilitySystem && Attributes && Attributes->GetHealth() > 0.f)
	{
		AbilitySystem->SetNumericAttributeBase(UMAZombieAttributeSet::GetHealthAttribute(), 0.f);
	}
	if (Footsteps)
	{
		Footsteps->SetFootstepsEnabled(false);
	}
	if (HitReaction)
	{
		HitReaction->CancelReaction();
	}
	if (Ragdoll)
	{
		Ragdoll->StartRagdoll(HitBone, ImpulseVector); // the capsule off, the body limp on every machine; freezes into a free corpse
	}
	OnDied.Broadcast(this);
}
