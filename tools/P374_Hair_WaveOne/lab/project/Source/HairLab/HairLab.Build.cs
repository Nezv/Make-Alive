using UnrealBuildTool;

public class HairLab : ModuleRules
{
	public HairLab(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.NoPCHs; // the shared ones take 2.6 GB of disk
		PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "RHI", "RenderCore", "Json", "HairStrandsCore" });
	}
}
