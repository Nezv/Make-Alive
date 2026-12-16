"""Unreal editor (commandlet with -AllowCommandletRendering): the engine's own mannequin to FBX, for rig.py.

The mannequin, its skeleton and its animations ship with Unreal (Templates), free to use in Unreal games;
tools/unreal.ps1 copies them into unreal/Content/Characters first.
"""
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "unreal/Source_models/survivors/manny.fbx"
OUT.parent.mkdir(parents=True, exist_ok=True)

task = unreal.AssetExportTask()
task.object = unreal.EditorAssetLibrary.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple")
task.filename = str(OUT)
task.automated = True
task.replace_identical = True
task.prompt = False
task.exporter = unreal.SkeletalMeshExporterFBX()
options = unreal.FbxExportOption()
options.level_of_detail = False
options.collision = False
task.options = options
if not unreal.Exporter.run_asset_export_task(task):
    raise RuntimeError("mannequin export failed")
unreal.log("MANNY exported")
