using UnrealBuildTool;

public class MALighting : ModuleRules
{
	public MALighting(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "InputCore", "ProceduralMeshComponent", "RenderCore", "RHI" });
	}
}
