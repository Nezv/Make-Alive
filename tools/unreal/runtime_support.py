"""Run with -ExecutePythonScript (tree LODs require the full editor subsystem)."""
import json
import os
from pathlib import Path
import runpy

import unreal


def publish(mesh, path):
    """Interchange sometimes puts the mesh in a nested StaticMeshes folder."""
    assets = unreal.EditorAssetLibrary
    if not assets.does_asset_exist(path):
        mesh = assets.duplicate_loaded_asset(mesh, path)
    if not mesh or not assets.save_loaded_asset(mesh, only_if_is_dirty=False):
        raise RuntimeError(f"Failed to publish {path}")


def main():
    tools = Path(__file__).resolve().parents[1]
    assets = unreal.EditorAssetLibrary
    menu = "/Game/Maps/Menu"
    if not (tools.parent / "unreal/Content/Maps/Menu.umap").is_file() and not assets.does_asset_exist(menu):
        level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
        if not level.new_level(menu) or not level.save_current_level():
            raise RuntimeError("Could not create the menu level")
    trees = runpy.run_path(str(tools / "P141_Foliage_WaveOne/trees/place_outskirts.py"))
    species = json.loads((trees["MODELS"] / "trees.json").read_bytes())
    missing = []
    for s in species:
        sid = s["id"]
        path = f"/Game/Street/Trees/{sid}/{sid}"
        if assets.does_asset_exist(path):
            continue
        nested = f"{path}/StaticMeshes/{sid}"
        if assets.does_asset_exist(nested):
            publish(assets.load_asset(nested), path)
        else:
            missing.append(s)
    if missing:
        materials = trees["materials"]()
        for s in missing:
            publish(trees["import_tree"](s, materials), f"/Game/Street/Trees/{s['id']}/{s['id']}")
    physics = runpy.run_path(str(tools / "P015_Physics_WaveOne/physics/place_world_physics.py"))
    for stem in physics["COVER_MODELS"]:
        path = f"/Game/Street/Cover/{stem}/{stem}"
        nested = f"{path}/StaticMeshes/{stem}"
        if not assets.does_asset_exist(path) and assets.does_asset_exist(nested):
            publish(assets.load_asset(nested), path)
    cover = physics["import_cover"]()
    for stem, (mesh, _) in cover.items():
        publish(mesh, f"/Game/Street/Cover/{stem}/{stem}")
    flag = "MA_CITYPROPS_USAGE_ONLY"
    previous = os.environ.get(flag)
    try:
        os.environ[flag] = "1"
        runpy.run_path(str(tools / "unreal/city_props.py"))
    finally:
        if previous is None:
            os.environ.pop(flag, None)
        else:
            os.environ[flag] = previous
    unreal.log(f"RUNTIME SUPPORT menu ready, {len(species)} tree species, {len(cover)} cover meshes")


main()
