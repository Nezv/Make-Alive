using UnrealBuildTool;

public class MakeAliveEditorTarget : TargetRules
{
	public MakeAliveEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.V7;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_8;
		ExtraModuleNames.Add("MakeAlive");
	}
}
