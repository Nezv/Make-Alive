#include "Survivor/Camera/MASurvivorCameraComponent.h"

namespace
{
	constexpr float KickStiffness = 18.f, KickMostDegrees = 15.f;
}

void UMASurvivorCameraComponent::AddKick(FVector2D DegreesPitchYaw, float Strength)
{
	// from rest, x(t) = v t e^(-wt), whose peak is v / (w e)
	KickSpeed += DegreesPitchYaw * (Strength * KickStiffness * UE_EULERS_NUMBER);
}

FRotator UMASurvivorCameraComponent::StepKick(float DeltaSeconds)
{
	const FVector2D Pull = KickSpeed + Kick * KickStiffness;
	const float Decay = FMath::Exp(-KickStiffness * DeltaSeconds);
	Kick = (Kick + Pull * DeltaSeconds) * Decay;
	KickSpeed = (KickSpeed - Pull * (KickStiffness * DeltaSeconds)) * Decay;
	return FRotator(FMath::Clamp(Kick.X, -KickMostDegrees, KickMostDegrees), FMath::Clamp(Kick.Y, -KickMostDegrees, KickMostDegrees), 0.f);
}
