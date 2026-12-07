using UnrealBuildTool;

public class MakeAlive : ModuleRules
{
	public MakeAlive(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "MALighting", "NightGuns", "GunSounds", "MakeAliveScope", "NightRain", "GroundWater", "HairStrandsCore" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Slate", "SlateCore", "Json", "RHI", "RenderCore" });
	}
}
