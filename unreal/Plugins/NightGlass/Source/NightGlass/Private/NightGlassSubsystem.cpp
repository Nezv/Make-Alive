#include "NightGlassSubsystem.h"

#include "Components/MeshComponent.h"
#include "Components/PostProcessComponent.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "TimerManager.h"

DEFINE_LOG_CATEGORY_STATIC(LogNightGlass, Log, All);

namespace
{
	// 0: Lumen's glass reflections off (sky and captures only). 1: mirror-like front-layer reflections.
	TAutoConsoleVariable<int32> CVarReflections(TEXT("NightGlass.Reflections"), 1,
		TEXT("Lumen front-layer reflections on glass: 0 off, 1 on. Read when a world starts."));

	// The guns are the guns plugin's (NightGuns): in the game they are left as they are (F006), unless this is 1.
	TAutoConsoleVariable<int32> CVarGuns(TEXT("NightGlass.Guns"), 0,
		TEXT("Dress guns (their metal, polymer, wood, rubber and lens slots) too: 0 no, 1 yes."));

	void Set(const TCHAR* Name, int32 Value)
	{
		if (IConsoleVariable* Var = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			Var->Set(Value, ECVF_SetByGameSetting);
		}
	}

	FString SlotName(const UMeshComponent* Component, int32 Index)
	{
		const TArray<FName> Names = Component->GetMaterialSlotNames();
		return Names.IsValidIndex(Index) ? Names[Index].ToString().ToLower() : FString();
	}

	/** A gun is known by a slot no building has (or by the component or actor tag "Gun"). */
	bool IsGun(const AActor* Actor)
	{
		if (!Actor)
		{
			return false;
		}
		if (Actor->ActorHasTag(TEXT("Gun")))
		{
			return true;
		}
		TInlineComponentArray<UMeshComponent*> Meshes(Actor);
		for (const UMeshComponent* Mesh : Meshes)
		{
			if (Mesh->ComponentHasTag(TEXT("Gun")))
			{
				return true;
			}
			for (const FName& Name : Mesh->GetMaterialSlotNames())
			{
				const FString Slot = Name.ToString().ToLower();
				if (Slot.StartsWith(TEXT("metal_worn")) || Slot.StartsWith(TEXT("polymer")) || Slot.StartsWith(TEXT("rubber")))
				{
					return true;
				}
			}
		}
		return false;
	}
}

bool UNightGlassSubsystem::DoesSupportWorldType(const EWorldType::Type Type) const
{
	return Type == EWorldType::Game || Type == EWorldType::PIE;
}

UMaterialInterface* UNightGlassSubsystem::Material(const TCHAR* Name)
{
	TObjectPtr<UMaterialInterface>& Found = Materials.FindOrAdd(Name);
	if (!Found)
	{
		Found = LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/NightGlass/Materials/%s.%s"), Name, Name));
		if (!Found)
		{
			UE_LOG(LogNightGlass, Warning, TEXT("missing material %s: run the plugin's build_assets.py"), Name);
		}
	}
	return Found;
}

void UNightGlassSubsystem::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	const int32 On = CVarReflections.GetValueOnGameThread();
	Set(TEXT("r.Lumen.TranslucencyReflections.FrontLayer.Allow"), On);
	Set(TEXT("r.Lumen.TranslucencyReflections.FrontLayer.EnableForProject"), On);
	if (On)
	{
		// The same switch as a post process setting, so it holds whatever the level's own volume says.
		APostProcessVolume* Volume = World.SpawnActor<APostProcessVolume>();
		Volume->bUnbound = true;
		Volume->Priority = -1.f;
		Volume->Settings.bOverride_LumenFrontLayerTranslucencyReflections = true;
		Volume->Settings.LumenFrontLayerTranslucencyReflections = true;
	}
	DressAll();
	// Spawned things get their meshes after the spawn call returns: dress them on the next frame.
	Spawned = World.AddOnActorSpawnedHandler(FOnActorSpawned::FDelegate::CreateWeakLambda(this, [this](AActor* Actor)
	{
		Pending.Add(Actor);
		if (Pending.Num() == 1)
		{
			GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this]()
			{
				for (const TWeakObjectPtr<AActor>& Each : Pending)
				{
					DressActor(Each.Get());
				}
				Pending.Reset();
			}));
		}
	}));
}

void UNightGlassSubsystem::Deinitialize()
{
	if (GetWorld())
	{
		GetWorld()->RemoveOnActorSpawnedHandler(Spawned);
	}
	Super::Deinitialize();
}

int32 UNightGlassSubsystem::Dress(UMeshComponent* Component)
{
	if (!Component)
	{
		return 0;
	}
	const bool bGun = IsGun(Component->GetOwner());
	if (bGun && CVarGuns.GetValueOnGameThread() == 0)
	{
		return 0;
	}
	int32 Changed = 0;
	for (int32 i = 0; i < Component->GetNumMaterials(); ++i)
	{
		const FString Slot = SlotName(Component, i);
		const TCHAR* Name = nullptr;
		if (Slot.Contains(TEXT("spectacle")))
		{
			Name = TEXT("MI_NG_Spectacle");
		}
		else if (Slot.Contains(TEXT("glass")) || Slot.StartsWith(TEXT("lens")))
		{
			Name = bGun ? TEXT("MI_NG_ScopeLens") : TEXT("MI_NG_Window");
		}
		else if (bGun)
		{
			// Longest first: "metal_worn" before "metal".
			static const TCHAR* Gun[][2] = { { TEXT("metal_worn"), TEXT("MI_NG_metal_worn") }, { TEXT("metal"), TEXT("MI_NG_metal") },
				{ TEXT("polymer"), TEXT("MI_NG_polymer") }, { TEXT("wood"), TEXT("MI_NG_wood") }, { TEXT("rubber"), TEXT("MI_NG_rubber") } };
			for (const auto& Pair : Gun)
			{
				if (Slot.StartsWith(Pair[0]))
				{
					Name = Pair[1];
					break;
				}
			}
		}
		UMaterialInterface* New = Name ? Material(Name) : nullptr;
		if (!New || Component->GetMaterial(i) == New)
		{
			continue;
		}
		Before.FindOrAdd(Component).FindOrAdd(i) = Component->GetMaterial(i);
		Component->SetMaterial(i, New);
		++Changed;
	}
	return Changed;
}

int32 UNightGlassSubsystem::DressActor(AActor* Actor)
{
	int32 Changed = 0;
	if (Actor)
	{
		TInlineComponentArray<UMeshComponent*> Meshes(Actor);
		for (UMeshComponent* Mesh : Meshes)
		{
			Changed += Dress(Mesh);
		}
	}
	return Changed;
}

void UNightGlassSubsystem::DressAll()
{
	int32 Changed = 0;
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		Changed += DressActor(*It);
	}
	UE_LOG(LogNightGlass, Display, TEXT("NIGHTGLASS dressed %d slots"), Changed);
}

void UNightGlassSubsystem::Undress()
{
	for (const auto& Entry : Before)
	{
		if (UMeshComponent* Component = Entry.Key.Get())
		{
			for (const auto& Slot : Entry.Value)
			{
				Component->SetMaterial(Slot.Key, Slot.Value.Get());
			}
		}
	}
	Before.Reset();
}

int32 UNightGlassLibrary::DressMesh(UMeshComponent* Component)
{
	UWorld* World = Component ? Component->GetWorld() : nullptr;
	UNightGlassSubsystem* Glass = World ? World->GetSubsystem<UNightGlassSubsystem>() : nullptr;
	return Glass ? Glass->Dress(Component) : 0;
}
