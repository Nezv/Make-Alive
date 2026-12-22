#include "Survivor/Camera/MASurvivorCameraComponent.h"

#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Game/Options.h"
#include "GameFramework/CharacterMovementComponent.h"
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
	Snap();
}

float UMASurvivorCameraComponent::Reach(const FVector& From, const FVector& To) const
{
	FCollisionQueryParams Query(SCENE_QUERY_STAT(MACamera), false, Myself.Get());
	if (const AActor* Look = Ignored.Get())
	{
		Query.AddIgnoredActor(Look);
	}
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
	if (const AActor* Look = Ignored.Get())
	{
		Query.AddIgnoredActor(Look);
	}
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
		double Y = Off[Axis] + Trailing, W = Own[Axis] - Target[Axis];
		Settle(Y, W, Stiffness[Axis], DeltaSeconds);
		Off[Axis] = FMath::Clamp(Y - Trailing, -Most[Axis], Most[Axis]);
		Own[Axis] = W + Target[Axis];
	}
	Lag = Frame.RotateVector(Off);
	PointSpeed = Frame.RotateVector(Own);
}

FVector UMASurvivorCameraComponent::Behind(ASurvivorCharacter& Who, const FVector& Anchor, const FRotator& Aim, float Aimed,
	float DeltaSeconds)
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
	const FRotator Frame(FMath::Clamp(FRotator::NormalizeAxis(Aim.Pitch) + float(TurnLag.Pitch), -89.f, 89.f), Aim.Yaw + TurnLag.Yaw, 0.f);
	const FRotationMatrix Axes(Frame);
	const FVector Forward = Axes.GetUnitAxis(EAxis::X), Rightward = Axes.GetUnitAxis(EAxis::Y), Upward = Axes.GetUnitAxis(EAxis::Z);

	// Indoors or in a narrow way the view stays close behind the shoulder: a roof with a wall by it, or walls on
	// both sides. Rays from the eyes, and a slow blend, so a doorway does not throw the camera in.
	const FRotationMatrix Level(FRotator(0.f, Aim.Yaw, 0.f));
	const FVector LevelRight = Level.GetUnitAxis(EAxis::Y);
	RoomWait -= DeltaSeconds;
	if (bSnap || RoomWait <= 0.f) // twenty times a second is enough for a blend this slow
	{
		RoomWait = 0.05f;
		const float Left = Ray(Anchor, Anchor - LevelRight * Set->SideFeel) * Set->SideFeel;
		const float Right = Ray(Anchor, Anchor + LevelRight * Set->SideFeel) * Set->SideFeel;
		const bool bRoof = Ray(Anchor, Anchor + FVector(0.f, 0.f, Set->RoofFeel)) < 1.f;
		const bool bWall = FMath::Min(Left, Right) < Set->SideFeel;
		const float Way = FMath::Max(Left, Right) < Set->SideFeel
			? FMath::Clamp((Set->NarrowWidth + 120.f - Left - Right) / 120.f, 0.f, 1.f) : 0.f;
		RoomNow = FMath::Max(Way, bRoof && bWall ? 1.f : 0.f);
	}
	Closed = bSnap ? RoomNow : FMath::Lerp(RoomNow, Closed, FMath::Exp(-Set->CloseStiffness * DeltaSeconds));

	// The wanted place: walking or aiming, a little closer with F, close behind where there is no room.
	float Want = FMath::Lerp(Set->Walking.Back, Set->Aiming.Back, Aimed) * (1.f - Set->FocusCloser * Focus);
	Want = FMath::Lerp(Want, FMath::Min(Want, Set->Near.Back), Closed);
	const float Narrow = FMath::Max(Tight, Closed);
	const float WantRight = FMath::Lerp(FMath::Lerp(Set->Walking.Right, Set->Aiming.Right, Aimed), Set->Near.Right, Narrow);
	const float Up = FMath::Lerp(FMath::Lerp(Set->Walking.Up, Set->Aiming.Up, Aimed), Set->Near.Up, Narrow);

	const FVector Point = Lag.SizeSquared() < 4.f ? Anchor : FMath::Lerp(Anchor, Anchor + Lag, Reach(Anchor, Anchor + Lag));

	// Feel as far back as the camera is now, not only as far as it is going: coming closer is the spring's work.
	const float Length = FMath::Max(Want, Boom);

	// The shoulder: how much room it has, sideways and then back. The other one is only looked at when this one is
	// short, or is not the chosen one.
	const UMAOptionsSubsystem* Options = nullptr;
	if (const UGameInstance* Game = GetWorld()->GetGameInstance())
	{
		Options = Game->GetSubsystem<UMAOptionsSubsystem>();
	}
	const float Preferred = Options && Options->DefaultAimShoulder() == EMAAimShoulder::Left ? -1.f : 1.f;
	auto Room = [&](float Sign, float& OutRight, float& OutBack)
	{
		const FVector Beside = Point + Rightward * (Sign * WantRight) + Upward * Up;
		const float Across = Reach(Point, Beside);
		const FVector From = FMath::Lerp(Point, Beside, Across);
		OutRight = Across * WantRight;
		OutBack = Reach(From, From - Forward * Length);
		return Across * OutBack;
	};
	float RightFree = 0.f, BackFree = 0.f;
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

	// A door frame or a corner: the shoulder is blocked (or will be, the survivor's way on) where the middle is not.
	// Come in toward the middle instead of closing up.
	const FVector Way = Who.GetVelocity() * Set->LookAheadSeconds;
	float ThenBack = 1.f;
	if (!Way.IsNearlyZero(1.f))
	{
		const FVector Full = Point + Rightward * (Shoulder * RightFree) + Upward * Up;
		const FVector Then = FMath::Lerp(Full, Full + Way, Ray(Full, Full + Way));
		ThenBack = Reach(Then, Then - Forward * Length);
	}
	const float Worst = FMath::Min(BackFree, ThenBack);
	const FVector Middle = Point + Upward * Up;
	const bool bFramed = Worst < 0.85f && Worst < Reach(Middle, Middle - Forward * Length) - 0.15f;

	// Sideways: calm toward the shoulder's room.
	const float SideGoal = Shoulder * RightFree * (bFramed ? 0.35f : 1.f);
	{
		float Y = Side - SideGoal;
		Settle(Y, SideSpeed, Set->ShoulderStiffness * (bFramed ? 1.7f : 1.f), DeltaSeconds);
		Side = bSnap ? SideGoal : SideGoal + Y;
	}
	// there already: the sweeps of Room stand for this place too
	const bool bSettled = FMath::Abs(Side - Shoulder * RightFree) < 2.f;
	FVector Beside = Point + Rightward * Side + Upward * Up;
	if (!bSettled)
	{
		Beside = FMath::Lerp(Point, Beside, Reach(Point, Beside));
	}

	// Back: in before a wall is on it. A turn of the mouse swings the camera, so it feels the way it is swinging; a
	// walk brings it where the survivor is, so it feels from there.
	const float Hard = (bSettled ? BackFree : Reach(Beside, Beside - Forward * Length)) * Length;
	float Goal = FMath::Min(Want, Hard);
	auto Feel = [&](float Share, float Weight)
	{
		Goal = FMath::Min(Goal, Want - FMath::Max(0.f, Want - Share * Length) * Weight);
	};
	const float Turning = bSnap ? 0.f : float(Turned.Yaw) / FMath::Max(DeltaSeconds, 0.001f);
	SwingRate = FMath::Lerp(Turning, SwingRate, FMath::Exp(-8.f * DeltaSeconds));
	if (FMath::Abs(SwingRate) > 5.f)
	{
		const float Toward = SwingRate > 0.f ? 1.f : -1.f;
		const float Much = FMath::Min(FMath::Abs(SwingRate) / 90.f, 1.f);
		for (const float Angle : { 10.f, 22.f, 36.f })
		{
			Feel(Ray(Beside, Beside - Forward.RotateAngleAxis(Angle * Toward, FVector::UpVector) * Length),
				Much * (Angle < 16.f ? 1.f : Angle < 30.f ? 0.85f : 0.6f));
		}
	}
	Feel(ThenBack, 0.8f);
	Goal = FMath::Max(Goal, FMath::Min(Hard, Set->Near.Back)); // a feeler alone never closes past the narrow view
	{
		const float Stiffness = Goal < Boom ? Set->InStiffness : Set->OutStiffness;
		if (BoomSpeed * (Goal - Boom) < 0.f)
		{
			BoomSpeed = 0.f; // turned about: from rest, no overshoot
		}
		float Y = Boom - Goal;
		Settle(Y, BoomSpeed, Stiffness, DeltaSeconds);
		Boom = bSnap ? Goal : FMath::Min(Goal + Y, Hard); // never behind what is really there
	}
	const float Short = 1.f - FMath::Clamp((Boom - Set->Near.Back) / FMath::Max(1.f, Set->Walking.Back - Set->Near.Back), 0.f, 1.f);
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
	const float WalkFov = Options ? Options->ThirdPersonFov() : Set->Walking.Fov;

	const FRotator Aim = Who.GetControlRotation();
	const UNightGunsComponent* Guns = Who.FindComponentByClass<UNightGunsComponent>();
	const float Aimed = Guns ? Guns->AimAlpha() : 0.f;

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
		Boom = Set->Walking.Back;
		Tight = 0.f;
	}
	const FVector Velocity = Who.GetVelocity();
	Trail(Anchor, Velocity, Aim.Yaw, Step);

	// Steps: a sway that follows the ground covered, so it is the same at any frame rate; calmer with F and the sights.
	const float Speed = Who.GetCharacterMovement()->IsMovingOnGround() ? float(Velocity.Size2D()) : 0.f;
	Phase = FMath::Fmod(Phase + Speed * Step / Set->StrideCm * UE_PI, 2.f * UE_PI);
	const float SwayGoal = FMath::Min(Speed / 500.f, 1.6f) * SwayChoice * FMath::Lerp(1.f, Set->FocusSway, Focus) * (1.f - 0.7f * Aimed);
	SwayNow = FMath::Lerp(SwayGoal, SwayNow, FMath::Exp(-8.f * Step));
	const float SwaySide = FMath::Sin(Phase) * Set->SwaySide * SwayNow;
	const float SwayUp = FMath::Sin(2.f * Phase) * Set->SwayUp * SwayNow;
	Settle(Dip, DipSpeed, Set->DipStiffness, Step);

	const FRotationMatrix Level(FRotator(0.f, Aim.Yaw, 0.f));
	const FVector Rightward = Level.GetUnitAxis(EAxis::Y);
	FVector At = GetComponentLocation() + Rightward * (SwaySide * 0.4f) + FVector(0.f, 0.f, SwayUp * 0.6f + Dip * 0.5f);
	if (ViewT > 0.f)
	{
		const FVector Far = Behind(Who, Anchor, Aim, Aimed, Step) + Rightward * SwaySide + FVector(0.f, 0.f, SwayUp + Dip);
		At = FMath::Lerp(At, Far, Out);
	}
	bSnap = false;

	const FRotator Kicked = StepKick(Step);
	Eyes.SetWorldLocationAndRotation(At, FRotator(FMath::Clamp(FRotator::NormalizeAxis(Aim.Pitch) + float(Kicked.Pitch), -89.9f, 89.9f), Aim.Yaw + Kicked.Yaw, 0.f));
	const float Lens = FMath::Lerp(Set->FirstPersonFov, FMath::Lerp(WalkFov, Set->Aiming.Fov, Aimed), Out);
	// With the back to a wall there is no room behind the head: a wider lens keeps it in the picture.
	const float Squeezed = bFirstPerson ? 0.f : FMath::Clamp((Set->Near.Back - Boom) / Set->Near.Back, 0.f, 1.f) * Out;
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

	const float Took = float((FPlatformTime::Seconds() - Started) * 1000.0);
	MeanMs = MeanMs > 0.f ? FMath::Lerp(MeanMs, Took, 0.01f) : Took;
}
