#include "Combat/MAMeleeCombatComponent.h"

#include "Audio/MASoundSettings.h"
#include "AbilitySystemComponent.h"
#include "AbilitySystemInterface.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimMontage.h"
#include "Components/CapsuleComponent.h"
#include "Components/MeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/OverlapResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Physics/MAPhysicsTypes.h"
#include "Survivor/Condition/MASurvivorSkillsComponent.h" // W004: Fighting skill + trait multipliers and XP
#include "Zombies/AI/MAAcousticSubsystem.h"
#include "Zombies/Body/MAZombieAttributeSet.h"
#include "Zombies/Body/MAZombieCharacter.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAMelee, Log, All);

namespace
{
	float SmoothStep01(float X)
	{
		X = FMath::Clamp(X, 0.f, 1.f);
		return X * X * (3.f - 2.f * X);
	}

	bool IsArmOrLeg(EMAZombieHitZone Zone)
	{
		return Zone == EMAZombieHitZone::ArmL || Zone == EMAZombieHitZone::ArmR || Zone == EMAZombieHitZone::LegL || Zone == EMAZombieHitZone::LegR;
	}

	// W004 (P108+P109): the owner's Fighting skill and trait multipliers, composed once per swing/shove/hit.
	// A pawn without them (the self-test stand-in) fights at 1x and banks no XP.
	UMASurvivorSkillsComponent* SkillsOf(const AActor* Owner) { return UMASurvivorSkillsComponent::FindOn(Owner); }
	FMASurvivorTraitModifiers TraitModsOf(const AActor* Owner)
	{
		const ASurvivorCharacter* Survivor = Cast<ASurvivorCharacter>(Owner);
		return Survivor ? Survivor->GetTraitModifiers() : FMASurvivorTraitModifiers();
	}
	float MeleePowerOf(const AActor* Owner)
	{
		UMASurvivorSkillsComponent* Skills = SkillsOf(Owner);
		return (Skills ? Skills->GetMeleePowerMultiplier() : 1.f) * TraitModsOf(Owner).MeleePowerMultiplier;
	}
	float MeleeStaminaScaleOf(const AActor* Owner)
	{
		UMASurvivorSkillsComponent* Skills = SkillsOf(Owner);
		return (Skills ? Skills->GetMeleeStaminaMultiplier() : 1.f) * TraitModsOf(Owner).StaminaCostMultiplier;
	}
}

UMAMeleeCombatComponent::UMAMeleeCombatComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
	// After the animation: the weapon's sockets are where the montage put them.
	PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
	SetIsReplicatedByDefault(true);
}

void UMAMeleeCombatComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UMAMeleeCombatComponent, EquippedWeapon);
	DOREPLIFETIME(UMAMeleeCombatComponent, Durability);
}

void UMAMeleeCombatComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UWorld* World = GetWorld())
	{
		FTimerManager& Timers = World->GetTimerManager();
		Timers.ClearTimer(WindowOpenTimer);
		Timers.ClearTimer(WindowCloseTimer);
		Timers.ClearTimer(FinishTimer);
		Timers.ClearTimer(ShoveImpactTimer);
		Timers.ClearTimer(ShoveFinishTimer);
	}
	Super::EndPlay(Reason);
}

void UMAMeleeCombatComponent::OnRep_EquippedWeapon()
{
	// Clients only mirror the weapon (the HUD, the montage choice); the swing is decided on the server.
}

// ---------------------------------------------------------------------------------------------------------------------
// Weapon

void UMAMeleeCombatComponent::SetEquippedWeapon(const UMAWeaponData* Weapon)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}
	if (Weapon && !Weapon->bIsMelee)
	{
		Weapon = nullptr;
	}
	if (EquippedWeapon)
	{
		DurabilityById.Add(EquippedWeapon->GetPrimaryAssetId().PrimaryAssetName, Durability);
	}
	ResetSwingState();
	EquippedWeapon = Weapon;
	NextCombo = 0;
	if (Weapon)
	{
		const float* Kept = DurabilityById.Find(Weapon->GetPrimaryAssetId().PrimaryAssetName);
		Durability = Kept ? *Kept : Weapon->MaxDurability;
	}
	else
	{
		Durability = 0.f;
	}
}

float UMAMeleeCombatComponent::RepairWeapon(float Amount)
{
	if (!EquippedWeapon || !GetOwner() || !GetOwner()->HasAuthority())
	{
		return GetDurability();
	}
	Durability = FMath::Clamp(Durability + Amount, 0.f, EquippedWeapon->MaxDurability);
	DurabilityById.Add(EquippedWeapon->GetPrimaryAssetId().PrimaryAssetName, Durability);
	return Durability;
}

void UMAMeleeCombatComponent::WearWeapon(float Amount)
{
	if (!EquippedWeapon || Amount <= 0.f)
	{
		return;
	}
	const bool bWasWhole = Durability > 0.f;
	Durability = FMath::Max(0.f, Durability - Amount);
	DurabilityById.Add(EquippedWeapon->GetPrimaryAssetId().PrimaryAssetName, Durability);
	if (bWasWhole && Durability <= 0.f)
	{
		UE_LOG(LogMAMelee, Log, TEXT("%s: %s broke."), *GetNameSafe(GetOwner()), *GetNameSafe(EquippedWeapon));
		OnWeaponBroke.Broadcast(EquippedWeapon);
	}
}

float UMAMeleeCombatComponent::SwingDamage() const
{
	if (!EquippedWeapon)
	{
		return 0.f;
	}
	float Damage = EquippedWeapon->BaseDamage * ComboDamageScale[FMath::Clamp(SwingCombo, 0, 2)];
	if (Durability <= 0.f)
	{
		Damage *= BrokenDamageScale;
	}
	return Damage;
}

// ---------------------------------------------------------------------------------------------------------------------
// Input and the server

bool UMAMeleeCombatComponent::RequestLightAttack()
{
	if (GetOwner() && GetOwner()->HasAuthority())
	{
		return StartLightAttack();
	}
	Server_RequestLightAttack();
	return true;
}

bool UMAMeleeCombatComponent::RequestShove()
{
	if (GetOwner() && GetOwner()->HasAuthority())
	{
		return StartShove();
	}
	Server_RequestShove();
	return true;
}

void UMAMeleeCombatComponent::Server_RequestLightAttack_Implementation()
{
	StartLightAttack();
}

void UMAMeleeCombatComponent::Server_RequestShove_Implementation()
{
	StartShove();
}

UAbilitySystemComponent* UMAMeleeCombatComponent::GetOwnerAbilities() const
{
	const IAbilitySystemInterface* Interface = Cast<IAbilitySystemInterface>(GetOwner());
	return Interface ? Interface->GetAbilitySystemComponent() : nullptr;
}

float UMAMeleeCombatComponent::GetSwingStaminaCost() const
{
	if (!EquippedWeapon)
	{
		return 0.f;
	}
	const float Span = SwingStaminaSourceMax - SwingStaminaSourceMin;
	const float Mapped = Span > 0.f
		? FMath::Clamp((EquippedWeapon->StaminaCost - SwingStaminaSourceMin) / Span, 0.f, 1.f)
		: 1.f;
	// W004: the one swing-cost site (TakeStamina never scales): Fighting stamina x traits' stamina cost.
	return (SwingStaminaCostMin + Mapped * (SwingStaminaCostMax - SwingStaminaCostMin)) * MeleeStaminaScaleOf(GetOwner());
}

float UMAMeleeCombatComponent::SwingSpeedScale() const
{
	// P105: Exhausted slows the swing (and the montage) to the survivor's scale; anyone else swings at full speed.
	if (const ASurvivorCharacter* Survivor = Cast<ASurvivorCharacter>(GetOwner()))
	{
		if (Survivor->IsExhausted())
		{
			return Survivor->ExhaustedSwingSpeedScale;
		}
	}
	return 1.f;
}

float UMAMeleeCombatComponent::EffectiveSwingSeconds() const
{
	if (!EquippedWeapon)
	{
		return 0.f;
	}
	return FMath::Max(0.1f, EquippedWeapon->SwingSeconds) / FMath::Max(SwingSpeedScale(), 0.05f);
}

bool UMAMeleeCombatComponent::TakeStamina(float Cost)
{
	if (Cost <= 0.f)
	{
		return true;
	}
	// P105: a survivor's spend goes through the survivor, so the regen pause and the Exhausted spell come with it.
	if (ASurvivorCharacter* Survivor = Cast<ASurvivorCharacter>(GetOwner()))
	{
		return Survivor->SpendStamina(Cost);
	}
	UAbilitySystemComponent* Abilities = GetOwnerAbilities();
	const FGameplayAttribute Stamina = UMASurvivorAttributeSet::GetStaminaAttribute();
	if (!Abilities || !Abilities->HasAttributeSetForAttribute(Stamina))
	{
		return true; // a pawn without the survivor's attributes swings for free
	}
	if (Abilities->GetNumericAttribute(Stamina) < Cost)
	{
		return false;
	}
	Abilities->ApplyModToAttribute(Stamina, EGameplayModOp::Additive, -Cost);
	return true;
}

FVector UMAMeleeCombatComponent::OwnerForward() const
{
	const AActor* Owner = GetOwner();
	if (!Owner)
	{
		return FVector::ForwardVector;
	}
	const FVector Flat = FVector(Owner->GetActorForwardVector().X, Owner->GetActorForwardVector().Y, 0.0).GetSafeNormal();
	return Flat.IsNearlyZero() ? FVector::ForwardVector : Flat;
}

void UMAMeleeCombatComponent::PlayMontage(UAnimMontage* Montage, float PlayRate) const
{
	const ACharacter* Character = Cast<ACharacter>(GetOwner());
	UAnimInstance* Anim = Character && Character->GetMesh() ? Character->GetMesh()->GetAnimInstance() : nullptr;
	if (Montage && Anim)
	{
		Anim->Montage_Play(Montage, PlayRate);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The light attack

bool UMAMeleeCombatComponent::StartLightAttack()
{
	UWorld* World = GetWorld();
	if (!World || !GetOwner() || !GetOwner()->HasAuthority() || !EquippedWeapon || bShoving || Phase != EMAMeleePhase::Idle)
	{
		return false;
	}
	const double Now = World->GetTimeSeconds();
	if (Now < NextAllowedTime)
	{
		return false;
	}
	if (Now - LastSwingEndTime > ComboWindowSeconds)
	{
		NextCombo = 0; // the chain was let go
	}
	if (!TakeStamina(GetSwingStaminaCost()))
	{
		return false;
	}

	const int32 Combo = NextCombo;
	BeginSwingState(Combo);
	const float Swing = EffectiveSwingSeconds(); // P105: stretched while Exhausted; the window fractions ride along
	if (!bNotifiesDriveHitWindow)
	{
		FTimerManager& Timers = World->GetTimerManager();
		Timers.SetTimer(WindowOpenTimer, FTimerDelegate::CreateUObject(this, &UMAMeleeCombatComponent::BeginHitWindow), FMath::Max(0.001f, Swing * EquippedWeapon->HitWindowStart), false);
		Timers.SetTimer(WindowCloseTimer, FTimerDelegate::CreateUObject(this, &UMAMeleeCombatComponent::EndHitWindow), FMath::Max(0.002f, Swing * EquippedWeapon->HitWindowEnd), false);
	}
	World->GetTimerManager().SetTimer(FinishTimer, FTimerDelegate::CreateUObject(this, &UMAMeleeCombatComponent::FinishSwing), Swing, false);
	Multicast_AttackStarted(Combo, Swing);
	return true;
}

void UMAMeleeCombatComponent::BeginSwingState(int32 ComboIndex)
{
	const UWorld* World = GetWorld();
	SwingCombo = FMath::Clamp(ComboIndex, 0, 2);
	NextCombo = (SwingCombo + 1) % 3;
	Phase = EMAMeleePhase::Windup;
	SwingStartTime = World ? World->GetTimeSeconds() : 0.0;
	bHavePrevBlade = false;
	bSwingStopped = false;
	TargetsHit = 0;
	PeakSubsteps = 0;
	HitActors.Reset();
	SwingHits.Reset();
	SetComponentTickEnabled(true);
}

void UMAMeleeCombatComponent::ResetSwingState()
{
	if (UWorld* World = GetWorld())
	{
		FTimerManager& Timers = World->GetTimerManager();
		Timers.ClearTimer(WindowOpenTimer);
		Timers.ClearTimer(WindowCloseTimer);
		Timers.ClearTimer(FinishTimer);
	}
	Phase = EMAMeleePhase::Idle;
	bHavePrevBlade = false;
	SwingHeightOffset = 0.f;
}

void UMAMeleeCombatComponent::Multicast_HitSound_Implementation(FName Slot, FVector_NetQuantize Point)
{
	MASound::Play(this, Slot, FVector(Point));
}

void UMAMeleeCombatComponent::Multicast_AttackStarted_Implementation(int32 ComboIndex, float SwingSeconds)
{
	OnAttackStarted.Broadcast(ComboIndex, EquippedWeapon, SwingSeconds);
	if (EquippedWeapon && GetNetMode() != NM_DedicatedServer && EquippedWeapon->LightAttackMontages.IsValidIndex(ComboIndex))
	{
		const TSoftObjectPtr<UAnimMontage>& Soft = EquippedWeapon->LightAttackMontages[ComboIndex];
		if (!Soft.IsNull())
		{
			if (UAnimMontage* Montage = Soft.LoadSynchronous())
			{
				PlayMontage(Montage, SwingSpeedScale()); // P105: the montage slows with the swing while Exhausted
			}
		}
	}
}

void UMAMeleeCombatComponent::BeginHitWindow()
{
	if (!GetOwner() || !GetOwner()->HasAuthority() || Phase != EMAMeleePhase::Windup || !EquippedWeapon)
	{
		return;
	}
	Phase = EMAMeleePhase::HitWindow;
	bHavePrevBlade = ComputeBladeNow(PrevBase, PrevTip);
}

void UMAMeleeCombatComponent::EndHitWindow()
{
	if (Phase != EMAMeleePhase::HitWindow)
	{
		return;
	}
	FVector Base, Tip;
	if (bHavePrevBlade && !bSwingStopped && ComputeBladeNow(Base, Tip))
	{
		SweepBlade(PrevBase, PrevTip, Base, Tip);
	}
	bHavePrevBlade = false;
	Phase = EMAMeleePhase::Recover;
}

void UMAMeleeCombatComponent::FinishSwing()
{
	if (Phase == EMAMeleePhase::Idle)
	{
		return;
	}
	EndHitWindow();
	const UWorld* World = GetWorld();
	const double Now = World ? World->GetTimeSeconds() : 0.0;
	ResetSwingState();
	LastSwingEndTime = Now;
	if (SwingCombo == 2)
	{
		NextCombo = 0;
		NextAllowedTime = Now + ComboEndRestSeconds;
	}
}

void UMAMeleeCombatComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	if (Phase == EMAMeleePhase::HitWindow && bHavePrevBlade && !bSwingStopped)
	{
		FVector Base, Tip;
		if (ComputeBladeNow(Base, Tip))
		{
			SweepBlade(PrevBase, PrevTip, Base, Tip);
			PrevBase = Base;
			PrevTip = Tip;
		}
	}

	// The shoved zombies slide back: ease-out, each frame by the difference of the curve.
	for (int32 i = Slides.Num() - 1; i >= 0; --i)
	{
		FSlide& Slide = Slides[i];
		AActor* Actor = Slide.Actor.Get();
		if (!Actor || Slide.Remaining <= 0.f)
		{
			Slides.RemoveAtSwap(i);
			continue;
		}
		const float Before = Slide.Elapsed / ShoveSlideSeconds;
		Slide.Elapsed += DeltaTime;
		const float After = FMath::Min(1.f, Slide.Elapsed / ShoveSlideSeconds);
		auto Ease = [](float X) { return 1.f - FMath::Square(1.f - FMath::Clamp(X, 0.f, 1.f)); };
		const float Step = ShoveDistanceCm * (Ease(After) - Ease(Before));
		Actor->AddActorWorldOffset(Slide.Direction * Step, /*bSweep=*/true);
		Slide.Remaining -= Step;
		if (After >= 1.f)
		{
			Slides.RemoveAtSwap(i);
		}
	}

	if (Phase == EMAMeleePhase::Idle && Slides.IsEmpty() && !bShoving)
	{
		SetComponentTickEnabled(false);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Where the blade is

void UMAMeleeCombatComponent::GetProceduralBlade(int32 ComboIndex, float Alpha, float HeightOffsetCm, FVector& OutBase, FVector& OutTip) const
{
	const AActor* Owner = GetOwner();
	const float BaseCm = EquippedWeapon ? EquippedWeapon->BladeBaseCm : 8.f;
	const float TipCm = EquippedWeapon ? EquippedWeapon->BladeTipCm : 50.f;
	if (!Owner)
	{
		OutBase = OutTip = FVector::ZeroVector;
		return;
	}
	const float OwnerYaw = Owner->GetActorRotation().Yaw;
	const FVector Origin = Owner->GetActorLocation() + FVector(0.0, 0.0, ShoulderHeightCm + HeightOffsetCm);
	const float T = SmoothStep01(Alpha);

	// A horizontal slash each way, then an overhead chop (pitch up is positive).
	float YawFrom = 0.f, YawTo = 0.f, PitchFrom = 0.f, PitchTo = 0.f;
	switch (FMath::Clamp(ComboIndex, 0, 2))
	{
	case 0: YawFrom = 70.f;  YawTo = -70.f; break;
	case 1: YawFrom = -70.f; YawTo = 70.f;  PitchFrom = -8.f; PitchTo = 8.f; break;
	default: PitchFrom = 75.f; PitchTo = -35.f; break;
	}
	const FRotator Aim(FMath::Lerp(PitchFrom, PitchTo, T), OwnerYaw + FMath::Lerp(YawFrom, YawTo, T), 0.f);
	const FVector Dir = Aim.Vector();
	OutBase = Origin + Dir * (ArmReachCm + BaseCm);
	OutTip = Origin + Dir * (ArmReachCm + TipCm);
}

float UMAMeleeCombatComponent::WindowAlphaNow() const
{
	if (bImmediate)
	{
		return ImmediateAlpha;
	}
	const UWorld* World = GetWorld();
	if (!World || !EquippedWeapon)
	{
		return 0.f;
	}
	const float Swing = EffectiveSwingSeconds();
	const float Start = Swing * EquippedWeapon->HitWindowStart;
	const float End = Swing * EquippedWeapon->HitWindowEnd;
	const float Elapsed = static_cast<float>(World->GetTimeSeconds() - SwingStartTime);
	return FMath::Clamp((Elapsed - Start) / FMath::Max(End - Start, 0.01f), 0.f, 1.f);
}

bool UMAMeleeCombatComponent::ComputeBladeNow(FVector& OutBase, FVector& OutTip) const
{
	if (UMeshComponent* Mesh = WeaponMesh.Get(); Mesh && Mesh->DoesSocketExist(BladeBaseSocket) && Mesh->DoesSocketExist(BladeTipSocket))
	{
		OutBase = Mesh->GetSocketLocation(BladeBaseSocket);
		OutTip = Mesh->GetSocketLocation(BladeTipSocket);
		return true;
	}
	if (!EquippedWeapon || !GetOwner())
	{
		return false;
	}
	GetProceduralBlade(SwingCombo, WindowAlphaNow(), SwingHeightOffset, OutBase, OutTip);
	return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// The sweep

void UMAMeleeCombatComponent::SweepBlade(const FVector& B0, const FVector& T0, const FVector& B1, const FVector& T1)
{
	if (!EquippedWeapon || bSwingStopped)
	{
		return;
	}
	const float Radius = EquippedWeapon->SweepRadiusCm;
	const float Travel = FMath::Max(FVector::Dist(B0, B1), FVector::Dist(T0, T1));
	const FVector Axis0 = (T0 - B0).GetSafeNormal();
	const FVector Axis1 = (T1 - B1).GetSafeNormal();
	const float TurnDegrees = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(static_cast<float>(FVector::DotProduct(Axis0, Axis1)), -1.f, 1.f)));
	const int32 ByDistance = FMath::CeilToInt(Travel / FMath::Max(1.f, Radius * SubstepRadii));
	const int32 ByAngle = FMath::CeilToInt(TurnDegrees / FMath::Max(0.5f, SubstepDegrees));
	const int32 Steps = FMath::Clamp(FMath::Max(ByDistance, ByAngle), 1, FMath::Max(1, MaxSubsteps));

	PeakSubsteps = FMath::Max(PeakSubsteps, Steps);
	for (int32 Step = 0; Step < Steps && !bSwingStopped; ++Step)
	{
		const float A = static_cast<float>(Step) / Steps;
		const float B = static_cast<float>(Step + 1) / Steps;
		const FVector BaseA = FMath::Lerp(B0, B1, A), TipA = FMath::Lerp(T0, T1, A);
		const FVector BaseB = FMath::Lerp(B0, B1, B), TipB = FMath::Lerp(T0, T1, B);
		const FVector CentreA = (BaseA + TipA) * 0.5;
		const FVector CentreB = (BaseB + TipB) * 0.5;
		const FVector Blade = (BaseB + TipB) * 0.5 - (BaseA + TipA) * 0.5; // the step's travel
		const FVector Mid = (TipA + TipB) * 0.5 - (BaseA + BaseB) * 0.5;   // the blade at mid-step
		// A striking part only a few cm long (an axe head's edge on its sockets) still sweeps: at least 2 cm, along the swing's own axis if it has none.
		FVector MidAxis = Mid.GetSafeNormal();
		if (MidAxis.IsNearlyZero())
		{
			MidAxis = Axis0.IsNearlyZero() ? Axis1 : Axis0;
		}
		if (MidAxis.IsNearlyZero())
		{
			continue;
		}
		const float Length = FMath::Max(2.f, static_cast<float>(Mid.Size()));
		if (SweepOnce(CentreA, CentreB, MidAxis, Length, Blade))
		{
			break;
		}
	}
}

bool UMAMeleeCombatComponent::SweepOnce(const FVector& CentreA, const FVector& CentreB, const FVector& Axis, float Length, const FVector& Travel)
{
	UWorld* World = GetWorld();
	AActor* Owner = GetOwner();
	if (!World || !Owner)
	{
		return true;
	}
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MAMeleeSweep), /*bTraceComplex=*/false, Owner);
	Params.bReturnPhysicalMaterial = false;
	TArray<AActor*> Attached;
	Owner->GetAttachedActors(Attached);
	Params.AddIgnoredActors(Attached);
	for (const TWeakObjectPtr<AActor>& Done : HitActors)
	{
		if (AActor* Actor = Done.Get())
		{
			Params.AddIgnoredActor(Actor);
		}
	}

	const float Radius = EquippedWeapon->SweepRadiusCm;
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Radius, Length * 0.5f + Radius);
	const FQuat Rotation = FRotationMatrix::MakeFromZ(Axis).ToQuat();

	for (int32 Iteration = 0; Iteration < 8; ++Iteration)
	{
		FHitResult Hit;
		if (!World->SweepSingleByChannel(Hit, CentreA, CentreB, Rotation, MAPhysics::ECC_Melee, Shape, Params))
		{
			return false;
		}
		AActor* Actor = Hit.GetActor();
		if (!Actor)
		{
			return false;
		}
		Params.AddIgnoredActor(Actor);
		HitActors.Add(Actor);
		if (ResolveContact(Hit, Travel, (CentreA + CentreB) * 0.5))
		{
			return true;
		}
	}
	return false;
}

bool UMAMeleeCombatComponent::ResolveContact(const FHitResult& Hit, const FVector& Travel, const FVector& Centre)
{
	AActor* Actor = Hit.GetActor();
	UPrimitiveComponent* Component = Hit.GetComponent();
	if (!Actor || !EquippedWeapon)
	{
		return false;
	}
	const FVector Direction = Travel.IsNearlyZero() ? OwnerForward() : Travel.GetSafeNormal();

	// Where on the body: a blade that started inside it has no impact point of its own, so take the nearest point of the body that was hit.
	FVector Point = FVector(Hit.ImpactPoint);
	if (Hit.bStartPenetrating && Component)
	{
		FVector Closest;
		if (Component->GetClosestPointOnCollision(Centre, Closest, Hit.BoneName) >= 0.f)
		{
			Point = Closest;
		}
	}

	if (UMAZombieDamageComponent* Damage = UMAZombieDamageComponent::FindOn(Actor))
	{
		const AMAZombieCharacter* Zombie = Cast<AMAZombieCharacter>(Actor);
		if (Zombie && Zombie->IsDead())
		{
			return false; // the blade passes a corpse
		}
		if (TargetsHit >= EquippedWeapon->MaxCleaveTargets)
		{
			return true;
		}
		++TargetsHit;
		ApplyToZombie(Actor, Damage, Hit, Direction, Point);
		Multicast_HitSound(EquippedWeapon->MeleeEdge == EMAMeleeEdge::Bladed ? TEXT("MeleeHitBlade") : TEXT("MeleeHitBlunt"), Point);
		return TargetsHit >= EquippedWeapon->MaxCleaveTargets;
	}
	if (Cast<APawn>(Actor))
	{
		return false; // a survivor or anything alive that is not a zombie: the blade passes
	}
	if (Component && Component->GetCollisionObjectType() == ECC_WorldStatic)
	{
		FMAMeleeHitRecord Record;
		Record.Actor = Actor;
		Record.Bone = Hit.BoneName;
		Record.Point = Point;
		Record.bWall = true;
		Record.ComboIndex = SwingCombo;
		SwingHits.Add(Record);
		OnMeleeHit.Broadcast(Record);
		Multicast_HitSound(TEXT("MeleeHitWall"), Point);
		WearWeapon(WearPerWallHit);
		EmitThud(Point);
		bSwingStopped = true;
		return true;
	}
	if (TargetsHit >= EquippedWeapon->MaxCleaveTargets)
	{
		return true;
	}
	++TargetsHit;
	ApplyToOther(Actor, Hit, Direction, Point);
	Multicast_HitSound(TEXT("MeleeHitWall"), Point); // a thing, not flesh
	return TargetsHit >= EquippedWeapon->MaxCleaveTargets;
}

void UMAMeleeCombatComponent::ApplyToZombie(AActor* Actor, UMAZombieDamageComponent* Damage, const FHitResult& Hit, const FVector& Direction, const FVector& Point)
{
	AMAZombieCharacter* Zombie = Cast<AMAZombieCharacter>(Actor);
	const FName Bone = Hit.BoneName;
	const EMAZombieHitZone Zone = Damage->ClassifyBone(Bone);
	EMAZombieLimb Limb = EMAZombieLimb::Head;
	const bool bHasLimb = Zombie && UMAZombieDamageComponent::LimbOfZone(Zone, Limb);
	const bool bLimbWasOn = bHasLimb && !Zombie->IsLimbSevered(Limb);

	UMASurvivorSkillsComponent* Skills = SkillsOf(GetOwner()); // W004
	const float PowerMult = MeleePowerOf(GetOwner()); // W004: Fighting x traits, composed once for this hit

	float Amount = SwingDamage();
	if (EquippedWeapon->MeleeEdge == EMAMeleeEdge::Bladed && IsArmOrLeg(Zone))
	{
		Amount *= 1.f + EquippedWeapon->DismemberBonus;
		Amount *= PowerMult; // W004 (P108/P109): the dismember damage the Fighting power scales
	}
	const bool bBroken = Durability <= 0.f;

	FMAMeleeHitRecord Record;
	Record.Actor = Actor;
	Record.Bone = Bone;
	Record.Point = Point;
	Record.Damage = Amount;
	Record.bZombie = true;
	Record.Zone = Zone;
	Record.ComboIndex = SwingCombo;
	Record.HealthTaken = Damage->ApplyZombieDamage(Amount, Bone, Direction, Point, EMAZombieHitKind::Melee, GetOwner());
	Record.bKilled = Zombie && Zombie->IsDead();
	if (!Record.bKilled && EquippedWeapon->PoiseStaggerDamage > 0.f)
	{
		const float Poise = EquippedWeapon->PoiseStaggerDamage * ComboPoiseScale[FMath::Clamp(SwingCombo, 0, 2)] * (bBroken ? BrokenDamageScale : 1.f) * PowerMult; // W004: stagger power
		Record.PoiseResult = Damage->AddPoiseDamage(Poise, Bone, Direction);
	}
	Record.bSevered = bLimbWasOn && Zombie->IsLimbSevered(Limb);

	if (Skills) // W004: Fighting XP once per enemy hit (sever/kill bonuses inside)
	{
		Skills->AwardMeleeHit(Record.bSevered, Record.bKilled);
	}

	SwingHits.Add(Record);
	OnMeleeHit.Broadcast(Record);
	WearWeapon(WearPerHit);
	EmitThud(Point);
}

void UMAMeleeCombatComponent::ApplyToOther(AActor* Actor, const FHitResult& Hit, const FVector& Direction, const FVector& Point)
{
	const APawn* OwnerPawn = Cast<APawn>(GetOwner());
	const float Amount = SwingDamage();
	UGameplayStatics::ApplyPointDamage(Actor, Amount, Direction, Hit, OwnerPawn ? OwnerPawn->GetController() : nullptr, GetOwner(), UMAMeleeDamageType::StaticClass());
	if (UPrimitiveComponent* Component = Hit.GetComponent(); Component && Component->IsSimulatingPhysics())
	{
		Component->AddImpulseAtLocation(Direction * Component->GetMass() * 350.f, Point); // a firm push: about 3.5 m/s
	}

	FMAMeleeHitRecord Record;
	Record.Actor = Actor;
	Record.Bone = Hit.BoneName;
	Record.Point = Point;
	Record.Damage = Amount;
	Record.ComboIndex = SwingCombo;
	SwingHits.Add(Record);
	OnMeleeHit.Broadcast(Record);
	WearWeapon(WearPerHit);
	EmitThud(Point);
}

void UMAMeleeCombatComponent::EmitThud(const FVector& Where) const
{
	const UWorld* World = GetWorld();
	if (!World || ThudRadiusMeters <= 0.f)
	{
		return;
	}
	const UMAAcousticSubsystem* Bus = World->GetSubsystem<UMAAcousticSubsystem>();
	UMAAcousticSubsystem::Emit(this, EMAAcousticKind::Custom, Where, GetOwner(), Bus && Bus->IsIndoor(Where), ThudEnergy, ThudRadiusMeters);
}

// ---------------------------------------------------------------------------------------------------------------------
// The crowd shove

bool UMAMeleeCombatComponent::StartShove()
{
	UWorld* World = GetWorld();
	if (!World || !GetOwner() || !GetOwner()->HasAuthority() || bShoving)
	{
		return false;
	}
	const double Now = World->GetTimeSeconds();
	if (Now < ShoveReadyTime || !TakeStamina(ShoveStaminaCost * MeleeStaminaScaleOf(GetOwner()))) // W004: Fighting x traits, once at this cost site
	{
		return false;
	}
	// The shove is the way out: it cuts a swing short.
	if (Phase != EMAMeleePhase::Idle)
	{
		FinishSwing();
	}
	bShoving = true;
	ShoveReadyTime = Now + ShoveCooldownSeconds;
	SetComponentTickEnabled(true);
	FTimerManager& Timers = World->GetTimerManager();
	Timers.SetTimer(ShoveImpactTimer, FTimerDelegate::CreateUObject(this, &UMAMeleeCombatComponent::ShoveImpact), FMath::Max(0.001f, ShoveImpactSeconds), false);
	Timers.SetTimer(ShoveFinishTimer, FTimerDelegate::CreateUObject(this, &UMAMeleeCombatComponent::FinishShove), FMath::Max(0.01f, ShoveSeconds), false);
	Multicast_ShoveStarted();
	return true;
}

void UMAMeleeCombatComponent::Multicast_ShoveStarted_Implementation()
{
	OnShoveStarted.Broadcast(ShoveSeconds);
	if (GetNetMode() != NM_DedicatedServer && !ShoveMontage.IsNull())
	{
		if (UAnimMontage* Montage = ShoveMontage.LoadSynchronous())
		{
			PlayMontage(Montage);
		}
	}
}

void UMAMeleeCombatComponent::ShoveImpact()
{
	DoShove(/*bInstant=*/false);
}

void UMAMeleeCombatComponent::FinishShove()
{
	bShoving = false;
}

int32 UMAMeleeCombatComponent::ShoveImmediate()
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return 0;
	}
	return DoShove(/*bInstant=*/true);
}

int32 UMAMeleeCombatComponent::DoShove(bool bInstant)
{
	UWorld* World = GetWorld();
	AActor* Owner = GetOwner();
	if (!World || !Owner || !Owner->HasAuthority())
	{
		return 0;
	}
	const FVector Origin = Owner->GetActorLocation();
	const FVector Forward = OwnerForward();
	const float CosLimit = FMath::Cos(FMath::DegreesToRadians(ShoveHalfAngleDegrees));

	// The capsules (object type Zombie) inside the reach plus their own radius; the cone then picks by the centre's bearing.
	TArray<FOverlapResult> Overlaps;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MAShove), false, Owner);
	World->OverlapMultiByObjectType(Overlaps, Origin, FQuat::Identity, FCollisionObjectQueryParams(MAPhysics::ECC_Zombie), FCollisionShape::MakeSphere(ShoveReachCm + 60.f), Params);

	struct FCandidate { AMAZombieCharacter* Zombie; float Distance; };
	TArray<FCandidate> Candidates;
	for (const FOverlapResult& Overlap : Overlaps)
	{
		AMAZombieCharacter* Zombie = Cast<AMAZombieCharacter>(Overlap.GetActor());
		if (!Zombie || Zombie->IsDead() || Candidates.ContainsByPredicate([Zombie](const FCandidate& C) { return C.Zombie == Zombie; }))
		{
			continue;
		}
		const FVector Flat = FVector(Zombie->GetActorLocation().X - Origin.X, Zombie->GetActorLocation().Y - Origin.Y, 0.0);
		const float Distance = static_cast<float>(Flat.Size());
		const float Radius = Zombie->GetCapsuleComponent() ? Zombie->GetCapsuleComponent()->GetScaledCapsuleRadius() : 34.f;
		if (Distance - Radius > ShoveReachCm)
		{
			continue;
		}
		if (Distance > 1.f && FVector::DotProduct(Flat / Distance, Forward) < CosLimit)
		{
			continue;
		}
		Candidates.Add({ Zombie, Distance });
	}
	Candidates.Sort([](const FCandidate& A, const FCandidate& B) { return A.Distance < B.Distance; });

	int32 Pushed = 0;
	for (const FCandidate& Candidate : Candidates)
	{
		if (Pushed >= ShoveMaxTargets)
		{
			break;
		}
		AMAZombieCharacter* Zombie = Candidate.Zombie;
		FVector Away = FVector(Zombie->GetActorLocation().X - Origin.X, Zombie->GetActorLocation().Y - Origin.Y, 0.0).GetSafeNormal();
		if (Away.IsNearlyZero())
		{
			Away = Forward;
		}
		if (UMAZombieDamageComponent* Damage = Zombie->GetDamageComponent())
		{
			Damage->AddPoiseDamage(ShovePoiseDamage * MeleePowerOf(Owner), TEXT("spine_02"), Away); // W004: Fighting stagger power
		}
		if (bInstant)
		{
			Zombie->AddActorWorldOffset(Away * ShoveDistanceCm, /*bSweep=*/true);
		}
		else
		{
			FSlide Slide;
			Slide.Actor = Zombie;
			Slide.Direction = Away;
			Slide.Remaining = ShoveDistanceCm;
			Slides.Add(Slide);
		}
		++Pushed;
	}
	if (Pushed > 0)
	{
		EmitThud(Origin + Forward * 60.f);
	}
	OnShove.Broadcast(Pushed);
	if (UMASurvivorSkillsComponent* Skills = SkillsOf(Owner)) // W004: Fighting XP per zombie pushed (0 pays nothing inside)
	{
		Skills->AwardShove(Pushed);
	}
	return Pushed;
}

// ---------------------------------------------------------------------------------------------------------------------
// Test hook

TArray<FMAMeleeHitRecord> UMAMeleeCombatComponent::RunSwingImmediate(int32 ComboIndex, float StepSeconds, float HeightOffsetCm)
{
	TArray<FMAMeleeHitRecord> None;
	if (!EquippedWeapon || !GetOwner() || !GetOwner()->HasAuthority() || Phase != EMAMeleePhase::Idle)
	{
		return None;
	}
	BeginSwingState(ComboIndex);
	SetComponentTickEnabled(false);
	bImmediate = true;
	SwingHeightOffset = HeightOffsetCm;
	ImmediateAlpha = 0.f;
	Phase = EMAMeleePhase::HitWindow;
	FVector Prev[2];
	ComputeBladeNow(Prev[0], Prev[1]);

	const float Window = FMath::Max(0.01f, EffectiveSwingSeconds() * (EquippedWeapon->HitWindowEnd - EquippedWeapon->HitWindowStart));
	const int32 Frames = FMath::Max(1, FMath::CeilToInt(Window / FMath::Max(0.001f, StepSeconds)));
	for (int32 Frame = 1; Frame <= Frames && !bSwingStopped; ++Frame)
	{
		ImmediateAlpha = static_cast<float>(Frame) / Frames;
		FVector Now[2];
		ComputeBladeNow(Now[0], Now[1]);
		SweepBlade(Prev[0], Prev[1], Now[0], Now[1]);
		Prev[0] = Now[0];
		Prev[1] = Now[1];
	}
	bImmediate = false;
	SwingHeightOffset = 0.f;
	Phase = EMAMeleePhase::Idle;
	bHavePrevBlade = false;
	NextCombo = 0;
	return SwingHits;
}

// ---------------------------------------------------------------------------------------------------------------------
// The no-PIE self-test

namespace
{
	const TCHAR* ZoneName(EMAZombieHitZone Zone)
	{
		switch (Zone)
		{
		case EMAZombieHitZone::Head: return TEXT("Head");
		case EMAZombieHitZone::Torso: return TEXT("Torso");
		case EMAZombieHitZone::ArmL: return TEXT("ArmL");
		case EMAZombieHitZone::ArmR: return TEXT("ArmR");
		case EMAZombieHitZone::LegL: return TEXT("LegL");
		default: return TEXT("LegR");
		}
	}
}

FString UMAMeleeCombatTools::RunMeleeSelfTest(const TArray<FString>& WeaponIds, const FString& ZombieMeshPath, const FString& PhysicsAssetPath)
{
	FString Log;
	bool bPass = true;
	auto Line = [&Log](const FString& Text)
	{
		Log += Text + TEXT("\n");
		UE_LOG(LogMAMelee, Display, TEXT("%s"), *Text);
	};
	auto Check = [&](bool bCondition, const FString& What)
	{
		bPass &= bCondition;
		Line(FString::Printf(TEXT("  [%s] %s"), bCondition ? TEXT("ok") : TEXT("FAIL"), *What));
	};
	if (!GEngine)
	{
		return TEXT("FAIL: no engine");
	}

	FWorldContext& WorldContext = GEngine->CreateNewWorldContext(EWorldType::Game);
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("MAMeleeTestWorld"));
	if (!World)
	{
		return TEXT("FAIL: could not create a test world");
	}
	WorldContext.SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();

	USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, *ZombieMeshPath);
	UPhysicsAsset* Physics = LoadObject<UPhysicsAsset>(nullptr, *PhysicsAssetPath);
	Line(FString::Printf(TEXT("zombie mesh %s: %s; physics asset %s: %s"), *ZombieMeshPath, Mesh ? TEXT("loaded") : TEXT("MISSING"), *PhysicsAssetPath, Physics ? TEXT("loaded") : TEXT("MISSING")));
	if (!Mesh || !Physics)
	{
		return Log + TEXT("FAIL\n");
	}

	const float FeetToCentre = GetDefault<AMAZombieCharacter>()->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	auto SpawnZombie = [&](const FVector& Feet, float Yaw) -> AMAZombieCharacter*
	{
		FActorSpawnParameters Spawn;
		Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AMAZombieCharacter* Zombie = World->SpawnActor<AMAZombieCharacter>(AMAZombieCharacter::StaticClass(), FTransform(FRotator(0.f, Yaw, 0.f), Feet + FVector(0.0, 0.0, FeetToCentre)), Spawn);
		if (Zombie)
		{
			if (!Zombie->HasActorBegunPlay())
			{
				Zombie->DispatchBeginPlay(); // the transient world does not start its actors by itself: the ability system, the melee response of the hitbox
			}
			USkeletalMeshComponent* Body = Zombie->GetMesh();
			Body->SetSkeletalMesh(Mesh);
			Body->SetPhysicsAsset(Physics, /*bForceReInit=*/true);
			Body->RefreshBoneTransforms();
			Body->UpdateKinematicBonesToAnim(Body->GetComponentSpaceTransforms(), ETeleportType::TeleportPhysics, true);
			Zombie->GetCapsuleComponent()->SetCollisionResponseToChannel(MAPhysics::ECC_Zombie, ECR_Ignore);
		}
		return Zombie;
	};
	auto HealthOf = [](const AMAZombieCharacter* Zombie) { return Zombie && Zombie->GetAttributes() ? Zombie->GetAttributes()->GetHealth() : -1.f; };

	// The stand-in survivor: an actor with a root, at the origin, facing +X (shoulder height 40 cm over its centre = the zombie's chest).
	AActor* Pawn = World->SpawnActor<AActor>();
	USceneComponent* Root = NewObject<USceneComponent>(Pawn, TEXT("Root"));
	Pawn->SetRootComponent(Root);
	Root->RegisterComponent();
	Pawn->SetActorLocation(FVector(0.0, 0.0, FeetToCentre));
	UMAMeleeCombatComponent* Melee = NewObject<UMAMeleeCombatComponent>(Pawn, TEXT("Melee"));
	Melee->RegisterComponent();
	UMAAcousticSubsystem* Bus = World->GetSubsystem<UMAAcousticSubsystem>();
	Line(FString::Printf(TEXT("test world: authority %d, acoustic bus %s, zombie capsule half height %.0f cm"), Pawn->HasAuthority() ? 1 : 0, Bus ? TEXT("yes") : TEXT("NO"), FeetToCentre));

	// What the zombie offers a Melee trace: its bodies, the profile, and a line through the chest.
	{
		AMAZombieCharacter* Probe = SpawnZombie(FVector(80.0, 0.0, 0.0), 180.f);
		if (Probe)
		{
			USkeletalMeshComponent* Body = Probe->GetMesh();
			Line(FString::Printf(TEXT("probe zombie began play: %d"), Probe->HasActorBegunPlay() ? 1 : 0));
			Line(FString::Printf(TEXT("probe zombie: profile %s, collision enabled %d, bodies %d, physics asset bodies %d, bounds centre %s extent %s, melee response %d"), *Body->GetCollisionProfileName().ToString(), static_cast<int32>(Body->GetCollisionEnabled()),
				Body->Bodies.Num(), Body->GetPhysicsAsset() ? Body->GetPhysicsAsset()->SkeletalBodySetups.Num() : -1, *Body->Bounds.Origin.ToString(), *Body->Bounds.BoxExtent.ToString(), static_cast<int32>(Body->GetCollisionResponseToChannel(MAPhysics::ECC_Melee))));
			TArray<FHitResult> Probes;
			FCollisionQueryParams Params(SCENE_QUERY_STAT(MAMeleeProbe), false, Pawn);
			World->LineTraceMultiByChannel(Probes, FVector(-50.0, 0.0, FeetToCentre + 40.0), FVector(250.0, 0.0, FeetToCentre + 40.0), MAPhysics::ECC_Melee, Params);
			Line(FString::Printf(TEXT("probe line trace at chest height: %d hit(s)"), Probes.Num()));
			for (const FHitResult& Hit : Probes)
			{
				Line(FString::Printf(TEXT("    %s / %s bone %s at %s"), *GetNameSafe(Hit.GetActor()), *GetNameSafe(Hit.GetComponent()), *Hit.BoneName.ToString(), *Hit.ImpactPoint.ToString()));
			}
			Probe->Destroy();
		}
	}

	for (const FString& Id : WeaponIds)
	{
		const FString Path = FString::Printf(TEXT("/Game/Authored/Data/Weapons/DA_Weapon_%s.DA_Weapon_%s"), *Id, *Id);
		UMAWeaponData* Weapon = LoadObject<UMAWeaponData>(nullptr, *Path);
		Line(FString::Printf(TEXT("\n== %s =="), *Id));
		Check(Weapon && Weapon->bIsMelee, TEXT("DA_Weapon_") + Id + TEXT(" loads and is melee"));
		if (!Weapon || !Weapon->bIsMelee)
		{
			continue;
		}
		Melee->SetEquippedWeapon(Weapon);
		Melee->RepairWeapon(1.0e9f);
		Line(FString::Printf(TEXT("%s: %s %s, damage %.0f, stamina %.0f, cleave %d, dismember +%.0f%%, poise %.0f, durability %.0f, blade %.0f..%.0f cm, swing %.2f s (window %.2f..%.2f)"),
			*Weapon->DisplayName.ToString(), Weapon->MeleeStance == EMAMeleeStance::TwoHanded ? TEXT("2H") : TEXT("1H"), Weapon->MeleeEdge == EMAMeleeEdge::Bladed ? TEXT("bladed") : TEXT("blunt"),
			Weapon->BaseDamage, Weapon->StaminaCost, Weapon->MaxCleaveTargets, Weapon->DismemberBonus * 100.f, Weapon->PoiseStaggerDamage, Weapon->MaxDurability,
			Weapon->BladeBaseCm, Weapon->BladeTipCm, Weapon->SwingSeconds, Weapon->HitWindowStart, Weapon->HitWindowEnd));

		// 1. The three arcs at a zombie in front. It stands where the blade's middle passes (arm + the middle of the blade, minus 30 cm so the chest is reached by all).
		const float Reach = Melee->ArmReachCm + 0.5f * (Weapon->BladeBaseCm + Weapon->BladeTipCm);
		const float Stand = FMath::Clamp(Reach, 60.f, 110.f);
		const int32 SeveredBefore = 0;
		(void)SeveredBefore;
		int32 TotalHits = 0;
		for (int32 Combo = 0; Combo < 3; ++Combo)
		{
			Melee->RepairWeapon(1.0e9f);
			AMAZombieCharacter* Zombie = SpawnZombie(FVector(Stand, 0.0, 0.0), 180.f);
			if (!Zombie)
			{
				Check(false, TEXT("a zombie spawns"));
				continue;
			}
			const float Health0 = HealthOf(Zombie);
			const int32 PendingBefore = Bus ? Bus->NumPending() : 0;
			const float Wear0 = Melee->GetDurability();
			const TArray<FMAMeleeHitRecord> Hits = Melee->RunSwingImmediate(Combo, 1.f / 60.f, 0.f);
			Line(FString::Printf(TEXT("combo %d (%s) at %.0f cm: %d hit(s), health %.0f -> %.0f"), Combo + 1, Combo == 0 ? TEXT("slash R-L") : (Combo == 1 ? TEXT("slash L-R") : TEXT("overhead")), Stand, Hits.Num(), Health0, HealthOf(Zombie)));
			for (const FMAMeleeHitRecord& Hit : Hits)
			{
				Line(FString::Printf(TEXT("    hit %s bone %s zone %s: damage %.1f, health taken %.1f, sever %s, killed %s, poise %s%s"), *GetNameSafe(Hit.Actor), *Hit.Bone.ToString(), ZoneName(Hit.Zone), Hit.Damage, Hit.HealthTaken,
					Hit.bSevered ? TEXT("YES") : TEXT("no"), Hit.bKilled ? TEXT("yes") : TEXT("no"), Hit.PoiseResult == 2 ? TEXT("KNOCKDOWN") : (Hit.PoiseResult == 1 ? TEXT("stagger") : TEXT("-")), Hit.bWall ? TEXT(", wall") : TEXT("")));
			}
			TotalHits += Hits.Num();
			if (Hits.Num() > 0)
			{
				Check(Melee->GetDurability() < Wear0, FString::Printf(TEXT("combo %d wore the weapon (%.0f -> %.0f)"), Combo + 1, Wear0, Melee->GetDurability()));
				Check(HealthOf(Zombie) < Health0 || Hits[0].bKilled, FString::Printf(TEXT("combo %d hurt the zombie"), Combo + 1));
				Check(!Bus || Bus->NumPending() > PendingBefore, FString::Printf(TEXT("combo %d made a thud on the acoustic bus (%d pending)"), Combo + 1, Bus ? Bus->NumPending() : 0));
			}
			Zombie->Destroy();
		}
		Check(TotalHits > 0, TEXT("the three arcs hit the zombie at least once"));

		// 2. Swings at the arms and legs until a limb comes off (the dismember bonus) or the zombie dies: at most 14 swings.
		{
			Melee->RepairWeapon(1.0e9f);
			AMAZombieCharacter* Zombie = SpawnZombie(FVector(Stand, 0.0, 0.0), 180.f);
			const float Heights[4] = { 0.f, -25.f, 12.f, -50.f };
			int32 Swings = 0;
			FString SeveredNow;
			bool bDead = false;
			while (Zombie && Swings < 14 && SeveredNow.IsEmpty() && !bDead)
			{
				const TArray<FMAMeleeHitRecord> Hits = Melee->RunSwingImmediate(Swings % 2, 1.f / 60.f, Heights[Swings % 4]);
				++Swings;
				for (const FMAMeleeHitRecord& Hit : Hits)
				{
					if (Hit.bSevered)
					{
						SeveredNow = FString::Printf(TEXT("%s (%s)"), ZoneName(Hit.Zone), *Hit.Bone.ToString());
					}
					bDead |= Hit.bKilled;
				}
			}
			Line(FString::Printf(TEXT("limb run: %d swing(s), %s, health left %.0f, weapon %.0f/%.0f"), Swings, SeveredNow.IsEmpty() ? (bDead ? TEXT("zombie died, no limb off") : TEXT("no limb off")) : *(TEXT("SEVERED ") + SeveredNow), HealthOf(Zombie), Melee->GetDurability(), Weapon->MaxDurability));
			if (Zombie && Zombie->IsKnockedDown())
			{
				Line(FString::Printf(TEXT("  note: this zombie is knocked down; its mesh's response to the Melee channel is now %d (0 ignore, 2 block), profile %s"), static_cast<int32>(Zombie->GetMesh()->GetCollisionResponseToChannel(MAPhysics::ECC_Melee)), *Zombie->GetMesh()->GetCollisionProfileName().ToString()));
			}
			if (Weapon->MeleeEdge == EMAMeleeEdge::Bladed && Weapon->DismemberBonus > 0.f && Weapon->BaseDamage >= 45.f)
			{
				Check(!SeveredNow.IsEmpty() || bDead, TEXT("a sharp, heavy blade takes a limb (or the zombie) within 14 swings"));
			}
			if (Zombie) { Zombie->Destroy(); }
		}

		// 3. A whole weapon against a broken one: 0.35x the damage.
		{
			float Whole = 0.f, Broken = 0.f;
			for (int32 Pass = 0; Pass < 2; ++Pass)
			{
				Melee->RepairWeapon(1.0e9f);
				if (Pass == 1)
				{
					Melee->RepairWeapon(-1.0e9f);
				}
				AMAZombieCharacter* Zombie = SpawnZombie(FVector(Stand, 0.0, 0.0), 180.f);
				const TArray<FMAMeleeHitRecord> Hits = Melee->RunSwingImmediate(2, 1.f / 60.f, 0.f);
				float Sum = 0.f;
				for (const FMAMeleeHitRecord& Hit : Hits) { Sum += Hit.Damage; }
				(Pass == 0 ? Whole : Broken) = Sum;
				if (Zombie) { Zombie->Destroy(); }
			}
			Line(FString::Printf(TEXT("durability: whole %.1f damage, broken %.1f damage (%.2fx)"), Whole, Broken, Whole > 0.f ? Broken / Whole : 0.f));
			Check(Whole > 0.f && FMath::IsNearlyEqual(Broken / Whole, Melee->BrokenDamageScale, 0.05f), TEXT("a broken weapon deals 0.35x"));
			Melee->RepairWeapon(1.0e9f);
		}

		// 4. Tunnelling: a 4 cm pole 3 degrees off the aim, where the blade passes between two frames. 60 fps with substeps, 20 fps with substeps,
		//    and 20 fps with the substeps off (the control: it should miss, which is what the substeps are for).
		{
			AStaticMeshActor* Pole = World->SpawnActor<AStaticMeshActor>();
			UStaticMesh* Cylinder = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
			UStaticMeshComponent* PoleMesh = Pole ? Pole->GetStaticMeshComponent() : nullptr;
			if (PoleMesh && Cylinder)
			{
				PoleMesh->SetMobility(EComponentMobility::Movable);
				PoleMesh->SetStaticMesh(Cylinder);
				PoleMesh->SetCollisionProfileName(MAPhysics::Profile::PhysicsClutter);
				PoleMesh->SetSimulatePhysics(false);
				const float Distance = Melee->ArmReachCm + Weapon->BladeTipCm - 4.f; // just inside the tip: where the straight chord of a coarse step falls furthest from the arc
				const float Angle = FMath::DegreesToRadians(3.f);
				Pole->SetActorScale3D(FVector(0.04, 0.04, 1.0));
				const FVector Where(Distance * FMath::Cos(Angle), Distance * FMath::Sin(Angle), FeetToCentre + Melee->ShoulderHeightCm);
				Pole->SetActorLocation(Where);
				const struct { float Step; const TCHAR* Name; } Runs[2] = { { 1.f / 60.f, TEXT("60 fps") }, { 1.f / 20.f, TEXT("20 fps") } };
				for (const auto& Run : Runs)
				{
					Melee->RepairWeapon(1.0e9f);
					const TArray<FMAMeleeHitRecord> Hits = Melee->RunSwingImmediate(0, Run.Step, 0.f);
					// The control: the same capsule laid at each frame's pose with no sweep between (what a once-a-frame overlap would see).
					const float Window = Weapon->SwingSeconds * (Weapon->HitWindowEnd - Weapon->HitWindowStart);
					const int32 Frames = FMath::Max(1, FMath::CeilToInt(Window / Run.Step));
					bool bDiscreteHit = false;
					float TipPerFrame = 0.f;
					FVector LastTip = FVector::ZeroVector;
					for (int32 Frame = 0; Frame <= Frames; ++Frame)
					{
						FVector Base, Tip;
						Melee->GetProceduralBlade(0, static_cast<float>(Frame) / Frames, 0.f, Base, Tip);
						if (Frame > 0) { TipPerFrame = FMath::Max(TipPerFrame, static_cast<float>(FVector::Dist(Tip, LastTip))); }
						LastTip = Tip;
						const FVector Axis = (Tip - Base).GetSafeNormal();
						FCollisionQueryParams Params(SCENE_QUERY_STAT(MAMeleeControl), false, Pawn);
						bDiscreteHit |= World->OverlapAnyTestByChannel((Base + Tip) * 0.5, FRotationMatrix::MakeFromZ(Axis).ToQuat(), MAPhysics::ECC_Melee,
							FCollisionShape::MakeCapsule(Weapon->SweepRadiusCm, static_cast<float>(FVector::Dist(Base, Tip)) * 0.5f + Weapon->SweepRadiusCm), Params);
					}
					Line(FString::Printf(TEXT("tunnel test, %s: the sweep %s the 4 cm pole (peak %d substeps, tip moves up to %.0f cm a frame = %.1f capsule widths); a once-a-frame overlap %s it"),
						Run.Name, Hits.Num() > 0 ? TEXT("HIT") : TEXT("MISSED"), Melee->GetPeakSubsteps(), TipPerFrame, TipPerFrame / (2.f * Weapon->SweepRadiusCm), bDiscreteHit ? TEXT("would also catch") : TEXT("would MISS")));
					Check(Hits.Num() > 0, FString::Printf(TEXT("the blade does not tunnel through a 4 cm pole (%s)"), Run.Name));
				}
			}
			else
			{
				Line(TEXT("  (no cylinder mesh: tunnel test skipped)"));
			}
			if (Pole) { Pole->Destroy(); }
		}
	}

	// 5. The crowd shove: four zombies in the cone at 95 to 110 cm, one beside, one behind, one far: the three nearest in the cone go 180 cm back.
	{
		Line(TEXT("\n== crowd shove =="));
		Melee->SetEquippedWeapon(nullptr);
		struct FPlace { const TCHAR* Name; float Distance; float Bearing; bool bExpectPushed; };
		const FPlace Places[] = {
			{ TEXT("cone -50 deg, 95 cm"), 95.f, -50.f, true }, { TEXT("cone -18 deg, 100 cm"), 100.f, -18.f, true }, { TEXT("cone +18 deg, 105 cm"), 105.f, 18.f, true },
			{ TEXT("cone +50 deg, 110 cm (the 4th)"), 110.f, 50.f, false }, { TEXT("beside +90 deg, 100 cm"), 100.f, 90.f, false },
			{ TEXT("behind 180 deg, 90 cm"), 90.f, 180.f, false }, { TEXT("far ahead, 400 cm"), 400.f, 0.f, false } };
		TArray<AMAZombieCharacter*> Crowd;
		TArray<FVector> Start;
		for (const FPlace& Place : Places)
		{
			const float Radians = FMath::DegreesToRadians(Place.Bearing);
			AMAZombieCharacter* Zombie = SpawnZombie(FVector(Place.Distance * FMath::Cos(Radians), Place.Distance * FMath::Sin(Radians), 0.0), 180.f + Place.Bearing);
			Crowd.Add(Zombie);
			Start.Add(Zombie ? Zombie->GetActorLocation() : FVector::ZeroVector);
		}
		const int32 PendingBefore = Bus ? Bus->NumPending() : 0;
		const int32 Pushed = Melee->ShoveImmediate();
		Check(Pushed == 3, FString::Printf(TEXT("the shove reaches exactly 3 zombies (reached %d)"), Pushed));
		for (int32 i = 0; i < Crowd.Num(); ++i)
		{
			if (!Crowd[i]) { continue; }
			const float Moved = static_cast<float>(FVector::Dist2D(Crowd[i]->GetActorLocation(), Start[i]));
			const float Poise = Crowd[i]->GetDamageComponent() ? Crowd[i]->GetDamageComponent()->GetPoise() : 0.f;
			Line(FString::Printf(TEXT("  %-34s moved %6.1f cm, poise %.0f"), Places[i].Name, Moved, Poise));
			if (Places[i].bExpectPushed)
			{
				Check(FMath::IsNearlyEqual(Moved, Melee->ShoveDistanceCm, 8.f), FString::Printf(TEXT("%s was pushed back %.0f cm"), Places[i].Name, Melee->ShoveDistanceCm));
			}
			else
			{
				Check(Moved < 1.f, FString::Printf(TEXT("%s stayed"), Places[i].Name));
			}
		}
		Check(!Bus || Bus->NumPending() > PendingBefore, TEXT("the shove made a thud"));
		Line(FString::Printf(TEXT("shove timing: %.2f s total, hands land at %.2f s, slide %.2f s"), Melee->ShoveSeconds, Melee->ShoveImpactSeconds, Melee->ShoveSlideSeconds));
		for (AMAZombieCharacter* Zombie : Crowd) { if (Zombie) { Zombie->Destroy(); } }
	}

	Line(bPass ? TEXT("PASS") : TEXT("FAIL"));
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	return Log;
}
