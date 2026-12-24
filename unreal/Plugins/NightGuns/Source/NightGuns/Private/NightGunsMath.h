// Small easing helpers the gun's pose files share.
#pragma once

#include "CoreMinimal.h"

class APlayerController;

namespace NightGuns
{
	/** The player at this machine when they hold this pawn, else null (NightGunsHold.cpp). */
	APlayerController* LocalControllerOf(const AActor* Owner);

	inline float Ease(float X) { return X * X * (3.f - 2.f * X); }
	inline float Smooth(float From, float To, float X) { return Ease(FMath::Clamp((X - From) / (To - From), 0.f, 1.f)); }
	inline float Pulse(float X, float From, float To) { return FMath::Sin(FMath::Clamp((X - From) / (To - From), 0.f, 1.f) * PI); }
	inline float Toward(float Value, float Goal, float Step) { return FMath::FInterpConstantTo(Value, Goal, 1.f, Step); }
	inline FRotator Mix(const FRotator& A, const FRotator& B, float W) { return FRotator(FMath::Lerp(A.Pitch, B.Pitch, W), FMath::Lerp(A.Yaw, B.Yaw, W), FMath::Lerp(A.Roll, B.Roll, W)); }
}
