"""Run inside the Unreal editor: imports assets/sounds/weapons into the plugin as /GunSounds/Audio.

    UnrealEditor-Cmd.exe <project> -run=pythonscript -script="<repo>/tools/P253_Weapons_WaveThree/S096/import_sounds.py"

assets/sounds/weapons/<folder>/<name>_<n>.wav -> /GunSounds/Audio/<folder>/SW_<name>_<n>. Safe to run again.
"""
import pathlib

import unreal

WAV = pathlib.Path(__file__).resolve().parents[3] / "assets" / "sounds" / "weapons"

files = sorted(WAV.rglob("*.wav"))
tasks = []
for path in files:
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", path.as_posix())
    task.set_editor_property("destination_path", "/GunSounds/Audio/" + path.parent.name)
    task.set_editor_property("destination_name", "SW_" + path.stem)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)
    tasks.append(task)

unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

done = 0
for path in files:
    asset = f"/GunSounds/Audio/{path.parent.name}/SW_{path.stem}"
    wave = unreal.EditorAssetLibrary.load_asset(asset)
    if not isinstance(wave, unreal.SoundWave):
        unreal.log_error(f"GUNSOUND not imported: {asset}")
        continue
    try:  # short sounds that must start on the frame: keep them in memory
        wave.set_editor_property("loading_behavior", unreal.SoundWaveLoadingBehavior.RETAIN_ON_LOAD)
    except Exception as error:  # noqa: BLE001 - an engine without the setting still plays them
        unreal.log_warning(f"GUNSOUND loading behaviour not set: {error}")
    unreal.EditorAssetLibrary.save_asset(asset, only_if_is_dirty=False)
    done += 1

unreal.log(f"GUNSOUND IMPORT DONE: {done} of {len(files)}")
