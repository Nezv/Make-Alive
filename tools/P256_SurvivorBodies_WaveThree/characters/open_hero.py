r"""Opens the hero woman in the Unreal editor for Nez to look at: the MetaHuman Creator view and the assembled character.

& "$(python tools\exe_paths.py unreal)\Engine\Binaries\Win64\UnrealEditor.exe" "<repo>\unreal\MakeAlive.uproject" -ExecCmds="py '<repo>/tools/P256_SurvivorBodies_WaveThree/characters/open_hero.py'"
"""
import unreal

PATHS = ["/Game/Characters/Hero/MHC_HeroFemale", "/Game/Characters/Hero/MetaHumans/MHC_HeroFemale/BP_MHC_HeroFemale"]
assets = [a for a in (unreal.EditorAssetLibrary.load_asset(p) for p in PATHS) if a]
unreal.log("OPEN HERO %s" % [a.get_path_name() for a in assets])
unreal.get_editor_subsystem(unreal.AssetEditorSubsystem).open_editor_for_assets(assets)
