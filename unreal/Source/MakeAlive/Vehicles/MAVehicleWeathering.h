#pragma once

#include "CoreMinimal.h"

class AActor;
class AStaticMeshActor;

/**
 * Visuals for the abandoned and wrecked vehicles the seeded city places (MACityGameplay::PlaceVehiclesAndCover), and
 * nothing else: no drivable vehicle goes through here. Everything is picked from a hash of the item's key, so a city
 * seed gives the same cars every run.
 *
 *  - PickModel: some sedans become police cruisers (about 15 % of all vehicles end up as one).
 *  - Apply: paint tint and heavy dust / mud / rust / fade on the existing M_VehiclePaint instances (MIDs), dirty or
 *    broken glass, and the pose: about a fifth of the light vehicles turn diagonally across the road, about one in
 *    eight rolls onto its side or its roof, grounded from the rotated mesh bounds.
 *  - AddPoliceLightbar: a red and blue bar on the roof of a police cruiser (a separate actor attached to the car).
 */
namespace MAVehicleWeathering
{
	/** Model id ("sedan_crashed") in, model id out: the same, or the police cruiser of the same state. Key = the item's id. */
	MAKEALIVE_API FString PickModel(const FString& Model, const FString& Key);

	/** Pose, paint and glass of a freshly spawned vehicle actor (still at its yaw-only spawn transform). Call before the loot attach. */
	MAKEALIVE_API void Apply(AStaticMeshActor* Vehicle, const FString& Model, const FString& Key);

	/** The cruiser's roof lightbar, attached to Vehicle, or nullptr when it is not a (non-burned) police car. Call after the loot attach. */
	MAKEALIVE_API AActor* AddPoliceLightbar(AStaticMeshActor* Vehicle);
}
