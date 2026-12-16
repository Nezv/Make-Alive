#include "Zombies/Attacks/MAZombieSpecialAbilities.h"

#include "AbilitySystemComponent.h"
#include "AbilitySystemInterface.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Mass/EntityFragments.h"
#include "Mass/EntityHandle.h"
#include "MassEntityManager.h"
#include "MassEntityUtils.h"
#include "MassRequirements.h"
#include "Net/UnrealNetwork.h"
#include "UObject/UObjectGlobals.h"
#include "UObject/UObjectIterator.h"
#include "Zombies/AI/MAAcousticSubsystem.h"
#include "Zombies/AI/MAZombieAIController.h"
#include "Zombies/AI/MAZombiePerception.h"
#include "Zombies/Body/MAZombieAttributeSet.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Zombies/Crowd/MAZombieAngerProcessor.h"
#include "Zombies/Crowd/MAZombieMassFragments.h"
#include "Zombies/Crowd/MAZombieRepresentationProcessor.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Physics/MAPhysicalHitReactionComponent.h"
#include "Physics/MAPhysicsTypes.h"
#include "Combat/MASurvivorGrappleComponent.h"

namespace
{
	FVector FlatForward(const AActor* Actor)
	{
		FVector Forward = Actor ? Actor->GetActorForwardVector() : FVector::ForwardVector;
		Forward.Z = 0.f;
		Forward = Forward.GetSafeNormal();
		return Forward.IsNearlyZero() ? FVector::ForwardVector : Forward;
	}

	float FlatDistance(const FVector& A, const FVector& B)
	{
		FVector Delta = B - A;
		Delta.Z = 0.f;
		return Delta.Size();
	}

	FVector FlatAway(const FVector& From, const FVector& To)
	{
		FVector Away = From - To;
		Away.Z = 0.f;
		Away = Away.GetSafeNormal();
		return Away;
	}

	/** The survivor's attribute set (the player pawn, an AI companion, or a test pawn): the combat component's rule. */
	bool ResolveSurvivorActor(AActor* Target, UMASurvivorAttributeSet*& OutAttributes)
	{
		OutAttributes = nullptr;
		if (!Target)
		{
			return false;
		}
		if (ASurvivorCharacter* Survivor = Cast<ASurvivorCharacter>(Target))
		{
			OutAttributes = Survivor->GetAttributes();
		}
		if (!OutAttributes)
		{
			if (const IAbilitySystemInterface* Interface = Cast<IAbilitySystemInterface>(Target))
			{
				if (UAbilitySystemComponent* Abilities = Interface->GetAbilitySystemComponent())
				{
					for (UAttributeSet* Set : Abilities->GetSpawnedAttributes())
					{
						if (UMASurvivorAttributeSet* Found = Cast<UMASurvivorAttributeSet>(Set))
						{
							OutAttributes = Found;
							break;
						}
					}
				}
			}
		}
		return OutAttributes && OutAttributes->GetHealth() > 0.f;
	}

	/** Niagara is not linked into this module: the engine's pooled spawn function is called by name, skipped if the plugin is not there (the damage component's armour spark does the same). */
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
		SetObject(TEXT("WorldContextObject"), World);
		SetObject(TEXT("SystemTemplate"), System);
		SetStruct(TEXT("Location"), At);
		SetStruct(TEXT("Rotation"), Rotation);
		SetStruct(TEXT("Scale"), FVector::OneVector);
		SetBool(TEXT("bAutoDestroy"), true);
		SetBool(TEXT("bAutoActivate"), true);
		SetBool(TEXT("bPreCullCheck"), true);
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
}

UMAZombieSpecialAbilities::UMAZombieSpecialAbilities()
{
	PrimaryComponentTick.bCanEverTick = true; // mass apply + the screamer spot/band checks; a free zombie falls straight through
	SetIsReplicatedByDefault(true);
}

void UMAZombieSpecialAbilities::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UMAZombieSpecialAbilities, Phase);
	DOREPLIFETIME(UMAZombieSpecialAbilities, InhaleTarget);
	DOREPLIFETIME(UMAZombieSpecialAbilities, InhaleStartedAt);
	DOREPLIFETIME(UMAZombieSpecialAbilities, InhaleEndsAt);
	DOREPLIFETIME(UMAZombieSpecialAbilities, LastInhaleCancelReason);
	DOREPLIFETIME(UMAZombieSpecialAbilities, ShriekSerial);
	DOREPLIFETIME(UMAZombieSpecialAbilities, ShriekLocation);
	DOREPLIFETIME(UMAZombieSpecialAbilities, RuptureSerial);
	DOREPLIFETIME(UMAZombieSpecialAbilities, RuptureLocation);
	DOREPLIFETIME(UMAZombieSpecialAbilities, bRuptured);
}

AMAZombieCharacter* UMAZombieSpecialAbilities::GetZombie() const
{
	return Cast<AMAZombieCharacter>(GetOwner());
}

float UMAZombieSpecialAbilities::NowSeconds() const
{
	const UWorld* World = GetWorld();
	return World ? static_cast<float>(World->GetTimeSeconds()) : 0.f;
}

EMAZombieSpecialKind UMAZombieSpecialAbilities::GetSpecialKind() const
{
	const AMAZombieCharacter* Zombie = GetZombie();
	if (!Zombie)
	{
		return EMAZombieSpecialKind::None;
	}
	switch (Zombie->GetArchetypeClass())
	{
	case EMAZombieClass::Screamer: return EMAZombieSpecialKind::Screamer;
	case EMAZombieClass::HeavyBloated: return EMAZombieSpecialKind::Bloated;
	default: return EMAZombieSpecialKind::None;
	}
}

bool UMAZombieSpecialAbilities::CanAct() const
{
	const AMAZombieCharacter* Zombie = GetZombie();
	if (!Zombie || !Zombie->HasAuthority() || Zombie->IsDead() || Zombie->IsKnockedDown() || Zombie->IsGettingUp())
	{
		return false;
	}
	return true;
}

float UMAZombieSpecialAbilities::GetInhaleTimeRemaining() const
{
	return Phase == EMAZombieSpecialPhase::Inhaling ? FMath::Max(0.f, InhaleEndsAt - NowSeconds()) : 0.f;
}

float UMAZombieSpecialAbilities::GetShriekCooldownRemaining() const
{
	return FMath::Max(0.f, static_cast<float>(NextShriekTime - NowSeconds()));
}

bool UMAZombieSpecialAbilities::CanShriekNow() const
{
	return Phase == EMAZombieSpecialPhase::Normal && NowSeconds() >= NextShriekTime;
}

// ---------------------------------------------------------------------------------------------------------------------
// Lifecycle and binding

void UMAZombieSpecialAbilities::BeginPlay()
{
	Super::BeginPlay();
	BindDamageComponent();
}

void UMAZombieSpecialAbilities::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(InhaleTimer);
	}
	// Teardown must not stick a movement lock on a dying pawn or leave delegates firing into a dead world: clear local
	// state silently (the authority's end-of-hold duty ends with the pawn itself).
	if (Phase == EMAZombieSpecialPhase::Inhaling)
	{
		Phase = EMAZombieSpecialPhase::Normal;
		InhaleTarget = nullptr;
	}
	UnlockMovement();
	UnbindDamageComponent();
	Super::EndPlay(Reason);
}

void UMAZombieSpecialAbilities::BindDamageComponent()
{
	AMAZombieCharacter* Zombie = GetZombie();
	if (!Zombie || !Zombie->HasAuthority() || bBoundDamage)
	{
		return;
	}
	UMAZombieDamageComponent* Damage = Zombie->GetDamageComponent();
	if (!Damage)
	{
		return;
	}
	Damage->OnZoneHit.AddDynamic(this, &UMAZombieSpecialAbilities::HandleZombieHit);
	Damage->OnKnockdown.AddDynamic(this, &UMAZombieSpecialAbilities::HandleZombieKnockdown);
	Zombie->OnDied.AddDynamic(this, &UMAZombieSpecialAbilities::HandleZombieDied);
	bBoundDamage = true;
}

void UMAZombieSpecialAbilities::UnbindDamageComponent()
{
	if (AMAZombieCharacter* Zombie = GetZombie())
	{
		if (UMAZombieDamageComponent* Damage = Zombie->GetDamageComponent())
		{
			Damage->OnZoneHit.RemoveDynamic(this, &UMAZombieSpecialAbilities::HandleZombieHit);
			Damage->OnKnockdown.RemoveDynamic(this, &UMAZombieSpecialAbilities::HandleZombieKnockdown);
		}
		Zombie->OnDied.RemoveDynamic(this, &UMAZombieSpecialAbilities::HandleZombieDied);
	}
	bBoundDamage = false;
}

void UMAZombieSpecialAbilities::HandleZombieHit(EMAZombieHitZone Zone, float HealthDamage, bool bArmorDeflected)
{
	if (HealthDamage <= 0.f)
	{
		return;
	}
	LastHitZone = Zone;
	bLastHitCleanHeadshot = Zone == EMAZombieHitZone::Head && !bArmorDeflected;
	// The counterplay window: a clean headshot in the gasp cuts the shriek off (OnZoneHit fires before the damage
	// component's own death call, so a killing headshot reports Headshot here, never Died).
	if (IsScreamer() && Phase == EMAZombieSpecialPhase::Inhaling && bLastHitCleanHeadshot)
	{
		CancelInhale(EMAZombieInhaleCancelReason::Headshot);
	}
}

void UMAZombieSpecialAbilities::HandleZombieKnockdown(FName Bone, FVector Impulse)
{
	if (Phase == EMAZombieSpecialPhase::Inhaling)
	{
		CancelInhale(EMAZombieInhaleCancelReason::Knockdown);
	}
}

void UMAZombieSpecialAbilities::HandleZombieDied(AMAZombieCharacter* Zombie)
{
	if (!Zombie)
	{
		return;
	}
	if (Phase == EMAZombieSpecialPhase::Inhaling)
	{
		CancelInhale(EMAZombieInhaleCancelReason::Died);
	}
	UnlockMovement();
	if (!IsBloated() || bRuptured)
	{
		return;
	}
	// A severed head is a clean headshot kill whatever zone landed last (a scripted sever, the head-pop meter).
	const bool bCleanHeadshot = bLastHitCleanHeadshot || Zombie->IsLimbSevered(EMAZombieLimb::Head);
	if (!bCleanHeadshot)
	{
		RuptureBloated(Zombie);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Tick: mass, the screamer spot/band, the bloated clouds

void UMAZombieSpecialAbilities::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	AMAZombieCharacter* Zombie = GetZombie();
	if (!Zombie)
	{
		return;
	}
	ApplyBloatedMassIfNeeded(Zombie); // every machine: the pooled pawn's mesh is local state
	CheckLocalPhaseTransitions(); // clients fire the inhale delegates from the tick, after the bunch has landed whole
	if (!Zombie->HasAuthority())
	{
		return;
	}
	if (!bBoundDamage)
	{
		BindDamageComponent();
	}

	// Pool cycle (ReturnToPool may not have called ResetForPool yet -- the pawn calls the combat component's, this
	// one's is the report's hookup): an inactive pawn cleans itself up here instead of carrying a gasp into its next life.
	if (Zombie->IsActivated())
	{
		bWasActivated = true;
	}
	else
	{
		if (bWasActivated || Phase == EMAZombieSpecialPhase::Inhaling || Clouds.Num() > 0)
		{
			ResetForPool();
		}
		bWasActivated = false;
		return;
	}

	const EMAZombieSpecialKind Kind = GetSpecialKind();
	if (Kind == EMAZombieSpecialKind::Bloated)
	{
		TickClouds(GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0);
		return;
	}
	if (Kind != EMAZombieSpecialKind::Screamer)
	{
		ApplyMovementLock(false);
		return;
	}

	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	if (Phase == EMAZombieSpecialPhase::CoolingDown && Now >= NextShriekTime)
	{
		Phase = EMAZombieSpecialPhase::Normal;
		if (AActor* Owner = GetOwner())
		{
			Owner->ForceNetUpdate();
		}
	}

	if (!CanAct())
	{
		ApplyMovementLock(false);
		return;
	}

	if (Phase == EMAZombieSpecialPhase::Inhaling)
	{
		ApplyMovementLock(true);
		AActor* Target = InhaleTarget.Get();
		UMASurvivorAttributeSet* TargetAttributes = nullptr;
		const bool bTargetValid = Target && ResolveSurvivorActor(Target, TargetAttributes)
			&& FlatDistance(Zombie->GetActorLocation(), Target->GetActorLocation()) <= SpotRangeCm * 1.5f;
		if (!bTargetValid)
		{
			CancelInhale(EMAZombieInhaleCancelReason::TargetLost);
			return;
		}
		if (AMAZombieAIController* Controller = Cast<AMAZombieAIController>(Zombie->GetController()))
		{
			Controller->FaceToward(Target->GetActorLocation(), 180.f, DeltaTime);
		}
		return;
	}

	UpdateSpotCache(Zombie);
	AActor* Spotted = SpottedSurvivor.Get();
	UMASurvivorAttributeSet* SpottedAttributes = nullptr;
	if (!Spotted || !ResolveSurvivorActor(Spotted, SpottedAttributes))
	{
		ApplyMovementLock(false);
		return;
	}

	const float Distance = FlatDistance(Zombie->GetActorLocation(), Spotted->GetActorLocation());
	if (Distance < PreferredMinCm)
	{
		// Too close: back away (own input on top of the mover's -- for a High/standalone pawn that holds the band;
		// a Mass-driven pawn's full 10-14 m spacing is P054's archetype rule, listed in the report).
		ApplyMovementLock(false);
		FVector Away = FlatAway(Zombie->GetActorLocation(), Spotted->GetActorLocation());
		if (Away.IsNearlyZero())
		{
			Away = -FlatForward(Zombie);
		}
		Zombie->AddMovementInput(Away, 1.f);
		return;
	}
	if (Distance <= PreferredMaxCm)
	{
		if (CanShriekNow())
		{
			ApplyMovementLock(true);
			TryBeginInhale(Spotted);
		}
		else
		{
			ApplyMovementLock(false);
		}
		return;
	}

	// Beyond the band: the mover pursues. A fallback-spotted pawn has no snapshot target for the brain to pursue yet,
	// so this component walks it in itself.
	ApplyMovementLock(false);
	if (bSpottedByFallback)
	{
		FVector Toward = Spotted->GetActorLocation() - Zombie->GetActorLocation();
		Toward.Z = 0.f;
		Toward = Toward.GetSafeNormal();
		if (!Toward.IsNearlyZero())
		{
			Zombie->AddMovementInput(Toward, 1.f);
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Spotting

AActor* UMAZombieSpecialAbilities::ResolveSnapshotTarget(AMAZombieCharacter* Zombie) const
{
	const AMAZombieAIController* Controller = Zombie ? Cast<AMAZombieAIController>(Zombie->GetController()) : nullptr;
	if (!Controller)
	{
		return nullptr;
	}
	const FMAZombieBrainSnapshot& Snapshot = Controller->GetBrainSnapshot();
	if (!Snapshot.bBrainActive)
	{
		return nullptr;
	}
	AActor* Target = Snapshot.TargetActor.Get();
	UMASurvivorAttributeSet* Attributes = nullptr;
	return ResolveSurvivorActor(Target, Attributes) ? Target : nullptr;
}

AActor* UMAZombieSpecialAbilities::ScanForSpottedSurvivor(AMAZombieCharacter* Zombie) const
{
	UWorld* World = GetWorld();
	if (!World || !Zombie)
	{
		return nullptr;
	}
	const FVector Eye = Zombie->GetActorLocation() + FVector(0.f, 0.f, Zombie->IsCrawler() ? 20.f : 60.f);
	const FVector Forward = FlatForward(Zombie);
	AActor* Best = nullptr;
	float BestDistance = TNumericLimits<float>::Max();

	for (TActorIterator<ASurvivorCharacter> It(World); It; ++It)
	{
		ASurvivorCharacter* Survivor = *It;
		if (!Survivor)
		{
			continue;
		}
		UMASurvivorAttributeSet* Attributes = nullptr;
		if (!ResolveSurvivorActor(Survivor, Attributes))
		{
			continue;
		}
		const float Distance = FlatDistance(Zombie->GetActorLocation(), Survivor->GetActorLocation());
		const bool bPeripheral = Distance <= SpotPeripheralCm;
		if (Distance > SpotRangeCm && !bPeripheral)
		{
			continue;
		}
		if (!bPeripheral && !MAZombiePerception::IsInCone(Forward, Eye, Survivor->GetActorLocation(), SpotConeDegrees))
		{
			continue;
		}
		FCollisionQueryParams Params(SCENE_QUERY_STAT(MAZombieSpecialSpot), false, Zombie);
		Params.AddIgnoredActor(Survivor);
		FHitResult Hit;
		if (World->LineTraceSingleByChannel(Hit, Eye, Survivor->GetActorLocation(), MAPhysics::ECC_ZombieSight, Params))
		{
			continue; // a wall (or foliage mass) between them: not spotted
		}
		if (Distance < BestDistance)
		{
			BestDistance = Distance;
			Best = Survivor;
		}
	}
	return Best;
}

void UMAZombieSpecialAbilities::UpdateSpotCache(AMAZombieCharacter* Zombie)
{
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	if (AActor* SnapshotTarget = ResolveSnapshotTarget(Zombie))
	{
		SpottedSurvivor = SnapshotTarget;
		bSpottedByFallback = false;
		NextSpotCheck = Now + FMath::Max(SpotCheckIntervalSeconds, 0.05);
		return;
	}
	if (Now < NextSpotCheck)
	{
		UMASurvivorAttributeSet* Attributes = nullptr;
		if (SpottedSurvivor.IsValid() && ResolveSurvivorActor(SpottedSurvivor.Get(), Attributes))
		{
			return; // cached fallback spot still alive: keep it until the next check
		}
		SpottedSurvivor.Reset();
		bSpottedByFallback = false;
		return;
	}
	NextSpotCheck = Now + FMath::Max(SpotCheckIntervalSeconds, 0.05);
	SpottedSurvivor = ScanForSpottedSurvivor(Zombie);
	bSpottedByFallback = SpottedSurvivor.IsValid();
}

// ---------------------------------------------------------------------------------------------------------------------
// Movement lock (the combat component's grapple pattern: cache the speeds, zero them, give them back)

void UMAZombieSpecialAbilities::LockMovement()
{
	AMAZombieCharacter* Zombie = GetZombie();
	UCharacterMovementComponent* Movement = Zombie ? Zombie->GetCharacterMovement() : nullptr;
	if (!Movement)
	{
		return;
	}
	if (!bMovementLocked)
	{
		CachedWalkSpeed = Movement->MaxWalkSpeed;
		CachedCrouchedSpeed = Movement->MaxWalkSpeedCrouched;
		bHasCachedSpeeds = true;
		Movement->StopMovementImmediately();
		bMovementLocked = true;
	}
	if (!FMath::IsNearlyZero(Movement->MaxWalkSpeed) || !FMath::IsNearlyZero(Movement->MaxWalkSpeedCrouched))
	{
		Movement->MaxWalkSpeed = 0.f;
		Movement->MaxWalkSpeedCrouched = 0.f;
	}
}

void UMAZombieSpecialAbilities::UnlockMovement()
{
	if (!bMovementLocked)
	{
		return;
	}
	bMovementLocked = false;
	AMAZombieCharacter* Zombie = GetZombie();
	if (Zombie && bHasCachedSpeeds)
	{
		if (UCharacterMovementComponent* Movement = Zombie->GetCharacterMovement())
		{
			Movement->MaxWalkSpeed = CachedWalkSpeed;
			Movement->MaxWalkSpeedCrouched = CachedCrouchedSpeed;
		}
	}
	bHasCachedSpeeds = false;
}

void UMAZombieSpecialAbilities::ApplyMovementLock(bool bWantLock)
{
	if (bWantLock)
	{
		LockMovement();
	}
	else
	{
		UnlockMovement();
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The screamer: inhale, cancel, shriek

bool UMAZombieSpecialAbilities::TryBeginInhale(AActor* Target)
{
	if (!CanAct() || !IsScreamer() || Phase == EMAZombieSpecialPhase::Inhaling || !CanShriekNow())
	{
		return false;
	}
	AActor* Survivor = Target ? Target : SpottedSurvivor.Get();
	UMASurvivorAttributeSet* Attributes = nullptr;
	if (!ResolveSurvivorActor(Survivor, Attributes))
	{
		return false;
	}
	AMAZombieCharacter* Zombie = GetZombie();
	if (!Zombie || FlatDistance(Zombie->GetActorLocation(), Survivor->GetActorLocation()) > FMath::Max(PreferredMaxCm, SpotRangeCm))
	{
		return false;
	}
	BeginInhale(Survivor);
	return true;
}

void UMAZombieSpecialAbilities::BeginInhale(AActor* Survivor)
{
	AMAZombieCharacter* Zombie = GetZombie();
	if (!Zombie || !Survivor)
	{
		return;
	}
	const float Now = NowSeconds();
	Phase = EMAZombieSpecialPhase::Inhaling;
	InhaleTarget = Survivor;
	InhaleStartedAt = Now;
	InhaleEndsAt = Now + FMath::Max(InhaleSeconds, 0.05f);
	LastInhaleCancelReason = EMAZombieInhaleCancelReason::None;
	LocalPhaseSeen = Phase; // the manual broadcast below is this machine's one firing
	LocalInhaleTarget = Survivor;

	const FVector ToSurvivor = Survivor->GetActorLocation() - Zombie->GetActorLocation();
	Zombie->SetActorRotation(FRotator(0.f, ToSurvivor.Rotation().Yaw, 0.f));
	LockMovement();

	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().SetTimer(InhaleTimer, this, &UMAZombieSpecialAbilities::CompleteInhale, FMath::Max(InhaleSeconds, 0.05f), false);
	}
	OnInhaleStarted.Broadcast(Survivor);
	Zombie->ForceNetUpdate();
}

void UMAZombieSpecialAbilities::CancelInhale(EMAZombieInhaleCancelReason Reason)
{
	if (Phase != EMAZombieSpecialPhase::Inhaling)
	{
		return;
	}
	AActor* Target = InhaleTarget.Get();
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(InhaleTimer);
	}
	LastInhaleCancelReason = Reason;
	Phase = EMAZombieSpecialPhase::Normal;
	InhaleTarget = nullptr;
	InhaleStartedAt = 0.f;
	InhaleEndsAt = 0.f;
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	switch (Reason)
	{
	case EMAZombieInhaleCancelReason::Headshot:
		NextShriekTime = Now + CancelledInhaleCooldownSeconds;
		break;
	case EMAZombieInhaleCancelReason::Knockdown:
		NextShriekTime = Now + ShriekCooldownSeconds;
		break;
	default:
		NextShriekTime = Now; // target lost / died / pooled: ready again the moment it can act
		break;
	}
	LocalPhaseSeen = Phase;
	LocalInhaleTarget.Reset();
	UnlockMovement();
	OnInhaleCancelled.Broadcast(Target, Reason);
	if (AActor* Owner = GetOwner())
	{
		Owner->ForceNetUpdate();
	}
}

void UMAZombieSpecialAbilities::CompleteInhale()
{
	if (Phase != EMAZombieSpecialPhase::Inhaling)
	{
		return;
	}
	AActor* Target = InhaleTarget.Get();
	AMAZombieCharacter* Zombie = GetZombie();
	if (Zombie && Zombie->IsDead())
	{
		CancelInhale(EMAZombieInhaleCancelReason::Died);
		return;
	}
	if (!CanAct())
	{
		// Knocked down outside the damage component's OnKnockdown (a direct KnockDown call): the gasp does not finish.
		CancelInhale(EMAZombieInhaleCancelReason::Knockdown);
		return;
	}
	UMASurvivorAttributeSet* Attributes = nullptr;
	if (!Zombie || !ResolveSurvivorActor(Target, Attributes)
		|| FlatDistance(Zombie->GetActorLocation(), Target->GetActorLocation()) > SpotRangeCm * 1.5f)
	{
		CancelInhale(EMAZombieInhaleCancelReason::TargetLost);
		return;
	}
	PerformShriek(Target);
}

void UMAZombieSpecialAbilities::PerformShriek(AActor* Survivor)
{
	AMAZombieCharacter* Zombie = GetZombie();
	if (!Zombie || !Survivor)
	{
		return;
	}
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	LastInhaleCancelReason = EMAZombieInhaleCancelReason::None;
	Phase = EMAZombieSpecialPhase::CoolingDown;
	InhaleTarget = nullptr;
	LocalPhaseSeen = Phase;
	LocalInhaleTarget.Reset();
	NextShriekTime = Now + ShriekCooldownSeconds;
	ShriekLocation = Zombie->GetActorLocation();
	++ShriekSerial;
	LocalShriekSeen = ShriekSerial;

	UMAAcousticSubsystem* Bus = GetWorld() ? GetWorld()->GetSubsystem<UMAAcousticSubsystem>() : nullptr;
	const bool bIndoorOrigin = Bus ? Bus->IsIndoor(ShriekLocation) : false;
	UMAAcousticSubsystem::Emit(GetOwner(), EMAAcousticKind::Custom, ShriekLocation, Zombie, bIndoorOrigin, ShriekPeakEnergy, ShriekRadiusMeters);

	FMAAcousticEvent Event;
	Event.Origin = ShriekLocation;
	Event.MaxRadiusMeters = ShriekRadiusMeters;
	Event.PeakEnergy = ShriekPeakEnergy;
	Event.Kind = EMAAcousticKind::Custom;
	Event.InstigatorActor = Zombie;
	Event.bIndoorOrigin = bIndoorOrigin;
	AddShriekAnger(ShriekLocation, Event);
	PunchSurvivorsNearShriek(ShriekLocation);

	UnlockMovement();
	OnShriekPerformed.Broadcast(ShriekLocation, ShriekRadiusMeters);
	Zombie->ForceNetUpdate();
}

void UMAZombieSpecialAbilities::AddShriekAnger(const FVector& Origin, const FMAAcousticEvent& Event)
{
	UWorld* World = GetWorld();
	if (!World || ShriekAngerBonus <= 0.f)
	{
		return;
	}
	// The bus's own hearing test (radius, wall cut, openings), so the flat bonus lands on exactly the zombies that
	// hear the shriek. Without a bus (the menu world) fall back to the flat radius.
	UMAAcousticSubsystem* Bus = World->GetSubsystem<UMAAcousticSubsystem>();
	auto HearsAt = [&](const FVector& ListenerLocation) -> bool
	{
		if (!Bus)
		{
			return FlatDistance(Origin, ListenerLocation) <= ShriekRadiusMeters * 100.f;
		}
		return Bus->Hear(Event, ListenerLocation, Bus->IsIndoor(ListenerLocation)).Energy > 0.f;
	};

	// The representation processor, when there is one, says which entities already have an actor: those are bumped
	// through their Anger attribute below (P052/P056 sync it both ways), the actor-less fragments here directly. With
	// no processor there are no links, so every entity is actor-less and both passes stay disjoint.
	UMAZombieRepresentationProcessor* Representation = nullptr;
	for (TObjectIterator<UMAZombieRepresentationProcessor> It; It; ++It)
	{
		if (!It->HasAnyFlags(RF_ClassDefaultObject) && It->GetWorld() == World)
		{
			Representation = *It;
			break;
		}
	}

	if (FMassEntityManager* Manager = UE::Mass::Utils::GetEntityManager(World))
	{
		FMassFragmentRequirements Requirements;
		Requirements.Initialize(Manager->AsShared());
		Requirements.AddRequirement(FMAZombieAngerFragment::StaticStruct(), EMassFragmentAccess::ReadOnly, EMassFragmentPresence::All);
		Requirements.AddRequirement(FMAZombieCombatFragment::StaticStruct(), EMassFragmentAccess::ReadOnly, EMassFragmentPresence::All);
		Requirements.AddRequirement(FTransformFragment::StaticStruct(), EMassFragmentAccess::ReadOnly, EMassFragmentPresence::All);
		TArray<FMassArchetypeHandle> Archetypes;
		Manager->GetMatchingArchetypes(Requirements, Archetypes);
		const FMAZombieAngerTuning Tuning = FMAZombieAngerTuning::FromCVars();
		for (const FMassArchetypeHandle Archetype : Archetypes)
		{
			FMassEntityManager::ForEachArchetypeChunkEntityList(Archetype, [&](TConstArrayView<FMassEntityHandle> Entities)
			{
				for (const FMassEntityHandle Entity : Entities)
				{
					const FMAZombieCombatFragment* Combat = Manager->GetFragmentDataPtr<FMAZombieCombatFragment>(Entity);
					if (!Combat || Combat->bDead)
					{
						continue;
					}
					if (Representation && Representation->GetActorOf(Entity))
					{
						continue; // promoted: the actor pass below bumps its Anger attribute
					}
					const FTransformFragment* Transform = Manager->GetFragmentDataPtr<FTransformFragment>(Entity);
					FMAZombieAngerFragment* Anger = Manager->GetFragmentDataPtr<FMAZombieAngerFragment>(Entity);
					if (!Transform || !Anger)
					{
						continue;
					}
					const FVector Pos = Transform->GetTransform().GetLocation();
					if (!HearsAt(Pos))
					{
						continue;
					}
					Anger->AngerLevel = FMath::Clamp(Anger->AngerLevel + ShriekAngerBonus, 0.f, 100.f);
					Anger->TimeSinceStimulus = 0.f;
					Anger->LastStimulusLocation = Origin;
					Anger->bHasStimulus = true;
					Anger->State = MAZombieAnger::StateFor(Tuning, Anger->AngerLevel, Anger->State);
				}
			});
		}
	}

	AMAZombieCharacter* Self = GetZombie();
	for (TActorIterator<AMAZombieCharacter> It(World); It; ++It)
	{
		AMAZombieCharacter* Other = *It;
		if (!Other || Other == Self || !Other->IsActivated() || Other->IsDead())
		{
			continue;
		}
		if (!HearsAt(Other->GetActorLocation()))
		{
			continue;
		}
		UAbilitySystemComponent* Abilities = Other->GetAbilitySystemComponent();
		const UMAZombieAttributeSet* Attributes = Other->GetAttributes();
		if (Abilities && Attributes)
		{
			Abilities->SetNumericAttributeBase(UMAZombieAttributeSet::GetAngerAttribute(),
				FMath::Clamp(Attributes->GetAnger() + ShriekAngerBonus, 0.f, 100.f));
		}
	}
}

void UMAZombieSpecialAbilities::PunchSurvivorsNearShriek(const FVector& Origin)
{
	UWorld* World = GetWorld();
	if (!World || CameraDistortionRadiusCm <= 0.f || ShriekCameraPunch <= 0.f)
	{
		return;
	}
	for (TActorIterator<ASurvivorCharacter> It(World); It; ++It)
	{
		ASurvivorCharacter* Survivor = *It;
		if (!Survivor)
		{
			continue;
		}
		const float Distance = FlatDistance(Origin, Survivor->GetActorLocation());
		if (Distance > CameraDistortionRadiusCm)
		{
			continue;
		}
		const float Power = ShriekCameraPunch * FMath::Clamp(1.f - Distance / CameraDistortionRadiusCm, 0.f, 1.f);
		if (Power <= 0.05f)
		{
			continue;
		}
		FVector Direction = FlatAway(Survivor->GetActorLocation(), Origin);
		if (Direction.IsNearlyZero())
		{
			Direction = FlatForward(Survivor);
		}
		if (UMASurvivorGrappleComponent* Grapple = UMASurvivorGrappleComponent::FindOn(Survivor))
		{
			Grapple->NotifyCameraPunch(Power, Direction);
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The bloated: mass, light-stagger resistance, the rupture cloud

void UMAZombieSpecialAbilities::ApplyBloatedMassIfNeeded(AMAZombieCharacter* Zombie)
{
	if (!Zombie)
	{
		return;
	}
	const bool bBloated = GetSpecialKind() == EMAZombieSpecialKind::Bloated && Zombie->IsActivated();
	const float DesiredMass = bBloated ? FMath::Max(BloatedMassScale, 0.05f) : 1.f;

	if (USkeletalMeshComponent* Mesh = Zombie->GetMesh())
	{
		USkeletalMesh* Asset = Mesh->GetSkeletalMeshAsset();
		if (MassAppliedMesh.Get() != Mesh || MassAppliedAsset.Get() != Asset || !FMath::IsNearlyEqual(AppliedMassScale, DesiredMass))
		{
			Mesh->SetAllMassScale(DesiredMass);
			AppliedMassScale = DesiredMass;
			MassAppliedMesh = Mesh;
			MassAppliedAsset = Asset;
		}
	}

	if (UMAPhysicalHitReactionComponent* Reaction = Zombie->GetHitReaction())
	{
		if (!bCapturedImpulseScale)
		{
			OriginalImpulseScale = Reaction->ImpulseScale;
			bCapturedImpulseScale = true;
		}
		const float DesiredImpulse = bBloated ? OriginalImpulseScale * BloatedHitReactionImpulseFactor : OriginalImpulseScale;
		if (!FMath::IsNearlyEqual(Reaction->ImpulseScale, DesiredImpulse))
		{
			Reaction->ImpulseScale = DesiredImpulse;
		}
		bImpulseScaleApplied = bBloated;
	}
}

void UMAZombieSpecialAbilities::RuptureBloated(AMAZombieCharacter* Zombie)
{
	if (!Zombie || !Zombie->HasAuthority() || bRuptured)
	{
		return;
	}
	bRuptured = true;
	RuptureLocation = Zombie->GetActorLocation() + FVector(0.f, 0.f, 100.f);
	++RuptureSerial;
	LocalRuptureSeen = RuptureSerial;

	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	FLingeringCloud Cloud;
	Cloud.Location = RuptureLocation;
	Cloud.ExpiresAt = Now + CloudDurationSeconds;
	Cloud.NextTickAt = Now;
	Clouds.Add(MoveTemp(Cloud));
	ApplyCloudToSurvivors(Clouds.Last()); // the dose lands with the rupture, not a tick later

	FireRuptureLocally();
	Zombie->ForceNetUpdate();
}

void UMAZombieSpecialAbilities::FireRuptureLocally()
{
	SpawnCloudVisual(RuptureLocation);
	OnBloatedRuptured.Broadcast(RuptureLocation, CloudRadiusCm);
}

void UMAZombieSpecialAbilities::SpawnCloudVisual(const FVector& At)
{
	if (BloatedCloudSystem.IsNull() || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	UObject* System = BloatedCloudSystem.Get();
	if (!System)
	{
		System = BloatedCloudSystem.LoadSynchronous();
	}
	SpawnNiagaraPooledAt(GetWorld(), System, At, FRotator::ZeroRotator);
}

void UMAZombieSpecialAbilities::TickClouds(double Now)
{
	for (int32 i = Clouds.Num() - 1; i >= 0; --i)
	{
		FLingeringCloud& Cloud = Clouds[i];
		if (Now >= Cloud.ExpiresAt)
		{
			Clouds.RemoveAtSwap(i, EAllowShrinking::No);
			continue;
		}
		if (Now < Cloud.NextTickAt)
		{
			continue;
		}
		Cloud.NextTickAt = Now + FMath::Max(CloudTickIntervalSeconds, 0.05);
		ApplyCloudToSurvivors(Cloud);
	}
}

void UMAZombieSpecialAbilities::ApplyCloudToSurvivors(FLingeringCloud& Cloud)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	Cloud.Exposed.RemoveAll([](const TWeakObjectPtr<AActor>& Survivor) { return !Survivor.IsValid(); });
	for (TActorIterator<ASurvivorCharacter> It(World); It; ++It)
	{
		ASurvivorCharacter* Survivor = *It;
		if (!Survivor)
		{
			continue;
		}
		UMASurvivorAttributeSet* Attributes = nullptr;
		if (!ResolveSurvivorActor(Survivor, Attributes))
		{
			continue;
		}
		if (FlatDistance(Cloud.Location, Survivor->GetActorLocation()) > CloudRadiusCm)
		{
			continue;
		}
		bool bExposed = false;
		for (const TWeakObjectPtr<AActor>& Seen : Cloud.Exposed)
		{
			if (Seen.Get() == Survivor)
			{
				bExposed = true;
				break;
			}
		}
		if (!bExposed)
		{
			Cloud.Exposed.Add(Survivor);
			// One bile dose per survivor per cloud: ApplyWound(Bile) brings Tuning.BileInfection with it. The ticks
			// after use the Claw kind at a damage far below the heavy-hit share, so they deal plain damage with no
			// trauma, no bleed and no second infection dose (kind is a dosing record here, not a claw).
			Attributes->ApplyWound(BileDamage, EMAWoundKind::Bile);
			FVector Away = FlatAway(Survivor->GetActorLocation(), Cloud.Location);
			if (Away.IsNearlyZero())
			{
				Away = FlatForward(Survivor);
			}
			if (UMASurvivorGrappleComponent* Grapple = UMASurvivorGrappleComponent::FindOn(Survivor))
			{
				Grapple->NotifyCameraPunch(BileCameraPunch, Away);
			}
		}
		else if (BileTickDamage > 0.f)
		{
			Attributes->ApplyWound(BileTickDamage, EMAWoundKind::Claw);
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Pool reset and replication callbacks

void UMAZombieSpecialAbilities::ResetLocalState(bool bNotifyClients)
{
	AActor* CancelTarget = (Phase == EMAZombieSpecialPhase::Inhaling) ? InhaleTarget.Get() : nullptr;
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(InhaleTimer);
	}
	Phase = EMAZombieSpecialPhase::Normal;
	InhaleTarget = nullptr;
	InhaleStartedAt = 0.f;
	InhaleEndsAt = 0.f;
	LastInhaleCancelReason = EMAZombieInhaleCancelReason::PoolReset;
	NextShriekTime = -1000.0;
	Clouds.Reset();
	bRuptured = false;
	LastHitZone = EMAZombieHitZone::Torso;
	bLastHitCleanHeadshot = false;
	SpottedSurvivor.Reset();
	bSpottedByFallback = false;
	NextSpotCheck = 0.0;
	LocalPhaseSeen = EMAZombieSpecialPhase::Normal;
	LocalInhaleTarget.Reset();
	UnlockMovement();

	if (bNotifyClients && CancelTarget)
	{
		OnInhaleCancelled.Broadcast(CancelTarget, EMAZombieInhaleCancelReason::PoolReset);
	}
	if (bNotifyClients && GetOwner())
	{
		GetOwner()->ForceNetUpdate();
	}
}

void UMAZombieSpecialAbilities::ResetForPool()
{
	ResetLocalState(true);
}

void UMAZombieSpecialAbilities::OnRep_Phase()
{
	// Deliberately empty: the phase/target/reason properties of one bunch land together, and the transition
	// delegates fire from CheckLocalPhaseTransitions in the tick after, when every value is final (a cancel clears
	// InhaleTarget in the same bunch that flips the phase, so OnRep would have to guess the survivor).
}

void UMAZombieSpecialAbilities::CheckLocalPhaseTransitions()
{
	if (Phase == LocalPhaseSeen)
	{
		return;
	}
	if (Phase == EMAZombieSpecialPhase::Inhaling)
	{
		LocalInhaleTarget = InhaleTarget.Get();
		OnInhaleStarted.Broadcast(InhaleTarget.Get());
	}
	else if (Phase == EMAZombieSpecialPhase::Normal && LocalPhaseSeen == EMAZombieSpecialPhase::Inhaling)
	{
		// A completed shriek goes to CoolingDown (and announces itself through OnRep_Shriek), so Inhaling -> Normal
		// is always a cancel; the survivor comes from the remembered target, already cleared by the bunch.
		OnInhaleCancelled.Broadcast(LocalInhaleTarget.Get(), LastInhaleCancelReason);
	}
	if (Phase != EMAZombieSpecialPhase::Inhaling)
	{
		LocalInhaleTarget.Reset();
	}
	LocalPhaseSeen = Phase;
}

void UMAZombieSpecialAbilities::OnRep_Shriek()
{
	if (ShriekSerial == LocalShriekSeen)
	{
		return;
	}
	LocalShriekSeen = ShriekSerial;
	if (GetNetMode() != NM_DedicatedServer)
	{
		OnShriekPerformed.Broadcast(ShriekLocation, ShriekRadiusMeters);
	}
}

void UMAZombieSpecialAbilities::OnRep_Rupture()
{
	if (RuptureSerial == LocalRuptureSeen)
	{
		return;
	}
	LocalRuptureSeen = RuptureSerial;
	if (bRuptured)
	{
		FireRuptureLocally();
	}
}
