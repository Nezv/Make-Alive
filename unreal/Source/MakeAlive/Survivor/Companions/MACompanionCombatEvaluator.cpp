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

	// 1. Rescue: the leader is held. The grapple clock (1.8 s, zombie side) is the whole window,
	// so this beats bandaging, shooting discipline and hurt alike; beyond RescueRangeCm nobody
	// arrives in time and the grappler is just the nearest threat again below.
	if (In.bLeaderGrappled && In.GrapplingZombie.IsValid())
	{
		const float DistCm = Dist2DCm(In.CompanionLocationCm, In.GrapplingZombieLocationCm);
		if (DistCm <= RescueRangeCm)
		{
			Out.Action = EMACompanionCombatAction::Rescue;
			Out.TargetZombie = In.GrapplingZombie;
			Out.TargetLocationCm = In.GrapplingZombieLocationCm;
			Out.bShootTarget = In.bHasGun && In.RoundsInGun > 0 && In.bGunSuppressed && DistCm <= GunEngageCm;
			Out.AimHeadFraction = HeadFraction;
			Out.Reason = TEXT("LeaderGrappled");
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

	// P281: a follower that has fallen far behind its leader drops ordinary combat/avoidance and lets
	// the order state (follow) catch up; rescue above still wins and bandaging had its turn.
	if (In.bLeashCombatToLeader && In.LeaderDistanceCm > CombatLeashCm)
	{
		Out.Reason = TEXT("Leash");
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

	// 3. Shoot: rounds in the gun, in gun range, and noise allows it. Suppressed is always quiet
	// enough; a loud shot needs the player to have fired loud first, or a frenzied swarm. While
	// the leader crouches in stealth an unsuppressed gun stays holstered by the same gate, and a
	// suppression-peaking (quiet) companion holds its loud fire unless the swarm is frenzied.
	const bool bFrenziedSwarm = In.FrenziedNearbyCount >= FrenziedShootCount;
	const bool bNoiseAllowsShot = In.bGunSuppressed || In.bLeaderFiredLoudRecently || bFrenziedSwarm;
	const bool bQuietHoldsFire = In.bCompanionQuiet && !bFrenziedSwarm && !In.bGunSuppressed;
	if (In.bHasGun && In.RoundsInGun > 0 && TargetDistCm <= GunEngageCm && bNoiseAllowsShot && !bQuietHoldsFire)
	{
		Out.Action = EMACompanionCombatAction::Shoot;
		Out.TargetZombie = Target;
		Out.TargetLocationCm = TargetLocationCm;
		Out.AimHeadFraction = HeadFraction;
		Out.Reason = In.bGunSuppressed ? FName(TEXT("Suppressed"))
			: (bFrenziedSwarm ? FName(TEXT("Frenzied4+")) : FName(TEXT("LeaderFired")));
		return Out;
	}

	// 4. Fight silently, unless hurt or unarmed (denial stands its ground either way): a hurt
	// companion backs off to bandage or be covered; bare hands (no melee weapon, gun empty or
	// noise-locked) don't charge, but inside shove reach they shove, which needs no weapon.
	const bool bArmed = In.bHasMeleeWeapon || In.RoundsInGun > 0;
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
