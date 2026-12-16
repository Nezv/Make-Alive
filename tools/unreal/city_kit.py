"""Unreal editor: the seeded city's own kit into /Game/CityKit - its trees, its street cover and its barricades'
materials and its water. tools\\city.ps1 runs it (step "kit").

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


def water():
    """The sea, lakes and rivers: dark and glossy, with two layers of ripples drifting over world position."""
    folder, name = "/Game/CityKit/Materials", "M_CityWater"
    if assets.does_asset_exist(f"{folder}/{name}"):
        return 1
    mel = unreal.MaterialEditingLibrary
    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    def node(kind, x, y, **values):
        made = mel.create_material_expression(mat, getattr(unreal, "MaterialExpression" + kind), x, y)
        for key, value in values.items():
            made.set_editor_property(key, value)
        return made

    def wire(source, target, pin="", out=""):
        if not mel.connect_material_expressions(source, out, target, pin):
            raise RuntimeError(f"M_CityWater: cannot connect to {target.get_name()} {pin}")

    ripples = unreal.load_asset("/Engine/Functions/Engine_MaterialFunctions02/ExampleContent/Textures/water_n")
    packed = ripples.get_editor_property("compression_settings") == unreal.TextureCompressionSettings.TC_NORMALMAP
    sampler = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL if packed else unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
    world = node("WorldPosition", -1400, 0)
    flat = node("ComponentMask", -1240, 0, r=True, g=True, b=False, a=False)
    wire(world, flat)
    layers = []
    for row, (size_cm, speed) in enumerate(((700.0, (0.03, 0.017)), (2300.0, (-0.006, 0.011)))):
        scaled = node("Divide", -1060, row * 300, const_b=size_cm)
        wire(flat, scaled, "A")
        pan = node("Panner", -880, row * 300, speed_x=speed[0], speed_y=speed[1])
        wire(scaled, pan, "Coordinate")
        sample = node("TextureSample", -700, row * 300, texture=ripples, sampler_type=sampler)
        wire(pan, sample, "UVs")
        if packed:
            layers.append((sample, "RGB"))
        else:
            signed = node("ConstantBiasScale", -460, row * 300, bias=-0.5, scale=2.0)
            wire(sample, signed, "", "RGB")
            layers.append((signed, ""))
    both = node("Add", -320, 150)
    wire(layers[0][0], both, "A", layers[0][1])
    wire(layers[1][0], both, "B", layers[1][1])
    calm = node("Multiply", -180, 150)
    wire(both, calm, "A")
    wire(node("Constant3Vector", -320, 320, constant=unreal.LinearColor(0.3, 0.3, 1.0, 1.0)), calm, "B")
    normal = node("Normalize", -60, 150)
    wire(calm, normal, "VectorInput")
    colour = node("Constant3Vector", -200, -200, constant=unreal.LinearColor(0.012, 0.04, 0.048, 1.0))
    rough = node("Constant", -200, -60, r=0.08)
    mel.connect_material_property(normal, "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    if not assets.save_loaded_asset(mat):
        raise RuntimeError("Failed to save M_CityWater")
    return 1


def main():
    counts = trees(), cover(), barricade_materials(), water()
    unreal.log("CITYKIT built: %d tree species, %d cover meshes, %d barricade materials, %d water material" % counts)


main()
