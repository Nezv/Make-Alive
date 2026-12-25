using UnrealBuildTool;

public class MakeAliveTarget : TargetRules
{
	public MakeAliveTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.V8;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
		ExtraModuleNames.Add("MakeAlive");
	}
}
