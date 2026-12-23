#include "Survivor/Camera/MASurvivorCameraComponent.h"

#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Game/Options.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "NightGunsComponent.h"
#include "Survivor/Character/MASurvivorCharacter.h"

namespace
{
	constexpr float StandEye = 75.f, CrouchEye = 45.f; // above the capsule's centre
	constexpr float StandardEye = 165.f, EyeUnderCrown = 11.f;
	constexpr float EyesAhead = 18.f; // clear of the chest and neck
	constexpr float LeanOut = 22.f;   // further forward when looking straight down
	constexpr double KickMostDegrees = 15.0;
	constexpr float Jumped = 250.f;   // further than this in one frame is a teleport: no gliding

	/** A critically damped spring, exact for any frame time: Offset from the goal and its speed, DeltaSeconds on. */
	template <typename T>
	void Settle(T& Offset, T& Speed, float Stiffness, float DeltaSeconds)
	{
		const T Pull = Speed + Offset * Stiffness;
		const float Decay = FMath::Exp(-Stiffness * DeltaSeconds);
		Offset = (Offset + Pull * DeltaSeconds) * Decay;
		Speed = (Speed - Pull * (Stiffness * DeltaSeconds)) * Decay;
	}

	/** The same toward a goal that may move. */
	void Toward(float& Value, float& Speed, float Goal, float Stiffness, float DeltaSeconds, bool bAtOnce)
	{
		float Y = bAtOnce ? 0.f : Value - Goal;
		if (bAtOnce)
		{
			Speed = 0.f;
		}
		Settle(Y, Speed, Stiffness, DeltaSeconds);
		Value = Goal + Y;
	}
}

void UMASurvivorCameraComponent::AddKick(FVector2D DegreesPitchYaw, float Strength)
{
	// from rest, x(t) = v t e^(-wt), whose peak is v / (w e)
	KickSpeed += DegreesPitchYaw * (Strength * GetDefault<UMACameraSettings>()->KickStiffness * UE_EULERS_NUMBER);
}

FRotator UMASurvivorCameraComponent::StepKick(float DeltaSeconds)
{
	const float Stiffness = GetDefault<UMACameraSettings>()->KickStiffness;
	const FVector2D Pull = KickSpeed + Kick * Stiffness;
	const float Decay = FMath::Exp(-Stiffness * DeltaSeconds);
	Kick = (Kick + Pull * DeltaSeconds) * Decay;
	KickSpeed = (KickSpeed - Pull * (Stiffness * DeltaSeconds)) * Decay;
	return FRotator(FMath::Clamp(Kick.X, -KickMostDegrees, KickMostDegrees), FMath::Clamp(Kick.Y, -KickMostDegrees, KickMostDegrees), 0.f);
}

void UMASurvivorCameraComponent::ToggleView()
{
	bFirstPerson = !bFirstPerson;
	const UGameInstance* Game = GetWorld() ? GetWorld()->GetGameInstance() : nullptr;
	if (UMAOptionsSubsystem* Options = Game ? Game->GetSubsystem<UMAOptionsSubsystem>() : nullptr)
	{
		Options->Keep(TEXT("CameraView"), bFirstPerson ? 1 : 0);
	}
}

void UMASurvivorCameraComponent::Land(float SpeedCmS)
{
	const UMACameraSettings* Set = GetDefault<UMACameraSettings>();
	const float Peak = FMath::Clamp((SpeedCmS - 250.f) * Set->DipPerSpeed, 0.f, Set->MostDip);
	DipSpeed -= Peak * Set->DipStiffness * UE_EULERS_NUMBER;
	AddKick(FVector2D(-Peak * 0.12f, 0.f));
}

void UMASurvivorCameraComponent::Snap()
{
	bSnap = true;
	bRedress = true; // a new body: what is hidden is hidden again
	EyeOffset = 0.f;
}

void UMASurvivorCameraComponent::Release(ASurvivorCharacter& Who)
{
	bRedress = true;
	HideOwn(Who, false, false);
	Senses.Others.Reset();
	HideOthers(GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr, FVector::ZeroVector);
	Snap();
}

/** Another survivor is never a wall to the camera: it steps round them (Around) or stops drawing them (HideOthers). */
void UMASurvivorCameraComponent::Overlook(FCollisionQueryParams& Query) const
{
	if (const AActor* Look = Ignored.Get())
	{
		Query.AddIgnoredActor(Look);
	}
	for (const TWeakObjectPtr<ASurvivorCharacter>& Each : Senses.Others)
	{
		if (const ASurvivorCharacter* Other = Each.Get())
		{
			Query.AddIgnoredActor(Other);
			Query.AddIgnoredActor(Other->GetLookActor());
		}
	}
}

float UMASurvivorCameraComponent::Reach(const FVector& From, const FVector& To) const
{
	FCollisionQueryParams Query(SCENE_QUERY_STAT(MACamera), false, Myself.Get());
	Overlook(Query);
	FHitResult Hit;
	const bool bHit = GetWorld()->SweepSingleByChannel(Hit, From, To, FQuat::Identity, ECC_Camera,
		FCollisionShape::MakeSphere(GetDefault<UMACameraSettings>()->ProbeRadius), Query);
	// Already touching at the start: what is there is beside the way, not across it, if the way leads off it.
	if (bHit && Hit.bStartPenetrating)
	{
		return FVector::DotProduct(Hit.Normal, To - From) > 0.f ? 1.f : 0.f;
	}
	return bHit ? Hit.Time : 1.f;
}

float UMASurvivorCameraComponent::Ray(const FVector& From, const FVector& To) const
{
	FCollisionQueryParams Query(SCENE_QUERY_STAT(MACameraRay), false, Myself.Get());
	Overlook(Query);
	FHitResult Hit;
	return GetWorld()->LineTraceSingleByChannel(Hit, From, To, ECC_Camera, Query) ? Hit.Time : 1.f;
}

/** The point the camera hangs from trails the eyes: sideways, along and up, each on its own spring. */
void UMASurvivorCameraComponent::Trail(const FVector& Anchor, const FVector& Velocity, float Yaw, float DeltaSeconds)
{
	const UMACameraSettings* Set = GetDefault<UMACameraSettings>();
	const FVector Moved = Anchor - LastAnchor;
	LastAnchor = Anchor;
	// What the survivor's speed does not explain (a step up, a sill, a ladder) the point does not move with.
	Lag += Velocity * DeltaSeconds - Moved;

	const FRotator Frame(0.f, Yaw, 0.f);
	FVector Off = Frame.UnrotateVector(Lag), Own = Frame.UnrotateVector(PointSpeed);
	const FVector Target = Frame.UnrotateVector(Velocity);
	const float Stiffness[3] = { Set->StiffnessBack, Set->StiffnessSide, Set->StiffnessUp };
	const double Most[3] = { Set->MostLag.Y, Set->MostLag.X, Set->MostLag.Z };
	for (int32 Axis = 0; Axis < 3; ++Axis)
	{
		// with a steady speed the point stays Trailing behind it
		const double Trailing = 2.0 * (1.0 - Set->Follow) * Target[Axis] / Stiffness[Axis];
		const double Was = Off[Axis];
		double Y = Was + Trailing, W = Own[Axis] - Target[Axis];
		Settle(Y, W, Stiffness[Axis], DeltaSeconds);
		Off[Axis] = FMath::Clamp(Y - Trailing, -Most[Axis], Most[Axis]);
		if (Axis == 0)
		{
			// a sprint stopped dead: the point catches up no faster than the camera may come in (they share that pace)
			const double Fastest = Set->MaxInSpeed * DeltaSeconds;
			if (Off[0] - Was > Fastest)
			{
				Off[0] = Was + Fastest;
				W = Set->MaxInSpeed;
			}
			Caught = float(FMath::Max(0.0, Off[0] - Was));
		}
		Own[Axis] = W + Target[Axis];
	}
	Lag = Frame.RotateVector(Off);
	PointSpeed = Frame.RotateVector(Own);
}

void UMASurvivorCameraComponent::Glide(const ASurvivorCharacter& Who, bool bSmart, float Aimed, float DeltaSeconds)
{
	const UMACameraSettings* Set = GetDefault<UMACameraSettings>();
	float Goal[int32(EMAFraming::Count)];
	Senses.Weigh(Who, Goal);
	if (!bSmart)
	{
		for (const EMAFraming Each : { EMAFraming::Sprint, EMAFraming::Crouch, EMAFraming::ClimbUp, EMAFraming::ClimbDown, EMAFraming::Edge,
				 EMAFraming::Cover, EMAFraming::Hurt, EMAFraming::Melee, EMAFraming::Surrounded, EMAFraming::LowRoof })
		{
			Goal[int32(Each)] = 0.f;
		}
	}
	// the camera's own: how little room is left behind
	Goal[int32(EMAFraming::Squeezed)] = FMath::Clamp((Set->Row(EMAFraming::Indoors).Back - Boom) / 35.f, 0.f, 1.f);
	for (int32 I = 0; I < int32(EMAFraming::Count); ++I)
	{
		const EMAFraming Which = EMAFraming(I);
		Toward(Weight[I], WeightSpeed[I], Goal[I], Which == EMAFraming::Indoors ? Set->CloseStiffness : Set->GlideStiffness, DeltaSeconds, bSnap);
		Weight[I] = FMath::Clamp(Weight[I], 0.f, 1.f);
	}
	Weight[int32(EMAFraming::Walk)] = 1.f;
	Weight[int32(EMAFraming::Aim)] = Aimed; // the sights have their own blend
}

void UMASurvivorCameraComponent::Tip(const ASurvivorCharacter& Who, APlayerController* Player, bool bMay, float DeltaSeconds)
{
	const UMACameraSettings* Set = GetDefault<UMACameraSettings>();
	FRotator Aim = Who.GetControlRotation();
	if (bSnap || !Aim.Equals(SeenAim, 0.05f)) // the mouse (or anything else) turned it: it is theirs again
	{
		MouseIdle = 0.f;
		bTipped = false;
		PitchSpeedNow = 0.f;
	}
	else
	{
		MouseIdle += DeltaSeconds;
	}
	const float Up = Weight[int32(EMAFraming::ClimbUp)], Down = Weight[int32(EMAFraming::ClimbDown)];
	const float Climbing = FMath::Max(Up, Down);
	if (bMay && Player && MouseIdle > Set->MouseStill && !Player->IsInputKeyDown(EKeys::LeftMouseButton))
	{
		const float Pitch = FRotator::NormalizeAxis(Aim.Pitch);
		if (!bTipped && Climbing > 0.5f)
		{
			bTipped = true;
			LevelPitch = Pitch;
		}
		if (bTipped)
		{
			const float Goal = Climbing > 0.25f ? (Up > Down ? Set->PitchUp : Set->PitchDown) : LevelPitch;
			float Next = Pitch;
			Toward(Next, PitchSpeedNow, Goal, 3.f, DeltaSeconds, false);
			const float Most = Set->PitchSpeed * DeltaSeconds;
			Aim.Pitch = FMath::Clamp(Next, Pitch - Most, Pitch + Most);
			Player->SetControlRotation(Aim);
			bTipped = Climbing > 0.25f || FMath::Abs(float(Aim.Pitch) - LevelPitch) > 0.3f;
		}
	}
	else
	{
		PitchSpeedNow = 0.f;
	}
	SeenAim = Who.GetControlRotation();
}

void UMASurvivorCameraComponent::Around(const FVector& From, const FRotationMatrix& Axes, float WantBack, float WantRight, float& OutCap,
	float& OutPush, float& OutUp) const
{
	OutCap = OutPush = OutUp = 0.f;
	for (const TWeakObjectPtr<ASurvivorCharacter>& Each : Senses.Others)
	{
		const ASurvivorCharacter* Other = Each.Get();
		if (!Other)
		{
			continue;
		}
		// their head against the camera the framing wants: how far behind the eyes, how far off its line, how near it
		const FVector To = Other->GetActorLocation() + FVector(0.f, 0.f, 60.f) - From;
		const float Depth = -float(FVector::DotProduct(To, Axes.GetUnitAxis(EAxis::X)));
		const float Off = float(FVector::DotProduct(To, Axes.GetUnitAxis(EAxis::Y))) - WantRight;
		const float Near = WantBack - Depth;
		const float Half = 40.f + 0.7f * FMath::Max(Near, 0.f);
		if (Near < -50.f || Near > 200.f || FMath::Abs(Off) > Half)
		{
			continue;
		}
		if (Depth > 130.f) // well behind the survivor: the camera comes round in front of them
		{
			OutCap = OutCap > 0.f ? FMath::Min(OutCap, Depth - 60.f) : Depth - 60.f;
		}
		else // beside: a step round, away from them and up
		{
			const float Step = FMath::Min(Half - FMath::Abs(Off) + 15.f, 60.f);
			if (Step > FMath::Abs(OutPush))
			{
				OutPush = Off > 0.f ? -Step : Step;
			}
			OutUp = 26.f;
		}
	}
}

FVector UMASurvivorCameraComponent::Behind(ASurvivorCharacter& Who, const UMAOptionsSubsystem* Options, const FVector& Anchor,
	const FRotator& Aim, bool bSmart, float Aimed, float DeltaSeconds)
{
	const UMACameraSettings* Set = GetDefault<UMACameraSettings>();

	// The camera's place trails a turn a little; where it looks never does.
	const FRotator Turned = (Aim - LastAim).GetNormalized();
	LastAim = Aim;
	{
		double* Lags[2] = { &TurnLag.Pitch, &TurnLag.Yaw };
		double* Speeds[2] = { &TurnSpeed.Pitch, &TurnSpeed.Yaw };
		const double Steps[2] = { Turned.Pitch, Turned.Yaw };
		for (int32 I = 0; I < 2; ++I)
		{
			double Y = *Lags[I] - Steps[I] * 0.4, W = *Speeds[I];
			Settle(Y, W, Set->TurnStiffness, DeltaSeconds);
			*Lags[I] = FMath::Clamp(Y, -Set->MostTurnLag, Set->MostTurnLag);
			*Speeds[I] = W;
		}
	}
	const float Turning = bSnap ? 0.f : float(Turned.Yaw) / FMath::Max(DeltaSeconds, 0.001f);
	SwingRate = FMath::Lerp(Turning, SwingRate, FMath::Exp(-8.f * DeltaSeconds));
	const FRotator Frame(FMath::Clamp(FRotator::NormalizeAxis(Aim.Pitch) + float(TurnLag.Pitch), -89.f, 89.f), Aim.Yaw + TurnLag.Yaw, 0.f);
	const FRotationMatrix Axes(Frame);
	const FVector Forward = Axes.GetUnitAxis(EAxis::X), Rightward = Axes.GetUnitAxis(EAxis::Y), Upward = Axes.GetUnitAxis(EAxis::Z);

	// The framing from the table. The distance back leaves out "squeezed", which follows from it; to the side and up
	// also count a boom a wall has shortened as indoors.
	float Weights[int32(EMAFraming::Count)];
	FMemory::Memcpy(Weights, Weight, sizeof(Weights));
	Weights[int32(EMAFraming::Squeezed)] = 0.f;
	const FMACameraFraming Plan = Set->Frame(Weights);
	Weights[int32(EMAFraming::Squeezed)] = Weight[int32(EMAFraming::Squeezed)];
	Weights[int32(EMAFraming::Indoors)] = FMath::Max(Weights[int32(EMAFraming::Indoors)], Tight);
	const FMACameraFraming Look = Set->Frame(Weights);
	Wider = Look.Wider;
	SwayShare = Look.Sway;

	float Want = Plan.Back * (1.f - Set->FocusCloser * Focus);
	// little room behind: less to the side, or the head is out of the picture
	const float WantRight = FMath::Min(Look.Right, FMath::Max(Set->SqueezedRight, Boom * Set->SqueezedSide));

	const FVector Point = Lag.SizeSquared() < 4.f ? Anchor : FMath::Lerp(Anchor, Anchor + Lag, Reach(Anchor, Anchor + Lag));

	// The shoulder: the player's choice in the options; left to the camera, the one with the view.
	const bool bAuto = bSmart && Options && Options->AutoShoulder();
	if (bAuto)
	{
		ViewRested += DeltaSeconds;
		ViewWaited = Senses.OpenSide != 0 && Senses.OpenSide != int32(ViewSide) && Aimed < 0.1f ? ViewWaited + DeltaSeconds : 0.f;
		if (bSnap)
		{
			ViewSide = Senses.OpenSide != 0 ? float(Senses.OpenSide) : 1.f;
		}
		else if (ViewWaited > Set->ViewWait && ViewRested > Set->ViewRest)
		{
			ViewSide = float(Senses.OpenSide);
			ViewWaited = ViewRested = 0.f;
		}
	}
	const float Preferred = bAuto ? ViewSide : Options && Options->DefaultAimShoulder() == EMAAimShoulder::Left ? -1.f : 1.f;

	// Another survivor in the way. Aiming, what was decided stays: the camera does not shift under the shot.
	if (Aimed < 0.5f)
	{
		Cap = PushGoal = LiftGoal = 0.f;
		if (bSmart)
		{
			Around(Point, Axes, Want, Shoulder * WantRight, Cap, PushGoal, LiftGoal);
		}
	}
	Toward(Push, PushSpeed, PushGoal, Set->ShoulderStiffness, DeltaSeconds, bSnap);
	Toward(Lift, LiftSpeed, LiftGoal, Set->ShoulderStiffness, DeltaSeconds, bSnap);
	if (Cap > 0.f)
	{
		Want = FMath::Min(Want, FMath::Max(Cap, Set->Row(EMAFraming::Indoors).Back));
	}
	const float Up = Look.Up + Lift;
	// leaning toward the zombies round the survivor, into a sprinting turn, and away from a companion
	const float Lean = Senses.ThreatSide * Set->ThreatLean * Weight[int32(EMAFraming::Surrounded)]
		+ FMath::Clamp(SwingRate / 120.f, -1.f, 1.f) * Set->SprintLead * Weight[int32(EMAFraming::Sprint)] + Push;

	// Feel as far back as the camera is now, not only as far as it is going: coming closer is the spring's work.
	const float Length = FMath::Max(Want, Boom);

	// The shoulder: how much room it has, sideways and then back. The other one is only looked at when this one is
	// short, or is not the preferred one. While nothing moves the last answers stand.
	float RightFree = 0.f, BackFree = 0.f, ThenBack = 1.f;
	bool bFramed = false;
	Swept.Age += DeltaSeconds;
	const bool bStill = !bSnap && Swept.Age < 0.1f && Shoulder == Preferred && Shoulder == Swept.Shoulder
		&& FVector::DistSquared(Point, Swept.Anchor) < 0.25f && Frame.Equals(Swept.Frame, 0.05f) && FMath::Abs(Length - Swept.Length) < 0.5f
		&& FMath::Abs(WantRight - Swept.Right) < 0.5f && FMath::Abs(Up - Swept.Up) < 0.5f;
	if (bStill)
	{
		RightFree = Swept.RightFree;
		BackFree = Swept.BackFree;
		ThenBack = Swept.ThenBack;
		bFramed = Swept.bFramed;
	}
	else
	{
		auto Room = [&](float Sign, float& OutRight, float& OutBack)
		{
			const FVector Beside = Point + Rightward * (Sign * WantRight) + Upward * Up;
			const float Across = Reach(Point, Beside);
			const FVector From = FMath::Lerp(Point, Beside, Across);
			OutRight = Across * WantRight;
			OutBack = Reach(From, From - Forward * Length);
			return Across * OutBack;
		};
		float Score = Room(Shoulder, RightFree, BackFree);
		bool bSwap = false;
		if (bSnap || Score < 0.6f || Shoulder != Preferred)
		{
			float OtherRight = 0.f, OtherBack = 0.f;
			const float Other = Room(-Shoulder, OtherRight, OtherBack);
			if (bSnap)
			{
				bSwap = Shoulder != Preferred ? Other >= Score : Other > Score + 0.3f;
			}
			else if ((Score < 0.45f && Other > Score + 0.3f) || (Shoulder != Preferred && (Other > 0.85f || Other >= Score)))
			{
				SwapWait += DeltaSeconds;
				bSwap = SwapWait > (Shoulder == Preferred ? 0.2f : 1.f);
			}
			else
			{
				SwapWait = 0.f;
			}
			if (bSwap)
			{
				Shoulder = -Shoulder;
				RightFree = OtherRight;
				BackFree = OtherBack;
				SwapWait = 0.f;
			}
		}
		else
		{
			SwapWait = 0.f;
		}

		// A door frame or a corner: the shoulder is blocked (or will be, the survivor's way on) where the middle is
		// not. Come in toward the middle instead of closing up. It may be a frame old: looked at every other time.
		bAhead = !bAhead;
		if (!bSnap && !bAhead && Swept.Shoulder == Shoulder)
		{
			ThenBack = Swept.ThenBack;
			bFramed = Swept.bFramed;
		}
		else
		{
			const FVector Way = Who.GetVelocity() * Set->LookAheadSeconds;
			if (!Way.IsNearlyZero(1.f))
			{
				const FVector Full = Point + Rightward * (Shoulder * RightFree) + Upward * Up;
				const FVector Then = FMath::Lerp(Full, Full + Way, Ray(Full, Full + Way));
				ThenBack = Reach(Then, Then - Forward * Length);
			}
			const float Worst = FMath::Min(BackFree, ThenBack);
			const FVector Middle = Point + Upward * Up;
			bFramed = Worst < 0.85f && Worst < Reach(Middle, Middle - Forward * Length) - 0.15f;
		}
		Swept = { Point, Frame, Length, WantRight, Up, Shoulder, 0.f, RightFree, BackFree, ThenBack, bFramed };
	}

	// Sideways: calm toward the shoulder's room.
	const float SideGoal = Shoulder * RightFree * (bFramed ? 0.35f : 1.f) + Lean;
	Toward(Side, SideSpeed, SideGoal, Set->ShoulderStiffness * (bFramed ? 1.7f : 1.f), DeltaSeconds, bSnap);
	// there already: the sweeps of Room stand for this place too
	const bool bSettled = FMath::Abs(Side - Shoulder * RightFree) < 2.f;
	FVector Beside = Point + Rightward * Side + Upward * Up;
	if (!bSettled)
	{
		Beside = FMath::Lerp(Point, Beside, Reach(Point, Beside));
	}

	// Back: in before a wall is on it. A turn of the mouse swings the camera, so it feels the way it is swinging, as far
	// round as it will be in a moment; a walk brings it where the survivor is, so it feels from there.
	const float Hard = (bSettled ? BackFree : Reach(Beside, Beside - Forward * Length)) * Length;
	float Goal = FMath::Min(Want, Hard);
	auto Feel = [&](float Share, float Much)
	{
		Goal = FMath::Min(Goal, Want - FMath::Max(0.f, Want - Share * Length) * Much);
	};
	const float Rate = FMath::Abs(SwingRate);
	if (Rate > 5.f)
	{
		const float Way = SwingRate > 0.f ? 1.f : -1.f;
		const float Much = FMath::Min(Rate / 90.f, 1.f);
		const float Ahead[3] = { 0.07f, 0.17f, 0.3f };
		for (int32 I = 0; I < 3; ++I)
		{
			const float Angle = FMath::Clamp(Rate * Ahead[I], 6.f * (I + 1), 25.f * (I + 1));
			const float Far = Length + Set->ProbeRadius;
			const float Hit = Ray(Beside, Beside - Forward.RotateAngleAxis(Angle * Way, FVector::UpVector) * Far) * Far;
			Feel(FMath::Max(0.f, Hit - Set->ProbeRadius) / Length, Much * (I < 2 ? 1.f : 0.85f));
		}
	}
	Feel(ThenBack, 0.8f);
	Goal = FMath::Max(Goal, FMath::Min(Hard, Set->FeelerClosest)); // a feeler alone never closes past this
	{
		const float Stiffness = Goal < Boom ? Set->InStiffness : Set->OutStiffness;
		if (BoomSpeed * (Goal - Boom) < 0.f)
		{
			BoomSpeed = 0.f; // turned about: from rest, no overshoot
		}
		float Y = Boom - Goal;
		Settle(Y, BoomSpeed, Stiffness, DeltaSeconds);
		float Next = Goal + Y;
		// in no faster than this of its own accord; the sights and a swinging mouse may be quicker
		// (what the point caught up by this frame counts toward it)
		const float Allow = FMath::Max(0.f, (Set->MaxInSpeed + Rate * 2.f) * DeltaSeconds - Caught) + FMath::Abs(Aimed - LastAimed) * 200.f;
		if (Next < Boom - Allow)
		{
			Next = Boom - Allow;
			BoomSpeed = -Allow / FMath::Max(DeltaSeconds, 0.001f);
		}
		Boom = bSnap ? Goal : FMath::Min(Next, Hard); // never behind what is really there
	}
	LastAimed = Aimed;
	const float Close = Set->Row(EMAFraming::Indoors).Back;
	const float Short = 1.f - FMath::Clamp((Boom - Close) / FMath::Max(1.f, Set->Row(EMAFraming::Walk).Back - Close), 0.f, 1.f);
	Tight = bSnap ? Short : FMath::Lerp(Short, Tight, FMath::Exp(-6.f * DeltaSeconds));

	return Beside - Forward * Boom;
}

void UMASurvivorCameraComponent::HideOwn(ASurvivorCharacter& Who, bool bHead, bool bBody)
{
	if (!bRedress && bHead == bInHead && bBody == bBodyHidden)
	{
		return;
	}
	bRedress = false;
	bInHead = bHead;
	bBodyHidden = bBody;
	TArray<UPrimitiveComponent*> Parts = { Who.GetMesh(), Who.Head };
	if (const AActor* Look = Who.GetLookActor())
	{
		TInlineComponentArray<UPrimitiveComponent*> Worn(Look);
		Parts.Append(Worn);
	}
	for (UPrimitiveComponent* Part : Parts)
	{
		if (Part->IsVisible()) // what is not drawn for anyone casts no shadow either
		{
			Part->bCastHiddenShadow = true;
		}
		Part->SetOwnerNoSee(bBody);
	}
	Who.HideOwnHead(bHead || bBody);
}

void UMASurvivorCameraComponent::HideOthers(APlayerController* Player, const FVector& At)
{
	TArray<TWeakObjectPtr<AActor>> Inside;
	for (const TWeakObjectPtr<ASurvivorCharacter>& Each : Senses.Others)
	{
		ASurvivorCharacter* Other = Each.Get();
		if (!Other)
		{
			continue;
		}
		const FVector Middle = Other->GetActorLocation();
		const float Near = FMath::PointDistToSegment(At, Middle - FVector(0.f, 0.f, 60.f), Middle + FVector(0.f, 0.f, 65.f));
		if (Near < (Unseen.Contains(Other) ? 55.f : 40.f))
		{
			Inside.Add(Other);
			if (AActor* Look = Other->GetLookActor())
			{
				Inside.Add(Look);
			}
		}
	}
	if (!Player || Inside == Unseen)
	{
		return;
	}
	for (const TWeakObjectPtr<AActor>& Each : Unseen)
	{
		Player->HiddenActors.Remove(Each.Get());
	}
	for (const TWeakObjectPtr<AActor>& Each : Inside)
	{
		Player->HiddenActors.AddUnique(Each.Get());
	}
	Unseen = MoveTemp(Inside);
}

void UMASurvivorCameraComponent::Update(ASurvivorCharacter& Who, UCameraComponent& Eyes, float DeltaSeconds)
{
	const double Started = FPlatformTime::Seconds();
	const UMACameraSettings* Set = GetDefault<UMACameraSettings>();
	const float Step = FMath::Min(DeltaSeconds, 0.1f);
	Myself = &Who;
	Ignored = Who.GetLookActor();

	const UGameInstance* Game = GetWorld()->GetGameInstance();
	const UMAOptionsSubsystem* Options = Game ? Game->GetSubsystem<UMAOptionsSubsystem>() : nullptr;
	if (Options)
	{
		if (const int32* View = Options->SavedValue(TEXT("CameraView")))
		{
			bFirstPerson = *View != 0;
		}
	}
	const float SwayChoice = Options ? Options->CameraSway() : 1.f;
	const float WalkFov = Options ? Options->ThirdPersonFov() : 80.f;
	const bool bSmart = !Options || Options->SmartCamera();

	APlayerController* Player = Cast<APlayerController>(Who.GetController());
	const UNightGunsComponent* Guns = Who.FindComponentByClass<UNightGunsComponent>();
	const float Aimed = Guns ? Guns->AimAlpha() : 0.f;
	Tip(Who, Player, bSmart && !bFirstPerson && Aimed < 0.05f, Step);
	const FRotator Aim = Who.GetControlRotation();

	ViewT = bSnap ? (bFirstPerson ? 0.f : 1.f) : FMath::Clamp(ViewT + (bFirstPerson ? -Step : Step) / Set->ViewBlendSeconds, 0.f, 1.f);
	const float Out = FMath::SmoothStep(0.f, 1.f, ViewT);
	FocusT = FMath::Clamp(FocusT + (bFocusHeld ? Step : -Step) / Set->FocusSeconds, 0.f, 1.f);
	Focus = FMath::SmoothStep(0.f, 1.f, FocusT);

	// The point at the eyes, where the guns' frames hang: exactly on the survivor, no weight in it.
	EyeOffset *= FMath::Exp(-14.f * Step);
	const float Shift = (Who.bHasProfile && Who.GetLookActor()) ? Who.Profile.Height - EyeUnderCrown - StandardEye : 0.f;
	const float Eye = (Who.IsCrouched() ? CrouchEye : StandEye) + EyeOffset + Shift;
	const float Down = FMath::Max(0.f, -FRotator::NormalizeAxis(Aim.Pitch)) / 90.f;
	SetRelativeLocation(FVector((EyesAhead + LeanOut * Down) * (1.f - Out), 0.f, Eye));
	SetWorldRotation(Aim);

	const FVector Anchor = Who.GetActorLocation() + FVector(0.f, 0.f, Eye);
	if (bSnap || FVector::DistSquared(Anchor, LastAnchor) > FMath::Square(Jumped))
	{
		bSnap = true;
		LastAnchor = Anchor;
		Lag = PointSpeed = FVector::ZeroVector;
		TurnLag = TurnSpeed = FRotator::ZeroRotator;
		LastAim = Aim;
		BoomSpeed = SideSpeed = Dip = DipSpeed = 0.f;
		SwingRate = 0.f;
		Boom = Set->Row(EMAFraming::Walk).Back;
		Tight = 0.f;
		Cap = PushGoal = LiftGoal = 0.f;
		Swept.Age = 1.f;
		ViewWaited = 0.f;
	}
	const FVector Velocity = Who.GetVelocity();
	Trail(Anchor, Velocity, Aim.Yaw, Step);
	Senses.Read(Who, Anchor, Aim.Yaw, Step, bSnap);
	Glide(Who, bSmart, Aimed, Step);

	// Steps: a sway that follows the ground covered, so it is the same at any frame rate; calmer with F and the sights.
	const float Speed = Who.GetCharacterMovement()->IsMovingOnGround() ? float(Velocity.Size2D()) : 0.f;
	Phase = FMath::Fmod(Phase + Speed * Step / Set->StrideCm * UE_PI, 2.f * UE_PI);
	const float Share = ViewT > 0.f ? SwayShare : 1.f - 0.7f * Aimed;
	const float SwayGoal = FMath::Min(Speed / 500.f, 1.6f) * SwayChoice * FMath::Lerp(1.f, Set->FocusSway, Focus) * Share;
	SwayNow = FMath::Lerp(SwayGoal, SwayNow, FMath::Exp(-8.f * Step));
	const float SwaySide = FMath::Sin(Phase) * Set->SwaySide * SwayNow;
	// hurt or frightened: a slow breath on top
	Breath = FMath::Fmod(Breath + Step * 0.35f * 2.f * UE_PI, 2.f * UE_PI);
	const float SwayUp = FMath::Sin(2.f * Phase) * Set->SwayUp * SwayNow
		+ FMath::Sin(Breath) * Set->BreathCm * SwayChoice * Weight[int32(EMAFraming::Hurt)];
	Settle(Dip, DipSpeed, Set->DipStiffness, Step);

	const FRotationMatrix Level(FRotator(0.f, Aim.Yaw, 0.f));
	const FVector Rightward = Level.GetUnitAxis(EAxis::Y);
	FVector At = GetComponentLocation() + Rightward * (SwaySide * 0.4f) + FVector(0.f, 0.f, SwayUp * 0.6f + Dip * 0.5f);
	if (ViewT > 0.f)
	{
		const FVector Far = Behind(Who, Options, Anchor, Aim, bSmart, Aimed, Step) + Rightward * SwaySide + FVector(0.f, 0.f, SwayUp + Dip);
		At = FMath::Lerp(At, Far, Out);
	}
	bSnap = false;

	const FRotator Kicked = StepKick(Step);
	Eyes.SetWorldLocationAndRotation(At, FRotator(FMath::Clamp(FRotator::NormalizeAxis(Aim.Pitch) + float(Kicked.Pitch), -89.9f, 89.9f), Aim.Yaw + Kicked.Yaw, 0.f));
	const float Lens = FMath::Lerp(Set->FirstPersonFov, FMath::Lerp(WalkFov + Wider, Set->AimFov, Aimed), Out);
	// With the back to a wall there is no room behind the head: a wider lens keeps it in the picture.
	const float Squeezed = bFirstPerson ? 0.f : Weight[int32(EMAFraming::Squeezed)] * Out;
	Eyes.SetFieldOfView((Lens + Set->SqueezedFov * Squeezed) * (1.f - Set->FocusFovCut * Focus));

	Drawn = FVector::Dist(At, GetComponentLocation());

	// The guns and the scope ask by this tag whether they are looked at from behind.
	const bool bFromBehind = Out > 0.25f;
	if (bFromBehind)
	{
		Who.Tags.AddUnique(TEXT("SeenFromBehind"));
	}
	else
	{
		Who.Tags.Remove(TEXT("SeenFromBehind"));
	}

	// The survivor is not drawn only when the camera is really in them; at the eyes the head is off, and with the
	// first-person arms up the whole body (they are the arms then).
	const FVector Head = Anchor - FVector(0.f, 0.f, 6.f);
	const bool bInside = bFromBehind && FVector::Dist(At, Head) < Set->InsideCm + (bBodyHidden ? 6.f : 0.f);
	const UPoseableMeshComponent* Arms = Who.Arms.Get();
	HideOwn(Who, !bFromBehind || bInside, bInside || (!bFromBehind && Arms && Arms->GetVisibleFlag()));
	HideOthers(Player, At);

	const float Took = float((FPlatformTime::Seconds() - Started) * 1000.0);
	MeanMs = MeanMs > 0.f ? FMath::Lerp(MeanMs, Took, 0.01f) : Took;
}
