#include "Survivor/Companions/MACompanionLead.h"

#include "GameFramework/CharacterMovementComponent.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Survivor/Companions/MACompanionTuning.h"

void FMACompanionLead::Start(EMACompanionPace NewPace, bool bNewDrawn)
{
	Pace = NewPace;
	if (IsMoving())
	{
		LastMove = Pace;
	}
	bDrawn = bNewDrawn;
	PaceWait = DrawnWait = FWait();
}

EMACompanionPace FMACompanionLead::PaceOf(const ASurvivorCharacter& Survivor)
{
	const EMASurvivorGait Gait = Survivor.GetGait();
	if (Survivor.GetVelocity().Size2D() < MACompanion::StoppedSpeedCmS)
	{
		return Gait == EMASurvivorGait::Sneak ? EMACompanionPace::Crouch : EMACompanionPace::Stand;
	}
	switch (Gait)
	{
	case EMASurvivorGait::Sneak: return EMACompanionPace::Sneak;
	case EMASurvivorGait::Walk: return EMACompanionPace::Walk;
	case EMASurvivorGait::Sprint: return EMACompanionPace::Sprint;
	default: return EMACompanionPace::Run;
	}
}

const TCHAR* FMACompanionLead::Word(EMACompanionPace Pace)
{
	static const TCHAR* Words[] = { TEXT("stand"), TEXT("crouch"), TEXT("sneak"), TEXT("walk"), TEXT("run"), TEXT("sprint") };
	return Words[static_cast<int32>(Pace)];
}

float FMACompanionLead::SpeedOf(EMACompanionPace Pace, bool bFaster)
{
	const float Walk = ASurvivorCharacter::SpeedOf(EMASurvivorGait::Walk), Run = ASurvivorCharacter::SpeedOf(EMASurvivorGait::Run);
	const float Sprint = ASurvivorCharacter::SpeedOf(EMASurvivorGait::Sprint);
	switch (Pace)
	{
	case EMACompanionPace::Crouch:
	case EMACompanionPace::Sneak: return ASurvivorCharacter::SpeedOf(EMASurvivorGait::Sneak);
	case EMACompanionPace::Walk: return bFaster ? Run : Walk;
	case EMACompanionPace::Sprint: return bFaster ? Sprint * 1.1f : Sprint;
	default: return bFaster ? Sprint : Run;
	}
}

bool FMACompanionLead::Ripe(FWait& Wait, bool bDiffers, double Now, int32 Place)
{
	if (!bDiffers)
	{
		Wait = FWait(); // changed their mind: nothing to copy
		return false;
	}
	if (Wait.Due < 0.0)
	{
		Wait.Seen = Now;
		Wait.Due = Now + 0.10 + 0.13 * ((Place + Changes) % 3) + FMath::FRandRange(0.0, 0.10);
	}
	return Now >= Wait.Due;
}

void FMACompanionLead::See(const ASurvivorCharacter& Leader, double Now, int32 Place, const FString& Who, bool bLog)
{
	const EMACompanionPace Seen = PaceOf(Leader);
	if (Ripe(PaceWait, Seen != Pace, Now, Place))
	{
		UE_CLOG(bLog, LogMACompanion, Display, TEXT("COPY %s: %s to %s, %.2f s after the leader"), *Who, Word(Pace), Word(Seen), Now - PaceWait.Seen);
		Pace = Seen;
		LastMove = IsMoving() ? Pace : LastMove;
		PaceWait = FWait();
		++Changes;
	}
	const bool bLeaderDrawn = Leader.IsWeaponDrawn();
	if (Ripe(DrawnWait, bLeaderDrawn != bDrawn, Now, Place))
	{
		UE_CLOG(bLog, LogMACompanion, Display, TEXT("COPY %s: weapon %s, %.2f s after the leader"), *Who, bLeaderDrawn ? TEXT("drawn") : TEXT("put away"), Now - DrawnWait.Seen);
		bDrawn = bLeaderDrawn;
		DrawnWait = FWait();
		++Changes;
	}
}
