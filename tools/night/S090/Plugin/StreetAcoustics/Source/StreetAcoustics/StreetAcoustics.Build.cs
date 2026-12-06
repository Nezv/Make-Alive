using UnrealBuildTool;

public class StreetAcoustics : ModuleRules
{
	public StreetAcoustics(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "AudioMixer", "SignalProcessing", "Synthesis", "Projects", "Json" });
	}
}
