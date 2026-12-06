#pragma once

#include "CoreMinimal.h"

class AWalker;

/** The check run's second half: walks every inner stair from the ground floor out onto the roof, then climbs every
 *  fire escape up and back down, from the generator's routes.json. */
class FRouteCheck
{
public:
	/** routes.json, written by tools/unreal/routes.py. */
	void Read(const FString& Path);
	/** True once everything has been walked; Passed and Failed hold the count. */
	bool Tick(AWalker* Walker, float DeltaSeconds);

	int32 Passed = 0, Failed = 0;

private:
	struct FWay
	{
		FString Name;
		TArray<FVector> Points; // a stair's waypoints (feet)
		FVector Out = FVector::ZeroVector; // set for a fire escape
		float Roof = 0.f;
	};
	void Say(bool bOk, const FString& What);
	void Next();

	TArray<FWay> Ways;
	int32 Way = 0, Point = 0, Stage = 0;
	float Age = 0.f;
	bool bClimbed = false;
};
