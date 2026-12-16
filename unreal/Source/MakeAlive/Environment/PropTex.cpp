// S133, furniture textures (wave 2 of S107). `MA.PropTex 1` (the default) shows the props in wave 2's textured materials,
// `MA.PropTex 0` puts wave 1's flat grey back. The materials (tools/unreal/prop_materials.py) all read the scalar `PropTex` of
// the collection /Game/Props/Materials/MPC_Props and blend between the two looks, so a prop's open and closed models, and a
// mesh swapped by a search (S115), always match: nothing is replaced on the actors. Like `MA.Clothes` (Fabric.cpp).
#include "CoreMinimal.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"

namespace
{
	TAutoConsoleVariable<int32> CVarPropTex(TEXT("MA.PropTex"), 1,
		TEXT("The furniture's look (S133). 1: wave 2's textures. 0: wave 1's flat grey."), ECVF_Default);

	const TCHAR* const CollectionPath = TEXT("/Game/Props/Materials/MPC_Props.MPC_Props");
	const FName ParamName(TEXT("PropTex"));

	UMaterialParameterCollection* Collection()
	{
		static TWeakObjectPtr<UMaterialParameterCollection> Cached;
		if (!Cached.IsValid())
		{
			// the asset is made by prop_materials.py: a build without props has none, and that is not a warning
			Cached = LoadObject<UMaterialParameterCollection>(nullptr, CollectionPath, nullptr, LOAD_Quiet | LOAD_NoWarn);
		}
		return Cached.Get();
	}

	void Apply(UWorld* World)
	{
		UMaterialParameterCollection* Props = World ? Collection() : nullptr;
		if (!Props)
		{
			return;
		}
		if (UMaterialParameterCollectionInstance* Instance = World->GetParameterCollectionInstance(Props))
		{
			Instance->SetScalarParameterValue(ParamName, CVarPropTex.GetValueOnGameThread() != 0 ? 1.f : 0.f);
		}
	}

	void ApplyEverywhere()
	{
		static int32 Last = -1;
		const int32 Now = CVarPropTex.GetValueOnGameThread() != 0 ? 1 : 0;
		if (Now == Last || !GEngine)
		{
			return;
		}
		Last = Now;
		for (const FWorldContext& Context : GEngine->GetWorldContexts())
		{
			Apply(Context.World());
		}
	}

	FAutoConsoleVariableSink PropTexSink(FConsoleCommandDelegate::CreateStatic(&ApplyEverywhere));

	/** A world that starts after the variable was set (the command line's `-ExecCmds`, a map change) starts with it. */
	struct FPropTexWorlds
	{
		FPropTexWorlds()
		{
			FWorldDelegates::OnPostWorldInitialization.AddStatic([](UWorld* World, const UWorld::InitializationValues)
			{
				Apply(World);
			});
		}
	} PropTexWorlds;
}
