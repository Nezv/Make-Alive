// The numbers and small tests the companion brain's files share (MASurvivorAIController*.cpp, MACompanionLead.cpp).
#pragma once

#include "CoreMinimal.h"
#include "Zombies/AI/MAZombieAIController.h"
#include "Zombies/Body/MAZombieCharacter.h"
#include "Zombies/Crowd/MAZombieMassFragments.h"

DECLARE_LOG_CATEGORY_EXTERN(LogMACompanion, Log, All);

namespace MACompanion
{
	// Following
	constexpr float StoppedSpeedCmS = 60.f;     // below this somebody is standing still
	constexpr float SlotMinCm = 280.f;          // formation slot distance from the leader (2.8 m, SPECS 2.7)
	constexpr float SlotMaxCm = 450.f;          // ... to 4.5 m
	constexpr float ArrivalRadiusCm = 70.f;     // close enough to a spot to stand and fidget
	constexpr float StopWithinCm = 600.f;       // the leader stops: whoever is this near stops too, others come up first
	constexpr float SettledFollowCm = 240.f;    // ... to here
	constexpr float StartAgainCm = 750.f;       // standing with a standing leader, this far off means walk up to them again
	constexpr float BehindFromCm = 330.f;       // this far from the slot: one gait faster ...
	constexpr float BehindToCm = 130.f;         // ... until this near
	constexpr float LeadInCm = 220.f;           // the goal lies this far ahead of a slot that moves, so nobody arrives and stops
	constexpr float CatchUpTeleportCm = 4500.f; // plan: teleport-catch-up only if stuck more than 45 m behind
	constexpr float MoveRepathSeconds = 0.5f;   // re-issue the move at least this often while away from the slot
	constexpr float DoorScanSeconds = 0.5f;

	// Fighting (engagement geometry and cadences, not balance)
	constexpr float ThreatScanSeconds = 0.25f;
	constexpr int32 SightTests = 6;               // the nearest few zombies are looked at for a clear line
	constexpr float AvoidClearSeconds = 0.75f;    // buffer must stay clear this long before resuming the order
	constexpr float CombatLostSightSeconds = 3.f; // drop a fight whose targets have been out of sight this long
	constexpr float LeashStandCm = 1200.f;        // further than this from a standing leader, ordinary fights are left ...
	constexpr float LeashWalkCm = 700.f;          // ... from one who walks or sneaks away ...
	constexpr float LeashRunCm = 350.f;           // ... or runs
	constexpr float MeleeStopCm = 115.f;          // centre distance a fighter closes to before swinging (blade tip reaches past it)
	constexpr float CloseCrowdCm = 250.f;         // zombies this close count as a crowd for the shove-over-swing choice
	constexpr float BandageSeconds = 2.f;         // hands busy bandaging before the bleed stops
	constexpr float StruggleTapSeconds = 0.25f;   // a grappled companion's struggle taps
	constexpr float FireLicenceSeconds = 8.f;     // guns stay free this long after the leader's shot, or an attack on the group
	constexpr float TriggerBurstSeconds = 0.18f;  // one trigger pull's burst
	constexpr float SafeLineCm = 45.f;            // no shot that passes this near a friend

	/** Pooled and dormant zombies are parked hidden with their collision off: never targets (P281). */
	inline bool IsTargetable(const AMAZombieCharacter* Zombie)
	{
		return Zombie && !Zombie->IsDead() && Zombie->IsActivated() && !Zombie->IsHidden() && Zombie->GetActorEnableCollision();
	}

	extern int32 GDebugLog; // MA.Debug.Companions
}
