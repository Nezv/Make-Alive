#pragma once

#include "CoreMinimal.h"

class UMAFabricData;
class UMALootTableData;
class UMASurvivorPersonaData;
class UMASurvivorPresetData;
class UMAWeaponData;
class UMAZombieArchetypeData;
enum class EMAZombieClass : uint8;

/**
 * S123: finds the authored DataAssets (/Game/Authored/Data/...) from runtime code.
 *
 * They are loaded once, on the first lookup, and kept alive until the engine exits, so they survive the Menu -> Street
 * level travel. Ids are matched without regard to case. Game thread only. Never call from a CDO constructor.
 * A lookup that finds nothing returns nullptr: callers keep their built-in defaults.
 */
namespace MAData
{
	/** Loads every kind if they are not loaded yet. Every lookup calls it. */
	MAKEALIVE_API void EnsureLoaded();

	/** Drops what is loaded and loads it again (for an editor that has just saved a new asset). */
	MAKEALIVE_API void Reload();

	/** The preset with this sex: the one called "Male" / "Female" if it matches, else the first loaded that does. */
	MAKEALIVE_API const UMASurvivorPresetData* FindSurvivorPreset(bool bMale);
	MAKEALIVE_API const UMASurvivorPresetData* FindSurvivorPresetById(FName PresetId);
	MAKEALIVE_API const UMAFabricData* FindFabric(FName FabricId);
	MAKEALIVE_API const UMAWeaponData* FindWeapon(FName WeaponId);
	MAKEALIVE_API TArray<const UMAWeaponData*> GetAllWeapons();
	MAKEALIVE_API const UMALootTableData* FindLootTable(FName TableId);
	/** P035: the zombie archetype of a class, nullptr if its asset is not seeded. */
	MAKEALIVE_API const UMAZombieArchetypeData* FindZombie(EMAZombieClass ZombieClass);
	/** P215: the survivor persona of this id ("f1", "m10"), nullptr if its asset is not seeded. */
	MAKEALIVE_API const UMASurvivorPersonaData* FindSurvivorPersona(FName PersonaId);
	MAKEALIVE_API TArray<const UMASurvivorPersonaData*> GetAllSurvivorPersonas();
}
