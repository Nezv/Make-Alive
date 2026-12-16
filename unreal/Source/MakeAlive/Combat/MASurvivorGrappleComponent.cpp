#include "Combat/MASurvivorGrappleComponent.h"

#include "AbilitySystemComponent.h"
#include "AbilitySystemInterface.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Pawn.h"
#include "Net/UnrealNetwork.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Zombies/Attacks/MAZombieCombatComponent.h"

UMASurvivorGrappleComponent::UMASurvivorGrappleComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	SetIsReplicatedByDefault(true);
}

void UMASurvivorGrappleComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UMASurvivorGrappleComponent, bIsGrappled);
	DOREPLIFETIME(UMASurvivorGrappleComponent, GrapplingZombie);
	DOREPLIFETIME(UMASurvivorGrappleComponent, GrappleEndsAt);
	DOREPLIFETIME(UMASurvivorGrappleComponent, LastGrappleBreakReason);
	DOREPLIFETIME(UMASurvivorGrappleComponent, StruggleTapCount);
	DOREPLIFETIME(UMASurvivorGrappleComponent, GrappleImmuneUntil);
	DOREPLIFETIME(UMASurvivorGrappleComponent, SlowScale);
	DOREPLIFETIME(UMASurvivorGrappleComponent, SlowEndsAt);
	DOREPLIFETIME(UMASurvivorGrappleComponent, CameraPunchSerial);
	DOREPLIFETIME(UMASurvivorGrappleComponent, CameraPunchPower);
	DOREPLIFETIME(UMASurvivorGrappleComponent, CameraPunchDirection);
}

float UMASurvivorGrappleComponent::NowSeconds() const
{
	const UWorld* World = GetWorld();
	return World ? static_cast<float>(World->GetTimeSeconds()) : 0.f;
}

APawn* UMASurvivorGrappleComponent::GetPawn() const
{
	return Cast<APawn>(GetOwner());
}

void UMASurvivorGrappleComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	ApplySpeedOverride(); // cheap early-out when free and not slowed; owns the speeds whenever either holds
}

// ---------------------------------------------------------------------------------------------------------------------
// Speed override: the grapple lock (0) and the ankle slow (SlowScale) over whatever the pawn last set.

void UMASurvivorGrappleComponent::ApplySpeedOverride()
{
	ACharacter* Pawn = Cast<ACharacter>(GetOwner());
	if (!Pawn)
	{
		return;
	}
	UCharacterMovementComponent* Movement = Pawn->GetCharacterMovement();
	if (!Movement)
	{
		return;
	}

	float Scale = 1.f;
	if (bIsGrappled)
	{
		Scale = 0.f;
	}
	else if (IsSlowed())
	{
		Scale = FMath::Clamp(SlowScale, 0.05f, 1.f);
	}
	if (Scale >= 0.999f && !bSpeedOverrideApplied)
	{
		return; // free and unslowed: the pawn's own speeds stand
	}

	const float CurrentWalk = Movement->MaxWalkSpeed;
	const float CurrentCrouched = Movement->MaxWalkSpeedCrouched;
	if (!bHasCachedBase || !FMath::IsNearlyEqual(CurrentWalk, LastAppliedWalk, 0.5f) || !FMath::IsNearlyEqual(CurrentCrouched, LastAppliedCrouched, 0.5f))
	{
		// First lock, or the pawn changed its bases under us (sprint, crouch, Exhausted, stagger -- all through
		// ApplyGroundSpeed): what is on the movement component now is the base to scale.
		CachedBaseWalk = CurrentWalk;
		CachedBaseCrouched = CurrentCrouched;
		bHasCachedBase = true;
	}

	const float NewWalk = CachedBaseWalk * Scale;
	const float NewCrouched = CachedBaseCrouched * Scale;
	Movement->MaxWalkSpeed = NewWalk;
	Movement->MaxWalkSpeedCrouched = NewCrouched;
	LastAppliedWalk = NewWalk;
	LastAppliedCrouched = NewCrouched;

	if (Scale <= 0.001f && (Pawn->HasAuthority() || Pawn->IsLocallyControlled()))
	{
		Movement->StopMovementImmediately(); // locked: no sliding out of the hold on the authority or the owning client
	}

	if (Scale >= 0.999f)
	{
		bSpeedOverrideApplied = false;
		bHasCachedBase = false;
		CachedBaseWalk = 0.f;
		CachedBaseCrouched = 0.f;
	}
	else
	{
		bSpeedOverrideApplied = true;
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Struggle taps

bool UMASurvivorGrappleComponent::RequestStruggleTap()
{
	if (!bIsGrappled)
	{
		return false;
	}
	if (GetOwner() && GetOwner()->HasAuthority())
	{
		return ProcessStruggleTap();
	}
	Server_RequestStruggleTap();
	return true; // the server decides whether it counted (OnStruggleProgress / OnGrappleEnded tell the result)
}

void UMASurvivorGrappleComponent::Server_RequestStruggleTap_Implementation()
{
	ProcessStruggleTap();
}

bool UMASurvivorGrappleComponent::ProcessStruggleTap()
{
	AActor* Owner = GetOwner();
	if (!Owner || !Owner->HasAuthority() || !bIsGrappled)
	{
		return false;
	}

	ASurvivorCharacter* Survivor = Cast<ASurvivorCharacter>(Owner);
	UMASurvivorAttributeSet* Attributes = Survivor ? Survivor->GetAttributes() : nullptr;
	if (!Attributes)
	{
		if (const IAbilitySystemInterface* Interface = Cast<IAbilitySystemInterface>(Owner))
		{
			if (UAbilitySystemComponent* Abilities = Interface->GetAbilitySystemComponent())
			{
				for (UAttributeSet* Set : Abilities->GetSpawnedAttributes())
				{
					if (UMASurvivorAttributeSet* Found = Cast<UMASurvivorAttributeSet>(Set))
					{
						Attributes = Found;
						break;
					}
				}
			}
		}
	}

	// P105/P104 rules the plan states outright: no stamina (or Exhausted) means the tap never counts.
	if (Survivor && Survivor->IsExhausted())
	{
		return false;
	}
	if (Attributes && Attributes->GetStamina() <= 0.f)
	{
		return false;
	}
	if (Survivor)
	{
		if (!Survivor->SpendStamina(StruggleTapStaminaCost))
		{
			return false; // cannot pay: the tap is wasted (it may have just tipped the survivor into Exhausted)
		}
	}
	else if (Attributes)
	{
		// A pawn with survivor vitals but not the survivor class: spend the same attribute directly.
		if (Attributes->GetStamina() < StruggleTapStaminaCost)
		{
			return false;
		}
		const IAbilitySystemInterface* Interface = Cast<IAbilitySystemInterface>(Owner);
		if (UAbilitySystemComponent* Abilities = Interface ? Interface->GetAbilitySystemComponent() : nullptr)
		{
			Abilities->ApplyModToAttribute(UMASurvivorAttributeSet::GetStaminaAttribute(), EGameplayModOp::Additive, -StruggleTapStaminaCost);
		}
	}

	++StruggleTapCount;
	OnStruggleProgress.Broadcast(StruggleTapCount, StruggleTapsToBreak);
	Owner->ForceNetUpdate();

	if (StruggleTapCount >= StruggleTapsToBreak)
	{
		if (AActor* Zombie = GrapplingZombie.Get())
		{
			if (UMAZombieCombatComponent* Combat = UMAZombieCombatComponent::FindOn(Zombie))
			{
				Combat->BreakGrapple(EMAGrappleBreakReason::TappedOut); // the zombie side shoves and lets go
			}
		}
	}
	return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// Grapple lifecycle (driven by the zombie combat component on the server)

void UMASurvivorGrappleComponent::AuthorityBeginGrapple(AActor* Zombie, float DurationSeconds)
{
	AActor* Owner = GetOwner();
	if (!Owner || !Owner->HasAuthority() || !Zombie)
	{
		return;
	}
	bIsGrappled = true;
	GrapplingZombie = Zombie;
	StruggleTapCount = 0;
	GrappleEndsAt = NowSeconds() + FMath::Max(DurationSeconds, 0.f);
	LastGrappleBreakReason = EMAGrappleBreakReason::None;
	bLocalGrappled = true;
	LocalGrappler = Zombie;
	ApplySpeedOverride();
	OnGrappleStarted.Broadcast(Zombie);
	Owner->ForceNetUpdate();
}

void UMASurvivorGrappleComponent::AuthorityEndGrapple(EMAGrappleBreakReason Reason, bool bGrantImmunity)
{
	AActor* Owner = GetOwner();
	if (!Owner || !Owner->HasAuthority())
	{
		return;
	}
	AActor* Zombie = GrapplingZombie.Get();
	if (!Zombie)
	{
		Zombie = LocalGrappler.Get();
	}
	bIsGrappled = false;
	GrapplingZombie = nullptr;
	StruggleTapCount = 0;
	GrappleEndsAt = 0.f;
	LastGrappleBreakReason = Reason;
	bLocalGrappled = false;
	LocalGrappler.Reset();
	if (bGrantImmunity)
	{
		GrantGrappleImmunity();
	}
	ApplySpeedOverride(); // back to the cached bases (or the ankle slow, if one is running under the grapple)
	OnGrappleEnded.Broadcast(Zombie, Reason, Reason == EMAGrappleBreakReason::BiteLanded);
	Owner->ForceNetUpdate();
}

void UMASurvivorGrappleComponent::GrantGrappleImmunity()
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}
	GrappleImmuneUntil = NowSeconds() + FMath::Max(GrappleImmunitySeconds, 0.f);
	GetOwner()->ForceNetUpdate();
}

bool UMASurvivorGrappleComponent::IsGrappleImmune() const
{
	return GrappleImmuneUntil > 0.f && NowSeconds() < GrappleImmuneUntil;
}

float UMASurvivorGrappleComponent::GetGrappleImmunityRemaining() const
{
	return FMath::Max(0.f, GrappleImmuneUntil - NowSeconds());
}

// ---------------------------------------------------------------------------------------------------------------------
// Ankle slow and camera punch

void UMASurvivorGrappleComponent::ApplyAnkleSlow(float Scale, float DurationSeconds)
{
	AActor* Owner = GetOwner();
	if (!Owner || !Owner->HasAuthority())
	{
		return;
	}
	SlowScale = FMath::Clamp(Scale, 0.05f, 1.f);
	// A refresh never shortens a slow already running.
	SlowEndsAt = FMath::Max(SlowEndsAt, NowSeconds() + FMath::Max(DurationSeconds, 0.f));
	ApplySpeedOverride();
	Owner->ForceNetUpdate();
}

void UMASurvivorGrappleComponent::NotifyCameraPunch(float Power, const FVector& Direction)
{
	AActor* Owner = GetOwner();
	if (!Owner || !Owner->HasAuthority())
	{
		return;
	}
	CameraPunchPower = FMath::Clamp(Power, 0.f, 1.f);
	CameraPunchDirection = Direction.GetSafeNormal();
	++CameraPunchSerial;
	Owner->ForceNetUpdate();
	FireCameraPunchIfLocal(); // a listen host's own pawn: OnRep never fires for its own change
}

void UMASurvivorGrappleComponent::FireCameraPunchIfLocal() const
{
	APawn* Pawn = GetPawn();
	if (Pawn && Pawn->IsLocallyControlled())
	{
		OnCameraPunch.Broadcast(CameraPunchPower, CameraPunchDirection);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Replication callbacks (clients; the authority broadcasts beside the sets above)

void UMASurvivorGrappleComponent::OnRep_GrappleState()
{
	ApplySpeedOverride();
	if (bIsGrappled && !bLocalGrappled)
	{
		bLocalGrappled = true;
		LocalGrappler = GrapplingZombie;
		OnGrappleStarted.Broadcast(GrapplingZombie.Get());
	}
	else if (!bIsGrappled && bLocalGrappled)
	{
		AActor* Zombie = LocalGrappler.Get();
		bLocalGrappled = false;
		LocalGrappler.Reset();
		OnGrappleEnded.Broadcast(Zombie, LastGrappleBreakReason, LastGrappleBreakReason == EMAGrappleBreakReason::BiteLanded);
	}
}

void UMASurvivorGrappleComponent::OnRep_Slow()
{
	ApplySpeedOverride();
}

void UMASurvivorGrappleComponent::OnRep_StruggleTaps()
{
	OnStruggleProgress.Broadcast(StruggleTapCount, StruggleTapsToBreak);
}

void UMASurvivorGrappleComponent::OnRep_CameraPunch()
{
	FireCameraPunchIfLocal();
}
