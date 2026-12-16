#include "Zombies/Attacks/MAZombieCombatComponent.h"

#include "AbilitySystemComponent.h"
#include "AbilitySystemInterface.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Net/UnrealNetwork.h"
#include "Zombies/AI/MAZombieAIController.h"
#include "Zombies/Body/MAZombieAttributeSet.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"

UMAZombieCombatComponent::UMAZombieCombatComponent()
{
	PrimaryComponentTick.bCanEverTick = true; // bind retry + the grapple speed lock; a free zombie falls straight through
	SetIsReplicatedByDefault(true);
}

void UMAZombieCombatComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UMAZombieCombatComponent, bIsGrappling);
	DOREPLIFETIME(UMAZombieCombatComponent, GrappledSurvivor);
	DOREPLIFETIME(UMAZombieCombatComponent, GrappleEndsAt);
	DOREPLIFETIME(UMAZombieCombatComponent, LastAttackKind);
	DOREPLIFETIME(UMAZombieCombatComponent, AttackSerial);
}

AMAZombieCharacter* UMAZombieCombatComponent::GetZombie() const
{
	return Cast<AMAZombieCharacter>(GetOwner());
}

float UMAZombieCombatComponent::NowSeconds() const
{
	const UWorld* World = GetWorld();
	return World ? static_cast<float>(World->GetTimeSeconds()) : 0.f;
}

bool UMAZombieCombatComponent::CanAct() const
{
	const AMAZombieCharacter* Zombie = GetZombie();
	if (!Zombie || !Zombie->HasAuthority() || Zombie->IsDead() || Zombie->IsKnockedDown() || Zombie->IsGettingUp())
	{
		return false;
	}
	return true;
}

void UMAZombieCombatComponent::BeginPlay()
{
	Super::BeginPlay();
	BindDamageComponent();
	if (AMAZombieCharacter* Zombie = GetZombie())
	{
		if (AMAZombieAIController* Controller = Cast<AMAZombieAIController>(Zombie->GetController()))
		{
			BindToAIController(Controller);
		}
	}
}

void UMAZombieCombatComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	// A zombie destroyed (or the world torn down) mid-hold must let its survivor go, or the survivor's lock would stick.
	if (GetOwner() && GetOwner()->HasAuthority() && bIsGrappling)
	{
		EndGrapple(EMAGrappleBreakReason::Ended, false, false);
	}
	UnbindAll();
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(GrappleTimer);
	}
	Super::EndPlay(Reason);
}

void UMAZombieCombatComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	AMAZombieCharacter* Zombie = GetZombie();
	if (!Zombie)
	{
		return;
	}
	if (!bBoundController)
	{
		if (AMAZombieAIController* Controller = Cast<AMAZombieAIController>(Zombie->GetController()))
		{
			BindToAIController(Controller);
		}
	}
	if (!Zombie->HasAuthority())
	{
		return;
	}
	if (!bBoundDamage)
	{
		BindDamageComponent();
	}
	if (bIsGrappling)
	{
		if (Zombie->IsDead())
		{
			BreakGrapple(EMAGrappleBreakReason::GrapplerDied);
			return;
		}
		if (UCharacterMovementComponent* Movement = Zombie->GetCharacterMovement())
		{
			if (!FMath::IsNearlyZero(Movement->MaxWalkSpeed) || !FMath::IsNearlyZero(Movement->MaxWalkSpeedCrouched))
			{
				Movement->MaxWalkSpeed = 0.f;
				Movement->MaxWalkSpeedCrouched = 0.f;
			}
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Binding

void UMAZombieCombatComponent::BindToAIController(AMAZombieAIController* Controller)
{
	if (!Controller)
	{
		return;
	}
	if (bBoundController && BoundController.Get() == Controller)
	{
		return;
	}
	if (AMAZombieAIController* Old = BoundController.Get())
	{
		Old->OnTargetInAttackRange.RemoveDynamic(this, &UMAZombieCombatComponent::HandleTargetInAttackRange);
	}
	BoundController = Controller;
	Controller->OnTargetInAttackRange.AddDynamic(this, &UMAZombieCombatComponent::HandleTargetInAttackRange);
	bBoundController = true;
}

void UMAZombieCombatComponent::BindDamageComponent()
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
	Damage->OnZoneHit.AddDynamic(this, &UMAZombieCombatComponent::HandleZombieHit);
	Damage->OnKnockdown.AddDynamic(this, &UMAZombieCombatComponent::HandleZombieKnockdown);
	Zombie->OnDied.AddDynamic(this, &UMAZombieCombatComponent::HandleZombieDied);
	bBoundDamage = true;
}

void UMAZombieCombatComponent::UnbindAll()
{
	if (AMAZombieAIController* Controller = BoundController.Get())
	{
		Controller->OnTargetInAttackRange.RemoveDynamic(this, &UMAZombieCombatComponent::HandleTargetInAttackRange);
	}
	BoundController.Reset();
	bBoundController = false;

	if (AMAZombieCharacter* Zombie = GetZombie())
	{
		if (UMAZombieDamageComponent* Damage = Zombie->GetDamageComponent())
		{
			Damage->OnZoneHit.RemoveDynamic(this, &UMAZombieCombatComponent::HandleZombieHit);
			Damage->OnKnockdown.RemoveDynamic(this, &UMAZombieCombatComponent::HandleZombieKnockdown);
		}
		Zombie->OnDied.RemoveDynamic(this, &UMAZombieCombatComponent::HandleZombieDied);
	}
	bBoundDamage = false;
}

void UMAZombieCombatComponent::HandleZombieHit(EMAZombieHitZone Zone, float HealthDamage, bool bArmorDeflected)
{
	// Any bullet or melee hit that reached the damage component (its OnZoneHit) breaks the hold at once.
	if (bIsGrappling)
	{
		BreakGrapple(EMAGrappleBreakReason::Hit);
	}
}

void UMAZombieCombatComponent::HandleZombieKnockdown(FName Bone, FVector Impulse)
{
	if (bIsGrappling)
	{
		BreakGrapple(EMAGrappleBreakReason::Knockdown);
	}
}

void UMAZombieCombatComponent::HandleZombieDied(AMAZombieCharacter* Zombie)
{
	if (bIsGrappling)
	{
		BreakGrapple(EMAGrappleBreakReason::GrapplerDied);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Helpers

bool UMAZombieCombatComponent::ResolveSurvivor(AActor* Target, UMASurvivorAttributeSet*& OutAttributes)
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
		// An attribute set is a subobject of the ability system, not a component: ask the ability system.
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

bool UMAZombieCombatComponent::IsFrenzied() const
{
	if (const AMAZombieAIController* Controller = BoundController.Get())
	{
		if (Controller->GetBrainSnapshot().AngerState == EMAZombieAngerState::Frenzied)
		{
			return true;
		}
	}
	const AMAZombieCharacter* Zombie = GetZombie();
	const UMAZombieAttributeSet* Attributes = Zombie ? Zombie->GetAttributes() : nullptr;
	return Attributes && Attributes->GetAnger() >= FrenziedAngerLevel;
}

bool UMAZombieCombatComponent::CanClawSwipeNow() const
{
	const AMAZombieCharacter* Zombie = GetZombie();
	return Zombie && Zombie->GetClawArmCount() > 0 && NowSeconds() >= NextClawTime;
}

float UMAZombieCombatComponent::GetClawCooldownRemaining() const
{
	return FMath::Max(0.f, static_cast<float>(NextClawTime - NowSeconds()));
}

bool UMAZombieCombatComponent::CanGrappleNow() const
{
	return !bIsGrappling && NowSeconds() >= NextGrappleTime;
}

bool UMAZombieCombatComponent::SweepHitsSurvivor(const FVector& CentreA, const FVector& CentreB, const FVector& Axis, float RadiusCm, float HalfLengthCm, AActor*& OutVictim)
{
	OutVictim = nullptr;
	UWorld* World = GetWorld();
	AActor* Owner = GetOwner();
	if (!World || !Owner)
	{
		return false;
	}
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MAZombieAttackSweep), /*bTraceComplex=*/false, Owner);
	Params.bReturnPhysicalMaterial = false;
	TArray<AActor*> Attached;
	Owner->GetAttachedActors(Attached);
	Params.AddIgnoredActors(Attached);

	const FCollisionShape Shape = FCollisionShape::MakeCapsule(RadiusCm, HalfLengthCm);
	const FQuat Rotation = FRotationMatrix::MakeFromZ(Axis).ToQuat();

	FHitResult Hit;
	if (!World->SweepSingleByChannel(Hit, CentreA, CentreB, Rotation, ECC_Pawn, Shape, Params))
	{
		return false;
	}
	AActor* Actor = Hit.GetActor();
	if (!Actor || Actor == Owner)
	{
		return false;
	}
	UMASurvivorAttributeSet* Attributes = nullptr;
	if (!ResolveSurvivor(Actor, Attributes))
	{
		return false; // a wall, another zombie, clutter: the swipe stops there
	}
	OutVictim = Actor;
	return true;
}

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
}

// ---------------------------------------------------------------------------------------------------------------------
// The attack hook and the three attacks

void UMAZombieCombatComponent::HandleTargetInAttackRange(AMAZombieCharacter* Zombie, AActor* Target)
{
	if (!CanAct() || bIsGrappling || !Target)
	{
		return;
	}
	AMAZombieCharacter* Self = GetZombie();
	if (!Self || (Zombie && Zombie != Self))
	{
		return;
	}
	const float Distance = FlatDistance(Self->GetActorLocation(), Target->GetActorLocation());
	if (Self->IsCrawler() && Distance <= AnkleRangeCm)
	{
		TryAnkleBite(Target);
		return;
	}
	if (TryBiteGrapple(Target))
	{
		return;
	}
	TryClawSwipe(Target);
}

bool UMAZombieCombatComponent::TryClawSwipe(AActor* Target)
{
	if (!CanAct() || bIsGrappling || !Target)
	{
		return false;
	}
	AMAZombieCharacter* Zombie = GetZombie();
	if (Zombie->GetClawArmCount() <= 0)
	{
		return false; // no intact arm, no claw (the zombie can only lunge and bite, P045)
	}
	const float Now = NowSeconds();
	if (Now < NextClawTime)
	{
		return false;
	}
	UMASurvivorAttributeSet* AttributesOfTarget = nullptr;
	if (!ResolveSurvivor(Target, AttributesOfTarget))
	{
		return false;
	}
	const float Distance = FlatDistance(Zombie->GetActorLocation(), Target->GetActorLocation());
	if (Distance > ClawRangeCm)
	{
		return false;
	}
	const FVector Forward = FlatForward(Zombie);
	FVector ToTarget = Target->GetActorLocation() - Zombie->GetActorLocation();
	ToTarget.Z = 0.f;
	ToTarget = ToTarget.GetSafeNormal();
	if (!ToTarget.IsNearlyZero() && FVector::DotProduct(Forward, ToTarget) < 0.2f)
	{
		return false; // swung the wrong way: an animation notify will land it when the hand is round
	}

	NextClawTime = Now + ClawCooldownSeconds;
	bool bLeftArm = false;
	if (Zombie->CanClaw(true) && Zombie->CanClaw(false))
	{
		bLeftArm = bNextClawLeft;
		bNextClawLeft = !bNextClawLeft;
	}
	else
	{
		bLeftArm = Zombie->CanClaw(true);
	}

	// One swept capsule: from the swinging hand, across the victim's chest, along the zombie's forward.
	const FVector Right = Zombie->GetActorRightVector().GetSafeNormal2D();
	const float ShoulderHeight = Zombie->IsCrawler() ? 45.f : 125.f;
	const FVector Centre = Zombie->GetActorLocation() + FVector(0.f, 0.f, ShoulderHeight);
	const float Reach = FMath::Clamp(Distance, 70.f, 160.f);
	const FVector Start = Centre + Forward * (Reach * 0.55f) + Right * (bLeftArm ? -55.f : 55.f);
	const FVector End = Target->GetActorLocation() + FVector(0.f, 0.f, 110.f) - Forward * 10.f + Right * (bLeftArm ? 55.f : -55.f);

	AActor* Victim = nullptr;
	const bool bHit = SweepHitsSurvivor(Start, End, Forward, ClawSweepRadiusCm, ClawSweepHalfLengthCm, Victim);

	float Taken = 0.f;
	if (bHit && Victim)
	{
		UMASurvivorAttributeSet* VictimAttributes = nullptr;
		ResolveSurvivor(Victim, VictimAttributes);
		float Damage = 0.f;
		if (const UMAZombieAttributeSet* Mine = Zombie->GetAttributes())
		{
			Damage = Mine->GetClawDamage();
		}
		if (Damage <= 0.f)
		{
			const UMAZombieArchetypeData* Data = Zombie->GetArchetypeData();
			Damage = Data ? Data->ClawDamage : 10.f;
		}
		if (VictimAttributes && Damage > 0.f)
		{
			Taken = VictimAttributes->ApplyWound(Damage, EMAWoundKind::Claw);
			if (FMath::FRand() < VictimAttributes->Tuning.ClawBleedChance)
			{
				VictimAttributes->SetBleeding(true);
			}
		}
		if (UMASurvivorGrappleComponent* Grapple = UMASurvivorGrappleComponent::FindOn(Victim))
		{
			Grapple->NotifyCameraPunch(ClawCameraPunch, Forward);
		}
	}

	LastAttackKind = EMAZombieCombatAttackKind::Claw;
	++AttackSerial;
	if (AActor* Owner = GetOwner())
	{
		Owner->ForceNetUpdate();
	}
	OnAttackPerformed.Broadcast(EMAZombieCombatAttackKind::Claw, bHit ? Victim : Target, Taken);
	return true;
}

bool UMAZombieCombatComponent::TryAnkleBite(AActor* Target)
{
	if (!CanAct() || bIsGrappling || !Target)
	{
		return false;
	}
	AMAZombieCharacter* Zombie = GetZombie();
	if (!Zombie->IsCrawler())
	{
		return false;
	}
	const float Now = NowSeconds();
	if (Now < NextAnkleTime)
	{
		return false;
	}
	UMASurvivorAttributeSet* AttributesOfTarget = nullptr;
	if (!ResolveSurvivor(Target, AttributesOfTarget))
	{
		return false;
	}
	const float Distance = FlatDistance(Zombie->GetActorLocation(), Target->GetActorLocation());
	if (Distance > AnkleRangeCm)
	{
		return false;
	}
	const FVector Forward = FlatForward(Zombie);
	FVector ToTarget = Target->GetActorLocation() - Zombie->GetActorLocation();
	ToTarget.Z = 0.f;
	ToTarget = ToTarget.GetSafeNormal();
	if (!ToTarget.IsNearlyZero() && FVector::DotProduct(Forward, ToTarget) <= 0.f)
	{
		return false;
	}

	NextAnkleTime = Now + AnkleCooldownSeconds;

	// A low swept capsule at the ankles.
	const FVector Start = Zombie->GetActorLocation() + Forward * 35.f + FVector(0.f, 0.f, 30.f);
	const FVector End = Target->GetActorLocation() + FVector(0.f, 0.f, 25.f) - Forward * 5.f;
	AActor* Victim = nullptr;
	const bool bHit = SweepHitsSurvivor(Start, End, Forward, 16.f, 20.f, Victim);

	float Taken = 0.f;
	if (bHit && Victim)
	{
		UMASurvivorAttributeSet* VictimAttributes = nullptr;
		ResolveSurvivor(Victim, VictimAttributes);
		float BiteDamage = 0.f;
		if (const UMAZombieAttributeSet* Mine = Zombie->GetAttributes())
		{
			BiteDamage = Mine->GetBiteDamage();
		}
		if (BiteDamage <= 0.f)
		{
			const UMAZombieArchetypeData* Data = Zombie->GetArchetypeData();
			BiteDamage = Data ? Data->BiteDamage : 15.f;
		}
		// Bite kind through P104: Trauma and Health, no Infection and no bleeding (that is the neck bite's).
		if (VictimAttributes && BiteDamage > 0.f)
		{
			Taken = VictimAttributes->ApplyWound(BiteDamage * AnkleDamageScale, EMAWoundKind::Bite);
		}
		if (UMASurvivorGrappleComponent* Grapple = UMASurvivorGrappleComponent::FindOn(Victim))
		{
			Grapple->ApplyAnkleSlow(AnkleSlowScale, AnkleSlowSeconds);
			Grapple->NotifyCameraPunch(AnkleCameraPunch, Forward);
		}
	}

	LastAttackKind = EMAZombieCombatAttackKind::AnkleBite;
	++AttackSerial;
	if (AActor* Owner = GetOwner())
	{
		Owner->ForceNetUpdate();
	}
	OnAttackPerformed.Broadcast(EMAZombieCombatAttackKind::AnkleBite, bHit ? Victim : Target, Taken);
	return true;
}

bool UMAZombieCombatComponent::TryBiteGrapple(AActor* Target)
{
	if (!CanAct() || bIsGrappling || !Target)
	{
		return false;
	}
	AMAZombieCharacter* Zombie = GetZombie();
	if (Zombie->IsCrawler())
	{
		return false; // crawlers bite ankles, they do not lock necks
	}
	UMASurvivorAttributeSet* Attributes = nullptr;
	if (!ResolveSurvivor(Target, Attributes))
	{
		return false;
	}
	UMASurvivorGrappleComponent* Grapple = UMASurvivorGrappleComponent::FindOn(Target);
	if (!Grapple || Grapple->IsGrappled())
	{
		return false;
	}
	if (NowSeconds() < NextGrappleTime || Grapple->IsGrappleImmune())
	{
		return false;
	}

	const float Distance = FlatDistance(Zombie->GetActorLocation(), Target->GetActorLocation());
	bool bEligible = false;
	if (IsFrenzied())
	{
		bEligible = Distance <= GrappleRangeCm;
	}
	else if (Distance <= FrontLungeRangeCm)
	{
		const FVector Forward = FlatForward(Zombie);
		FVector ToTarget = Target->GetActorLocation() - Zombie->GetActorLocation();
		ToTarget.Z = 0.f;
		ToTarget = ToTarget.GetSafeNormal();
		bEligible = ToTarget.IsNearlyZero() || FVector::DotProduct(Forward, ToTarget) >= FrontLungeDot;
	}
	if (!bEligible)
	{
		return false;
	}

	BeginGrapple(Target);
	return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// Grapple lifecycle

void UMAZombieCombatComponent::BeginGrapple(AActor* Survivor)
{
	AMAZombieCharacter* Zombie = GetZombie();
	UMASurvivorGrappleComponent* Grapple = UMASurvivorGrappleComponent::FindOn(Survivor);
	if (!Zombie || !Survivor || !Grapple)
	{
		return;
	}

	// Face the victim, cache the speeds the lock is about to zero, then lunge in and lock.
	const FVector ToSurvivor = Survivor->GetActorLocation() - Zombie->GetActorLocation();
	const FRotator Facing(0.f, ToSurvivor.Rotation().Yaw, 0.f);
	Zombie->SetActorRotation(Facing);
	const FVector Forward = Facing.Vector().GetSafeNormal2D();

	bIsGrappling = true;
	GrappledSurvivor = Survivor;
	GrappleEndsAt = NowSeconds() + GrappleDurationSeconds;
	LastAttackKind = EMAZombieCombatAttackKind::Grapple;
	++AttackSerial;

	if (UCharacterMovementComponent* Movement = Zombie->GetCharacterMovement())
	{
		PreGrappleWalk = Movement->MaxWalkSpeed;
		PreGrappleCrouched = Movement->MaxWalkSpeedCrouched;
		bHasPreGrappleSpeed = true;
		Movement->StopMovementImmediately();
		if (GrappleLungeSpeedCmS > 0.f)
		{
			Zombie->LaunchCharacter(Forward * GrappleLungeSpeedCmS, false, false);
		}
		Movement->MaxWalkSpeed = 0.f;
		Movement->MaxWalkSpeedCrouched = 0.f;
	}

	Grapple->AuthorityBeginGrapple(Zombie, GrappleDurationSeconds);

	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().SetTimer(GrappleTimer, this, &UMAZombieCombatComponent::ExpireGrapple, FMath::Max(GrappleDurationSeconds, 0.05f), false);
	}
	OnGrappleStarted.Broadcast(Survivor);
	Zombie->ForceNetUpdate();
}

void UMAZombieCombatComponent::BreakGrapple(EMAGrappleBreakReason Reason)
{
	if (!bIsGrappling)
	{
		return;
	}
	if (Reason == EMAGrappleBreakReason::BiteLanded)
	{
		ExpireGrapple();
		return;
	}
	const bool bGrantImmunity = Reason == EMAGrappleBreakReason::TappedOut || Reason == EMAGrappleBreakReason::Hit
		|| Reason == EMAGrappleBreakReason::Knockdown || Reason == EMAGrappleBreakReason::GrapplerDied;
	EndGrapple(Reason, bGrantImmunity, Reason == EMAGrappleBreakReason::TappedOut);
}

void UMAZombieCombatComponent::EndGrapple(EMAGrappleBreakReason Reason, bool bGrantImmunity, bool bApplyShove)
{
	AActor* Survivor = GrappledSurvivor.Get();
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(GrappleTimer);
	}
	// Clear our own state before any call that can re-enter (the shove's poise can knock this zombie down).
	bIsGrappling = false;
	GrappledSurvivor = nullptr;
	GrappleEndsAt = 0.f;
	NextGrappleTime = NowSeconds() + GrappleCooldownSeconds;

	if (AMAZombieCharacter* Zombie = GetZombie())
	{
		if (bHasPreGrappleSpeed)
		{
			if (UCharacterMovementComponent* Movement = Zombie->GetCharacterMovement())
			{
				Movement->MaxWalkSpeed = PreGrappleWalk;
				Movement->MaxWalkSpeedCrouched = PreGrappleCrouched;
			}
			bHasPreGrappleSpeed = false;
		}
	}

	if (Survivor)
	{
		if (UMASurvivorGrappleComponent* Grapple = UMASurvivorGrappleComponent::FindOn(Survivor))
		{
			Grapple->AuthorityEndGrapple(Reason, bGrantImmunity);
		}
	}
	if (bApplyShove && Survivor)
	{
		ShoveZombieOff(Survivor);
	}
	if (GetOwner())
	{
		GetOwner()->ForceNetUpdate();
	}
	OnGrappleEnded.Broadcast(Survivor, Reason, Reason == EMAGrappleBreakReason::BiteLanded);
}

void UMAZombieCombatComponent::ExpireGrapple()
{
	if (!bIsGrappling)
	{
		return;
	}
	AActor* Survivor = GrappledSurvivor.Get();
	AMAZombieCharacter* Zombie = GetZombie();
	UMASurvivorAttributeSet* Attributes = nullptr;
	float Taken = 0.f;
	if (Survivor && Zombie && ResolveSurvivor(Survivor, Attributes))
	{
		Taken = LandNeckBite(Survivor, Attributes); // partial taps do not save: this is the failure case (0 Stamina included)
	}
	EndGrapple(EMAGrappleBreakReason::BiteLanded, false, false);
	if (Survivor)
	{
		OnAttackPerformed.Broadcast(EMAZombieCombatAttackKind::Grapple, Survivor, Taken);
	}
}

float UMAZombieCombatComponent::LandNeckBite(AActor* Survivor, UMASurvivorAttributeSet* Attributes)
{
	AMAZombieCharacter* Zombie = GetZombie();
	if (!Zombie || !Survivor || !Attributes)
	{
		return 0.f;
	}
	float BiteDamage = 0.f;
	if (const UMAZombieAttributeSet* Mine = Zombie->GetAttributes())
	{
		BiteDamage = Mine->GetBiteDamage();
	}
	if (BiteDamage <= 0.f)
	{
		const UMAZombieArchetypeData* Data = Zombie->GetArchetypeData();
		BiteDamage = Data ? Data->BiteDamage : 15.f;
	}
	// The heavy one, through P104: Health, Trauma (the Bite share), Infection and bleeding in one wound.
	const float Taken = Attributes->ApplyBite(BiteDamage * NeckBiteDamageScale);
	if (UMASurvivorGrappleComponent* Grapple = UMASurvivorGrappleComponent::FindOn(Survivor))
	{
		Grapple->NotifyCameraPunch(NeckBiteCameraPunch, FlatForward(Zombie));
	}
	LastAttackKind = EMAZombieCombatAttackKind::Grapple;
	++AttackSerial;
	return Taken;
}

void UMAZombieCombatComponent::ShoveZombieOff(AActor* Survivor)
{
	AMAZombieCharacter* Zombie = GetZombie();
	if (!Zombie || Zombie->IsDead())
	{
		return;
	}
	FVector Away = Zombie->GetActorLocation() - Survivor->GetActorLocation();
	Away.Z = 0.f;
	Away = Away.GetSafeNormal();
	if (Away.IsNearlyZero())
	{
		Away = -FlatForward(Zombie);
	}
	Zombie->LaunchCharacter(Away * BreakShoveSpeedCmS + FVector(0.f, 0.f, BreakShoveUpCmS), false, false);
	if (UMAZombieDamageComponent* Damage = Zombie->GetDamageComponent())
	{
		Damage->AddPoiseDamage(BreakShovePoiseDamage, FName(TEXT("spine_02")), Away);
	}
}

void UMAZombieCombatComponent::ResetForPool()
{
	if (bIsGrappling)
	{
		EndGrapple(EMAGrappleBreakReason::Ended, false, false);
	}
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(GrappleTimer);
	}
	NextClawTime = -1000.0;
	NextAnkleTime = -1000.0;
	NextGrappleTime = -1000.0;
	bNextClawLeft = true;
	LastAttackKind = EMAZombieCombatAttackKind::None;
	++AttackSerial;
	if (GetOwner())
	{
		GetOwner()->ForceNetUpdate();
	}
}

void UMAZombieCombatComponent::OnRep_Grapple()
{
	// Clients read the replicated grapple state (IsGrappling/GetGrappledSurvivor/GetLastAttack) for animation;
	// the authority's movement replication already carries the lock, so there is nothing to apply here.
}
