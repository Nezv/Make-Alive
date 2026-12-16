"""Unreal editor (commandlet): rig.py's FBX files into /Game/Survivors, on the mannequin's skeleton (S029).

Run by tools/unreal.ps1. Head and body are two skeletal meshes per survivor; the game drives the head from the body.
"""
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
SRC = ROOT / "unreal/Source_models/survivors"
DEST = "/Game/Survivors"
tools = unreal.AssetToolsHelpers.get_asset_tools()
assets = unreal.EditorAssetLibrary
skeleton = assets.load_asset("/Game/Characters/Mannequins/Meshes/SK_Mannequin")
# the older FBX importer takes a given skeleton as told
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")


def colour(name, rgb, rough):
    mat = tools.create_asset(f"M_{name}", f"{DEST}/Materials", unreal.Material, unreal.MaterialFactoryNew())
    lib = unreal.MaterialEditingLibrary
    base = lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -350, 0)
    base.set_editor_property("constant", unreal.LinearColor(*rgb, 1.0))
    lib.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    r = lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -350, 200)
    r.set_editor_property("r", rough)
    lib.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    lib.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


MATERIALS = {name: colour(name, rgb, rough) for name, rgb, rough in (
    ("skin", (0.36, 0.30, 0.26), 0.6), ("lips", (0.33, 0.20, 0.18), 0.45),
    ("eye", (0.55, 0.53, 0.50), 0.25), ("iris", (0.05, 0.035, 0.025), 0.15))}


def bring(stem):
    options = unreal.FbxImportUI()
    options.import_mesh = True
    options.import_as_skeletal = True
    options.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    options.skeleton = skeleton
    options.import_animations = False
    options.import_materials = False
    options.import_textures = False
    options.create_physics_asset = False
    data = options.skeletal_mesh_import_data
    data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    data.set_editor_property("update_skeleton_reference_pose", False)
    task = unreal.AssetImportTask()
    task.filename = str(SRC / f"{stem}.fbx")
    task.destination_path = DEST
    task.destination_name = stem
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = options
    tools.import_asset_tasks([task])
    mesh = assets.load_asset(f"{DEST}/{stem}")
    if not isinstance(mesh, unreal.SkeletalMesh):
        raise RuntimeError(f"{stem}: no skeletal mesh came in")
    if mesh.get_editor_property("skeleton") != skeleton:
        raise RuntimeError(f"{stem}: not on the mannequin's skeleton")
    # the slots come out as copies: change them one by one and hand the list back
    slots, named = [], []
    for slot in mesh.get_editor_property("materials"):
        name = str(slot.get_editor_property("imported_material_slot_name")).split(".")[0]
        slot.set_editor_property("material_interface", MATERIALS.get(name, MATERIALS["skin"]))
        slots.append(slot)
        named.append(name)
    mesh.set_editor_property("materials", slots)
    for slot in mesh.get_editor_property("materials"):
        if slot.get_editor_property("material_interface") not in MATERIALS.values():
            raise RuntimeError(f"{stem}: a part has no material")
    assets.save_loaded_asset(mesh)
    box = mesh.get_bounds()
    top = box.origin.z + box.box_extent.z
    bottom = box.origin.z - box.box_extent.z
    unreal.log(f"SURVIVOR {stem}: {bottom:.0f} to {top:.0f} cm, slots {named}")
    return top, bottom


for sex in ("male", "female"):
    _, floor = bring(f"SK_{sex}_body")
    top, _ = bring(f"SK_{sex}_head")
    if not (150 < top < 200 and -5 < floor < 5):
        raise RuntimeError(f"{sex}: wrong size or axes ({floor:.0f} to {top:.0f} cm)")
unreal.log("SURVIVOR built")
