"""Unreal, off screen: a shipped MetaHuman preset's geometry, unrigged, out as FBX (P318). No Epic sign-in: nothing is
rigged or textured, only shaped. Env ZOMBIE_PRESET (default Lorenzo). Writes work/gated/zombie_mh/raw/ and removes what it
made in /Game.

    python tools/night/turn.py --ue -- powershell -NoProfile -File tools/P035_ZombieLook_WaveThree/unreal_run.ps1
        -Script mh_export.py -Proof "ZMH done"
"""
import os
from pathlib import Path

import unreal

NAME = os.environ.get('ZOMBIE_PRESET', 'Lorenzo')
TMP = '/Game/_ZombieMH'
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / 'work/gated/zombie_mh/raw'


def log(*a):
    unreal.log('ZMH ' + ' '.join(str(x) for x in a))


def fbx(asset):
    task = unreal.AssetExportTask()
    task.object = asset
    task.filename = str(OUT / (asset.get_name() + '.fbx'))
    task.automated, task.prompt, task.replace_identical = True, False, True
    options = unreal.FbxExportOption()
    options.ascii, options.level_of_detail = False, False
    task.options = options
    assert unreal.Exporter.run_asset_export_task(task), 'FBX export failed: ' + asset.get_name()
    log('wrote', task.filename)


OUT.mkdir(parents=True, exist_ok=True)
eal = unreal.EditorAssetLibrary
if eal.does_directory_exist(TMP):
    eal.delete_directory(TMP)
character = unreal.load_asset(f'/MetaHumanCharacter/Optional/Presets/{NAME}')   # edited in memory, never saved
assert character, 'no such preset'
subsystem = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
assert subsystem.try_add_object_to_edit(character)
try:
    params = unreal.MetaHumanGeometryExportParams()
    params.project_path = TMP + '/Geo'
    params.head_skeletal_mesh = True
    params.body_skeletal_mesh = True
    params.full_body_skeletal_mesh = True
    params.overwrite_existing_assets = True
    unreal.MetaHumanCharacterExportBlueprintLibrary.export_geometry(character, params)
    found = 0
    for path in eal.list_assets(TMP + '/Geo', recursive=True):
        asset = eal.load_asset(path)
        log('asset', path, type(asset).__name__)
        if isinstance(asset, unreal.SkeletalMesh):
            fbx(asset)
            found += 1
    log('done' if found else 'FAILED: no mesh came out', found)
finally:
    subsystem.remove_object_to_edit(character)
    eal.delete_directory(TMP)
    unreal.SystemLibrary.quit_editor()
