using UnrealBuildTool;

public class MakeAliveAutomationEditor : ModuleRules
{
	public MakeAliveAutomationEditor(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PrivateDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "UnrealEd" });
	}
}
