#include "Survivor/Companions/MACompanionCombatEvaluator.h" // same folder (the module root is not an include path: root files prefix AI/, files in AI\ do not)

namespace
{
	float Dist2DCm(const FVector& A, const FVector& B)
	{
		return static_cast<float>(FVector::Dist2D(A, B));
	}
}

FString UMACompanionCombatEvaluator::ActionWord(EMACompanionCombatAction Action)
{
	switch (Action)
	{
	case EMACompanionCombatAction::FightMelee: return TEXT("FightMelee");
	case EMACompanionCombatAction::Shoot: return TEXT("Shoot");
	case EMACompanionCombatAction::Rescue: return TEXT("Rescue");
	case EMACompanionCombatAction::BandageSelf: return TEXT("BandageSelf");
	case EMACompanionCombatAction::Avoid: return TEXT("Avoid");
	case EMACompanionCombatAction::None:
	default: return TEXT("None");
	}
}

float UMACompanionCombatEvaluator::EngageRangeCm(const FMACompanionCombatInputs& In)
{
	// The buffer plus a Fighting-scaled step-in: 1 star only fights what is already closing
	// (~buffer + 140 cm), 7 stars step in from ~7 m. Geometry, not damage: the swing/shove
	// itself already scales through P108's melee multipliers in the melee component.
	const float Stars = static_cast<float>(FMath::Clamp(In.FightingStars, 1, 7));
	return FMath::Clamp(In.ZombieBufferCm + 100.f + Stars * 40.f, In.ZombieBufferCm + 100.f, 700.f);
}

float UMACompanionCombatEvaluator::HeadFractionFor(int32 ShootingStars)
{
	// 1 star aims at the chest, 7 stars at the head; NightGuns' own spread/recoil multipliers
	// (already pushed by the pawn) do the rest of the Shooting scaling.
	return static_cast<float>(FMath::Clamp(ShootingStars, 1, 7) - 1) / 6.f;
}

FMACompanionCombatDecision UMACompanionCombatEvaluator::Evaluate(const FMACompanionCombatInputs& In) const
{
	FMACompanionCombatDecision Out;
	const float HeadFraction = HeadFractionFor(In.ShootingStars);

	// 1. Rescue: a friend is held. The grapple clock (1.8 s, zombie side) is the whole window,
	// so this beats bandaging, shooting discipline and hurt alike; beyond RescueRangeCm nobody
	// arrives in time and the grappler is just the nearest threat again below.
	if (In.bFriendHeld && In.GrapplingZombie.IsValid())
	{
		const float DistCm = Dist2DCm(In.CompanionLocationCm, In.GrapplingZombieLocationCm);
		if (DistCm <= RescueRangeCm)
		{
			Out.Action = EMACompanionCombatAction::Rescue;
			Out.TargetZombie = In.GrapplingZombie;
			Out.TargetLocationCm = In.GrapplingZombieLocationCm;
			Out.bShootTarget = In.bHasGun && In.RoundsInGun > 0 && DistCm <= GunEngageCm; // a hold is an attack: the guns are free
			Out.AimHeadFraction = HeadFraction;
			Out.Reason = TEXT("FriendHeld");
			return Out;
		}
	}

	// 2. Bandage: injured (under the plan's 55%, or bleeding) with a Bandage in the pack, already
	// bandaged once for this injury aside, and out of swing range. In swing range the zombie is
	// fought first; the next tick out of range bandages (and closing back in interrupts).
	const bool bThreatInSwingRange = In.NearestDistCm >= 0.f && In.NearestDistCm <= SwingRangeCm;
	const bool bNeedsBandage = (In.bIsBleeding || In.HealthShare < BandageHealthShare)
		&& In.bHasBandageItem && !In.bBandagedForInjury;
	if (bNeedsBandage && !bThreatInSwingRange)
	{
		Out.Action = EMACompanionCombatAction::BandageSelf;
		Out.Reason = In.bIsBleeding ? FName(TEXT("Bleeding")) : FName(TEXT("Hurt"));
		return Out;
	}

	// Left behind: ordinary fights and dodging wait, the order state catches up (and shoves what stands in the way).
	if (In.bLeftBehind)
	{
		Out.Reason = TEXT("Leash");
		return Out;
	}

	// 3. Shoot, only with the gun in the hands (the leader's is too then). Beside a leader who sneaks nobody shoots first:
	// not before the leader has, or a zombie has attacked one of the group. Otherwise also at what is already coming for
	// the group, and quietly at anything near. A companion gone quiet (suppression, P217) only when it must.
	const bool bFrenziedSwarm = In.FrenziedNearbyCount >= FrenziedShootCount;
	const bool bFree = In.bFireFreed || (!In.bLeaderSneaks && (In.bNearestHunts || In.bGunSuppressed || bFrenziedSwarm));
	const bool bQuietHoldsFire = In.bCompanionQuiet && !bFrenziedSwarm && !In.bGunSuppressed && !In.bGroupAttacked;
	if (In.bHasGun && In.RoundsInGun > 0 && bFree && !bQuietHoldsFire && In.NearestZombie.IsValid() && In.NearestDistCm <= GunEngageCm)
	{
		Out.Action = EMACompanionCombatAction::Shoot;
		Out.TargetZombie = In.NearestZombie;
		Out.TargetLocationCm = In.NearestZombieLocationCm;
		Out.AimHeadFraction = HeadFraction;
		Out.Reason = In.bGroupAttacked ? FName(TEXT("Attacked")) : In.bFireFreed ? FName(TEXT("LeaderFired"))
			: In.bNearestHunts ? FName(TEXT("Hunted")) : In.bGunSuppressed ? FName(TEXT("Suppressed")) : FName(TEXT("Frenzied4+"));
		return Out;
	}

	// Pick the target: the nearest zombie, unless one is on the leader (inside the buffer of them)
	// and this companion can step in on it: help kill nearby zombies (SPECS 2.7).
	AActor* Target = In.NearestZombie.Get();
	FVector TargetLocationCm = In.NearestZombieLocationCm;
	float TargetDistCm = In.NearestDistCm;
	const float EngageCm = EngageRangeCm(In);
	if (In.LeaderThreatZombie.IsValid() && In.LeaderThreatDistCm >= 0.f && In.LeaderThreatDistCm < In.ZombieBufferCm)
	{
		const float DistToLeaderThreatCm = Dist2DCm(In.CompanionLocationCm, In.LeaderThreatLocationCm);
		if (DistToLeaderThreatCm <= EngageCm && (TargetDistCm < 0.f || DistToLeaderThreatCm < TargetDistCm))
		{
			Target = In.LeaderThreatZombie.Get();
			TargetLocationCm = In.LeaderThreatLocationCm;
			TargetDistCm = DistToLeaderThreatCm;
		}
	}

	// Beside a leader who sneaks a zombie that has not noticed anybody is only kept clear of.
	if (In.bLeaderSneaks && !In.bGroupAttacked)
	{
		if (In.NearestZombie.IsValid() && In.NearestDistCm >= 0.f && In.NearestDistCm < In.ZombieBufferCm * 0.6f && !In.bRefusesRetreat)
		{
			Out.Action = EMACompanionCombatAction::Avoid;
			Out.TargetZombie = In.NearestZombie;
			Out.TargetLocationCm = In.NearestZombieLocationCm;
		}
		Out.Reason = TEXT("Sneaking");
		return Out;
	}

	// No target inside engagement range: avoid only when the nearest is already inside the buffer
	// (the P185 case; denial refuses even that), else the order states run.
	if (!Target || TargetDistCm < 0.f || TargetDistCm > EngageCm)
	{
		if (In.NearestZombie.IsValid() && In.NearestDistCm >= 0.f && In.NearestDistCm < In.ZombieBufferCm && !In.bRefusesRetreat)
		{
			Out.Action = EMACompanionCombatAction::Avoid;
			Out.TargetZombie = In.NearestZombie;
			Out.TargetLocationCm = In.NearestZombieLocationCm;
			Out.Reason = TEXT("Buffer");
			return Out;
		}
		return Out; // None
	}

	// 4. Fight silently, unless hurt or unarmed (denial stands its ground either way): a hurt
	// companion backs off to bandage or be covered; bare hands (or a gun that is not to
	// be fired) don't charge, but inside shove reach they shove, which needs no weapon.
	const bool bArmed = In.bHasMeleeWeapon;
	if (In.HealthShare < HurtAvoidShare && !In.bRefusesRetreat)
	{
		Out.Action = EMACompanionCombatAction::Avoid;
		Out.TargetZombie = Target;
		Out.TargetLocationCm = TargetLocationCm;
		Out.Reason = TEXT("Hurt");
		return Out;
	}
	if (!bArmed && TargetDistCm > In.ShoveReachCm && !In.bRefusesRetreat)
	{
		if (TargetDistCm >= In.ZombieBufferCm)
		{
			return Out; // not near enough to dodge
		}
		Out.Action = EMACompanionCombatAction::Avoid;
		Out.TargetZombie = Target;
		Out.TargetLocationCm = TargetLocationCm;
		Out.Reason = TEXT("Unarmed");
		return Out;
	}

	Out.Action = EMACompanionCombatAction::FightMelee;
	Out.TargetZombie = Target;
	Out.TargetLocationCm = TargetLocationCm;
	Out.AimHeadFraction = HeadFraction;
	Out.Reason = In.bHasMeleeWeapon ? FName(TEXT("Melee")) : FName(TEXT("ShoveOnly"));
	return Out;
}
