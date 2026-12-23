#include "Survivor/Camera/MACameraSenses.h"

#include "Combat/MAMeleeCombatComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Physics/MAPhysicsTypes.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Zombies/Body/MAZombieCharacter.h"

namespace
{
	double FeetOf(const ASurvivorCharacter& Who)
	{
		return Who.GetActorLocation().Z - Who.GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	}
}

float FMACameraSenses::Ray(const ASurvivorCharacter& Who, const FVector& From, const FVector& To) const
{
	FCollisionQueryParams Query(SCENE_QUERY_STAT(MACameraSense), false, &Who);
	Query.AddIgnoredActor(Who.GetLookActor());
	for (const TWeakObjectPtr<ASurvivorCharacter>& Each : Others) // a companion is not a wall
	{
		if (const ASurvivorCharacter* Other = Each.Get())
		{
			Query.AddIgnoredActor(Other);
			Query.AddIgnoredActor(Other->GetLookActor());
		}
	}
	FHitResult Hit;
	return Who.GetWorld()->LineTraceSingleByChannel(Hit, From, To, ECC_Camera, Query) ? Hit.Time : 1.f;
}

/** Indoors or in a narrow way (a roof with a wall by it, or walls on both sides), and a roof low over a crouch. */
void FMACameraSenses::LookRoom(const ASurvivorCharacter& Who, const FVector& Anchor, float Yaw)
{
	const UMACameraSettings* Set = GetDefault<UMACameraSettings>();
	const FVector Side = FRotationMatrix(FRotator(0.f, Yaw, 0.f)).GetUnitAxis(EAxis::Y) * Set->SideFeel;
	const float Left = Ray(Who, Anchor, Anchor - Side) * Set->SideFeel;
	const float Right = Ray(Who, Anchor, Anchor + Side) * Set->SideFeel;
	const float Roof = Ray(Who, Anchor, Anchor + FVector(0.f, 0.f, Set->RoofFeel)) * Set->RoofFeel;
	const bool bWall = FMath::Min(Left, Right) < Set->SideFeel;
	const float Narrow = FMath::Max(Left, Right) < Set->SideFeel
		? FMath::Clamp((Set->NarrowWidth + 120.f - Left - Right) / 120.f, 0.f, 1.f) : 0.f;
	Room = FMath::Max(Narrow, Roof < Set->RoofFeel && bWall ? 1.f : 0.f);
	bLowRoof = Roof < 90.f;
}

/** The zombies and the other survivors close by. */
void FMACameraSenses::LookPawns(const ASurvivorCharacter& Who, float Yaw)
{
	const UMACameraSettings* Set = GetDefault<UMACameraSettings>();
	TArray<FOverlapResult> Found;
	FCollisionObjectQueryParams Bodies(ECC_Pawn);
	Bodies.AddObjectTypesToQuery(MAPhysics::ECC_Survivor);
	Bodies.AddObjectTypesToQuery(MAPhysics::ECC_Zombie);
	Who.GetWorld()->OverlapMultiByObjectType(Found, Who.GetActorLocation(), FQuat::Identity, Bodies,
		FCollisionShape::MakeSphere(FMath::Max(Set->ThreatRadius, 600.f)), FCollisionQueryParams(SCENE_QUERY_STAT(MACameraPawns), false, &Who));
	const FVector Rightward = FRotationMatrix(FRotator(0.f, Yaw, 0.f)).GetUnitAxis(EAxis::Y);
	TArray<const AActor*, TInlineAllocator<32>> Seen;
	Others.Reset();
	Zombies = 0;
	float Sum = 0.f;
	for (const FOverlapResult& Each : Found)
	{
		AActor* Actor = Each.GetActor();
		if (!Actor || Seen.Contains(Actor))
		{
			continue;
		}
		Seen.Add(Actor);
		if (ASurvivorCharacter* Other = Cast<ASurvivorCharacter>(Actor))
		{
			Others.Add(Other);
		}
		else if (const AMAZombieCharacter* Zombie = Cast<AMAZombieCharacter>(Actor))
		{
			const FVector To = Zombie->GetActorLocation() - Who.GetActorLocation();
			if (!Zombie->IsDead() && To.Size2D() < Set->ThreatRadius)
			{
				++Zombies;
				Sum += float(FVector::DotProduct(To.GetSafeNormal2D(), Rightward));
			}
		}
	}
	ThreatSide = Zombies > 0 ? Sum / Zombies : 0.f;
}

/** Which shoulder has the view: how far each sees ahead. */
void FMACameraSenses::LookShoulders(const ASurvivorCharacter& Who, const FVector& Anchor, float Yaw)
{
	const UMACameraSettings* Set = GetDefault<UMACameraSettings>();
	const FRotationMatrix Axes(FRotator(0.f, Yaw, 0.f));
	auto Sees = [&](float Sign)
	{
		const FVector Beside = Anchor + Axes.GetUnitAxis(EAxis::Y) * (Sign * 45.f);
		return Ray(Who, Anchor, Beside) < 1.f ? 0.f : Ray(Who, Beside, Beside + Axes.GetUnitAxis(EAxis::X) * Set->ViewFeel) * Set->ViewFeel;
	};
	const float Right = Sees(1.f), Left = Sees(-1.f);
	OpenSide = Left < Set->ViewFeel * 0.5f && Right > 2.f * Left ? 1 : Right < Set->ViewFeel * 0.5f && Left > 2.f * Right ? -1 : 0;
}

/** A drop just ahead, or something low ahead to see over. */
void FMACameraSenses::LookAhead(const ASurvivorCharacter& Who, float Yaw)
{
	const FVector Forward = FRotator(0.f, Yaw, 0.f).Vector();
	const FVector Feet(Who.GetActorLocation().X, Who.GetActorLocation().Y, FeetOf(Who));
	const FVector Low = Feet + FVector(0.f, 0.f, 55.f);
	const bool bLowHit = Ray(Who, Low, Low + Forward * 170.f) < 1.f;
	const FVector High = Feet + FVector(0.f, 0.f, 150.f);
	bCover = bLowHit && Ray(Who, High, High + Forward * 250.f) >= 1.f;
	// a drop of more than 220 under the point 130 ahead
	const FVector Over = Low + Forward * 130.f;
	bEdge = !bLowHit && Who.GetCharacterMovement()->IsMovingOnGround() && Ray(Who, Over, Over - FVector(0.f, 0.f, 275.f)) >= 1.f;
}

void FMACameraSenses::Read(ASurvivorCharacter& Who, const FVector& Anchor, float Yaw, float DeltaSeconds, bool bAll)
{
	const double Feet = FeetOf(Who);
	const float Moved = float(Feet - LastFeet);
	LastFeet = Feet;
	const float Speed = float(Who.GetVelocity().Size2D());
	if (bAll)
	{
		Rise = Climb = Swung = 0.f;
	}
	else if (Who.GetCharacterMovement()->IsMovingOnGround() && FMath::Abs(Moved) < 40.f && DeltaSeconds > 0.f)
	{
		// steps come one at a time: smoothed, then as a share of the way walked
		Rise = FMath::Lerp(Moved / DeltaSeconds, Rise, FMath::Exp(-3.f * DeltaSeconds));
		Climb = Speed > 60.f ? Rise / Speed : Climb * FMath::Exp(-0.5f * DeltaSeconds);
	}
	const UMAMeleeCombatComponent* Melee = Who.GetMelee();
	Swung = Melee && Melee->IsBusy() ? 2.f : FMath::Max(0.f, Swung - DeltaSeconds);

	// a look every other frame, so each one a few times a second
	Turn = (Turn + 1) % 8;
	if (bAll || Turn == 0)
	{
		LookRoom(Who, Anchor, Yaw);
	}
	if (bAll || Turn == 2)
	{
		LookPawns(Who, Yaw);
	}
	if (bAll || Turn == 4)
	{
		LookShoulders(Who, Anchor, Yaw);
	}
	if (bAll || Turn == 6)
	{
		LookAhead(Who, Yaw);
	}
}

void FMACameraSenses::Weigh(const ASurvivorCharacter& Who, float (&Out)[int32(EMAFraming::Count)]) const
{
	const UMACameraSettings* Set = GetDefault<UMACameraSettings>();
	const bool bCrouched = Who.IsCrouched();
	float Health = 1.f, Stress = 0.f;
	if (const UMASurvivorAttributeSet* Attributes = Who.GetAttributes())
	{
		Health = Attributes->GetHealth() / FMath::Max(1.f, Attributes->GetMaxHealth());
	}
	if (const UMASurvivorStressComponent* Component = Who.GetStressComponent())
	{
		Stress = Component->GetStress01();
	}
	for (float& Each : Out)
	{
		Each = 0.f;
	}
	auto Set1 = [&Out](EMAFraming Which, float Much) { Out[int32(Which)] = FMath::Clamp(Much, 0.f, 1.f); };
	Set1(EMAFraming::Walk, 1.f);
	Set1(EMAFraming::Sprint, (float(Who.GetVelocity().Size2D()) - 540.f) / 200.f);
	Set1(EMAFraming::Crouch, bCrouched ? 1.f : 0.f);
	Set1(EMAFraming::ClimbUp, (Climb - 0.15f) / 0.3f);
	Set1(EMAFraming::ClimbDown, (-Climb - 0.15f) / 0.3f);
	Set1(EMAFraming::Edge, bEdge ? 1.f : 0.f);
	Set1(EMAFraming::Cover, bCover && bCrouched ? 1.f : 0.f);
	Set1(EMAFraming::Hurt, FMath::Max((0.45f - Health) / 0.3f, (Stress - 0.6f) / 0.3f));
	Set1(EMAFraming::Melee, Swung > 0.f ? 1.f : 0.f);
	Set1(EMAFraming::Surrounded, (Zombies - 1.f) / FMath::Max(1.f, Set->ThreatFull - 1.f));
	Set1(EMAFraming::Indoors, Room);
	Set1(EMAFraming::LowRoof, bLowRoof && bCrouched ? 1.f : 0.f);
}
