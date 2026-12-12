#pragma once

#include "CoreMinimal.h"
#include "Engine/EngineTypes.h"

/**
 * P015: the game's collision channels and profile names. Header-only (nothing to export).
 *
 * Mirrors [/Script/Engine.CollisionProfile] in unreal/Config/DefaultEngine.ini 1:1: the ECC_GameTraceChannelN below
 * are the N of the `DefaultChannelResponses` lines, and the profile names are the `Profiles` lines. Change both together.
 * Channels 1-9 are used, 10-18 are free. No engine channel is reused.
 *
 * Trace channels (what a query asks, pass to LineTrace*ByChannel / Sweep*ByChannel):
 *   Bullet      default Block. Walls, props and the Hitbox mesh stop it; survivor and zombie capsules ignore it.
 *   Melee       default Ignore. Opt in: Hitbox meshes, Breakable, MA_SimpleWorld and MA_PhysicsClutter block it.
 *   Interact    default Ignore. Opt in: containers, doors, pickups, companions set Block on their own component;
 *               MA_SimpleWorld blocks it too, so nothing is used through a wall.
 *   ZombieSight default Block. Walls and survivor capsules stop it, MA_FoliageSensor overlaps it (use a multi trace
 *               and count the overlaps to attenuate), clutter, zombies and hitbox meshes ignore it.
 * Object channels (what a component is, pass to SetCollisionObjectType or via a profile):
 *   Hitbox      limb and ragdoll bone bodies.   Survivor / Zombie   the capsules.
 *   Breakable   breakable props (default Block, so every trace and body reaches it).
 *   Foliage     overlap-only foliage volumes (default Ignore).
 *
 * Profiles (SetCollisionProfileName(MAPhysics::Profile::...)):
 *   MA_SurvivorCapsule, MA_ZombieCapsule, MA_HitboxMesh, MA_SimpleWorld, MA_PhysicsClutter, MA_FoliageSensor.
 *
 * The aliases live in namespace MAPhysics so they never collide with the engine's global ECC_* names:
 * write MAPhysics::ECC_Bullet, or `using namespace MAPhysics;` inside a .cpp.
 */
namespace MAPhysics
{
	// Trace channels
	constexpr ECollisionChannel ECC_Bullet = ECC_GameTraceChannel1;
	constexpr ECollisionChannel ECC_Melee = ECC_GameTraceChannel2;
	constexpr ECollisionChannel ECC_Interact = ECC_GameTraceChannel3;
	constexpr ECollisionChannel ECC_ZombieSight = ECC_GameTraceChannel4;

	// Object channels
	constexpr ECollisionChannel ECC_Hitbox = ECC_GameTraceChannel5;
	constexpr ECollisionChannel ECC_Survivor = ECC_GameTraceChannel6;
	constexpr ECollisionChannel ECC_Zombie = ECC_GameTraceChannel7;
	constexpr ECollisionChannel ECC_Breakable = ECC_GameTraceChannel8;
	constexpr ECollisionChannel ECC_Foliage = ECC_GameTraceChannel9;

	/** The channels' `Name=` in DefaultEngine.ini, for SetCollisionResponseToChannel lookups by name and for tools. */
	namespace Channel
	{
		inline const FName Bullet(TEXT("Bullet"));
		inline const FName Melee(TEXT("Melee"));
		inline const FName Interact(TEXT("Interact"));
		inline const FName ZombieSight(TEXT("ZombieSight"));
		inline const FName Hitbox(TEXT("Hitbox"));
		inline const FName Survivor(TEXT("Survivor"));
		inline const FName Zombie(TEXT("Zombie"));
		inline const FName Breakable(TEXT("Breakable"));
		inline const FName Foliage(TEXT("Foliage"));
	}

	/** Collision profile names, as in DefaultEngine.ini. */
	namespace Profile
	{
		inline const FName SurvivorCapsule(TEXT("MA_SurvivorCapsule"));
		inline const FName ZombieCapsule(TEXT("MA_ZombieCapsule"));
		inline const FName HitboxMesh(TEXT("MA_HitboxMesh"));
		inline const FName SimpleWorld(TEXT("MA_SimpleWorld"));
		inline const FName PhysicsClutter(TEXT("MA_PhysicsClutter"));
		inline const FName FoliageSensor(TEXT("MA_FoliageSensor"));
	}
}
