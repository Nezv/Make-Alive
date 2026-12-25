#include "Data/MADataRegistry.h"

#include "Data/MAFabricData.h"
#include "Data/MALootTableData.h"
#include "Data/MASurvivorData.h"
#include "Data/MASurvivorPersonaData.h"
#include "Data/MAWeaponData.h"
#include "Data/MAZombieData.h"

#include "AssetRegistry/AssetData.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "AssetRegistry/IAssetRegistry.h"
#include "Engine/AssetManager.h"
#include "Misc/CoreDelegates.h"
#include "Modules/ModuleManager.h"
#include "UObject/StrongObjectPtr.h"
#include "UObject/UObjectGlobals.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAData, Log, All);

namespace
{
	struct FMADataStore
	{
		bool bLoaded = false;
		bool bExitHookAdded = false;
		TArray<TStrongObjectPtr<UObject>> KeepAlive;
		TMap<FName, const UMASurvivorPresetData*> Survivors;
		TMap<FName, const UMAWeaponData*> Weapons;
		TMap<FName, const UMAFabricData*> Fabrics;
		TMap<FName, const UMALootTableData*> LootTables;
		TMap<EMAZombieClass, const UMAZombieArchetypeData*> Zombies;
		TMap<FName, const UMASurvivorPersonaData*> Personas;
		TArray<const UMAWeaponData*> WeaponList; // in load order
		TArray<const UMASurvivorPersonaData*> PersonaList; // in load order

		void Clear()
		{
			Survivors.Reset();
			Weapons.Reset();
			Fabrics.Reset();
			LootTables.Reset();
			Zombies.Reset();
			Personas.Reset();
			WeaponList.Reset();
			PersonaList.Reset();
			KeepAlive.Reset();
			bLoaded = false;
		}
	};

	FMADataStore& Store()
	{
		static FMADataStore Instance;
		return Instance;
	}

	FName Normalize(FName Id)
	{
		return Id.IsNone() ? Id : FName(*Id.ToString().ToLower());
	}

	FName KeyOf(FName Id, const UObject* Asset)
	{
		return Normalize(Id.IsNone() ? Asset->GetFName() : Id);
	}

	/** Loads every asset of class T under Folder: the Asset Manager's list of PrimaryAssetType first, the Asset Registry's
	 *  scan of the folder when that gave none. Returns them, kept alive in the store. */
	template <typename T>
	TArray<T*> LoadAll(const TCHAR* PrimaryType, const TCHAR* Folder)
	{
		TArray<T*> Found;
		auto Take = [&Found](UObject* Object)
		{
			if (T* Typed = Cast<T>(Object))
			{
				if (!Found.Contains(Typed))
				{
					Found.Add(Typed);
					Store().KeepAlive.Emplace(Typed);
				}
			}
		};

		if (UAssetManager* Manager = UAssetManager::GetIfInitialized())
		{
			TArray<FPrimaryAssetId> Ids;
			Manager->GetPrimaryAssetIdList(FPrimaryAssetType(PrimaryType), Ids);
			for (const FPrimaryAssetId& Id : Ids)
			{
				Take(Manager->GetPrimaryAssetPath(Id).TryLoad());
			}
		}

		if (Found.IsEmpty())
		{
			FAssetRegistryModule& Module = FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry"));
			IAssetRegistry& Registry = Module.Get();
			if (!UE::GetIsCookerLoadingPackage())
			{
				Registry.ScanPathsSynchronous({ FString(Folder) }, false); // a no-op when the content is cooked into paks
			}
			TArray<FAssetData> Assets;
			Registry.GetAssetsByPath(FName(Folder), Assets, /*bRecursive=*/true);
			for (const FAssetData& Data : Assets)
			{
				Take(Data.GetSoftObjectPath().TryLoad());
			}
		}
		return Found;
	}
}

void MAData::EnsureLoaded()
{
	FMADataStore& S = Store();
	if (S.bLoaded)
	{
		return;
	}
	if (!UObjectInitialized() || IsEngineExitRequested() || !IsInGameThread())
	{
		return; // too early or too late: stays unloaded, so a later call tries again
	}
	S.bLoaded = true;

	if (!S.bExitHookAdded)
	{
		S.bExitHookAdded = true;
		FCoreDelegates::OnPreExit.AddLambda([]() { Store().Clear(); });
	}

	for (UMASurvivorPresetData* Preset : LoadAll<UMASurvivorPresetData>(TEXT("MASurvivorPreset"), TEXT("/Game/Authored/Data/Survivors")))
	{
		S.Survivors.Add(KeyOf(Preset->PresetId, Preset), Preset);
	}
	for (UMAWeaponData* Weapon : LoadAll<UMAWeaponData>(TEXT("MAWeapon"), TEXT("/Game/Authored/Data/Weapons")))
	{
		S.Weapons.Add(KeyOf(Weapon->WeaponId, Weapon), Weapon);
		S.WeaponList.Add(Weapon);
	}
	for (UMAFabricData* Fabric : LoadAll<UMAFabricData>(TEXT("MAFabric"), TEXT("/Game/Authored/Data/Fabrics")))
	{
		S.Fabrics.Add(KeyOf(Fabric->FabricId, Fabric), Fabric);
	}
	for (UMALootTableData* Table : LoadAll<UMALootTableData>(TEXT("MALootTable"), TEXT("/Game/Authored/Data/Loot")))
	{
		S.LootTables.Add(KeyOf(Table->TableId, Table), Table);
	}

	for (UMAZombieArchetypeData* Zombie : LoadAll<UMAZombieArchetypeData>(TEXT("MAZombie"), TEXT("/Game/Authored/Data/Zombies")))
	{
		S.Zombies.Add(Zombie->ZombieClass, Zombie);
	}

	for (UMASurvivorPersonaData* Persona : LoadAll<UMASurvivorPersonaData>(TEXT("MASurvivorPersona"), TEXT("/Game/Authored/Data/Personas")))
	{
		S.Personas.Add(KeyOf(Persona->PersonaId, Persona), Persona);
		S.PersonaList.Add(Persona);
	}

	UE_LOG(LogMAData, Display, TEXT("DATA loaded: %d survivor presets, %d weapons, %d fabrics, %d loot tables, %d zombie archetypes, %d personas"),
		S.Survivors.Num(), S.Weapons.Num(), S.Fabrics.Num(), S.LootTables.Num(), S.Zombies.Num(), S.Personas.Num());
}

void MAData::Reload()
{
	Store().Clear();
	EnsureLoaded();
}

const UMASurvivorPresetData* MAData::FindSurvivorPresetById(FName PresetId)
{
	EnsureLoaded();
	const UMASurvivorPresetData* const* Found = Store().Survivors.Find(Normalize(PresetId));
	return Found ? *Found : nullptr;
}

const UMASurvivorPresetData* MAData::FindSurvivorPreset(bool bMale)
{
	if (const UMASurvivorPresetData* Named = FindSurvivorPresetById(bMale ? TEXT("Male") : TEXT("Female")))
	{
		if (Named->bMale == bMale)
		{
			return Named;
		}
	}
	for (const TPair<FName, const UMASurvivorPresetData*>& Pair : Store().Survivors)
	{
		if (Pair.Value->bMale == bMale)
		{
			return Pair.Value;
		}
	}
	return nullptr;
}

const UMAFabricData* MAData::FindFabric(FName FabricId)
{
	EnsureLoaded();
	const UMAFabricData* const* Found = Store().Fabrics.Find(Normalize(FabricId));
	return Found ? *Found : nullptr;
}

const UMAWeaponData* MAData::FindWeapon(FName WeaponId)
{
	EnsureLoaded();
	const UMAWeaponData* const* Found = Store().Weapons.Find(Normalize(WeaponId));
	return Found ? *Found : nullptr;
}

TArray<const UMAWeaponData*> MAData::GetAllWeapons()
{
	EnsureLoaded();
	return Store().WeaponList;
}

const UMALootTableData* MAData::FindLootTable(FName TableId)
{
	EnsureLoaded();
	const UMALootTableData* const* Found = Store().LootTables.Find(Normalize(TableId));
	return Found ? *Found : nullptr;
}

const UMAZombieArchetypeData* MAData::FindZombie(EMAZombieClass ZombieClass)
{
	EnsureLoaded();
	const UMAZombieArchetypeData* const* Found = Store().Zombies.Find(ZombieClass);
	return Found ? *Found : nullptr;
}

const UMASurvivorPersonaData* MAData::FindSurvivorPersona(FName PersonaId)
{
	EnsureLoaded();
	const UMASurvivorPersonaData* const* Found = Store().Personas.Find(Normalize(PersonaId));
	return Found ? *Found : nullptr;
}

TArray<const UMASurvivorPersonaData*> MAData::GetAllSurvivorPersonas()
{
	EnsureLoaded();
	return Store().PersonaList;
}
