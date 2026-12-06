using UnrealBuildTool;

public class GroundWaterShaders : ModuleRules
{
	public GroundWaterShaders(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Projects", "RenderCore" });
	}
}
