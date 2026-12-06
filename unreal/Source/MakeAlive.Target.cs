using UnrealBuildTool;

public class MakeAliveTarget : TargetRules
{
	public MakeAliveTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.V7;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_8;
		ExtraModuleNames.Add("MakeAlive");
	}
}
