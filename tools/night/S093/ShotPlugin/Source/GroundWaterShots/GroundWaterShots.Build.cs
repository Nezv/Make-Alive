using UnrealBuildTool;

public class GroundWaterShots : ModuleRules
{
	public GroundWaterShots(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "GroundWater", "RHI", "RenderCore" });
	}
}
