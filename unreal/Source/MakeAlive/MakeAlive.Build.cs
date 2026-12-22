using UnrealBuildTool;

public class MakeAlive : ModuleRules
{
	public MakeAlive(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		// Each .cpp keeps its own anonymous-namespace helpers (Names, Grey, Words, Pace, ...): merged into one unity file they collide.
		bUseUnity = false;
		// The sources sit in feature folders and include each other from here: #include "Zombies/Body/MAZombieCharacter.h".
		PublicIncludePaths.Add(ModuleDirectory);
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "DeveloperSettings", "InputCore", "EnhancedInput", "GameplayAbilities", "GameplayTags", "GameplayTasks", "AIModule", "NavigationSystem", "MALighting", "NightGuns", "GunSounds", "MakeAliveScope", "NightRain", "GroundWater", "HairStrandsCore", "CustomizableObject", "PhysicsCore", "PhysicsControl", "StreetAcoustics", "MassCore", "MassEntity", "MassCommon", "MassMovement", "MassNavigation", "MassRepresentation", "MassSpawner", "MassActors", "StateTreeModule", "GameplayStateTreeModule", "ChaosVehicles", "Niagara" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Slate", "SlateCore", "Json", "RHI", "RenderCore", "AssetRegistry", "ProceduralMeshComponent", "ImageWrapper" });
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
			PrivateDependencyModuleNames.AddRange(new string[] { "UnrealEd", "ClothingSystemEditor", "ClothingSystemEditorInterface", "ClothingSystemRuntimeCommon", "ClothingSystemRuntimeInterface", "CustomizableObjectEditor", "MeshDescription", "SkeletalMeshDescription" });
			// S127: Mutable's editor headers include its Internal folder (the graph calls in MutableWardrobe.cpp)
			string MutableSource = System.IO.Path.Combine(EngineDirectory, "Plugins", "Mutable", "Source");
			PrivateIncludePaths.AddRange(new string[] { System.IO.Path.Combine(MutableSource, "CustomizableObject", "Internal"), System.IO.Path.Combine(MutableSource, "MutableRuntime", "Internal"), System.IO.Path.Combine(MutableSource, "CustomizableObjectEditor", "Internal") });
		}
	}
}
