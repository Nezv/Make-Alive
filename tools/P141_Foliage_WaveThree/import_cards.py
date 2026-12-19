"""Unreal editor (full editor: the LODs need its mesh editor subsystem): the card trees (P325) into /Game/CityKit/Trees.

    python tools/unreal/live.py run tools/P141_Foliage_WaveThree/import_cards.py [ONLY=spruce_tall,fir_dense]
    tools/unreal/city_kit.py trees() calls import_card_tree() for a species whose trees.json entry has "foliage": "cards"

Textures (assets/trees/cards/) into /Game/CityKit/Trees/Cards; M_TreeNeedles (masked, two-sided, the atlas and its
normal map, darker towards the crown's inside) and M_TreeTrunk (Epic's bark), both with the WaveOne wind
(place_outskirts.WIND_CODE); then each species' mesh replaced at /Game/CityKit/Trees/<id>/<id> with its three LODs, its
two slots and the trunk capsule. Logs `CARDTREES imported <n>`.
"""
import json
import os
import runpy
from pathlib import Path

import unreal

ROOT = Path(__file__).resolve().parents[2]
CARDS = ROOT / "assets/trees/cards"
MAKER = runpy.run_path(str(ROOT / "tools/P141_Foliage_WaveOne/trees/place_outskirts.py"))
DIR = MAKER["DIR"]
TEX_DIR = f"{DIR}/Cards"
lib = unreal.MaterialEditingLibrary
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()


def texture(file, normal=False):
    stem = Path(file).stem
    task = unreal.AssetImportTask()
    task.filename = str(CARDS / file)
    task.destination_path = TEX_DIR
    task.destination_name = stem
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    tex = assets.load_asset(f"{TEX_DIR}/{stem}")
    if not tex:
        raise RuntimeError(f"cannot import {file}")
    if normal:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("flip_green_channel", True)  # baked OpenGL style (+Y up the picture)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    assets.save_loaded_asset(tex, only_if_is_dirty=False)
    return tex


def material(name, colour, normal=None, masked=False, tiling=(1.0, 1.0)):
    path = f"{DIR}/{name}"
    mat = assets.load_asset(path) if assets.does_asset_exist(path) else \
        tools.create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())
    lib.delete_all_material_expressions(mat)
    lib.set_base_material_usage(mat, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED if masked else unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", masked)
    mat.set_editor_property("dithered_lod_transition", True)
    if masked:
        mat.set_editor_property("opacity_mask_clip_value", 0.45)
    y = [0]

    def node(cls, x=-900, **props):
        n = lib.create_material_expression(mat, cls, x, y[0])
        y[0] += 140
        for key, value in props.items():
            n.set_editor_property(key, value)
        return n

    def wire(a, out, b, pin):
        if not lib.connect_material_expressions(a, out, b, pin):
            raise RuntimeError(f"{name}: cannot wire {out} -> {pin}")

    def to(a, out, prop):
        if not lib.connect_material_property(a, out, prop):
            raise RuntimeError(f"{name}: cannot wire {prop}")

    uv = node(unreal.MaterialExpressionTextureCoordinate, -1300, u_tiling=tiling[0], v_tiling=tiling[1])
    tex = node(unreal.MaterialExpressionTextureSampleParameter2D, -1100, parameter_name="Colour", texture=colour)
    wire(uv, "", tex, "UVs")
    tint = node(unreal.MaterialExpressionVectorParameter, parameter_name="Tint", default_value=unreal.LinearColor(1, 1, 1, 1))
    tinted = node(unreal.MaterialExpressionMultiply, -700)
    wire(tex, "RGB", tinted, "A")
    wire(tint, "", tinted, "B")
    colour_out = tinted
    vc = node(unreal.MaterialExpressionVertexColor)
    if masked:
        # the crown's inside (low flutter weight, vertex colour B) is darker: cheap depth without ambient occlusion
        inner = node(unreal.MaterialExpressionScalarParameter, parameter_name="InnerShade", default_value=0.45)
        shade = node(unreal.MaterialExpressionLinearInterpolate, -700)
        wire(inner, "", shade, "A")
        wire(node(unreal.MaterialExpressionConstant, r=1.0), "", shade, "B")
        wire(vc, "B", shade, "Alpha")
        colour_out = node(unreal.MaterialExpressionMultiply, -500)
        wire(tinted, "", colour_out, "A")
        wire(shade, "", colour_out, "B")
        to(tex, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
    to(colour_out, "", unreal.MaterialProperty.MP_BASE_COLOR)
    if normal:
        nrm = node(unreal.MaterialExpressionTextureSampleParameter2D, -1100, parameter_name="Normal", texture=normal,
                   sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        wire(uv, "", nrm, "UVs")
        to(nrm, "RGB", unreal.MaterialProperty.MP_NORMAL)
    to(node(unreal.MaterialExpressionScalarParameter, -500, parameter_name="Roughness", default_value=0.85),
       "", unreal.MaterialProperty.MP_ROUGHNESS)
    to(node(unreal.MaterialExpressionScalarParameter, -500, parameter_name="Specular", default_value=0.25),
       "", unreal.MaterialProperty.MP_SPECULAR)

    inputs = [("WindWeights", vc, ""), ("WindPhase", vc, "A"), ("TimeSec", node(unreal.MaterialExpressionTime), ""),
              ("ObjPos", node(unreal.MaterialExpressionObjectPositionWS), ""),
              ("InstRand", node(unreal.MaterialExpressionPerInstanceRandom), ""),
              ("VertPos", node(unreal.MaterialExpressionWorldPosition), ""),
              ("Strength", node(unreal.MaterialExpressionScalarParameter, parameter_name="WindStrength", default_value=1.0), ""),
              ("Speed", node(unreal.MaterialExpressionScalarParameter, parameter_name="WindSpeed", default_value=1.0), "")]
    pins = []
    for pin_name, _, _ in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", pin_name)
        pins.append(pin)
    wind = node(unreal.MaterialExpressionCustom, -400, inputs=pins, code=MAKER["WIND_CODE"],
                output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    for pin_name, source, out in inputs:
        wire(source, out, wind, pin_name)
    to(wind, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    errors = lib.recompile_material(mat)
    if errors:
        raise RuntimeError(f"{name} does not compile: {list(errors)}")
    assets.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


_MADE = {}


def materials():
    """{slot: material}, made once a run."""
    if not _MADE:
        atlas, atlas_n = texture("T_Spruce_Cards_CA.png"), texture("T_Spruce_Cards_N.png", normal=True)
        bark = texture("T_Spruce_Bark_C.png")
        _MADE["needles"] = material("M_TreeNeedles", atlas, atlas_n, masked=True)
        # the trunk's UVs are metres (round it, up it): one bark picture every 0.6 m round and 1.5 m up
        _MADE["trunk"] = material("M_TreeTrunk", bark, tiling=(1.0 / 0.6, 1.0 / 1.5))
    return _MADE


def import_card_tree(info):
    sid = info["id"]
    made = materials()
    folder = f"{DIR}/{sid}"
    if assets.does_directory_exist(folder):
        assets.delete_directory(folder)
    editor = MAKER["subsystem"](unreal.StaticMeshEditorSubsystem)
    mesh = MAKER["import_lod0"](sid, info["lods"]["lod0"]["file"])
    target = f"{folder}/{sid}"
    if mesh.get_path_name().split(".")[0] != target:
        if not assets.rename_asset(mesh.get_path_name().split(".")[0], target):
            raise RuntimeError(f"{sid}: cannot move the mesh to {target}")
        mesh = assets.load_asset(target)
    top = mesh.get_bounding_box().max.z
    if abs(top - info["bounds"]["height_m"] * 100.0) > 15.0:
        raise RuntimeError(f"{sid}: {top:.0f} cm tall but trees.json says {info['bounds']['height_m']} m")
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)
    mesh.set_editor_property("nanite_settings", nanite)
    verts = MAKER["add_lods"](editor, mesh, info)
    build = editor.get_lod_build_settings(mesh, 0)
    build.set_editor_property("distance_field_resolution_scale", 0.0)
    editor.set_lod_build_settings(mesh, 0, build)
    for i, slot in enumerate(mesh.get_editor_property("static_materials")):
        name = str(slot.get_editor_property("imported_material_slot_name")).lower()
        key = next((k for k in made if k in name), None)
        if not key:
            raise RuntimeError(f"{sid}: unknown material slot '{name}'")
        mesh.set_material(i, made[key])
    MAKER["trunk_collision"](editor, mesh, info["collision_capsule"])
    if not assets.save_loaded_asset(mesh, only_if_is_dirty=False):
        raise RuntimeError(f"cannot save {target}")
    # the glTF's own material instances stay in <id>/<id>/Materials: deleting them here hung the headless editor
    unreal.log(f"CARDTREES {sid}: LOD vertices {verts}")
    return mesh


def run():
    only = [s for s in os.environ.get("ONLY", "").split(",") if s]
    species = json.loads((ROOT / "assets/trees/trees.json").read_text(encoding="utf-8"))
    done = [import_card_tree(s) for s in species if s.get("foliage") == "cards" and (not only or s["id"] in only)]
    unreal.log(f"CARDTREES imported {len(done)}")


if __name__ == "__main__":
    run()
