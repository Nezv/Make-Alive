using UnrealBuildTool;

public class StreetAcoustics : ModuleRules
{
	public StreetAcoustics(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "AudioMixer", "SignalProcessing", "Synthesis", "Projects", "Json" });
		// The impulse responses and the places are read from files beside the plugin: a packaged game needs them staged.
		RuntimeDependencies.Add("$(PluginDir)/Resources/IR/...", StagedFileType.NonUFS);
		RuntimeDependencies.Add("$(PluginDir)/Resources/Dry/...", StagedFileType.NonUFS);
		RuntimeDependencies.Add("$(PluginDir)/Resources/spots.json", StagedFileType.NonUFS);
	}
}
