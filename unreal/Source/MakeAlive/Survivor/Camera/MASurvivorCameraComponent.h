#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "Survivor/Camera/MACameraSenses.h"
#include "Survivor/Camera/MACameraSettings.h"
#include "MASurvivorCameraComponent.generated.h"

class APlayerController;
struct FCollisionQueryParams;
class ASurvivorCharacter;
class UCameraComponent;
class UMAOptionsSubsystem;

/**
 * P364, P366: the local player's camera on a survivor. This component is the point at the eyes (the gun frames hang
 * from it); the survivor's UCameraComponent is its child and is placed by Update. Third person follows with weight,
 * takes its framing from what is going on and keeps out of walls; first person is at the eyes. The view looks where
 * the mouse says. Nothing here replicates.
 */
UCLASS()
class MAKEALIVE_API UMASurvivorCameraComponent : public USceneComponent
{
	GENERATED_BODY()

public:
	/** The survivor's own tick, on the machine that looks through it. */
	void Update(ASurvivorCharacter& Who, UCameraComponent& Eyes, float DeltaSeconds);
	/** First person and back, smoothly; the choice is kept in the options. */
	void ToggleView();
	bool IsFirstPerson() const { return bFirstPerson; }
	/** G: a slow zoom while held. */
	void SetFocusHeld(bool bHeld) { bFocusHeld = bHeld; }
	/** A landing at this downward speed (cm/s): a soft dip. */
	void Land(float SpeedCmS);
	/** The capsule changed height: the eyes glide there. */
	void ShiftEyes(float Cm) { EyeOffset += Cm; }
	/** A new survivor: the camera is in its place at once, nothing glides there. */
	void Snap();
	/** Nobody looks through this survivor any more (a seat, another body): all of them is drawn again. */
	void Release(ASurvivorCharacter& Who);
	/**
	 * A visual kick on the camera (recoil, a blow). DegreesPitchYaw times Strength is the peak the view swings to
	 * (X: pitch, up positive; Y: yaw, right positive); a critically damped spring brings it back. Kicks add up.
	 * The control rotation is not touched: what should stay risen (recoil climb) is the caller's to add there.
	 */
	void AddKick(FVector2D DegreesPitchYaw, float Strength = 1.f);

	/** How far the camera is from this point, cm. */
	float Distance() const { return Drawn; }
	/** The camera is in the head, so it is not drawn for you. */
	bool InOwnHead() const { return bInHead; }
	/** Game thread time of Update in ms: a running mean. */
	float CostMs() const { return MeanMs; }
	/** For the probe: how much of a situation's row is in the framing now, and the shoulder in use (1 right). */
	float Held(EMAFraming Situation) const { return Weight[int32(Situation)]; }
	float ShoulderSide() const { return Shoulder; }

private:
	FRotator StepKick(float DeltaSeconds);
	/** Sweeps the probe from From toward To: how far of the way it gets, 0 to 1. */
	float Reach(const FVector& From, const FVector& To) const;
	/** The same with a thin ray: cheap, for feeling ahead. */
	float Ray(const FVector& From, const FVector& To) const;
	/** What the camera's traces do not see: the own clothes and the other survivors. */
	void Overlook(FCollisionQueryParams& Query) const;
	/** The framing's weights glide toward what the senses say. */
	void Glide(const ASurvivorCharacter& Who, bool bSmart, float Aimed, float DeltaSeconds);
	/** On stairs, with the mouse still, the view tips the way walked. The one thing that turns the camera by itself. */
	void Tip(const ASurvivorCharacter& Who, APlayerController* Player, bool bMay, float DeltaSeconds);
	/** The third-person place for the eyes' point Anchor, looking along Aim. */
	FVector Behind(ASurvivorCharacter& Who, const UMAOptionsSubsystem* Options, const FVector& Anchor, const FRotator& Aim,
		bool bSmart, float Aimed, float DeltaSeconds);
	/** Where another survivor stands in the way of the framing wanted: how to get round them. */
	void Around(const FVector& From, const FRotationMatrix& Axes, float WantBack, float WantRight, float& OutCap, float& OutPush, float& OutUp) const;
	void Trail(const FVector& Anchor, const FVector& Velocity, float Yaw, float DeltaSeconds);
	void HideOwn(ASurvivorCharacter& Who, bool bHead, bool bBody);
	/** A survivor the camera has ended up inside is not drawn for this player until it is out again. */
	void HideOthers(APlayerController* Player, const FVector& At);

	FMACameraSenses Senses;
	float Weight[int32(EMAFraming::Count)] = {};
	float WeightSpeed[int32(EMAFraming::Count)] = {};

	bool bFirstPerson = false, bFocusHeld = false, bSnap = true;
	bool bInHead = true, bBodyHidden = false, bRedress = true;
	float ViewT = 1.f;   // 0 at the eyes, 1 behind
	float FocusT = 0.f;
	float Focus = 0.f;
	float EyeOffset = 0.f;
	float Drawn = 0.f;
	float Phase = 0.f, SwayNow = 0.f, Breath = 0.f, SwayShare = 1.f, Wider = 0.f;
	float Dip = 0.f, DipSpeed = 0.f;
	float Boom = 245.f, BoomSpeed = 0.f;
	float Side = 45.f, SideSpeed = 0.f;
	float Tight = 0.f, SwingRate = 0.f, LastAimed = 0.f;
	float Shoulder = 1.f, SwapWait = 0.f;
	float ViewSide = 1.f, ViewWaited = 0.f, ViewRested = 0.f;
	float Push = 0.f, PushSpeed = 0.f, PushGoal = 0.f, Lift = 0.f, LiftSpeed = 0.f, LiftGoal = 0.f, Cap = 0.f;
	float MouseIdle = 0.f, LevelPitch = 0.f, PitchSpeedNow = 0.f;
	bool bTipped = false;
	float MeanMs = 0.f;
	/** The last sweeps: while nothing moves they stand. */
	struct FSwept
	{
		FVector Anchor = FVector::ZeroVector;
		FRotator Frame = FRotator::ZeroRotator;
		float Length = 0.f, Right = 0.f, Up = 0.f, Shoulder = 0.f, Age = 1.f;
		float RightFree = 0.f, BackFree = 0.f, ThenBack = 1.f;
		bool bFramed = false;
	} Swept;
	bool bAhead = false; // the door frame look is taken every other sweep
	float Caught = 0.f;  // how far the trailing point closed up this frame
	FVector LastAnchor = FVector::ZeroVector, Lag = FVector::ZeroVector, PointSpeed = FVector::ZeroVector;
	FRotator TurnLag = FRotator::ZeroRotator, TurnSpeed = FRotator::ZeroRotator, LastAim = FRotator::ZeroRotator;
	FRotator SeenAim = FRotator::ZeroRotator;
	FVector2D Kick = FVector2D::ZeroVector, KickSpeed = FVector2D::ZeroVector;
	TArray<TWeakObjectPtr<AActor>> Unseen;
	TWeakObjectPtr<AActor> Ignored;
	TWeakObjectPtr<AActor> Myself;
};
