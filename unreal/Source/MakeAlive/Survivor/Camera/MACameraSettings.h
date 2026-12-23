#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "MACameraSettings.generated.h"

/** P366: what is going on around the survivor, as far as the camera cares. Each has one row of the framing table. */
UENUM()
enum class EMAFraming : uint8
{
	Walk, Sprint, Crouch, ClimbUp, ClimbDown, Edge, Cover, Hurt, Melee, Surrounded, Aim, Indoors, LowRoof, Squeezed,
	Count UMETA(Hidden)
};

/** One row of the framing table: where the third-person camera sits from the eyes (cm) and how it looks. */
USTRUCT()
struct FMACameraFraming
{
	GENERATED_BODY()

	FMACameraFraming() = default;
	FMACameraFraming(EMAFraming InSituation, float InBack, float InRight, float InUp, float InWider, float InSway)
		: Situation(InSituation), Back(InBack), Right(InRight), Up(InUp), Wider(InWider), Sway(InSway) {}

	UPROPERTY(EditAnywhere) EMAFraming Situation = EMAFraming::Walk;
	UPROPERTY(EditAnywhere) float Back = 245.f;
	/** To the side of the shoulder in use. */
	UPROPERTY(EditAnywhere) float Right = 45.f;
	UPROPERTY(EditAnywhere) float Up = -8.f;
	/** Degrees of lens added to the player's own third-person field of view. */
	UPROPERTY(EditAnywhere) float Wider = 0.f;
	/** Share of the step sway. */
	UPROPERTY(EditAnywhere) float Sway = 1.f;
};

/** Every number of the camera, in DefaultGame.ini [/Script/MakeAlive.MACameraSettings]. */
UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "Make Alive: camera"))
class MAKEALIVE_API UMACameraSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	UMACameraSettings();

	/** The framing table, weakest first: each row takes over from the ones above it by as much as its situation holds. */
	UPROPERTY(Config, EditAnywhere) TArray<FMACameraFraming> Framings;

	/** The table read for these weights (one per EMAFraming, 0 to 1). */
	FMACameraFraming Frame(const float (&Weights)[int32(EMAFraming::Count)]) const;
	/** The row of one situation; a missing one is an error and reads as walking. */
	const FMACameraFraming& Row(EMAFraming Situation) const;

	/** The lens down the sights from behind, whatever the player's option says. */
	UPROPERTY(Config, EditAnywhere) float AimFov = 70.f;
	UPROPERTY(Config, EditAnywhere) float FirstPersonFov = 95.f;

	// Gliding between framings (critically damped; higher is quicker), and the fastest the camera comes in on its own
	// (cm/s; a swinging mouse adds to it, a wall overrides it).
	UPROPERTY(Config, EditAnywhere) float GlideStiffness = 4.f;
	UPROPERTY(Config, EditAnywhere) float MaxInSpeed = 240.f;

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
	/** The slow breath of a hurt or frightened survivor (cm). */
	UPROPERTY(Config, EditAnywhere) float BreathCm = 0.8f;

	// Walls.
	UPROPERTY(Config, EditAnywhere) float ProbeRadius = 12.f;
	UPROPERTY(Config, EditAnywhere) float InStiffness = 16.f;
	UPROPERTY(Config, EditAnywhere) float OutStiffness = 3.5f;
	UPROPERTY(Config, EditAnywhere) float ShoulderStiffness = 7.f;
	/** A feeler alone does not bring the camera closer than this. */
	UPROPERTY(Config, EditAnywhere) float FeelerClosest = 40.f;
	/** With the back to a wall the side offset shrinks to this share of the room behind, so the head stays in the
	 *  picture, but not under SqueezedRight. */
	UPROPERTY(Config, EditAnywhere) float SqueezedSide = 0.6f;
	UPROPERTY(Config, EditAnywhere) float SqueezedRight = 22.f;
	/** Indoors or between walls: how far up a roof and to the sides a wall count (cm from the eyes), the width of
	 *  way that counts as narrow, and how fast the view closes and opens. */
	UPROPERTY(Config, EditAnywhere) float RoofFeel = 220.f;
	UPROPERTY(Config, EditAnywhere) float SideFeel = 300.f;
	UPROPERTY(Config, EditAnywhere) float NarrowWidth = 220.f;
	UPROPERTY(Config, EditAnywhere) float CloseStiffness = 4.f;
	/** Degrees of lens added with the back to a wall. */
	UPROPERTY(Config, EditAnywhere) float SqueezedFov = 12.f;
	/** How far along its own way (s) the camera looks for a wall. */
	UPROPERTY(Config, EditAnywhere) float LookAheadSeconds = 0.35f;
	/** Closer to the head than this, the survivor is not drawn. */
	UPROPERTY(Config, EditAnywhere) float InsideCm = 30.f;

	// The situation.
	/** Zombies within this of the survivor count as round them; this many is fully surrounded. */
	UPROPERTY(Config, EditAnywhere) float ThreatRadius = 450.f;
	UPROPERTY(Config, EditAnywhere) float ThreatFull = 4.f;
	/** Surrounded: the camera leans toward the side the zombies are on (cm). */
	UPROPERTY(Config, EditAnywhere) float ThreatLean = 30.f;
	/** Sprinting: the camera leans into a turn (cm). */
	UPROPERTY(Config, EditAnywhere) float SprintLead = 24.f;
	/** A shoulder sees this far or less, and the other one more than twice as far: the open one is taken, after
	 *  ViewWait seconds, and not twice within ViewRest. */
	UPROPERTY(Config, EditAnywhere) float ViewFeel = 700.f;
	UPROPERTY(Config, EditAnywhere) float ViewWait = 0.5f;
	UPROPERTY(Config, EditAnywhere) float ViewRest = 1.5f;
	/** On stairs, with the mouse still this long, the view tips this way (degrees), no faster than PitchSpeed. */
	UPROPERTY(Config, EditAnywhere) float MouseStill = 1.5f;
	UPROPERTY(Config, EditAnywhere) float PitchUp = 9.f;
	UPROPERTY(Config, EditAnywhere) float PitchDown = -18.f;
	UPROPERTY(Config, EditAnywhere) float PitchSpeed = 16.f;

	// G, held.
	UPROPERTY(Config, EditAnywhere) float FocusSeconds = 0.75f;
	UPROPERTY(Config, EditAnywhere) float FocusFovCut = 0.22f;
	UPROPERTY(Config, EditAnywhere) float FocusCloser = 0.12f;
	UPROPERTY(Config, EditAnywhere) float FocusSway = 0.3f;

	UPROPERTY(Config, EditAnywhere) float ViewBlendSeconds = 0.35f;
	/** The kick spring (AddKick). */
	UPROPERTY(Config, EditAnywhere) float KickStiffness = 18.f;
};
