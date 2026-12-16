#include "City/Interactables/ClimbRoute.h"

float AClimbRoute::Length() const
{
	float Total = 0.f;
	for (int32 i = 1; i < Points.Num(); ++i)
	{
		Total += FVector::Dist(Points[i - 1], Points[i]);
	}
	return Total;
}

FVector AClimbRoute::At(float Along) const
{
	for (int32 i = 1; i < Points.Num(); ++i)
	{
		const float Step = FVector::Dist(Points[i - 1], Points[i]);
		if (Along <= Step && Step > 0.f)
		{
			return FMath::Lerp(Points[i - 1], Points[i], FMath::Max(Along, 0.f) / Step);
		}
		Along -= Step;
	}
	return Points.Num() ? Points.Last() : FVector::ZeroVector;
}
