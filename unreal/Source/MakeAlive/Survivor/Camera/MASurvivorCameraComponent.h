#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "MASurvivorCameraComponent.generated.h"

class UCameraComponent;

/** P364: the local player's camera on a survivor. Nothing here replicates. */
UCLASS()
class MAKEALIVE_API UMASurvivorCameraComponent : public USceneComponent
{
	GENERATED_BODY()

public:
	/**
	 * A visual kick on the camera (recoil, a blow). DegreesPitchYaw times Strength is the peak the view swings to
	 * (X: pitch, up positive; Y: yaw, right positive); a critically damped spring brings it back. Kicks add up.
	 * The control rotation is not touched: what should stay risen (recoil climb) is the caller's to add there.
	 */
	void AddKick(FVector2D DegreesPitchYaw, float Strength = 1.f);
	/** Steps the kick spring and returns this frame's offset (pitch, yaw, roll 0). */
	FRotator StepKick(float DeltaSeconds);

private:
	FVector2D Kick = FVector2D::ZeroVector, KickSpeed = FVector2D::ZeroVector;
};
