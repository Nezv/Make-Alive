#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "Engine/DeveloperSettings.h"
#include "MASurvivorCameraComponent.generated.h"

class ASurvivorCharacter;
class UCameraComponent;

/** Where the third-person camera sits from the eyes (cm), and its lens. */
USTRUCT()
struct FMACameraView
{
	GENERATED_BODY()

	FMACameraView() = default;
	FMACameraView(float InBack, float InRight, float InUp, float InFov) : Back(InBack), Right(InRight), Up(InUp), Fov(InFov) {}

	UPROPERTY(EditAnywhere) float Back = 245.f;
	UPROPERTY(EditAnywhere) float Right = 45.f;
	UPROPERTY(EditAnywhere) float Up = -8.f;
	UPROPERTY(EditAnywhere) float Fov = 80.f;
};

/** Every number of the camera, in DefaultGame.ini [/Script/MakeAlive.MACameraSettings]. */
UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "Make Alive: camera"))
class MAKEALIVE_API UMACameraSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	/** Walking (its Fov is only the default of the options page's) and aiming down a gun from behind. */
	UPROPERTY(Config, EditAnywhere) FMACameraView Walking;
	UPROPERTY(Config, EditAnywhere) FMACameraView Aiming = { 122.f, 41.f, 8.f, 70.f };
	UPROPERTY(Config, EditAnywhere) float FirstPersonFov = 95.f;

	// Weight: critically damped springs on the point the camera hangs from. Higher stiffness, less lag. Follow is the
	// share of the survivor's speed the spring keeps up with, so only starts and stops are felt, not a long trail.
	UPROPERTY(Config, EditAnywhere) float StiffnessSide = 11.f;
	UPROPERTY(Config, EditAnywhere) float StiffnessBack = 10.f;
	UPROPERTY(Config, EditAnywhere) float StiffnessUp = 16.f;
	UPROPERTY(Config, EditAnywhere) float Follow = 0.85f;
	/** The most the point trails: side, back, up (cm). */
	UPROPERTY(Config, EditAnywhere) FVector MostLag = FVector(40.f, 30.f, 30.f);
	/** How the camera's place (never its aim) trails a turn of the mouse. */
	UPROPERTY(Config, EditAnywhere) float TurnStiffness = 22.f;
	UPROPERTY(Config, EditAnywhere) float MostTurnLag = 6.f;

	// Steps and landings.
	UPROPERTY(Config, EditAnywhere) float SwaySide = 2.0f;
	UPROPERTY(Config, EditAnywhere) float SwayUp = 1.6f;
	UPROPERTY(Config, EditAnywhere) float StrideCm = 115.f;
	UPROPERTY(Config, EditAnywhere) float DipPerSpeed = 0.014f;
	UPROPERTY(Config, EditAnywhere) float MostDip = 16.f;
	UPROPERTY(Config, EditAnywhere) float DipStiffness = 11.f;

	// Walls.
	UPROPERTY(Config, EditAnywhere) float ProbeRadius = 12.f;
	/** In a narrow place the view closes up to this, over the shoulder. */
	UPROPERTY(Config, EditAnywhere) FMACameraView Near = { 75.f, 40.f, 6.f, 80.f };
	UPROPERTY(Config, EditAnywhere) float InStiffness = 16.f;
	UPROPERTY(Config, EditAnywhere) float OutStiffness = 3.5f;
	UPROPERTY(Config, EditAnywhere) float ShoulderStiffness = 7.f;
	/** Indoors or between walls: how far up a roof and to the sides a wall count (cm from the eyes), the width of
	 *  way that counts as narrow, and how fast the view closes and opens. */
	UPROPERTY(Config, EditAnywhere) float RoofFeel = 220.f;
	UPROPERTY(Config, EditAnywhere) float SideFeel = 300.f;
	UPROPERTY(Config, EditAnywhere) float NarrowWidth = 220.f;
	UPROPERTY(Config, EditAnywhere) float CloseStiffness = 4.f;
	/** Degrees of lens added with the back to a wall. */
	UPROPERTY(Config, EditAnywhere) float SqueezedFov = 12.f;
	/** How far along its own way (s) the camera looks for a wall. */
	UPROPERTY(Config, EditAnywhere) float LookAheadSeconds = 0.3f;
	/** Closer to the head than this, the survivor is not drawn. */
	UPROPERTY(Config, EditAnywhere) float InsideCm = 30.f;

	// F, held.
	UPROPERTY(Config, EditAnywhere) float FocusSeconds = 0.75f;
	UPROPERTY(Config, EditAnywhere) float FocusFovCut = 0.22f;
	UPROPERTY(Config, EditAnywhere) float FocusCloser = 0.12f;
	UPROPERTY(Config, EditAnywhere) float FocusSway = 0.3f;

	UPROPERTY(Config, EditAnywhere) float ViewBlendSeconds = 0.35f;
	/** The kick spring (AddKick). */
	UPROPERTY(Config, EditAnywhere) float KickStiffness = 18.f;
};

/**
 * P364: the local player's camera on a survivor. This component is the point at the eyes (the gun frames hang from
 * it); the survivor's UCameraComponent is its child and is placed by Update. Third person follows with weight and keeps
 * out of walls; first person is at the eyes. The view always looks where the mouse says. Nothing here replicates.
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
	/** F: a slow zoom while held. */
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
	/** Game thread time of Update, a running mean in ms. */
	float CostMs() const { return MeanMs; }

private:
	FRotator StepKick(float DeltaSeconds);
	/** Sweeps the probe from From toward To: how far of the way it gets, 0 to 1. */
	float Reach(const FVector& From, const FVector& To) const;
	/** The same with a thin ray: cheap, for feeling ahead. */
	float Ray(const FVector& From, const FVector& To) const;
	/** The third-person place for the eyes' point Anchor, looking along Aim. */
	FVector Behind(ASurvivorCharacter& Who, const FVector& Anchor, const FRotator& Aim, float Aimed, float DeltaSeconds);
	void Trail(const FVector& Anchor, const FVector& Velocity, float Yaw, float DeltaSeconds);
	void HideOwn(ASurvivorCharacter& Who, bool bHead, bool bBody);

	bool bFirstPerson = false, bFocusHeld = false, bSnap = true;
	bool bInHead = true, bBodyHidden = false, bRedress = true;
	float ViewT = 1.f;   // 0 at the eyes, 1 behind
	float FocusT = 0.f;
	float Focus = 0.f;
	float EyeOffset = 0.f;
	float Drawn = 0.f;
	float Phase = 0.f, SwayNow = 0.f;
	float Dip = 0.f, DipSpeed = 0.f;
	float Boom = 245.f, BoomSpeed = 0.f;
	float Side = 45.f, SideSpeed = 0.f;
	float Tight = 0.f, Closed = 0.f, SwingRate = 0.f;
	float RoomNow = 0.f, RoomWait = 0.f;
	float Shoulder = 1.f, SwapWait = 0.f;
	float MeanMs = 0.f;
	FVector LastAnchor = FVector::ZeroVector, Lag = FVector::ZeroVector, PointSpeed = FVector::ZeroVector;
	FRotator TurnLag = FRotator::ZeroRotator, TurnSpeed = FRotator::ZeroRotator, LastAim = FRotator::ZeroRotator;
	FVector2D Kick = FVector2D::ZeroVector, KickSpeed = FVector2D::ZeroVector;
	TWeakObjectPtr<AActor> Ignored;
	TWeakObjectPtr<AActor> Myself;
};
