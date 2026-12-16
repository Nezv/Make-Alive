"""S104: the built woman's body and face (LOD 0, with their skeletons) to FBX, so her clothes can be sewn on her in Blender,
and her iris pictures, so the other eye colours can be made from them.

    python tools/unreal/live.py run tools/P258_Clothes_WaveThree/characters/dice/export_hero.py
"""
import os
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
MALE = os.environ.get("DICE_WHO") == "male"  # S117: the man; his files go beside hers
OUT = ROOT / ("unreal/Source_models/dice_male" if MALE else "unreal/Source_models/dice")
OUT.mkdir(parents=True, exist_ok=True)
NAME = "HeroMale" if MALE else "HeroFemale"
HERO = "/Game/Characters/Hero/MetaHumans/MHC_" + NAME

for part, path in (("body", HERO + "/Body/SKM_MHC_%s_BodyMesh" % NAME), ("face", HERO + "/Face/SKM_MHC_%s_FaceMesh" % NAME)):
    task = unreal.AssetExportTask()
    task.object = unreal.EditorAssetLibrary.load_asset(path)
    task.filename = str(OUT / ("%s.fbx" % part))
    task.automated = True
    task.replace_identical = True
    task.prompt = False
    task.exporter = unreal.SkeletalMeshExporterFBX()
    options = unreal.FbxExportOption()
    options.level_of_detail = False
    options.collision = False
    options.export_morph_targets = False
    task.options = options
    if not unreal.Exporter.run_asset_export_task(task):
        raise RuntimeError("%s export failed" % part)
    unreal.log("HERO %s exported" % part)

# her irises as built: dress.py makes the other eye colours from them
for side in (() if MALE else ("L", "R")):  # his irises are hers: the same pattern and colour
    task = unreal.AssetExportTask()
    task.object = unreal.EditorAssetLibrary.load_asset("%s/Face/Baked/T_EyeIris%s_BC" % (HERO, side))
    task.filename = str(OUT / ("iris_%s.png" % side))
    task.automated = True
    task.replace_identical = True
    task.prompt = False
    task.exporter = unreal.TextureExporterPNG()
    if not unreal.Exporter.run_asset_export_task(task):
        raise RuntimeError("iris %s export failed" % side)
    unreal.log("HERO iris %s exported" % side)
