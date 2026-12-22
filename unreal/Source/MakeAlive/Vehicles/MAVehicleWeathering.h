#pragma once

#include "CoreMinimal.h"

class AActor;
class AStaticMeshActor;
class UMeshComponent;

/**
 * Visuals for the abandoned and wrecked vehicles the seeded city places (MACityGameplay::PlaceVehiclesAndCover); a
 * drivable car standing in for one of them copies its look (CopyLook). Everything is picked from a hash of the item's key, so a city
 * seed gives the same cars every run.
 *
 *  - PickModel: some sedans become police cruisers (about 15 % of all vehicles end up as one).
 *  - Apply: paint, weathering and glass as runtime material instances (MIDs of the existing vehicle materials, no new
 *    shaders and no extra draw calls, so the GPU cost is the same):
 *      paint    - a weighted, family-biased palette (sedan / pickup / suv4x4 / van) with a per-car hue, saturation and
 *                 value jitter; taxi, police, ambulance, fire engine, bus and army truck keep their factory colour,
 *                 jittered. One of six weathering archetypes (kept, dusty, sun-baked, mud-plugged, rust bucket,
 *                 road-grimed) plus family and wreck bias sets Dirt / Mud / Rust / Fade, so a few cars stay glossy
 *                 while others are chalked, peeling, caked in mud or eaten by rust.
 *      glass    - per-car tint, dust film (from nearly clean, reflective glass to a dusty opaque film), varied cracks
 *                 on broken windows (some intact cars carry a cracked windscreen), soot on burned ones. Far glass gets
 *                 a matching tint and roughness for LOD1.
 *      interior - dust in the cabin, more in a wrecked or rolled car.
 *    and the pose: about a fifth of the light vehicles turn diagonally across the road, about one in eight rolls onto
 *    its side or its roof, grounded from the rotated mesh bounds.
 *  - AddPoliceLightbar: a red and blue bar on the roof of a police cruiser (a separate actor attached to the car).
 */
namespace MAVehicleWeathering
{
	/** Model id ("sedan_crashed") in, model id out: the same, or the police cruiser of the same state. Key = the item's id. */
	MAKEALIVE_API FString PickModel(const FString& Model, const FString& Key);

	/** Pose, paint, glass and interior of a freshly spawned vehicle actor (still at its yaw-only spawn transform). Call before the loot attach. */
	MAKEALIVE_API void Apply(AStaticMeshActor* Vehicle, const FString& Model, const FString& Key);

	/** The cruiser's roof lightbar, attached to Vehicle, or nullptr when it is not a (non-burned) police car. Call after the loot attach. */
	MAKEALIVE_API AActor* AddPoliceLightbar(AStaticMeshActor* Vehicle);

	/** From's materials onto To's slots of the same kind (paint, trim, glass, far glass, interior), by slot name (P352). */
	MAKEALIVE_API void CopyLook(const UMeshComponent* From, UMeshComponent* To);
}
