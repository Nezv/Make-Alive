"""Unreal editor: the seeded city's own kit into /Game/CityKit - its trees, its street cover and its barricades'
materials. tools\\city.ps1 runs it (step "kit").

Needs the full editor (-ExecutePythonScript): the trees' LODs need its mesh editor subsystem. The cover takes the
props' shared materials, so the props step comes first. What is already there is kept.
"""
import json
import runpy
from pathlib import Path

import unreal

TOOLS = Path(__file__).resolve().parents[1]
assets = unreal.EditorAssetLibrary


def publish(mesh, path):
    """Interchange sometimes puts the mesh in a nested StaticMeshes folder; the game loads <folder>/<name>/<name>."""
    if not assets.does_asset_exist(path):
        mesh = assets.duplicate_loaded_asset(mesh, path)
    if not mesh or not assets.save_loaded_asset(mesh, only_if_is_dirty=False):
        raise RuntimeError(f"Failed to publish {path}")


def trees():
    maker = runpy.run_path(str(TOOLS / "P141_Foliage_WaveOne/trees/place_outskirts.py"))
    species = json.loads((maker["MODELS"] / "trees.json").read_bytes())
    materials = None
    for s in species:
        path = f"{maker['DIR']}/{s['id']}/{s['id']}"
        if assets.does_asset_exist(path):
            continue
        nested = f"{path}/StaticMeshes/{s['id']}"
        if assets.does_asset_exist(nested):
            publish(assets.load_asset(nested), path)
            continue
        materials = materials or maker["materials"]()
        publish(maker["import_tree"](s, materials), path)
    return len(species)


def cover():
    physics = runpy.run_path(str(TOOLS / "P015_Physics_WaveOne/physics/place_world_physics.py"))
    for stem in physics["COVER_MODELS"]:
        path = f"{physics['COVER_PKG']}/{stem}/{stem}"
        nested = f"{path}/StaticMeshes/{stem}"
        if not assets.does_asset_exist(path) and assets.does_asset_exist(nested):
            publish(assets.load_asset(nested), path)
    made = physics["import_cover"]()
    for stem, (mesh, _) in made.items():
        publish(mesh, f"{physics['COVER_PKG']}/{stem}/{stem}")
    return len(made)


def barricade_materials():
    placer = runpy.run_path(str(TOOLS / "unreal/place_barricades.py"))
    for kind, value in placer["KIND_GREY"].items():
        placer["grey"](f"M_Barricade_{kind}", value)
    return len(placer["KIND_GREY"])


def main():
    counts = trees(), cover(), barricade_materials()
    unreal.log("CITYKIT built: %d tree species, %d cover meshes, %d barricade materials" % counts)


main()
