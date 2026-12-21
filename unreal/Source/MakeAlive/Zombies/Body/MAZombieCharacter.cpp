#include "Zombies/Body/MAZombieCharacter.h"

#include "AbilitySystemComponent.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Data/MADataRegistry.h"
#include "Engine/AssetManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/RootMotionSource.h" // P321 HR: the stagger push
#include "GameplayEffect.h"
#include "GameplayEffectTypes.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Zombies/Body/MAZombieAttributeSet.h"
#include "Zombies/Body/MAZombieDamageComponent.h"
#include "Zombies/Body/MAZombieDismemberComponent.h" // P047 W2
#include "Zombies/AI/MAZombieAIController.h"
#include "Zombies/Attacks/MAZombieCombatComponent.h"
#include "Zombies/Attacks/MAZombieSpecialAbilities.h" // W004 (P061)
#include "Net/UnrealNetwork.h"
#include "Physics/MAFootstepComponent.h"
#include "Physics/MAPhysicalHitReactionComponent.h"
#include "Physics/MAPhysicsTypes.h"
#include "Physics/MARagdollComponent.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "TimerManager.h"
#include "Zombies/Body/MAZombiePoolSubsystem.h"
#include "Zombies/Body/MAZombieHitRewindSubsystem.h"
#include "Zombies/Body/MASeveredLimbActor.h"
#include "UObject/UObjectGlobals.h"
#include "UObject/UnrealType.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAZombie, Log, All);

namespace
{
	constexpr float KStandMaxStepCm = 40.f;
	constexpr int32 KLimbCount = 5;
	constexpr uint8 KAllLimbBits = 0x1F;
	constexpr uint8 KAllArmorBits = 0x03; // helmet and vest

	/** The pool's variant of a seed (its index wrapped like the pool's own lookups). */
	const FMAZombieVariant& VariantOf(const UMAZombiePoolSubsystem* Pool, int32 Seed)
	{
		const int32 Count = Pool->GetVariantCount();
		return Pool->GetVariant(Count > 0 ? ((Seed % Count) + Count) % Count : INDEX_NONE);
	}

	/** The colour of the sleeve and the trouser leg by what the zombie did in life: the neutral palette (blacks, greys, off-whites, browns, khakis). */
	FLinearColor FabricColorFor(EMAZombieOccupation Occupation, int32 Seed)
	{
		FLinearColor Base;
		switch (Occupation)
		{
		case EMAZombieOccupation::Office:   Base = FLinearColor(0.26f, 0.265f, 0.275f); break; // grey suit
		case EMAZombieOccupation::Work:     Base = FLinearColor(0.17f, 0.12f, 0.075f); break;  // brown overalls
		case EMAZombieOccupation::Security: Base = FLinearColor(0.035f, 0.036f, 0.04f); break; // black uniform
		case EMAZombieOccupation::Medical:  Base = FLinearColor(0.6f, 0.585f, 0.54f); break;   // off-white scrubs
		default:                            Base = FLinearColor(0.3f, 0.25f, 0.17f); break;    // khaki
		}
		FRandomStream Random(Seed * 7919 + static_cast<int32>(Occupation));
		const float Shade = 0.8f + 0.4f * Random.FRand();
		return FLinearColor(Base.R * Shade, Base.G * Shade, Base.B * Shade);
	}

	// P321 W2: the crawler's quadruped clips, after the walker's five in WalkerClips.
	constexpr int32 CrawlIdle = 5, CrawlCrawl = 6, CrawlGallop = 7, CrawlPounce = 8, CrawlGetUp = 9, CrawlDrop = 10, CrawlEnd = 11;

	/** What the crawler's clip choice remembers between ticks: the last attack it answered, whether this rise played. */
	struct FCrawlerClipState
	{
		int32 SeenAttackSerial = 0;
		bool bRisePlayed = false;
	};
	TMap<TObjectKey<AMAZombieCharacter>, FCrawlerClipState> GCrawlerClipStates;

	/** The combat component's per-attack counter (private, replicated: it moves on every client too). */
	int32 AttackSerialOf(const UMAZombieCombatComponent* Combat)
	{
		static const FIntProperty* Serial = FindFProperty<FIntProperty>(UMAZombieCombatComponent::StaticClass(), TEXT("AttackSerial"));
		return Combat && Serial ? Serial->GetPropertyValue_InContainer(Combat) : 0;
	}
}

AMAZombieCharacter::AMAZombieCharacter()
{
	// The pool enables this only for promoted actors. Medium representations run at their reduced tick rate.
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	// Twenty of them at once: a low rate, a short reach. (A zombie 80 m away is not drawn anyway.)
	SetNetUpdateFrequency(20.f);
	SetMinNetUpdateFrequency(4.f);
	SetNetCullDistanceSquared(FMath::Square(8000.f));

	// The pool's actors get an AI controller when they are spawned; W003: the P059 StateTree brain, possessed
	// automatically (the combat component binds its attack hook; parked pooled zombies soak until activated).
	AIControllerClass = AMAZombieAIController::StaticClass();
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
	// Default to off-screen culling; close combat zombies are promoted by UpdateAnimTickTier, and bullets trigger
	// EnsureFreshBonesForTrace() only when a ray actually intersects the outer bounding capsule.
	Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	Body->bEnableUpdateRateOptimizations = false;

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
	DamageComponent = CreateDefaultSubobject<UMAZombieDamageComponent>(TEXT("DamageComponent"));
	CreateDefaultSubobject<UMAZombieDismemberComponent>(TEXT("Dismember")); // P047 W2: mid-limb cuts, stumps, pieces, blood (Zombie.md)
	Combat = CreateDefaultSubobject<UMAZombieCombatComponent>(TEXT("Combat"));
	SpecialAbilities = CreateDefaultSubobject<UMAZombieSpecialAbilities>(TEXT("SpecialAbilities")); // W004 (P061): arms itself only for Screamer/HeavyBloated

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
	DOREPLIFETIME(AMAZombieCharacter, SeverImpulse);
	DOREPLIFETIME(AMAZombieCharacter, bInPool);
	DOREPLIFETIME(AMAZombieCharacter, bChasing);
	DOREPLIFETIME(AMAZombieCharacter, bGettingUp);
	DOREPLIFETIME(AMAZombieCharacter, bSeatedRise);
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

	// P321 HR (Zombie.md, "Hit Reactions & Crawler"): the crawler's drop cue and the dismember component's events, on every machine.
	OnBecameCrawler.AddUniqueDynamic(this, &AMAZombieCharacter::HandleBecameCrawler);
	if (UMAZombieDismemberComponent* Dismember = UMAZombieDismemberComponent::Get(this))
	{
		Dismember->OnLimbSevered.AddUniqueDynamic(this, &AMAZombieCharacter::HandleDismemberLimb);
		Dismember->OnHeadDestroyed.AddUniqueDynamic(this, &AMAZombieCharacter::HandleHeadDestroyed);
	}

	// Whatever was replicated before the first frame (or the defaults, for a zombie that nobody activated).
	PreloadStumpMeshes();
	ApplyIdentity();
	ApplySeveredLimbs(/*bQuiet=*/true);
	ApplyArmor();

	if (HasAuthority() && !bInPool)
	{
		if (UMAZombieHitRewindSubsystem* Rewind = UMAZombieHitRewindSubsystem::Get(GetWorld()))
		{
			Rewind->RegisterZombie(this);
		}
	}
}

void AMAZombieCharacter::EndPlay(const EEndPlayReason::Type Reason)
{
	GCrawlerClipStates.Remove(TObjectKey<AMAZombieCharacter>(this));
	ClearHelmetTimer();
	UnbindSeverReady();
	if (StumpLoadHandle.IsValid())
	{
		StumpLoadHandle->ReleaseHandle();
		StumpLoadHandle.Reset();
	}
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(LegFallTimer);
		World->GetTimerManager().ClearTimer(KnockdownTimer);
		World->GetTimerManager().ClearTimer(GetUpTimer);
		World->GetTimerManager().ClearTimer(HitSlowTimer);
		if (UMAZombieHitRewindSubsystem* Rewind = UMAZombieHitRewindSubsystem::Get(World))
		{
			Rewind->UnregisterZombie(this);
		}
	}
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

	PreviousWalkerLocation = GetActorLocation();
	WalkerSpeed = 0.f;
	WalkerClip = INDEX_NONE;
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
	if (UMAZombieHitRewindSubsystem* Rewind = UMAZombieHitRewindSubsystem::Get(GetWorld()))
	{
		Rewind->RegisterZombie(this);
	}
	SetNetDormancy(DORM_Awake);
	FlushNetDormancy();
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
	if (UMAZombieHitRewindSubsystem* Rewind = UMAZombieHitRewindSubsystem::Get(GetWorld()))
	{
		Rewind->UnregisterZombie(this);
	}
	ForceNetUpdate();
	SetNetDormancy(DORM_DormantAll);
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
	bHelmetHandledByDamage = false;
	if (DamageComponent)
	{
		DamageComponent->ResetForPool();
	}
	if (Combat)
	{
		Combat->ResetForPool(); // releases any survivor this zombie was grappling before it is parked/reused
	}
	if (SpecialAbilities)
	{
		SpecialAbilities->ResetForPool(); // W004 (P061): inhale let go, bile clouds cleared, bloated mass restored
	}

	ClearKnockdownState();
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

	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(LegFallTimer);
	}
	bFallStun = false;
	UnbindSeverReady();
	// P321 HR: no push, no slow and no pending drop carried into the next life.
	StopStagger();
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(HitSlowTimer);
	}
	HitSlowScale = 1.f;
	bPendingCrawlerDrop = false;

	SeveredLimbsMask = 0;
	SeverImpulse = FMAQuantizedImpulse();
	ArmorMask = 0;
	AppliedArmorMask = 0; // the helmet was parked above: nothing to take off
	bChasing = false;
	bActivated = false;

	ApplySeveredLimbs(/*bQuiet=*/true); // every bone visible again
	ClearWoundSpheres();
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
	// The knockdown ragdoll is a living zombie on the floor: it can be shot, severed and killed.
	return (Ragdoll && Ragdoll->IsRagdolling() && !bKnockdownRagdoll) || (Attributes && Attributes->GetHealth() <= 0.f);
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

	ApplyArmorPhysicalMaterials();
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
	const float Base = Archetype == EMAZombieClass::Shambler
		? (bChasing ? FMath::Min(Chase, 95.f) : FMath::Min(Walk, 65.f))
		: (bChasing ? Chase : Walk);
	if (bFallStun || bKnockdownRagdoll || bGettingUp)
	{
		return 0.f; // on the floor (a leg gone, or a blast): it cannot move until it has fallen and starts to crawl, or has got up
	}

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
	return Base * Scale * HitSlowScale; // P321 HR: the slow after an arm, torso or leg hit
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

uint8 AMAZombieCharacter::ComputeBakedMask(const USkeletalMesh* Asset) const
{
	// Only a Mutable mesh (built in the transient package) has a limb cut out of it; a placeholder's cut is the bone alone.
	if (!Asset || Asset->GetPackage() != GetTransientPackage())
	{
		return 0;
	}
	const UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(GetWorld());
	if (!Pool || !Pool->IsMeshPoolReady())
	{
		return 0;
	}
	uint8 Baked = 0;
	const bool bSwapped = Asset == SwappedCutMesh.Get();
	if (Asset == Pool->GetVariantMesh(VariantSeed) || bSwapped)
	{
		const FMAZombieVariant& Variant = VariantOf(Pool, VariantSeed);
		if (Variant.bPreSevered)
		{
			Baked |= FMAZombieSpawnSpec::LimbBit(Variant.SeveredLimb);
		}
	}
	if (bSwapped && CutMeshLimb >= 0)
	{
		Baked |= FMAZombieSpawnSpec::LimbBit(static_cast<EMAZombieLimb>(CutMeshLimb));
	}
	return Baked;
}

bool AMAZombieCharacter::UpdateCutMesh()
{
	USkeletalMeshComponent* Body = GetMesh();
	USkeletalMesh* Current = Body ? Body->GetSkeletalMeshAsset() : nullptr;
	UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(GetWorld());
	if (!Current || !Pool || !Pool->IsMeshPoolReady())
	{
		return false;
	}
	USkeletalMesh* Base = Pool->GetVariantMesh(VariantSeed);
	if (!Base)
	{
		return false;
	}
	if (Current == Base)
	{
		CutMeshLimb = -1;
		SwappedCutMesh.Reset();
	}
	else if (Current != SwappedCutMesh.Get())
	{
		return false; // not a body the pool gave this zombie (a test pawn, a mesh somebody else set): leave it
	}
	if (Ragdoll && Ragdoll->IsRagdolling())
	{
		return false; // a corpse in its ragdoll keeps its body: the bone is hidden instead
	}

	// The limbs the variant's own mesh is already without do not count; the first of the others gets its cut mesh.
	const FMAZombieVariant& Variant = VariantOf(Pool, VariantSeed);
	const uint8 PreBit = Variant.bPreSevered ? FMAZombieSpawnSpec::LimbBit(Variant.SeveredLimb) : 0;
	const uint8 Extra = static_cast<uint8>(SeveredLimbsMask & ~PreBit & KAllLimbBits);

	USkeletalMesh* Want = Base;
	int32 WantLimb = -1;
	bool bPending = false;
	if (Extra != 0)
	{
		int32 Pick = -1;
		if (CutMeshLimb >= 0 && (Extra & FMAZombieSpawnSpec::LimbBit(static_cast<EMAZombieLimb>(CutMeshLimb))) != 0)
		{
			Pick = CutMeshLimb; // the mesh it already wears
		}
		else
		{
			for (int32 I = 0; I < KLimbCount && Pick < 0; ++I)
			{
				Pick = (Extra & FMAZombieSpawnSpec::LimbBit(static_cast<EMAZombieLimb>(I))) != 0 ? I : -1;
			}
		}
		USkeletalMesh* Cut = Pool->GetSeveredVariantMesh(VariantSeed, static_cast<EMAZombieLimb>(Pick));
		if (Cut)
		{
			Want = Cut;
			WantLimb = Pick;
		}
		else
		{
			bPending = true; // being built on Mutable's threads: the bone hides the limb until then
			Want = Current;
			WantLimb = CutMeshLimb;
		}
	}
	if (bPending)
	{
		if (!SeverReadyHandle.IsValid())
		{
			SeverReadyHandle = Pool->OnSeverMeshReady.AddUObject(this, &AMAZombieCharacter::OnSeverMeshReady);
		}
	}
	else
	{
		UnbindSeverReady();
	}

	if (Want == Current)
	{
		return false;
	}
	if (HitReaction)
	{
		HitReaction->CancelReaction(); // its physics bodies belong to the mesh that is going
	}
	Body->SetSkeletalMesh(Want);
	CutMeshLimb = Want == Base ? -1 : WantLimb;
	if (Want == Base)
	{
		SwappedCutMesh.Reset();
	}
	else
	{
		SwappedCutMesh = Want;
	}
	ApplyBodyLook(); // the gaunt morph and the physics asset, on the new mesh
	return true;
}

void AMAZombieCharacter::OnSeverMeshReady(int32 /*VariantIndex*/, EMAZombieLimb /*Limb*/)
{
	ApplySeveredLimbs(/*bQuiet=*/true); // the event fired when the limb came off: only the body changes now
}

void AMAZombieCharacter::UnbindSeverReady()
{
	if (SeverReadyHandle.IsValid())
	{
		if (UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(GetWorld()))
		{
			Pool->OnSeverMeshReady.Remove(SeverReadyHandle);
		}
		SeverReadyHandle.Reset();
	}
}

void AMAZombieCharacter::PreloadStumpMeshes()
{
	if (GetNetMode() == NM_DedicatedServer || StumpLoadHandle.IsValid())
	{
		return;
	}
	TArray<FSoftObjectPath> Paths;
	auto Gather = [&Paths](const TMap<EMAZombieLimb, TSoftObjectPtr<UStaticMesh>>& Map, TMap<EMAZombieLimb, TObjectPtr<UStaticMesh>>& Cache)
	{
		for (const TPair<EMAZombieLimb, TSoftObjectPtr<UStaticMesh>>& Pair : Map)
		{
			if (Pair.Value.IsNull())
			{
				continue;
			}
			if (UStaticMesh* AlreadyLoaded = Pair.Value.Get())
			{
				Cache.Add(Pair.Key, AlreadyLoaded);
			}
			else
			{
				Paths.Add(Pair.Value.ToSoftObjectPath());
			}
		}
	};
	Gather(StumpMeshesFemale, LoadedStumpsFemale);
	Gather(StumpMeshesMale, LoadedStumpsMale);
	if (Paths.Num() == 0)
	{
		return;
	}
	TWeakObjectPtr<AMAZombieCharacter> WeakThis(this);
	StumpLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
		Paths,
		FStreamableDelegate::CreateWeakLambda(this, [WeakThis]()
		{
			AMAZombieCharacter* Self = WeakThis.Get();
			if (!Self)
			{
				return;
			}
			for (const TPair<EMAZombieLimb, TSoftObjectPtr<UStaticMesh>>& Pair : Self->StumpMeshesFemale)
			{
				if (UStaticMesh* Mesh = Pair.Value.Get())
				{
					Self->LoadedStumpsFemale.Add(Pair.Key, Mesh);
				}
			}
			for (const TPair<EMAZombieLimb, TSoftObjectPtr<UStaticMesh>>& Pair : Self->StumpMeshesMale)
			{
				if (UStaticMesh* Mesh = Pair.Value.Get())
				{
					Self->LoadedStumpsMale.Add(Pair.Key, Mesh);
				}
			}
		}));
}

void AMAZombieCharacter::ApplyModularLimbSections(uint8 SeveredMask)
{
	USkeletalMeshComponent* Body = GetMesh();
	if (!Body || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	if (ModularLimbMaterialSections.IsEmpty() && ModularStumpMaterialSections.IsEmpty())
	{
		return;
	}
	// Toggle authored body/stump material sections directly on the skeletal mesh (zero rebuilds, unlimited combos, works mid-ragdoll).
	const int32 NumLODs = Body->GetNumLODs();
	for (int32 I = 0; I < KLimbCount; ++I)
	{
		const EMAZombieLimb Limb = static_cast<EMAZombieLimb>(I);
		const bool bSevered = (SeveredMask & FMAZombieSpawnSpec::LimbBit(Limb)) != 0;
		if (const int32* BodyMatIdx = ModularLimbMaterialSections.Find(Limb))
		{
			for (int32 LOD = 0; LOD < NumLODs; ++LOD)
			{
				Body->ShowMaterialSection(*BodyMatIdx, *BodyMatIdx, !bSevered, LOD);
			}
		}
		if (const int32* StumpMatIdx = ModularStumpMaterialSections.Find(Limb))
		{
			for (int32 LOD = 0; LOD < NumLODs; ++LOD)
			{
				Body->ShowMaterialSection(*StumpMatIdx, *StumpMatIdx, bSevered, LOD);
			}
		}
	}
}

void AMAZombieCharacter::AddWoundSphere(const FVector& WorldLocation, float RadiusCm)
{
	USkeletalMeshComponent* Body = GetMesh();
	if (!Body || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	if (WoundSpheres.Num() < MaxWoundSpheres)
	{
		WoundSpheres.SetNum(MaxWoundSpheres);
		for (FLinearColor& S : WoundSpheres)
		{
			S = FLinearColor(0.f, 0.f, 0.f, 0.f);
		}
	}
	// Store in skeletal mesh component space so the material shader carves wounds right on the deforming surface.
	const FVector LocalPos = Body->GetComponentTransform().InverseTransformPosition(WorldLocation);
	WoundSpheres[NextWoundSlot] = FLinearColor(LocalPos.X, LocalPos.Y, LocalPos.Z, FMath::Max(1.f, RadiusCm));
	NextWoundSlot = (NextWoundSlot + 1) % MaxWoundSpheres;
	UpdateWoundMaterialParameters();
}

void AMAZombieCharacter::ClearWoundSpheres()
{
	NextWoundSlot = 0;
	if (WoundSpheres.IsEmpty() && WoundMaterials.IsEmpty())
	{
		return;
	}
	for (FLinearColor& S : WoundSpheres)
	{
		S = FLinearColor(0.f, 0.f, 0.f, 0.f);
	}
	UpdateWoundMaterialParameters();
}

void AMAZombieCharacter::UpdateWoundMaterialParameters()
{
	USkeletalMeshComponent* Body = GetMesh();
	if (!Body || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const int32 NumMats = Body->GetNumMaterials();
	if (WoundMaterials.Num() != NumMats)
	{
		WoundMaterials.Reset();
		WoundMaterials.Reserve(NumMats);
		for (int32 I = 0; I < NumMats; ++I)
		{
			WoundMaterials.Add(Body->CreateDynamicMaterialInstance(I));
		}
	}
	static const FName WoundNames[MaxWoundSpheres] = {
		TEXT("Wound0"),
		TEXT("Wound1"),
		TEXT("Wound2"),
		TEXT("Wound3"),
	};
	int32 ActiveCount = 0;
	for (int32 I = 0; I < WoundSpheres.Num() && I < MaxWoundSpheres; ++I)
	{
		if (WoundSpheres[I].A > 0.f)
		{
			++ActiveCount;
		}
	}
	for (UMaterialInstanceDynamic* Mid : WoundMaterials)
	{
		if (!Mid)
		{
			continue;
		}
		Mid->SetScalarParameterValue(TEXT("WoundCount"), static_cast<float>(ActiveCount));
		for (int32 I = 0; I < MaxWoundSpheres; ++I)
		{
			const FLinearColor Val = WoundSpheres.IsValidIndex(I) ? WoundSpheres[I] : FLinearColor(0.f, 0.f, 0.f, 0.f);
			Mid->SetVectorParameterValue(WoundNames[I], Val);
		}
	}
}

void AMAZombieCharacter::ApplyStumps(uint8 HiddenBits)
{
	USkeletalMeshComponent* Body = GetMesh();
	if (!Body || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	bool bMale = false;
	if (const UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(GetWorld()))
	{
		bMale = VariantOf(Pool, VariantSeed).bMale;
	}
	const TMap<EMAZombieLimb, TSoftObjectPtr<UStaticMesh>>& Stumps = bMale ? StumpMeshesMale : StumpMeshesFemale;
	const TMap<EMAZombieLimb, TObjectPtr<UStaticMesh>>& Preloaded = bMale ? LoadedStumpsMale : LoadedStumpsFemale;

	for (int32 I = 0; I < KLimbCount; ++I)
	{
		const EMAZombieLimb Limb = static_cast<EMAZombieLimb>(I);
		const FName Bone = LimbRootBone(Limb);
		UStaticMesh* Shape = nullptr;
		if ((HiddenBits & FMAZombieSpawnSpec::LimbBit(Limb)) != 0 && Body->GetBoneIndex(Bone) != INDEX_NONE)
		{
			if (const TObjectPtr<UStaticMesh>* Cached = Preloaded.Find(Limb))
			{
				Shape = Cached->Get();
			}
			else if (const TSoftObjectPtr<UStaticMesh>* Found = Stumps.Find(Limb))
			{
				Shape = Found->Get();
			}
		}

		TObjectPtr<UStaticMeshComponent>* Existing = StumpComponents.Find(Limb);
		if (!Shape)
		{
			if (Existing && *Existing)
			{
				(*Existing)->SetVisibility(false);
			}
			continue;
		}
		UStaticMeshComponent* Stump = Existing ? Existing->Get() : nullptr;
		if (!Stump)
		{
			Stump = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
			Stump->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Stump->SetGenerateOverlapEvents(false);
			Stump->SetCanEverAffectNavigation(false);
			Stump->PrimaryComponentTick.bCanEverTick = false;
			Stump->SetupAttachment(Body, Bone);
			Stump->RegisterComponent();
			StumpComponents.Add(Limb, Stump);
		}
		if (Stump->GetStaticMesh() != Shape)
		{
			Stump->SetStaticMesh(Shape);
		}
		Stump->AttachToComponent(Body, FAttachmentTransformRules::SnapToTargetNotIncludingScale, Bone);
		Stump->SetRelativeTransform(StumpRelativeTransform);
		Stump->SetVisibility(true);
	}
}

void AMAZombieCharacter::SpawnFlyingLimb(EMAZombieLimb Limb, FName Bone)
{
	USkeletalMeshComponent* Body = GetMesh();
	if (!bSpawnSeveredLimbActors || !Body || bInPool || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const int32 BoneIndex = Body->GetBoneIndex(Bone);
	if (BoneIndex == INDEX_NONE)
	{
		return;
	}

	// Where it comes off, and which way it points: shoulder to hand, hip to foot, neck up the head.
	const FVector Cut = Body->GetBoneLocation(Bone, EBoneSpaces::WorldSpace);
	FName FarBone = NAME_None;
	switch (Limb)
	{
	case EMAZombieLimb::LeftArm:  FarBone = FName(TEXT("hand_l")); break;
	case EMAZombieLimb::RightArm: FarBone = FName(TEXT("hand_r")); break;
	case EMAZombieLimb::LeftLeg:  FarBone = FName(TEXT("foot_l")); break;
	case EMAZombieLimb::RightLeg: FarBone = FName(TEXT("foot_r")); break;
	default: break;
	}

	FMASeveredLimbLaunch Launch;
	Launch.Limb = Limb;
	Launch.CutLocation = Cut;
	Launch.Axis = GetActorUpVector();
	if (!FarBone.IsNone() && Body->GetBoneIndex(FarBone) != INDEX_NONE)
	{
		const FVector Far = Body->GetBoneLocation(FarBone, EBoneSpaces::WorldSpace);
		if (!(Far - Cut).IsNearlyZero())
		{
			Launch.Axis = (Far - Cut).GetSafeNormal();
			Launch.LengthCm = (Far - Cut).Size();
		}
	}
	else if (Limb == EMAZombieLimb::Head)
	{
		const FName Parent = Body->GetParentBone(Bone);
		if (!Parent.IsNone())
		{
			const FVector Up = Cut - Body->GetBoneLocation(Parent, EBoneSpaces::WorldSpace);
			if (!Up.IsNearlyZero())
			{
				Launch.Axis = Up.GetSafeNormal();
			}
		}
	}
	const FVector Away = FVector(Cut.X - GetActorLocation().X, Cut.Y - GetActorLocation().Y, 0.f);
	Launch.OutwardDirection = Away.IsNearlyZero() ? GetActorForwardVector() : Away.GetSafeNormal();
	Launch.InheritedVelocity = GetVelocity();
	if (!SeverImpulse.IsZero())
	{
		Launch.Impulse = SeverImpulse.GetImpulse();
	}
	const int32 LimbIndex = static_cast<int32>(Limb);
	if (FlyingLimbRadiiCm.IsValidIndex(LimbIndex))
	{
		Launch.RadiusCm = FlyingLimbRadiiCm[LimbIndex];
	}

	EMAZombieOccupation Job = static_cast<EMAZombieOccupation>(FMath::Min<int32>(Occupation, 4));
	if (const UMAZombiePoolSubsystem* Pool = UMAZombiePoolSubsystem::Get(GetWorld()))
	{
		const FMAZombieVariant& Variant = VariantOf(Pool, VariantSeed);
		Launch.bMale = Variant.bMale;
	}
	Launch.FabricTint = FabricColorFor(Job, VariantSeed);

	AMASeveredLimbActor::SpawnLimb(GetWorld(), SeveredLimbClass, Launch);
}

void AMAZombieCharacter::RefreshAttackState()
{
	if (!HasAuthority() || !AbilitySystem || !Attributes)
	{
		return;
	}
	// A claw swipe needs an arm: none left, none of it. (Which arm swings is CanClaw's answer for the brain and the animation.)
	const UMAZombieArchetypeData* Data = GetArchetypeData();
	const float Claw = CanOnlyLungeBite() ? 0.f : (Data ? Data->ClawDamage : 10.f);
	AbilitySystem->SetNumericAttributeBase(UMAZombieAttributeSet::GetClawDamageAttribute(), Claw);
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
	AppliedSeveredMask = SeveredLimbsMask;
	const bool bWasCrawler = bIsCrawler;

	// P047 W2 (Zombie.md, "Dismemberment & Gore"): the dismember component cuts mid-limb, throws the piece and caps both ends;
	// when it draws the mask, the whole-limb hide, the stump meshes and the flying cylinder below stand aside.
	UMAZombieDismemberComponent* Dismember = UMAZombieDismemberComponent::Get(this);
	const bool bDismember = Dismember && Dismember->ApplySevered(SeveredLimbsMask, Added, bQuiet,
		SeverImpulse.IsZero() ? FVector::ZeroVector : SeverImpulse.GetImpulse());

	// What came off just now: the flying piece and the event, while the pose still has the limb where it was.
	for (int32 I = 0; I < KLimbCount && !bQuiet; ++I)
	{
		const EMAZombieLimb Limb = static_cast<EMAZombieLimb>(I);
		if ((Added & FMAZombieSpawnSpec::LimbBit(Limb)) != 0)
		{
			const FName Bone = LimbRootBone(Limb);
			if (!bDismember)
			{
				SpawnFlyingLimb(Limb, Bone);
			}
			OnLimbSevered.Broadcast(Limb, Bone);
		}
	}

	// Modular skeletal material sections (zero mesh rebuilds, unlimited multi-limb combos, works mid-ragdoll).
	const bool bUseModularSections = !ModularLimbMaterialSections.IsEmpty() || !ModularStumpMaterialSections.IsEmpty();
	if (bUseModularSections)
	{
		ApplyModularLimbSections(SeveredLimbsMask);
	}

	// The body the mask asks for: the pool's cut mesh (the limb and its sleeve or trouser leg gone in one piece, the stump cap on).
	if (!bUseModularSections && !bDismember && UpdateCutMesh())
	{
		Asset = Body->GetSkeletalMeshAsset();
		HiddenOnMesh = Asset;
	}

	// The limbs no cut mesh has taken: their bones are hidden (the body stays in the physics asset, PBO_None: the ragdoll of a
	// limbless corpse is still one piece) and, when set, a stump cap covers the end. A cut mesh keeps its limb's bone: it carries
	// the stump's own vertices.
	const uint8 HideBits = (bUseModularSections || bDismember) ? 0 : static_cast<uint8>(SeveredLimbsMask & ~ComputeBakedMask(Asset));
	for (int32 I = 0; I < KLimbCount; ++I)
	{
		const EMAZombieLimb Limb = static_cast<EMAZombieLimb>(I);
		const FName Bone = LimbRootBone(Limb);
		if (Body->GetBoneIndex(Bone) == INDEX_NONE)
		{
			continue;
		}
		const bool bWantHidden = (HideBits & FMAZombieSpawnSpec::LimbBit(Limb)) != 0;
		const bool bBoneHidden = Body->IsBoneHiddenByName(Bone);
		if (bWantHidden && !bBoneHidden)
		{
			Body->HideBoneByName(Bone, PBO_None);
		}
		else if (!bWantHidden && bBoneHidden)
		{
			Body->UnHideBoneByName(Bone);
		}
	}
	ApplyStumps(HideBits);

	ApplyPosture(/*bMoveActor=*/true); // a lost leg makes it a crawler
	RefreshMoveSpeed();
	RefreshAttackState();

	const uint8 LegBits = FMAZombieSpawnSpec::LimbBit(EMAZombieLimb::LeftLeg) | FMAZombieSpawnSpec::LimbBit(EMAZombieLimb::RightLeg);
	if (!bQuiet && !bWasCrawler && bIsCrawler && (Added & LegBits) != 0)
	{
		OnBecameCrawler.Broadcast();
	}
}

void AMAZombieCharacter::BeginLegFall(FName Bone, const FVector& Impulse)
{
	if (!HasAuthority() || IsDead())
	{
		return;
	}
	bFallStun = true;
	if (UCharacterMovementComponent* Movement = GetCharacterMovement())
	{
		Movement->StopMovementImmediately();
	}
	RefreshMoveSpeed(); // 0 while it falls
	if (HitReaction && !bKnockdownRagdoll) // already on the floor in its knockdown ragdoll: nothing more to knock down
	{
		// It goes down: the hit's own shove, or backwards when nothing pushed it.
		const FVector Shove = Impulse.IsNearlyZero() ? GetActorForwardVector() * -900.f : Impulse * LegSeverKnockdownScale;
		HitReaction->ReactToHit(Bone, Shove);
	}
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().SetTimer(LegFallTimer, this, &AMAZombieCharacter::EndLegFall, FMath::Max(0.05f, LegSeverFallSeconds), false);
	}
}

void AMAZombieCharacter::EndLegFall()
{
	bFallStun = false;
	RefreshMoveSpeed(); // the crawl's speed
}

bool AMAZombieCharacter::KnockDown(FName HitBone, FVector ImpulseVector)
{
	return KnockDownFor(HitBone, ImpulseVector, KnockdownSeconds);
}

bool AMAZombieCharacter::KnockDownFor(FName HitBone, FVector ImpulseVector, float Seconds)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || !Ragdoll || Seconds <= 0.f || IsDead() || bIsCrawler || IsKnockedDown() || bGettingUp)
	{
		return false;
	}
	if (World->GetTimeSeconds() - LastGetUpTime < KnockdownCooldownSeconds)
	{
		return false;
	}

	bKnockdownRagdoll = true; // before the ragdoll starts: IsDead() must stay false while it runs
	KnockdownDirection = ImpulseVector.GetSafeNormal2D();
	if (HitReaction)
	{
		HitReaction->CancelReaction();
	}
	if (Footsteps)
	{
		Footsteps->SetFootstepsEnabled(false);
	}
	StopStagger(); // the ragdoll takes over from the push
	RefreshMoveSpeed(); // 0 while it lies there
	Ragdoll->StartRagdoll(HitBone, ImpulseVector);
	if (!Ragdoll->IsRagdolling())
	{
		// The component refused (a ragdoll already active): nothing to rise from.
		bKnockdownRagdoll = false;
		RefreshMoveSpeed();
		return false;
	}
	World->GetTimerManager().SetTimer(KnockdownTimer, this, &AMAZombieCharacter::GetUpFromKnockdown, Seconds, false);
	OnKnockedDown.Broadcast();
	return true;
}

// ---- P321 HR (Zombie.md, "Hit Reactions & Crawler"): what each zone does to a zombie the hit left alive -------------------

void AMAZombieCharacter::ReactToZoneHit(EMAZombieHitZone Zone, FName Bone, const FVector& Impulse, float RawDamage, float Taken, bool bDeflected, EMAZombieHitKind Kind)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || bInPool || IsDead() || Kind == EMAZombieHitKind::Blast || RawDamage <= 0.f)
	{
		return; // a blast has its own knockdown in the damage component
	}
	const FVector Flat = Impulse.GetSafeNormal2D();
	const bool bBusy = IsKnockedDown() || bGettingUp;
	auto Flinch = [this, &Bone, &Impulse, bBusy]()
	{
		if (HitReaction && !bBusy)
		{
			HitReaction->ReactToHit(Bone, Impulse);
		}
	};

	switch (Zone)
	{
	case EMAZombieHitZone::Head:
		if (!bDeflected && Kind == EMAZombieHitKind::Bullet && bBulletHeadshotKills && !HasHelmetOn())
		{
			UE_LOG(LogMAZombie, Log, TEXT("HitReact %s: headshot (%s, raw %.1f) -> dead"), *GetName(), *Bone.ToString(), RawDamage);
			Die(Bone, Impulse);
			return;
		}
		Flinch(); // a helmet or a fist: the head snaps back, nothing more
		return;

	case EMAZombieHitZone::LegL:
	case EMAZombieHitZone::LegR:
	{
		const EMAZombieLimb Leg = Zone == EMAZombieHitZone::LegL ? EMAZombieLimb::LeftLeg : EMAZombieLimb::RightLeg;
		if (IsLimbSevered(Leg))
		{
			return; // the sever's own fall (BeginLegFall) and the crawler's drop handle it
		}
		if (bIsCrawler || bBusy)
		{
			Flinch();
			return;
		}
		const float MaxHealth = Attributes ? FMath::Max(1.f, Attributes->GetMaxHealth()) : 100.f;
		if (RawDamage >= LegKnockdownMinDamage * MaxHealth / 100.f
			&& KnockDownFor(Bone, Impulse * LegKnockdownImpulseScale, LegKnockdownSeconds))
		{
			UE_LOG(LogMAZombie, Log, TEXT("HitReact %s: leg %s raw %.1f -> knocked down %.1fs"), *GetName(), *Bone.ToString(), RawDamage, LegKnockdownSeconds);
			return;
		}
		// Too light a hit, or the knockdown's cooldown: it buckles and limps instead.
		StartStagger(Flat, FMath::Clamp(RawDamage * StaggerSpeedPerDamage * ArmStaggerScale, StaggerMinSpeed, StaggerMaxSpeed));
		ApplyHitSlow();
		Flinch();
		return;
	}

	default: // the torso and the arms
	{
		const bool bArm = Zone == EMAZombieHitZone::ArmL || Zone == EMAZombieHitZone::ArmR;
		float Speed = FMath::Clamp(RawDamage * (bDeflected ? .5f : 1.f) * StaggerSpeedPerDamage * (bArm ? ArmStaggerScale : 1.f), StaggerMinSpeed, StaggerMaxSpeed);
		if (bIsCrawler)
		{
			Speed *= .6f; // low and heavy on its hands
		}
		StartStagger(Flat, Speed);
		ApplyHitSlow();
		Flinch();
		UE_LOG(LogMAZombie, Verbose, TEXT("HitReact %s: %s raw %.1f -> stagger %.0f cm/s"), *GetName(), *Bone.ToString(), RawDamage, Speed);
		return;
	}
	}
}

bool AMAZombieCharacter::IsStaggered() const
{
	const UWorld* World = GetWorld();
	return World && StaggerEndTime > World->GetTimeSeconds();
}

FName AMAZombieCharacter::GetCurrentClipName() const
{
	const USkeletalMeshComponent* Body = GetMesh();
	UAnimSingleNodeInstance* Node = Body ? Body->GetSingleNodeInstance() : nullptr;
	const UAnimationAsset* Asset = Node ? Node->GetCurrentAsset() : nullptr;
	return Asset ? Asset->GetFName() : NAME_None;
}

void AMAZombieCharacter::StartStagger(const FVector& Direction, float Speed)
{
	UCharacterMovementComponent* Movement = GetCharacterMovement();
	UWorld* World = GetWorld();
	if (!World || !Movement || !Movement->IsComponentTickEnabled() || !Movement->IsMovingOnGround() || Direction.IsNearlyZero()
		|| Speed <= 0.f || StaggerSeconds <= 0.f || IsKnockedDown() || bGettingUp || IsDead())
	{
		return; // a crowd-tier zombie (no movement tick) or one in the air keeps its course
	}
	if (IsStaggered())
	{
		// A second round while it still reels: part of what was left of the push carries into the new one.
		Speed = FMath::Min(StaggerMaxSpeed, Speed + StaggerSpeed * StaggerCarryShare);
	}
	StopStagger();

	TSharedPtr<FRootMotionSource_ConstantForce> Push = MakeShared<FRootMotionSource_ConstantForce>();
	Push->InstanceName = TEXT("MAHitStagger");
	Push->AccumulateMode = ERootMotionAccumulateMode::Override; // the AI's own walk stops for the push
	Push->Priority = 50;
	Push->Force = Direction.GetSafeNormal2D() * Speed;
	Push->Duration = StaggerSeconds;
	Push->FinishVelocityParams.Mode = ERootMotionFinishVelocityMode::SetVelocity;
	Push->FinishVelocityParams.SetVelocity = Push->Force * StaggerCarryShare; // the inertia it stumbles on with
	StaggerRootMotionId = Movement->ApplyRootMotionSource(Push);
	StaggerSpeed = Speed;
	StaggerEndTime = World->GetTimeSeconds() + StaggerSeconds;
}

void AMAZombieCharacter::StopStagger()
{
	if (IsStaggered() && StaggerRootMotionId != 0)
	{
		if (UCharacterMovementComponent* Movement = GetCharacterMovement())
		{
			Movement->RemoveRootMotionSourceByID(StaggerRootMotionId);
		}
	}
	StaggerRootMotionId = 0;
	StaggerEndTime = -1.0;
	StaggerSpeed = 0.f;
}

void AMAZombieCharacter::ApplyHitSlow()
{
	UWorld* World = GetWorld();
	if (!World || HitSlowPercent <= 0.f || HitSlowSeconds <= 0.f)
	{
		return;
	}
	HitSlowScale = FMath::Clamp(1.f - HitSlowPercent / 100.f, 0.f, 1.f);
	World->GetTimerManager().SetTimer(HitSlowTimer, this, &AMAZombieCharacter::EndHitSlow, HitSlowSeconds, false); // a new hit restarts it
	RefreshMoveSpeed();
}

void AMAZombieCharacter::EndHitSlow()
{
	HitSlowScale = 1.f;
	if (!IsDead())
	{
		RefreshMoveSpeed();
	}
}

void AMAZombieCharacter::HandleBecameCrawler()
{
	bPendingCrawlerDrop = true; // the Tick plays the drop onto its hands, whatever clip it had a moment ago
	StopStagger();
	UE_LOG(LogMAZombie, Log, TEXT("HitReact %s: became a crawler"), *GetName());
}

void AMAZombieCharacter::HandleDismemberLimb(EMAZombieLimb Limb, FName CutBone, FVector Impulse)
{
	UE_LOG(LogMAZombie, Log, TEXT("HitReact %s: limb %d cut at %s"), *GetName(), static_cast<int32>(Limb), *CutBone.ToString());
	if (Limb == EMAZombieLimb::LeftArm || Limb == EMAZombieLimb::RightArm)
	{
		StartStagger(Impulse.GetSafeNormal2D(), StaggerMaxSpeed * .5f); // the arm's loss spins it back a step
	}
}

void AMAZombieCharacter::HandleHeadDestroyed(FVector Impulse)
{
	UE_LOG(LogMAZombie, Log, TEXT("HitReact %s: head destroyed"), *GetName());
	StopStagger();
}

void AMAZombieCharacter::GetUpFromKnockdown()
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || !bKnockdownRagdoll || !Ragdoll)
	{
		return;
	}
	if (IsDead())
	{
		ClearKnockdownState(); // killed on the floor: the death ragdoll carries on
		return;
	}

	// Where the body lies and how it lies, read while the mesh is still the ragdoll's (a dedicated server does not simulate it:
	// the capsule then rises where it fell and there is no pose to keep).
	USkeletalMeshComponent* Body = GetMesh();
	FVector Rise = GetActorLocation();
	const bool bHasBody = Body && GetNetMode() != NM_DedicatedServer && Body->GetBoneIndex(PelvisBone) != INDEX_NONE;
	if (bHasBody)
	{
		Body->SnapshotPose(GetUpSnapshot);
		Rise = Body->GetBoneLocation(PelvisBone, EBoneSpaces::WorldSpace);
		// Down to the floor under the pelvis: the capsule's centre stands one half-height above it.
		const float HalfHeight = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : StandHalfHeightCm;
		FHitResult Floor;
		FCollisionQueryParams Query(SCENE_QUERY_STAT(MAZombieGetUp), false, this);
		if (World->LineTraceSingleByChannel(Floor, Rise + FVector(0.f, 0.f, 120.f), Rise - FVector(0.f, 0.f, 400.f), ECC_Visibility, Query))
		{
			Rise.Z = Floor.ImpactPoint.Z + HalfHeight + 2.f;
		}
		else
		{
			Rise.Z = GetActorLocation().Z; // no floor found: keep the old height rather than drop into the void
		}
	}
	FRotator Facing = GetActorRotation();
	if (!KnockdownDirection.IsNearlyZero())
	{
		Facing.Yaw = (-KnockdownDirection).Rotation().Yaw; // up from the floor, looking back along the blow
	}

	Ragdoll->ResetRagdoll(); // capsule collision back, mesh on the capsule, movement walking: replicated to the clients
	bKnockdownRagdoll = false;
	ApplySeveredLimbs(/*bQuiet=*/true); // a limb cut while it lay there: the cut mesh and the crawler posture the ragdoll postponed
	TeleportTo(Rise, Facing, /*bIsATest=*/false, /*bNoCheck=*/false);

	BeginWalkerRise(false);
	LastGetUpTime = World->GetTimeSeconds();
	if (Footsteps)
	{
		Footsteps->SetFootstepsEnabled(true);
	}

	ForceNetUpdate();
	OnGotUp.Broadcast();
}

void AMAZombieCharacter::BeginWalkerRise(bool bSeated)
{
	bSeatedRise = bSeated;
	bGettingUp = true;
	RefreshMoveSpeed();
	GetCharacterMovement()->StopMovementImmediately();
	const float Duration = bSeated ? 4.1f : FMath::Max(.05f, GetUpSeconds);
	GetWorldTimerManager().SetTimer(GetUpTimer, this, &AMAZombieCharacter::FinishGetUp, Duration, false);
}

void AMAZombieCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	USkeletalMeshComponent* Body = GetMesh();
	if (bInPool || IsHidden() || !Body || IsDead())
	{
		return;
	}

	// Distance-tiered animation updates (throttled to ~4 Hz per zombie).
	if (UWorld* World = GetWorld())
	{
		const double Now = World->GetTimeSeconds();
		if (Now >= NextAnimTierCheckTime)
		{
			NextAnimTierCheckTime = Now + 0.25;
			float NearestDist = BIG_NUMBER;
			for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
			{
				if (const APlayerController* PC = It->Get())
				{
					FVector ViewLoc;
					FRotator ViewRot;
					PC->GetPlayerViewPoint(ViewLoc, ViewRot);
					NearestDist = FMath::Min(NearestDist, static_cast<float>(FVector::Dist(GetActorLocation(), ViewLoc)));
				}
			}
			if (NearestDist < BIG_NUMBER)
			{
				UpdateAnimTickTier(NearestDist);
			}
		}
	}

	if (GetNetMode() == NM_DedicatedServer || !Body->GetSkeletalMeshAsset()
		|| bKnockdownRagdoll || Body->IsSimulatingPhysics() || Body->GetSkeletalMeshAsset()->GetFName() != TEXT("SK_SlowWalker"))
	{
		return;
	}
	if (WalkerClips.IsEmpty())
	{
		for (const TCHAR* Name : { TEXT("Idle"), TEXT("Roaming"), TEXT("Chasing"), TEXT("GettingUp"), TEXT("GettingUpSit") })
		{
			const FString Path = FString::Printf(TEXT("/Game/Authored/Characters/SlowWalker/AS_%s.AS_%s"), Name, Name);
			WalkerClips.Add(LoadObject<UAnimSequence>(nullptr, *Path));
		}
		// P321 W2: the crawler's quadruped set (tools/P321_ZombieMotion_WaveTwo), indices CrawlIdle..CrawlDrop.
		for (const TCHAR* Name : { TEXT("Idle"), TEXT("Crawl"), TEXT("Gallop"), TEXT("Pounce"), TEXT("GetUp"), TEXT("Drop") })
		{
			const FString Path = FString::Printf(TEXT("/Game/Authored/Characters/SlowWalker/Crawler/AS_Crawler%s.AS_Crawler%s"), Name, Name);
			WalkerClips.Add(LoadObject<UAnimSequence>(nullptr, *Path));
		}
		PreviousWalkerLocation = GetActorLocation();
	}
	bool bQuadruped = bIsCrawler && WalkerClips.Num() >= CrawlEnd;
	for (int32 i = CrawlIdle; bQuadruped && i < CrawlEnd; ++i)
	{
		bQuadruped = WalkerClips[i] && WalkerClips[i]->GetSkeleton() == Body->GetSkeletalMeshAsset()->GetSkeleton();
	}
	if (bFallStun && !bQuadruped)
	{
		return; // a walker without the crawler's clips falls in its hit reaction
	}

	// The lower-cost crowd tier moves by transform and has no CharacterMovement velocity.
	const FVector Here = GetActorLocation();
	const float Speed = GetCharacterMovement()->IsComponentTickEnabled() ? GetVelocity().Size2D()
		: FVector::Dist2D(Here, PreviousWalkerLocation) / FMath::Max(DeltaSeconds, .001f);
	PreviousWalkerLocation = Here;
	WalkerSpeed = FMath::FInterpTo(WalkerSpeed, FMath::Min(bQuadruped ? 420.f : 240.f, Speed), DeltaSeconds, 8.f);
	if (bQuadruped)
	{
		// P321 W2: a crawler on all fours. The one-shots (pounce, rise, drop) play to their end; the loops follow the speed.
		FCrawlerClipState& State = GCrawlerClipStates.FindOrAdd(TObjectKey<AMAZombieCharacter>(this));
		const int32 Serial = AttackSerialOf(Combat);
		if (WalkerClip == INDEX_NONE)
		{
			State = FCrawlerClipState(); // a new life from the pool: no attack to answer, no rise played
			State.SeenAttackSerial = Serial;
		}
		const bool bAttacked = Serial != State.SeenAttackSerial;
		State.SeenAttackSerial = Serial;
		if (!bGettingUp)
		{
			State.bRisePlayed = false;
		}
		UAnimSingleNodeInstance* Node = Body->GetSingleNodeInstance();
		const bool bHolding = WalkerClip >= CrawlPounce && WalkerClip <= CrawlDrop && Node
			&& Node->GetCurrentAsset() == WalkerClips[WalkerClip] && Body->IsPlaying();
		const bool bWasWalking = (WalkerClip >= 0 && WalkerClip < CrawlIdle) || bPendingCrawlerDrop; // P321 HR: OnBecameCrawler
		bPendingCrawlerDrop = false;
		const int32 Next = bHolding ? WalkerClip
			: bWasWalking && !bGettingUp ? CrawlDrop // it was on its feet a moment ago (a leg lost): down onto its hands
			: bFallStun ? CrawlIdle
			: bGettingUp ? (State.bRisePlayed ? CrawlIdle : CrawlGetUp)
			: bAttacked ? CrawlPounce
			: bChasing && WalkerSpeed > (WalkerClip == CrawlGallop ? 60.f : 75.f) ? CrawlGallop
			: WalkerSpeed > (WalkerClip == CrawlCrawl || WalkerClip == CrawlGallop ? 5.f : 12.f) ? CrawlCrawl : CrawlIdle;
		UAnimSequence* Clip = WalkerClips[Next];
		const bool bLoop = Next <= CrawlGallop;
		if (WalkerClip != Next || !Node || Node->GetCurrentAsset() != Clip)
		{
			float Phase = FMath::Frac((VariantSeed + GetUniqueID() % 17) * .618034f);
			if ((WalkerClip == CrawlCrawl || WalkerClip == CrawlGallop) && Next != CrawlIdle && bLoop && Node && WalkerClips[WalkerClip])
			{
				Phase = Body->GetPosition() / WalkerClips[WalkerClip]->GetPlayLength(); // crawl <-> gallop keep their stride
			}
			Body->PlayAnimation(Clip, bLoop);
			Body->SetPosition(bLoop ? Phase * Clip->GetPlayLength() : 0.f, false);
			WalkerClip = Next;
			State.bRisePlayed |= Next == CrawlGetUp;
			UE_LOG(LogMAZombie, Log, TEXT("Crawler %s %s speed=%.1f at %s"), *GetName(), *Clip->GetName(), WalkerSpeed, *Here.ToCompactString());
		}
		// The loops' natural speeds: crawl 50 cm/s, gallop 135 cm/s (crawler_motion.py's strides).
		const float Rate = Next == CrawlCrawl ? FMath::Clamp(WalkerSpeed / 50.f, .4f, 1.8f)
			: Next == CrawlGallop ? FMath::Clamp(WalkerSpeed / 135.f, .6f, 2.4f)
			: Next == CrawlIdle ? .9f + .02f * (VariantSeed % 10)
			: Next == CrawlGetUp ? FMath::Clamp(Clip->GetPlayLength() / FMath::Max(.05f, bSeatedRise ? 4.1f : GetUpSeconds), .5f, 1.5f)
			: Next == CrawlDrop ? FMath::Clamp(Clip->GetPlayLength() / FMath::Max(.05f, LegSeverFallSeconds), .6f, 1.6f) : 1.f;
		Body->SetPlayRate(Rate);
		return;
	}
	const int32 Next = bGettingUp ? (bSeatedRise ? 4 : 3)
		: bChasing ? 2 : WalkerSpeed > (WalkerClip == 1 ? 5.f : 12.f) ? 1 : 0;
	UAnimSequence* Clip = WalkerClips[Next];
	if (!Clip || !Clip->GetSkeleton() || Clip->GetSkeleton() != Body->GetSkeletalMeshAsset()->GetSkeleton())
	{
		return;
	}
	if (WalkerClip != Next || !Body->GetSingleNodeInstance() || Body->GetSingleNodeInstance()->GetCurrentAsset() != Clip)
	{
		float Phase = FMath::Frac((VariantSeed + GetUniqueID() % 17) * .618034f);
		if (WalkerClip >= 0 && WalkerClip < 3 && WalkerClips[WalkerClip] && Body->GetSingleNodeInstance())
		{
			Phase = Body->GetPosition() / WalkerClips[WalkerClip]->GetPlayLength();
		}
		Body->PlayAnimation(Clip, Next < 3);
		Body->SetPosition(Next < 3 ? Phase * Clip->GetPlayLength() : 0.f, false);
		WalkerClip = Next;
		UE_LOG(LogMAZombie, Log, TEXT("Walker %s %s speed=%.1f at %s"), *GetName(), *Clip->GetName(), WalkerSpeed, *Here.ToCompactString());
	}
	const float Rate = Next == 1 ? FMath::Clamp(WalkerSpeed / 40.f, .55f, 1.65f)
		: Next == 2 ? FMath::Clamp(WalkerSpeed / 90.f, .64f, 1.55f)
		: Next == 0 ? .88f + .025f * (VariantSeed % 10)
		: Next == 3 ? Clip->GetPlayLength() / FMath::Max(.05f, GetUpSeconds) : 1.f;
	Body->SetPlayRate(Rate);
}

void AMAZombieCharacter::FinishGetUp()
{
	bGettingUp = false;
	RefreshMoveSpeed();
}

void AMAZombieCharacter::ClearKnockdownState()
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(KnockdownTimer);
		World->GetTimerManager().ClearTimer(GetUpTimer);
	}
	bKnockdownRagdoll = false;
	bGettingUp = false;
	LastGetUpTime = -1000.0;
}

void AMAZombieCharacter::SeverLimb(EMAZombieLimb Limb, FVector ImpulseVector)
{
	if (!HasAuthority() || IsLimbSevered(Limb))
	{
		return;
	}
	const FName Bone = LimbRootBone(Limb);
	SeverImpulse = FMAQuantizedImpulse::Make(Bone, ImpulseVector); // goes out in the same bunch as the mask: the clients throw the limb the way the server does
	SeveredLimbsMask |= FMAZombieSpawnSpec::LimbBit(Limb);
	ApplySeveredLimbs(/*bQuiet=*/false); // the authority's own copy (replication calls it on the clients)
	ForceNetUpdate();

	switch (Limb)
	{
	case EMAZombieLimb::Head:
		DetachHelmet(ImpulseVector);
		Die(Bone, ImpulseVector); // an instant, lethal collapse
		break;
	case EMAZombieLimb::LeftLeg:
	case EMAZombieLimb::RightLeg:
		BeginLegFall(Bone, ImpulseVector); // down on the floor, then a crawler for good (the posture follows the mask)
		break;
	default:
		break; // an arm: RefreshAttackState has already taken that claw (both: the lunge and the bite only)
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
		if (bHelmetHandledByDamage)
		{
			ParkHelmet(); // the damage component's clutter actor is the falling helmet
		}
		else if (!bInPool && GetNetMode() != NM_DedicatedServer && GetWorld() && WasRecentlyRendered(1.f))
		{
			LooseHelmetNow(PendingHelmetPush);
		}
		else
		{
			ParkHelmet();
		}
	}
	PendingHelmetPush = FVector::ZeroVector;
	bHelmetHandledByDamage = false;
	ApplyArmorPhysicalMaterials();
}

void AMAZombieCharacter::ApplyArmorPhysicalMaterials()
{
	USkeletalMeshComponent* Body = GetMesh();
	if (!Body || !Body->IsPhysicsStateCreated())
	{
		return;
	}

	const bool bHelmeted = HasHelmetOn();
	const bool bVested = (ArmorMask & static_cast<uint8>(EMAZombieArmorSlot::Vest)) != 0;

	if ((bHelmeted || bVested) && !CachedArmorPhysMat && !bArmorPhysMatLoadTried)
	{
		bArmorPhysMatLoadTried = true;
		if (!ArmorPhysicalMaterial.IsNull())
		{
			CachedArmorPhysMat = ArmorPhysicalMaterial.LoadSynchronous();
		}
		else
		{
			CachedArmorPhysMat = LoadObject<UPhysicalMaterial>(nullptr, TEXT("/Game/Authored/Physics/PM_Metal.PM_Metal"));
		}
	}

	// Head body gets PM_Metal override while helmeted (falls back to PM_HeadBone when cleared).
	if (FBodyInstance* HeadBody = Body->GetBodyInstance(FName(TEXT("head")), /*bGetWelded=*/false))
	{
		HeadBody->SetPhysMaterialOverride(bHelmeted ? CachedArmorPhysMat.Get() : nullptr);
	}
	// Chest body gets PM_Metal override while vested (falls back to PM_Flesh when cleared).
	if (FBodyInstance* ChestBody = Body->GetBodyInstance(FName(TEXT("spine_04")), /*bGetWelded=*/false))
	{
		ChestBody->SetPhysMaterialOverride(bVested ? CachedArmorPhysMat.Get() : nullptr);
	}
}

void AMAZombieCharacter::UpdateAnimTickTier(float NearestViewerDistanceCm)
{
	USkeletalMeshComponent* Body = GetMesh();
	if (!Body)
	{
		return;
	}

	if (NearestViewerDistanceCm <= CloseAnimTierDistanceCm)
	{
		// Close combat: always keep bones fresh and disable URO so hitboxes match visuals 1:1.
		Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		Body->bEnableUpdateRateOptimizations = false;
	}
	else if (NearestViewerDistanceCm <= MediumAnimTierDistanceCm)
	{
		Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
		Body->bEnableUpdateRateOptimizations = false;
	}
	else
	{
		Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
		Body->bEnableUpdateRateOptimizations = true;
	}
}

void AMAZombieCharacter::EnsureFreshBonesForTrace()
{
	USkeletalMeshComponent* Body = GetMesh();
	if (!Body || !Body->GetSkeletalMeshAsset() || Body->IsSimulatingPhysics())
	{
		return;
	}
	if (Ragdoll && Ragdoll->IsRagdolling())
	{
		return; // P321 HR: a frozen corpse is not simulating, but its pose is the ragdoll's: never pose it back to the clip
	}
	if (LastBoneRefreshFrame == GFrameCounter)
	{
		return;
	}
	LastBoneRefreshFrame = GFrameCounter;
	Body->RefreshBoneTransforms(nullptr);
	Body->UpdateBounds();
	if (Body->IsPhysicsStateCreated())
	{
		// Sync kinematic hitbox bodies to the freshly evaluated pose so the Chaos line trace hits accurately.
		Body->UpdateKinematicBonesToAnim(Body->GetComponentSpaceTransforms(), ETeleportType::TeleportPhysics, /*bNeedsSkinning=*/false);
	}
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
	if (!DamageComponent)
	{
		return 0.f;
	}
	return DamageComponent->ApplyZombieDamage(Damage, HitBone, ImpulseVector, GetActorLocation(), EMAZombieHitKind::Bullet);
}

void AMAZombieCharacter::Die(FName HitBone, FVector ImpulseVector)
{
	if (!HasAuthority() || (Ragdoll && Ragdoll->IsRagdolling() && !bKnockdownRagdoll))
	{
		return; // already dead
	}
	// Killed on the floor in its knockdown: the ragdoll is already simulating and simply becomes the death ragdoll (no get-up).
	const bool bWasKnockedDown = bKnockdownRagdoll;
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(KnockdownTimer);
		World->GetTimerManager().ClearTimer(GetUpTimer);
	}
	bKnockdownRagdoll = false;
	bGettingUp = false;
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
	if (Ragdoll && bWasKnockedDown)
	{
		if (USkeletalMeshComponent* Body = Ragdoll->GetTargetMesh(); Body && GetNetMode() != NM_DedicatedServer && !Ragdoll->IsFrozen())
		{
			Body->AddImpulse(ImpulseVector, UMARagdollComponent::ResolveBodyBone(Body, HitBone)); // the killing blow lands on the moving body
		}
	}
	else if (Ragdoll)
	{
		StopStagger();
		EnsureFreshBonesForTrace(); // P321 HR: this frame's pose (never the reference pose) is what goes limp
		Ragdoll->StartRagdoll(HitBone, ImpulseVector); // the capsule off, the body limp on every machine; freezes into a free corpse
	}
	OnDied.Broadcast(this);
}
