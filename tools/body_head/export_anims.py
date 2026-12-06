"""Unreal editor (commandlet): the mannequin's walk and idle to FBX, for check.py and the pictures (S063).

Run in a throwaway project (models/body_head/S063/ue_export: a .uproject with a copy of the engine's mannequin
content), so the game's own project is never touched.
"""
from pathlib import Path

import unreal

OUT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
A = "/Game/Characters/Mannequins/Anims/Unarmed"
for name, asset in (("walk", f"{A}/Walk/MF_Unarmed_Walk_Fwd"), ("idle", f"{A}/MM_Idle")):
    task = unreal.AssetExportTask()
    task.object = unreal.EditorAssetLibrary.load_asset(asset)
    task.filename = str(OUT / f"{name}.fbx")
    task.automated, task.replace_identical, task.prompt = True, True, False
    task.exporter = unreal.AnimSequenceExporterFBX()
    options = unreal.FbxExportOption()
    options.export_preview_mesh = False
    task.options = options
    if not unreal.Exporter.run_asset_export_task(task):
        raise RuntimeError(f"{name}: export failed")
    unreal.log(f"ANIM {name} exported")
