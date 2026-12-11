using UnrealBuildTool;

public class MakeAliveAutomation : ModuleRules
{
	public MakeAliveAutomation(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "MakeAlive" });
		PrivateDependencyModuleNames.AddRange(new string[] { "InputCore", "EnhancedInput", "Slate", "SlateCore", "Json", "RHI", "RenderCore", "GameplayAbilities", "GameplayTags", "GameplayTasks", "AIModule", "MALighting", "NightGuns" });
	}
}
