using UnrealBuildTool;

public class MakeAliveScope : ModuleRules
{
	public MakeAliveScope(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "EnhancedInput", "InputCore" });
		PrivateDependencyModuleNames.AddRange(new string[] { "RHI", "RenderCore", "AssetRegistry" });
	}
}
