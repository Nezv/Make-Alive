"""Unreal editor: the garment as one static mesh with its four LODs, /Game/Authored/Clothes/<Item>/SM_<Item> (P258, Wave Four).

    python tools/unreal/live.py run tools/P258_Clothes_WaveFour/garment/import_ue.py [P258_ITEM=sweatshirt]

Imports work/gated/P258_<item>/cache/gltf/<item>_LOD0.gltf through the glTF Interchange pipeline (its material instance, two-sided
because the glTF material is, and the three textures), then LOD1-LOD3 into a scratch folder, copies each into the
LOD0 mesh as its LOD n and deletes the scratch folder. Nanite, collision, distance fields and lightmap UVs stay off: a
garment is drawn on a body, never collided with or lit by baked light. Sets the LOD screen sizes and makes the material
instance two-sided.
"""
import sys
import traceback
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from items import CACHE, NAME, UE_DIR, UE_MATERIAL, UE_MESH  # noqa: E402

SRC = CACHE / "gltf"
DEST = UE_DIR
SCRATCH = DEST + "/Scratch"
LODS = 4
# where each LOD takes over (share of the screen's height): Unreal's auto distances (0.75, 0.56, 0.42, 0.32) put the last LOD on a
# survivor a few metres off; these keep LOD0 close up and LOD3 for the far crowd
SCREEN = [1.0, 0.4, 0.18, 0.08]

assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
meshes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)


def pipeline():
    pipe = unreal.load_asset("/Interchange/Pipelines/DefaultGLTFAssetsPipeline.DefaultGLTFAssetsPipeline")
    if pipe is None:
        raise RuntimeError("cannot load the default glTF Interchange assets pipeline")
    # edited in memory only, never saved (as tools/unreal/build_street.py does)
    common = pipe.get_editor_property("common_meshes_properties")
    common.set_editor_property("recompute_normals", False)    # the glTF's normals and tangents: the normal map
    common.set_editor_property("recompute_tangents", False)   # was baked against Blender's MikkTSpace ones
    common.set_editor_property("import_lods", False)
    mesh_pipe = pipe.get_editor_property("mesh_pipeline")
    mesh_pipe.set_editor_property("build_nanite", False)
    mesh_pipe.set_editor_property("max_lumen_mesh_cards", 0)
    mesh_pipe.set_editor_property("distance_field_resolution_scale", 0.0)
    mesh_pipe.set_editor_property("collision", False)
    mesh_pipe.set_editor_property("generate_lightmap_u_vs", False)
    pipe.set_editor_property("scene_name_sub_folder", False)
    pipe.set_editor_property("asset_type_sub_folders", False)
    stack = unreal.InterchangePipelineStackOverride()
    stack.add_pipeline(pipe)
    return stack


def import_gltf(path, folder):
    task = unreal.AssetImportTask()
    task.filename = str(path)
    task.destination_path = folder
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = pipeline()
    tools.import_asset_tasks([task])
    found = [assets.load_asset(p) for p in assets.list_assets(folder, recursive=False)]
    mesh = [a for a in found if isinstance(a, unreal.StaticMesh) and a.get_name().endswith(path.stem)]
    if len(mesh) != 1:
        raise RuntimeError(f"{path.name}: expected one static mesh in {folder}, got {[a.get_name() for a in found]}")
    return mesh[0]


def run():
    for folder in (SCRATCH, DEST):
        if assets.does_directory_exist(folder):
            assets.delete_directory(folder)
    assets.make_directory(DEST)
    lod0 = import_gltf(SRC / f"{NAME}_LOD0.gltf", DEST)
    if not assets.rename_asset(lod0.get_path_name(), f"{DEST}/{UE_MESH}"):
        raise RuntimeError(f"could not rename the LOD0 mesh to {UE_MESH}")
    garment = assets.load_asset(f"{DEST}/{UE_MESH}")
    for i in range(1, LODS):
        part = import_gltf(SRC / f"{NAME}_LOD{i}.gltf", SCRATCH)
        got = meshes.set_lod_from_static_mesh(garment, i, part, 0, True)
        if got != i:
            raise RuntimeError(f"LOD{i}: set_lod_from_static_mesh returned {got}")
        # the copied LOD brings the scratch import's material as a slot of its own: wear LOD0's instead
        meshes.set_lod_material_slot(garment, 0, i, 0)
    mats = list(garment.get_editor_property("static_materials"))
    garment.set_editor_property("static_materials", mats[:1])
    for i in range(LODS):
        if meshes.get_lod_material_slot(garment, i, 0) != 0:
            raise RuntimeError(f"LOD{i} does not wear {UE_MATERIAL}")
    assets.delete_directory(SCRATCH)
    if not meshes.set_lod_screen_sizes(garment, SCREEN):
        raise RuntimeError("set_lod_screen_sizes failed")
    assets.save_loaded_asset(garment)
    # Interchange gives the glTF's doubleSided material a one-sided parent: the inside of the garment shows at the
    # neck, cuffs and hem, so the instance turns two-sided on
    mi = assets.load_asset(f"{DEST}/{UE_MATERIAL}")
    over = mi.get_editor_property("base_property_overrides")
    over.set_editor_property("override_two_sided", True)
    over.set_editor_property("two_sided", True)
    mi.set_editor_property("base_property_overrides", over)
    unreal.MaterialEditingLibrary.update_material_instance(mi)
    assets.save_loaded_asset(mi)
    tris = [garment.get_num_triangles(i) for i in range(garment.get_num_lods())]
    unreal.log(f"[P258] {UE_MESH}: {garment.get_num_lods()} LODs, triangles {tris}, material slots "
               f"{[m.get_editor_property('material_interface').get_name() for m in garment.get_editor_property('static_materials')]}, "
               f"screen sizes {[round(s, 3) for s in meshes.get_lod_screen_sizes(garment)]}")
    for path in assets.list_assets(DEST, recursive=True):
        a = assets.load_asset(path)
        line = f"[P258] {a.get_class().get_name()} {path}"
        if isinstance(a, unreal.MaterialInstance):
            over = a.get_editor_property("base_property_overrides")
            line += (f" parent {a.get_editor_property('parent').get_path_name()}, two-sided "
                     f"{over.get_editor_property('override_two_sided') and over.get_editor_property('two_sided')}")
        if isinstance(a, unreal.Texture2D):
            line += f" srgb {a.get_editor_property('srgb')} flip_green {a.get_editor_property('flip_green_channel')} " \
                    f"compression {a.get_editor_property('compression_settings')}"
        unreal.log(line)


try:
    run()
except Exception:
    unreal.log_error("[P258] import failed:\n" + traceback.format_exc())
    raise
