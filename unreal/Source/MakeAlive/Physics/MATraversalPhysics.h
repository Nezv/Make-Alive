// P028 (PHYS-14): ledge probing for vault and mantle, ready for Phase 3 MotionWarping.
//
// FMATraversalProbe::FindVaultOrMantleLedge looks ahead of a character for an obstacle whose top is 60 to 125 cm above
// its feet and says what to do with it:
//   Vault   a THIN barrier (fence, counter, window frame, <= ThinMaxThickness) with floor beyond it: go over and land on the far side.
//   Mantle  a SOLID ledge (crate, table, wide wall top) with room to stand on it: climb up and stand.
//   None    nothing there, too low (a step), too tall, a low ceiling, or no room on top or beyond.
// It is a pure query (line and sphere sweeps, one overlap test per candidate): no state, no replication, safe to call
// on the server and on a predicting client alike. It never moves anything; the result carries three capsule-centre
// transforms (front, apex, landing) for MotionWarping targets.
//
// Obstacles are found by object type (WorldStatic and WorldDynamic by default, so kickable clutter is not vaulted).
// The numbers are cm. Z up, as in Unreal.
#pragma once

#include "CoreMinimal.h"
#include "Engine/EngineTypes.h"
#include "MATraversalPhysics.generated.h"

class ACharacter;
class UWorld;

/** P028 fall rule numbers, shared by the survivor and by tests. */
namespace MATraversalPhysics
{
	/** Landing speed (cm/s, downward) below which a landing is safe: stairs and a normal jump (JumpZ 700 lands at about 7 m/s). */
	constexpr float SafeLandingSpeedCmS = 850.f;
	/** Landing speed above which a fall is lethal (about 14 m, four storeys). */
	constexpr float LethalLandingSpeedCmS = 1650.f;

	/** 0 below the safe speed; MaxHealth * t^2 up to the lethal speed (t = 0..1, so 1350 cm/s costs 39 % and the lethal speed all of it). */
	MAKEALIVE_API float FallDamage(float ImpactSpeedCmS, float MaxHealth, float SafeSpeed = SafeLandingSpeedCmS, float LethalSpeed = LethalLandingSpeedCmS);
	/** 0 at the safe speed, 1 at the lethal one: how bad the landing was. */
	MAKEALIVE_API float FallSeverity(float ImpactSpeedCmS, float SafeSpeed = SafeLandingSpeedCmS, float LethalSpeed = LethalLandingSpeedCmS);
}

UENUM(BlueprintType)
enum class EMATraversalKind : uint8
{
	None,
	/** A thin barrier with floor beyond: over it and down the other side. */
	Vault,
	/** A solid ledge: up and stand on it. */
	Mantle,
};

USTRUCT(BlueprintType)
struct MAKEALIVE_API FMATraversalParams
{
	GENERATED_BODY()

	/** Obstacle tops lower than this are steps (the movement component walks them); higher than MaxHeight is a climb, not a vault. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Traversal") float MinHeight = 60.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Traversal") float MaxHeight = 125.f;
	/** How far ahead of the capsule's edge the obstacle's face is looked for. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Traversal") float ReachDistance = 110.f;
	/** Radius of the probing spheres. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Traversal") float ProbeRadius = 12.f;
	/** An obstacle this thick or thinner is a barrier to vault; thicker is a ledge to mantle. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Traversal") float ThinMaxThickness = 60.f;
	/** The top is followed this far inward looking for its far edge. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Traversal") float MaxScanDepth = 160.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Traversal") float ScanStep = 10.f;
	/** Free height needed above the top for the body to pass or stand. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Traversal") float ClearanceAbove = 100.f;
	/** The vault lands this far past the far edge. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Traversal") float LandingForward = 45.f;
	/** The floor beyond a vaulted barrier may be this far below the character's feet (more is a jump, not a vault) or this far above (stairs behind a rail). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Traversal") float MaxDropBeyond = 120.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Traversal") float MaxRiseBeyond = 50.f;
	/** Half height of the pose the body takes over a vault (crouched-ish), used for the apex and the landing's room check. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Traversal") float VaultPoseHalfHeight = 55.f;
	/** Surfaces steeper than this (normal Z below it) are not tops or floors. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Traversal") float WalkableNormalZ = 0.7f;
	/** Object types the probe sees, ECC_TO_BITFIELD style. */
	int32 ObjectTypeMask = ECC_TO_BITFIELD(ECC_WorldStatic) | ECC_TO_BITFIELD(ECC_WorldDynamic);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Traversal") bool bDebugDraw = false;
};

USTRUCT(BlueprintType)
struct MAKEALIVE_API FMATraversalResult
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Traversal") EMATraversalKind Kind = EMATraversalKind::None;
	/** Height of the top above the character's feet, and how thick the top is (to its far edge, or to a wall behind it). */
	UPROPERTY(BlueprintReadOnly, Category = "Traversal") float ObstacleHeight = 0.f;
	UPROPERTY(BlueprintReadOnly, Category = "Traversal") float ObstacleThickness = 0.f;
	/** The face of the obstacle that was hit, and its (horizontal) normal. */
	UPROPERTY(BlueprintReadOnly, Category = "Traversal") FVector FrontPoint = FVector::ZeroVector;
	UPROPERTY(BlueprintReadOnly, Category = "Traversal") FVector FrontNormal = FVector::ZeroVector;
	/** The point on the top just past the face. */
	UPROPERTY(BlueprintReadOnly, Category = "Traversal") FVector LedgeTop = FVector::ZeroVector;
	/** Capsule-centre positions for MotionWarping: where to stand to start, the highest point over the obstacle, where to end. */
	UPROPERTY(BlueprintReadOnly, Category = "Traversal") FVector WarpStart = FVector::ZeroVector;
	UPROPERTY(BlueprintReadOnly, Category = "Traversal") FVector WarpApex = FVector::ZeroVector;
	UPROPERTY(BlueprintReadOnly, Category = "Traversal") FVector WarpLanding = FVector::ZeroVector;
	/** Facing during the move: into the obstacle. */
	UPROPERTY(BlueprintReadOnly, Category = "Traversal") FRotator WarpRotation = FRotator::ZeroRotator;

	bool IsValid() const { return Kind != EMATraversalKind::None; }
};

struct MAKEALIVE_API FMATraversalProbe
{
	/**
	 * Probes ahead of Character along Direction (flattened; zero = the actor's forward). Returns true and fills Out when
	 * there is something to vault or mantle; on false Out.Kind is None. Uses the character's capsule for sizes.
	 */
	static bool FindVaultOrMantleLedge(const ACharacter* Character, const FVector& Direction, const FMATraversalParams& Params, FMATraversalResult& Out);
};
