using UnrealBuildTool;

public class MakeAlive : ModuleRules
{
	public MakeAlive(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		// Each .cpp keeps its own anonymous-namespace helpers (Names, Grey, Words, Pace, ...): merged into one unity file they collide.
		bUseUnity = false;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "GameplayAbilities", "GameplayTags", "GameplayTasks", "AIModule", "NavigationSystem", "MALighting", "NightGuns", "GunSounds", "MakeAliveScope", "NightRain", "GroundWater", "HairStrandsCore" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Slate", "SlateCore", "Json", "RHI", "RenderCore", "AssetRegistry" });
		// NVIDIA DLSS (S116): only where tools\dlss.ps1 has unpacked NVIDIA's plugins; without them no DLSS lines.
		bool bDlss = System.IO.File.Exists(System.IO.Path.Combine(ModuleDirectory, "..", "..", "Plugins", "NVIDIA", "DLSS", "DLSS.uplugin"));
		if (bDlss)
		{
			PrivateDependencyModuleNames.AddRange(new string[] { "DLSSBlueprint", "StreamlineBlueprint", "StreamlineDLSSGBlueprint", "StreamlineReflexBlueprint" });
		}
		PublicDefinitions.Add("MA_WITH_DLSS=" + (bDlss ? "1" : "0"));
		// S118's cloth test: the editor makes the coat into Chaos Cloth (ClothCompare.cpp). The packaged game needs none of it.
		if (Target.bBuildEditor)
		{
			PrivateDependencyModuleNames.AddRange(new string[] { "UnrealEd", "ClothingSystemEditor", "ClothingSystemEditorInterface", "ClothingSystemRuntimeCommon", "ClothingSystemRuntimeInterface" });
		}
	}
}
