// Who carries the guns, and where the one in use is (P372): hidden, put away on the body, in the first-person arms, or
// in the hands of the body seen from outside. The local player's component also has the keys, the HUD and the camera;
// anybody else's is worked by whoever steers that pawn, and is always seen from outside.
#include "NightGunsComponent.h"

#include "Camera/CameraComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EnhancedInputSubsystems.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "GunRules.h"
#include "NightGunsHud.h"
#include "NightGunsMath.h"

using namespace NightGuns;

namespace
{
	/** The camera is out behind past this (cm): the body is seen and holds the gun. */
	constexpr float ThirdFrom = 60.f, EyesAheadThird = 18.f;
	/** At the shoulder: the butt this far ahead of the head's middle, this far right, the sights this far under the eyes. */
	constexpr float ButtAhead = -2.f, ShoulderRight = 11.f, SightUnderEye = 6.f;
	constexpr float EyeOverHeadBone = 6.f;

	bool IsPistol(const FGunDef& Def, const FGunAnchors& A) { return Def.Casing == ECasing::Pistol && A.Muzzle.X < 20.f; }
}

APlayerController* NightGuns::LocalControllerOf(const AActor* Owner)
{
	const APawn* Pawn = Cast<APawn>(Owner);
	APlayerController* PC = Pawn ? Cast<APlayerController>(Pawn->GetController()) : nullptr;
	return (PC && PC->IsLocalController()) ? PC : nullptr;
}

UNightGunsComponent* UNightGunsComponent::GiveTo(APawn& Pawn)
{
	UNightGunsComponent* Guns = Pawn.FindComponentByClass<UNightGunsComponent>();
	if (!Guns)
	{
		Guns = NewObject<UNightGunsComponent>(&Pawn, TEXT("NightGuns"));
		Guns->RegisterComponent();
	}
	Guns->SetCarried(true);
	return Guns;
}

void UNightGunsComponent::SetCarried(bool bNewCarried)
{
	bNewCarried &= !bLocallyActive;
	if (bCarried != bNewCarried)
	{
		bCarried = bNewCarried;
		RefreshHold();
	}
}

/** Nothing pressed, nothing under way; the gun stays where it is, drawn or put away. */
void UNightGunsComponent::Rest()
{
	bFireHeld = bAimHeld = bClicked = false;
	FlashLeft = Aim = Sprint = ReloadWeight = Ready = UpHold = 0.f;
}

void UNightGunsComponent::SetLocallyActive(bool bActive)
{
	if (bLocallyActive == bActive)
	{
		return;
	}
	bLocallyActive = bActive;
	bHolstered = false; // W002: possession forgets the holster; the survivor's poll reapplies it if a melee weapon is still out
	Rest();
	Raise = bDrawn ? 1.f : 0.f;
	if (bActive)
	{
		bCarried = false;
		if (APlayerController* PC = LocalControllerOf(GetOwner()))
		{
			PC->ConsoleCommand(TEXT("r.SetNearClipPlane 3"));
			LastView = PC->GetControlRotation();
		}
	}
	else
	{
		if (ULocalPlayer* LP = BoundLocalPlayer.Get())
		{
			if (auto* Sub = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(LP); Sub && Mapping)
			{
				Sub->RemoveMappingContext(Mapping);
			}
		}
		BoundLocalPlayer.Reset();
		BoundInputComponent.Reset();
	}
	RefreshHold();
}

// W002: out of the hands for a melee weapon (one held weapon: LMB swings or fires, never both). The input mapping
// stays: slot and wheel keys draw the gun again (SelectGun un-holsters).
void UNightGunsComponent::SetHolstered(bool bNewHolstered)
{
	if (bHolstered == bNewHolstered)
	{
		return;
	}
	bHolstered = bNewHolstered;
	if (bHolstered)
	{
		Rest();
		State->ReloadLeft = 0.f; // the rounds only leave the reserve when a reload is done
		Raise = 0.f;
	}
	RefreshHold();
}

void UNightGunsComponent::SetDrawn(bool bNewDrawn)
{
	if (bDrawn == bNewDrawn)
	{
		return;
	}
	bDrawn = bNewDrawn;
	if (!bDrawn)
	{
		Rest();
		State->ReloadLeft = 0.f;
		State->BurstLeft = 0;
	}
	else if (bLocallyActive && DrawsTold < 3)
	{
		++DrawsTold;
		Notice(TEXT("H puts the weapon away"));
	}
	if (Pivot && !bHolstered)
	{
		Send(ENightGunEvent::Handling, Pivot->GetComponentTransform(), bDrawn ? TEXT("draw") : TEXT("holster"));
	}
}

/** True with the gun in the hands. The player's own keys draw it; nobody else's gun comes out by being used. */
bool UNightGunsComponent::DrawnToUse()
{
	if (!bDrawn && bLocallyActive && !bHolstered)
	{
		SetDrawn(true);
	}
	return bDrawn;
}

FVector UNightGunsComponent::EyePoint() const
{
	if (bLocallyActive || !OwnerMesh)
	{
		return Camera->GetComponentLocation();
	}
	FVector At = GetOwner()->GetActorLocation(); // the head's height, over the middle of the body: it does not sway with the walk
	At.Z = OwnerMesh->GetSocketLocation(TEXT("head")).Z + EyeOverHeadBone;
	return At;
}

/** Says anew how the gun is shown; costs nothing while that stays the same. */
void UNightGunsComponent::RefreshHold()
{
	if (!Pivot)
	{
		return; // before BeginPlay
	}
	EGunHold To = EGunHold::Hidden;
	if (!bHolstered && (bLocallyActive || bCarried))
	{
		// A game that keeps the view behind tags its pawn: a camera pushed in by a wall is still behind.
		const USceneComponent* EyeParent = Camera->GetAttachParent();
		const bool bThird = bCarried || (EyeParent && (GetOwner()->ActorHasTag(TEXT("SeenFromBehind"))
			|| FVector::Dist(Camera->GetComponentLocation(), EyeParent->GetComponentLocation()) > ThirdFrom));
		const bool bInHands = bDrawn || Raise > 0.f;
		To = bThird ? (bInHands ? EGunHold::Shoulder : EGunHold::Stowed) : (bInHands ? EGunHold::Eyes : EGunHold::Hidden);
	}
	if (To != Hold || !bHoldSet)
	{
		SetHold(To);
	}
	const bool bHud = bLocallyActive && !bHolstered && Hud.IsValid();
	UGameViewportClient* Viewport = GetWorld() ? GetWorld()->GetGameViewport() : nullptr;
	if (Viewport && bHud != bHudInViewport)
	{
		if (bHud) { Viewport->AddViewportWidgetContent(Hud.ToSharedRef(), 5); }
		else if (Hud) { Viewport->RemoveViewportWidgetContent(Hud.ToSharedRef()); }
		bHudInViewport = bHud;
	}
}

void UNightGunsComponent::SetHold(EGunHold To)
{
	Hold = To;
	bHoldSet = true;
	const bool bShown = To != EGunHold::Hidden, bInHands = To == EGunHold::Eyes || To == EGunHold::Shoulder;
	bViewThird = To == EGunHold::Stowed || To == EGunHold::Shoulder;

	// The gun hangs on the camera's frame from the eyes, on its own frame from behind.
	Pivot->AttachToComponent(bViewThird ? GunFrameTP.Get() : Camera.Get(), FAttachmentTransformRules::KeepRelativeTransform);
	const EFirstPersonPrimitiveType Type = bViewThird ? EFirstPersonPrimitiveType::None : EFirstPersonPrimitiveType::FirstPerson;
	for (UStaticMeshComponent* Mesh : { BodyMesh.Get(), MagMesh.Get(), ActionMesh.Get(), SilenceMesh.Get(), ShellMesh.Get() })
	{
		Mesh->SetFirstPersonPrimitiveType(Type);
		Mesh->SetCastShadow(bViewThird);
		Mesh->SetVisibility(bShown && Mesh != ShellMesh);
	}
	ShowSilencer();
	for (UStaticMeshComponent* Sheet : FlashPlanes)
	{
		Sheet->SetFirstPersonPrimitiveType(Type);
		Sheet->SetVisibility(false);
	}
	for (UPointLightComponent* Light : { FlashLight.Get(), GunFill.Get(), ArmFill.Get() })
	{
		if (!bInHands || !bLocallyActive)
		{
			Light->SetIntensity(0.f);
			Light->SetVisibility(false);
		}
	}

	if (!OwnerMesh || !ArmsFP || !BodyTP)
	{
		return;
	}
	// The body with the gun in its hands is a puppet of the walker's own; otherwise the walker's own is the body.
	const bool bPuppet = To == EGunHold::Shoulder;
	OwnerMesh->SetVisibility(!bPuppet);
	OwnerMesh->SetCastShadow(!bPuppet);
	BodyTP->SetVisibility(bPuppet);
	BodyTP->SetCastShadow(bPuppet);
	ArmsFP->SetVisibility(To == EGunHold::Eyes);
	for (const TCHAR* Arm : { TEXT("upperarm_l"), TEXT("upperarm_r") })
	{
		// from the eyes the arms in the gun's hands are drawn instead of the body's own
		if (To == EGunHold::Eyes) { OwnerMesh->HideBoneByName(Arm, PBO_None); }
		else { OwnerMesh->UnHideBoneByName(Arm); }
	}
}

FVector UNightGunsComponent::AtShoulder() const
{
	const FGunAnchors& A = GunAnchors[Shown];
	if (IsPistol(State->Def(), A))
	{
		return FVector(46.f - EyesAheadThird, 5.f, -9.f) - A.Sight; // a pistol, at arm's length
	}
	// The butt in the shoulder, the sights just under the eye.
	return FVector(ButtAhead - EyesAheadThird - ButtX(), ShoulderRight, -SightUnderEye - A.Sight.Z);
}

/** Drawn and not in use: in both hands before the body, the muzzle down and to the left. */
FTransform UNightGunsComponent::Lowered() const
{
	const FVector Up = AtShoulder();
	return IsPistol(State->Def(), GunAnchors[Shown])
		? FTransform(FRotator(-50.f, -12.f, 0.f), Up + FVector(-14.f, 1.f, -26.f))
		: FTransform(FRotator(-38.f, -28.f, 0.f), Up + FVector(2.f, -2.f, -20.f));
}

/** Put away: a long gun slung across the back, a pistol at the right thigh. In the world. */
FTransform UNightGunsComponent::PutAway() const
{
	const FGunAnchors& A = GunAnchors[Shown];
	const FVector Ahead = GetOwner()->GetActorForwardVector(), Right = GetOwner()->GetActorRightVector(), Top = FVector::UpVector;
	const bool bPistol = IsPistol(State->Def(), A);
	const FName Bone = bPistol ? TEXT("thigh_r") : TEXT("spine_04");
	const FVector On = OwnerMesh ? OwnerMesh->GetSocketLocation(Bone) : GetOwner()->GetActorLocation();
	const FVector Point = bPistol ? On + Right * 9.f - Top * 14.f : On - Ahead * 16.f;
	const FVector Barrel = bPistol ? -Top : (Top * 0.82f - Right * 0.57f).GetSafeNormal();
	const FVector Sights = bPistol ? Ahead : (Right * 0.82f + Top * 0.57f).GetSafeNormal();
	const FQuat Turn = FRotationMatrix::MakeFromXZ(Barrel, Sights).ToQuat();
	const float Middle = bPistol ? A.Muzzle.X * 0.5f : (ButtX() + A.Muzzle.X) * 0.5f;
	return FTransform(Turn, Point - Turn.RotateVector(FVector(Middle, 0.f, 0.f)));
}

/** A tick with the gun put away: it goes with the body, whole and still. */
void UNightGunsComponent::Stow()
{
	if (Pending >= 0)
	{
		ShowGun(Pending);
	}
	const FTransform At = PutAway();
	Pivot->SetWorldLocationAndRotation(At.GetLocation(), At.GetRotation());
	ActionMesh->SetRelativeLocation(FVector::ZeroVector);
	MagMesh->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator(0.f, 90.f, 0.f));
	MagMesh->SetVisibility(true);
}

/** The frame a gun is held in, seen from outside: at the eyes, turned with the aim when it is up and with the body when it is lowered. */
void UNightGunsComponent::PlaceFrame(float Up)
{
	const APawn* Pawn = Cast<APawn>(GetOwner());
	const FRotator Aimed = Pawn->GetControlRotation(), Level(0.f, bCarried ? Pawn->GetActorRotation().Yaw : Aimed.Yaw, 0.f);
	const FRotator View = FQuat::Slerp(Level.Quaternion(), Aimed.Quaternion(), Up).Rotator();
	const FVector Eyes = bCarried ? EyePoint() : Camera->GetAttachParent()->GetComponentLocation();
	GunFrameTP->SetWorldLocationAndRotation(Eyes + FRotator(0.f, View.Yaw, 0.f).RotateVector(FVector(EyesAheadThird, 0.f, 0.f)), View);
}
