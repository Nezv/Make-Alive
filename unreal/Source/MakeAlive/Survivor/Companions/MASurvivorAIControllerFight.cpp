// How a companion fights and what is in its hands (P186, P372): the weapon drawn and put away with the leader's, the gun,
// melee and shoves, getting a zombie off a friend, bandaging; and what the evaluator is told to decide on.
#include "Survivor/Companions/MASurvivorAIController.h"

#include "Combat/MAMeleeCombatComponent.h"
#include "Combat/MASurvivorGrappleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "Game/MAGameState.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Items/MAInventoryComponent.h"
#include "NightGunsComponent.h"
#include "PluginJoins/GunsJoin.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Companions/MACompanionTuning.h"
#include "Survivor/Condition/MASurvivorSkillsComponent.h"
#include "Survivor/Condition/MASurvivorStressComponent.h"
#include "Zombies/Attacks/MAZombieCombatComponent.h"

using namespace MACompanion;

float AMASurvivorAIController::ZombieBufferCm() const
{
	// 3 m (SPECS 2.7's buffer), scaled by caution: anxious backs off earlier, stubborn stands its ground.
	float Neuroticism = 0.5f;
	bool bCautious = false;
	bool bStubborn = false;
	if (const ASurvivorCharacter* Companion = GetSurvivorPawn())
	{
		if (const UMASurvivorStressComponent* Stress = Companion->GetStressComponent())
		{
			Neuroticism = Stress->GetNeuroticism();
		}
		else if (Companion->GetPersona().bHasPersona)
		{
			Neuroticism = Companion->GetPersona().Neuroticism;
		}
		for (const FName& Trait : Companion->GetProfile().Traits)
		{
			bCautious |= Trait == TEXT("cautious");
			bStubborn |= Trait == TEXT("stubborn");
		}
	}
	float Scale = FMath::Lerp(0.85f, 1.3f, FMath::Clamp(Neuroticism, 0.f, 1.f));
	if (bCautious)
	{
		Scale *= 1.2f;
	}
	if (bStubborn)
	{
		Scale *= 0.85f;
	}
	return 300.f * Scale;
}

void AMASurvivorAIController::UpdateFighting(float DeltaSeconds)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	AMAZombieCharacter* Target = Cast<AMAZombieCharacter>(LastCombatDecision.TargetZombie.Get());
	if (!Companion || !IsTargetable(Target))
	{
		if (Companion)
		{
			StopMovement(); // the target died/went: next tick's evaluation re-decides
			bMoveIssued = false;
		}
		return;
	}
	TargetSpotCm = Target->GetActorLocation();
	bAtTarget = static_cast<float>(FVector::Dist2D(Companion->GetActorLocation(), TargetSpotCm)) <= MeleeStopCm;

	if (LastCombatDecision.Action == EMACompanionCombatAction::Shoot)
	{
		if (TryShootTarget(Companion, Target, AimPointOnZombie(Target, LastCombatDecision.AimHeadFraction), DeltaSeconds))
		{
			return;
		}
	}
	EngageMeleeTarget(Companion, Target, DeltaSeconds, false);
}

void AMASurvivorAIController::UpdateRescuing(float DeltaSeconds)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	AMAZombieCharacter* Grappler = Cast<AMAZombieCharacter>(LastCombatDecision.TargetZombie.Get());
	if (!Companion || !IsTargetable(Grappler))
	{
		if (Companion)
		{
			StopMovement(); // the hold ended (or the grappler died): next tick resumes the order
			bMoveIssued = false;
		}
		return;
	}
	TargetSpotCm = Grappler->GetActorLocation();
	bAtTarget = static_cast<float>(FVector::Dist2D(Companion->GetActorLocation(), TargetSpotCm)) <= MeleeStopCm;

	// A shove pushes a zombie, but it does not let go of whom it holds (only a wound or a fall makes it): this one does.
	const double Now = GetWorld()->GetTimeSeconds();
	if (ShoveLandsSeconds >= 0.0 && Now >= ShoveLandsSeconds)
	{
		const bool bLands = Now - ShoveLandsSeconds < 0.2; // else it was for an earlier hold
		ShoveLandsSeconds = -1.0;
		UMAZombieCombatComponent* Hold = Grappler->GetCombat();
		const FVector ToCm = Grappler->GetActorLocation() - Companion->GetActorLocation();
		if (bLands && Hold && Hold->IsGrappling() && Companion->GetMelee() && ToCm.Size2D() < Companion->GetMelee()->ShoveReachCm + 60.f
			&& FVector::DotProduct(ToCm.GetSafeNormal2D(), Companion->GetActorForwardVector()) > 0.5f)
		{
			UE_CLOG(GDebugLog != 0, LogMACompanion, Display, TEXT("FREED %s shoves %s off %s"), *Companion->GetName(), *Grappler->GetName(), *GetNameSafe(Hold->GetGrappledSurvivor()));
			Hold->BreakGrapple(EMAGrappleBreakReason::Hit);
			return;
		}
	}

	// The friend it holds is mostly in the way of a shot: then the hands do it.
	const FVector HeadCm = AimPointOnZombie(Grappler, LastCombatDecision.AimHeadFraction);
	const UNightGunsComponent* Guns = DrawnGun(Companion);
	if (LastCombatDecision.bShootTarget && Guns && IsLineOfFireClear(Companion, Grappler, Guns->EyePoint(), HeadCm)
		&& TryShootTarget(Companion, Grappler, HeadCm, DeltaSeconds))
	{
		return;
	}
	ReleaseGunTrigger();
	EngageMeleeTarget(Companion, Grappler, DeltaSeconds, true);
}

void AMASurvivorAIController::UpdateBandaging(float DeltaSeconds)
{
	ASurvivorCharacter* Companion = GetSurvivorPawn();
	UWorld* World = GetWorld();
	if (!Companion || !World)
	{
		return;
	}
	TargetSpotCm = Companion->GetActorLocation();
	bAtTarget = true;
	SetCrouchDesired(Companion, false); // standing, hands busy (no bandage animation exists yet)
	ApplyDesiredSpeed(Companion, ASurvivorCharacter::SpeedOf(EMASurvivorGait::Walk));
	IdleAtSpot(DeltaSeconds, false); // brakes, and already looks at a threat instead of freezing

	const double Now = World->GetTimeSeconds();
	if (BandageStartSeconds < 0.0)
	{
		BandageStartSeconds = Now;
		const UMASurvivorAttributeSet* Attributes = Companion->GetAttributes();
		UE_LOG(LogMACompanion, Display, TEXT("%s: bandaging (bleeding=%d health=%.0f%%)"),
			*GetName(), Attributes && Attributes->IsBleeding() ? 1 : 0,
			Attributes ? 100.f * Attributes->GetHealth() / FMath::Max(Attributes->GetEffectiveMaxHealth(), 1.f) : 0.f);
	}
	if (ThreatDistCm >= 0.f)
	{
		FacePoint(Companion, ThreatLocationCm, DeltaSeconds); // hands busy, eyes on the threat
	}
	if (Now - BandageStartSeconds >= BandageSeconds)
	{
		// One leaves the pack, and only then does it work.
		UMAInventoryComponent* Inventory = Companion->GetInventory();
		UMASurvivorAttributeSet* Attributes = Companion->GetAttributes();
		const bool bSpent = Inventory && Attributes && Inventory->RemoveItem(TEXT("Bandage"), 1) == 1;
		if (bSpent)
		{
			Attributes->Bandage();
		}
		bBandagedForInjury = true; // one attempt per injury (cleared on recovery / a fresh bleed)
		BandageStartSeconds = -1.0;
		UE_LOG(LogMACompanion, Display, TEXT("%s: %s"), *Companion->GetName(), bSpent ? TEXT("bandaged, one Bandage out of the pack") : TEXT("no Bandage left to use"));
	}
}

void AMASurvivorAIController::EngageMeleeTarget(ASurvivorCharacter* Companion, AActor* TargetZombie, float DeltaSeconds, bool bRescue)
{
	if (!Companion || !TargetZombie)
	{
		return;
	}
	const FVector PawnLocationCm = Companion->GetActorLocation();
	const FVector TargetLocationCm = TargetZombie->GetActorLocation();
	TargetSpotCm = TargetLocationCm;
	const float DistCm = static_cast<float>(FVector::Dist2D(PawnLocationCm, TargetLocationCm));

	SetCrouchDesired(Companion, false); // a fight is stood up (the leader's crouch resumes on the order states)
	const bool bSprint = bRescue || DistCm > 350.f; // rescue is the 1.8 s grapple window: always flat out
	ApplyDesiredSpeed(Companion, ASurvivorCharacter::SpeedOf(bSprint ? EMASurvivorGait::Sprint : EMASurvivorGait::Run));

	const UMAMeleeCombatComponent* Arms = Companion->GetMelee();
	const float StopCm = bRescue && Arms ? FMath::Max(MeleeStopCm, Arms->ShoveReachCm - 10.f) : MeleeStopCm; // no step more than it takes
	if (DistCm > StopCm)
	{
		// To a point well inside the reach: the walk ends the pawn's own radius before its goal, and with the goal at the
		// reach itself everybody stood 2 m off, shoving nothing (P372).
		FVector ToTargetCm = TargetLocationCm - PawnLocationCm;
		ToTargetCm.Z = 0.f;
		FVector GoalCm = TargetLocationCm - ToTargetCm.GetSafeNormal() * MeleeStopCm * 0.5f;
		FVector ProjectedCm;
		if (ProjectToNavigation(GoalCm, ProjectedCm))
		{
			GoalCm = ProjectedCm;
		}
		DriveTo(GoalCm, 5.f);
		bAtTarget = false;
		return;
	}
	bAtTarget = true;

	// In range: brake, face the target (the swing arc and the shove cone both read the pawn's
	// forward), and attack. The melee component gates stamina, combo and cooldowns itself; calling
	// only when it is not busy keeps a finished swing chaining into the next.
	if (Companion->GetCharacterMovement() && Companion->GetCharacterMovement()->Velocity.Size2D() > 10.f)
	{
		StopMovement();
		bMoveIssued = false;
	}
	FacePoint(Companion, TargetLocationCm, DeltaSeconds);

	UMAMeleeCombatComponent* Melee = Companion->GetMelee();
	if (!Melee || Melee->IsBusy())
	{
		return;
	}
	const bool bHasWeapon = Melee->GetEquippedWeapon() != nullptr;
	const bool bCrowd = CloseZombieCount >= 2 && DistCm <= Melee->ShoveReachCm;
	if (bRescue && DistCm <= Melee->ShoveReachCm)
	{
		if (Melee->RequestShove())
		{
			ShoveLandsSeconds = GetWorld()->GetTimeSeconds() + Melee->ShoveImpactSeconds; // UpdateRescuing
		}
	}
	else if (bHasWeapon && !Melee->IsWeaponBroken() && !bCrowd)
	{
		Melee->RequestLightAttack();
	}
	else if (DistCm <= Melee->ShoveReachCm)
	{
		Melee->RequestShove(); // bare hands, a broken weapon, or a crowd: the shove needs no weapon
	}
	else if (bHasWeapon)
	{
		Melee->RequestLightAttack(); // broken weapon in reach of the blade but past shove reach
	}
}

bool AMASurvivorAIController::IsPlayersCompanion(const ASurvivorCharacter* Companion) const
{
	const UWorld* World = GetWorld();
	const AMAGameState* GS = World ? World->GetGameState<AMAGameState>() : nullptr;
	return GS && !bHasExplicitLeader && Order != EMACompanionOrder::Roam && GS->GetCommunity().Contains(Companion);
}

void AMASurvivorAIController::GroupMembers(TArray<ASurvivorCharacter*, TInlineAllocator<8>>& Out) const
{
	ASurvivorCharacter* Me = GetSurvivorPawn();
	const UWorld* World = GetWorld();
	const AMAGameState* GS = World ? World->GetGameState<AMAGameState>() : nullptr;
	if (IsPlayersCompanion(Me))
	{
		for (const TObjectPtr<ASurvivorCharacter>& Member : GS->GetCommunity())
		{
			if (Member && !IsPawnDead(Member.Get()))
			{
				Out.Add(Member.Get());
			}
		}
		return;
	}
	Out.Add(Me);
	if (ASurvivorCharacter* StrayLeader = ExplicitLeader.Get())
	{
		Out.Add(StrayLeader);
	}
}

UNightGunsComponent* AMASurvivorAIController::DrawnGun(const ASurvivorCharacter* Companion) const
{
	UNightGunsComponent* Guns = Companion ? Companion->FindComponentByClass<UNightGunsComponent>() : nullptr;
	return Guns && Guns->IsDrawn() ? Guns : nullptr;
}

void AMASurvivorAIController::UpdateWeapon(ASurvivorCharacter* Companion)
{
	if (!IsPlayersCompanion(Companion))
	{
		return;
	}
	UNightGunsComponent* Guns = UNightGunsComponent::GiveTo(*Companion);
	if (!Guns->ReloadClipRifle)
	{
		const UMAGunsSettings* Settings = GetDefault<UMAGunsSettings>(); // the local player's get theirs from UGunsJoin, which reports a missing one
		Guns->ReloadClipRifle = Settings->ReloadClipRifle.LoadSynchronous();
		Guns->ReloadClipPistol = Settings->ReloadClipPistol.LoadSynchronous();
	}
	// The one place a companion's weapon comes out or goes away (P372): as the leader's has.
	if (Copy.bDrawn != Companion->IsWeaponDrawn())
	{
		ReleaseGunTrigger();
		Companion->SetWeaponDrawn(Copy.bDrawn);
	}
	if (Guns->IsDrawn() && !Guns->IsReloading() && Guns->RoundsInReserve() > 0)
	{
		// Empty: at once. Half empty: when nothing is near.
		const int32 Rounds = Guns->RoundsInGun();
		if (Rounds <= 0 || (Rounds * 2 < Guns->MagazineSize() && !bGunTriggerHeld && (ThreatDistCm < 0.f || ThreatDistCm > 1200.f)))
		{
			ReleaseGunTrigger();
			Guns->Reload();
		}
	}
}

bool AMASurvivorAIController::IsLineOfFireClear(const ASurvivorCharacter* Companion, const AActor* Target, const FVector& EyeCm, const FVector& AimPointCm) const
{
	TArray<ASurvivorCharacter*, TInlineAllocator<8>> Group;
	GroupMembers(Group);
	const FVector WayCm = (AimPointCm - EyeCm).GetSafeNormal();
	const float FarCm = static_cast<float>(FVector::Dist(EyeCm, AimPointCm));
	for (const ASurvivorCharacter* Friend : Group)
	{
		if (Friend == Companion)
		{
			continue;
		}
		const FVector MiddleCm = Friend->GetActorLocation();
		const float AlongCm = static_cast<float>(FVector::DotProduct(MiddleCm - EyeCm, WayCm));
		if (AlongCm > 0.f && AlongCm < FarCm + 60.f)
		{
			const FVector PassCm = EyeCm + WayCm * AlongCm - MiddleCm;
			if (PassCm.Size2D() < SafeLineCm + 20.f && FMath::Abs(PassCm.Z) < Friend->GetSimpleCollisionHalfHeight() + 20.f)
			{
				return false;
			}
		}
	}
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MACompanionShotLine), false, Companion);
	return !GetWorld()->LineTraceSingleByChannel(Hit, EyeCm, AimPointCm, ECC_Visibility, Params)
		|| Hit.GetActor() == Target || Cast<AMAZombieCharacter>(Hit.GetActor()) || Hit.Distance > FarCm - 40.f;
}

bool AMASurvivorAIController::TryShootTarget(ASurvivorCharacter* Companion, AActor* TargetZombie, const FVector& AimPointCm, float DeltaSeconds)
{
	UNightGunsComponent* Guns = DrawnGun(Companion);
	const UWorld* World = GetWorld();
	if (!Guns || !TargetZombie || !World)
	{
		return false;
	}
	if (Guns->IsReloading() || Guns->RoundsInGun() <= 0)
	{
		ReleaseGunTrigger();
		return false; // UpdateWeapon loads it; until then hands and feet
	}

	// From where it stands, as low as the leader is.
	SetCrouchDesired(Companion, Order == EMACompanionOrder::FollowLeader && Copy.IsLow());
	ApplyDesiredSpeed(Companion, ASurvivorCharacter::SpeedOf(EMASurvivorGait::Walk));
	if (Companion->GetVelocity().Size2D() > 10.f)
	{
		StopMovement();
		bMoveIssued = false;
	}
	bAtTarget = true;
	Guns->SetAim(true);
	bGunAimHeld = true;
	const FVector EyeCm = Guns->EyePoint();
	FacePoint(Companion, AimPointCm, DeltaSeconds);
	SetControlRotation((AimPointCm - EyeCm).Rotation());

	const double Now = World->GetTimeSeconds();
	const float OffDegrees = FMath::Abs(FMath::FindDeltaAngleDegrees(Companion->GetActorRotation().Yaw, GetControlRotation().Yaw));
	if (OffDegrees > 20.f || !IsLineOfFireClear(Companion, TargetZombie, EyeCm, AimPointCm))
	{
		Guns->SetTrigger(false);
		bGunTriggerHeld = false;
		return true;
	}
	// Short bursts with a breath between them; each is a fresh pull, which the semi-automatic guns need.
	if (!bGunTriggerHeld && Now >= NextTriggerOnSeconds)
	{
		Guns->SetTrigger(true);
		bGunTriggerHeld = true;
		NextTriggerOffSeconds = Now + TriggerBurstSeconds;
	}
	else if (bGunTriggerHeld && Now >= NextTriggerOffSeconds)
	{
		Guns->SetTrigger(false);
		bGunTriggerHeld = false;
		NextTriggerOnSeconds = Now + FMath::FRandRange(0.25, 0.55);
	}
	return true;
}

void AMASurvivorAIController::ReleaseGunTrigger()
{
	if (!bGunTriggerHeld && !bGunAimHeld)
	{
		return;
	}
	bGunTriggerHeld = false;
	bGunAimHeld = false;
	if (ASurvivorCharacter* Companion = GetSurvivorPawn())
	{
		if (UNightGunsComponent* Guns = Companion->FindComponentByClass<UNightGunsComponent>())
		{
			Guns->SetTrigger(false);
			Guns->SetAim(false);
		}
	}
}

void AMASurvivorAIController::FacePoint(ASurvivorCharacter* Companion, const FVector& PointCm, float DeltaSeconds, float TurnDegreesPerSecond)
{
	if (!Companion)
	{
		return;
	}
	FaceYaw((PointCm - Companion->GetActorLocation()).Rotation().Yaw, DeltaSeconds, TurnDegreesPerSecond);
}

FVector AMASurvivorAIController::AimPointOnZombie(AActor* ZombieActor, float HeadFraction) const
{
	if (!ZombieActor)
	{
		return FVector::ZeroVector;
	}
	// Its own bones, whatever it is doing: crawling, stooping, getting up. (An actor's place is its middle, not its feet.)
	FVector ChestCm = ZombieActor->GetActorLocation(), HeadCm = ChestCm;
	AMAZombieCharacter* Zombie = Cast<AMAZombieCharacter>(ZombieActor);
	if (Zombie)
	{
		Zombie->EnsureFreshBonesForTrace(); // behind the player's camera its body stands still while it walks: shots went through it
	}
	if (const USkeletalMeshComponent* Mesh = Zombie ? Zombie->GetMesh() : nullptr)
	{
		if (Mesh->GetBoneIndex(TEXT("spine_03")) != INDEX_NONE)
		{
			ChestCm = HeadCm = Mesh->GetSocketLocation(TEXT("spine_03"));
		}
		if (Mesh->GetBoneIndex(TEXT("head")) != INDEX_NONE)
		{
			HeadCm = Mesh->GetSocketLocation(TEXT("head"));
		}
	}
	return FMath::Lerp(ChestCm, HeadCm, FMath::Clamp(HeadFraction, 0.f, 1.f));
}

void AMASurvivorAIController::BindGunEvents()
{
	UWorld* World = GetWorld();
	UNightGunEvents* Events = World ? World->GetSubsystem<UNightGunEvents>() : nullptr;
	if (Events && BoundGunEvents.Get() != Events)
	{
		UnbindGunEvents();
		Events->OnGunEvent.AddDynamic(this, &AMASurvivorAIController::HandleGunShotEvent);
		BoundGunEvents = Events;
		bGunEventsBound = true;
	}
}

void AMASurvivorAIController::UnbindGunEvents()
{
	if (bGunEventsBound)
	{
		if (UNightGunEvents* Events = BoundGunEvents.Get())
		{
			Events->OnGunEvent.RemoveDynamic(this, &AMASurvivorAIController::HandleGunShotEvent);
		}
		BoundGunEvents.Reset();
		bGunEventsBound = false;
	}
}

void AMASurvivorAIController::HandleGunShotEvent(const FNightGunEvent& Event)
{
	if (GDebugLog != 0 && Event.Type == ENightGunEvent::Impact && Event.Shooter.Get() == GetSurvivorPawn())
	{
		UE_LOG(LogMACompanion, Display, TEXT("HIT %s: %s %s"), *GetNameSafe(Event.Shooter), *GetNameSafe(Event.HitActor), *Event.HitBone.ToString());
	}
	const UWorld* World = GetWorld();
	if (World && Event.Type == ENightGunEvent::Shot && Leader.IsValid() && Event.Shooter.Get() == Leader.Get())
	{
		(Event.bSuppressed ? LastLeaderQuietShotSeconds : LastLeaderLoudShotSeconds) = World->GetTimeSeconds();
	}
}

void AMASurvivorAIController::BuildCombatInputs(ASurvivorCharacter* Companion, ASurvivorCharacter* LeaderChar, double NowSeconds, FMACompanionCombatInputs& OutInputs) const
{
	OutInputs = FMACompanionCombatInputs();
	if (!Companion)
	{
		return;
	}
	const FVector PawnLocationCm = Companion->GetActorLocation();
	OutInputs.CompanionLocationCm = PawnLocationCm;
	OutInputs.ZombieBufferCm = ZombieBufferCm();

	if (const UMASurvivorAttributeSet* Attributes = Companion->GetAttributes())
	{
		const float EffectiveMax = FMath::Max(Attributes->GetEffectiveMaxHealth(), 1.f);
		OutInputs.HealthShare = FMath::Clamp(Attributes->GetHealth() / EffectiveMax, 0.f, 1.f);
		OutInputs.bIsBleeding = Attributes->IsBleeding();
	}
	OutInputs.bBandagedForInjury = bBandagedForInjury;
	if (const UMAInventoryComponent* Inventory = Companion->GetInventory())
	{
		for (const FMAInventoryItem& Item : Inventory->GetItems())
		{
			if (Item.Quantity > 0 && Item.ItemId == TEXT("Bandage"))
			{
				OutInputs.bHasBandageItem = true;
				break;
			}
		}
	}
	if (const UMAMeleeCombatComponent* Melee = Companion->GetMelee())
	{
		OutInputs.bHasMeleeWeapon = Melee->GetEquippedWeapon() != nullptr;
		OutInputs.bMeleeWeaponBroken = Melee->IsWeaponBroken();
		OutInputs.ShoveReachCm = Melee->ShoveReachCm;
	}
	if (const UMASurvivorSkillsComponent* Skills = Companion->GetSkills())
	{
		OutInputs.FightingStars = Skills->GetFightingStars();
		OutInputs.ShootingStars = Skills->GetShootingStars();
	}
	if (const UMASurvivorStressComponent* Stress = Companion->GetStressComponent())
	{
		OutInputs.bRefusesRetreat = Stress->IsRefusesRetreat();
		OutInputs.bCompanionQuiet = Stress->IsQuiet();
	}

	// Suppressed is the plugin's own definition: a fitted silencer or a built-in suppressed gun (the AS Val).
	if (const UNightGunsComponent* Guns = DrawnGun(Companion))
	{
		OutInputs.bHasGun = true;
		OutInputs.bGunSuppressed = Guns->IsSilenced() || Guns->GunId() == TEXT("asval");
		OutInputs.RoundsInGun = Guns->IsReloading() ? 0 : Guns->RoundsInGun();
	}

	// Beside a sneaking leader who fires a silenced gun, only silenced guns join in: a loud one would undo it.
	OutInputs.bLeaderSneaks = LeaderChar && Copy.IsLow();
	OutInputs.bGroupAttacked = NowSeconds - LastAttackSeconds <= FireLicenceSeconds;
	OutInputs.bFireFreed = OutInputs.bGroupAttacked || NowSeconds - LastLeaderLoudShotSeconds <= FireLicenceSeconds
		|| (NowSeconds - LastLeaderQuietShotSeconds <= FireLicenceSeconds && (!OutInputs.bLeaderSneaks || OutInputs.bGunSuppressed));
	OutInputs.bLeftBehind = bLeftBehind;
	if (const ASurvivorCharacter* Friend = HeldFriend.Get())
	{
		AActor* Holder = Friend->GetGrapple() && Friend->GetGrapple()->IsGrappled() ? Friend->GetGrapple()->GetGrapplingZombie() : nullptr;
		if (Holder)
		{
			OutInputs.bFriendHeld = true;
			OutInputs.GrapplingZombie = Holder;
			OutInputs.GrapplingZombieLocationCm = Holder->GetActorLocation();
		}
	}

	OutInputs.NearestZombie = ThreatZombie.Get();
	OutInputs.NearestZombieLocationCm = ThreatLocationCm;
	OutInputs.NearestDistCm = ThreatDistCm;
	OutInputs.bNearestHunts = bThreatHunts;
	OutInputs.LeaderThreatZombie = LeaderThreatZombie.Get();
	OutInputs.LeaderThreatLocationCm = LeaderThreatLocationCm;
	OutInputs.LeaderThreatDistCm = LeaderThreatDistCm;
	OutInputs.NearbyZombieCount = NearbyZombieCount;
	OutInputs.FrenziedNearbyCount = FrenziedNearbyCount;
}

bool AMASurvivorAIController::IsTargetInSight(const ASurvivorCharacter* Companion, const AActor* Target) const
{
	// P281: the zombie must be reachable by eye (walls/buildings block); ignored actors: self and target.
	UWorld* World = GetWorld();
	if (!World || !Companion || !Target || !IsValid(Target))
	{
		return false;
	}
	const FVector EyeCm = Companion->GetActorLocation() + FVector(0.f, 0.f, Companion->BaseEyeHeight); // from the middle of the body up
	const FVector ChestCm = Target->GetActorLocation() + FVector(0.f, 0.f, 30.f);
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MACompanionSight), false, Companion);
	Params.AddIgnoredActor(Target);
	return !World->LineTraceSingleByChannel(Hit, EyeCm, ChestCm, ECC_Visibility, Params);
}
