"""P005: Wave 3 hero garments into /Game/Authored/Characters/Mutable/Wave3_M1/ (live editor).

  python tools/unreal/live.py run tools/P258_Clothes_WaveThree/characters/mutable/import_wave3.py [ONLY=polo,boots] [SEX=FM] [SKIP_MATERIAL=1]

For each garment (polo, overcoat, jeans, boots) and sex:
  SKM_<g>_<F|M>   skeletal mesh on the MetaHuman skeleton, LOD0..3 (one material slot "cloth": work/gated/characters/M1_pilot/fbx/, made by
                  bl_merge_slots.py from the garments' masters, so Mutable gets ONE section per LOD)
  T_<g>_<S>_N/_AO/_Wear   the 2K bakes (normal flipped to Unreal's green, AO and Wear as linear masks)
  MI_W3_<g>_<S>   instance of M_SurvivorGarment_W3 (M_SurvivorGarment + AO and wear maps), fabric textures of the neutral Dice fabric
M_SurvivorGarment_W3 is built once (FORCE_MASTER=1 rebuilds it)."""
import os
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
SRC = ROOT / "assets/garments/wave3"
FBX = ROOT / "work/gated/characters/M1_pilot/fbx"
DIR = "/Game/Authored/Characters/Mutable"
DEST = DIR + "/Wave3_M1"
SKELETON = "/Game/Characters/Hero/MetaHumans/Common/Female/Medium/NormalWeight/Body/metahuman_base_skel"
FABRIC = "/Game/Dice/Fabric/"
MEL = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
assets = unreal.EditorAssetLibrary

# garment -> (Dice fabric, TilesPerM (the wave 3 UV0 is already in tiles of 6-14 cm, so about 1), neutral colours Colour / Colour2 / Colour3, roughness)
GARMENTS = {
    "polo": ("pique", 1.0, ((0.30, 0.28, 0.25), (0.34, 0.31, 0.27), (0.24, 0.22, 0.20)), 0.9),
    "overcoat": ("twill", 1.0, ((0.62, 0.60, 0.56), (0.66, 0.64, 0.60), (0.55, 0.53, 0.50)), 0.88),
    "jeans": ("denim", 0.7, ((0.06, 0.06, 0.065), (0.10, 0.10, 0.11), (0.04, 0.04, 0.045)), 0.8),
    "boots": ("leather", 1.0, ((0.045, 0.036, 0.03), (0.07, 0.056, 0.045), (0.03, 0.025, 0.02)), 0.55),
}
log = lambda *a: unreal.log("P005 " + " ".join(str(x) for x in a))


def master():
    path = DIR + "/M_SurvivorGarment_W3"
    if assets.does_asset_exist(path):
        if not os.environ.get("FORCE_MASTER"):
            return unreal.load_asset(path)
        for n in assets.list_assets(DEST, recursive=False):
            if "/MI_W3_" in n:
                mi = unreal.load_asset(n); mi.set_editor_property("parent", unreal.load_asset(DIR + "/M_SurvivorGarment")); assets.save_loaded_asset(mi)
        assets.delete_asset(path)
    assets.duplicate_asset(DIR + "/M_SurvivorGarment", path)
    m = unreal.load_asset(path)
    node = lambda cls, x, y: MEL.create_material_expression(m, cls, x, y)

    def tex(name, y, srgb=False):
        t = node(unreal.MaterialExpressionTextureSampleParameter2D, -2400, y)
        t.set_editor_property("parameter_name", name)
        t.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        t.set_editor_property("texture", unreal.load_asset(DIR + "/Wave3_M1/T_Flat_Mask"))
        uv = node(unreal.MaterialExpressionTextureCoordinate, -2700, y); uv.set_editor_property("coordinate_index", 1)
        MEL.connect_material_expressions(uv, "", t, "UVs")
        return t

    def scalar(name, v, y):
        s = node(unreal.MaterialExpressionScalarParameter, -2400, y); s.set_editor_property("parameter_name", name); s.set_editor_property("default_value", v)
        return s

    ao, wear = tex("AOMap", 3200), tex("WearMap", 3500)
    ao_k, wear_k, hem_k = scalar("AOStrength", 1.0, 3350), scalar("WearLight", 0.35, 3650), scalar("WearDark", 0.35, 3750)
    base = MEL.get_material_property_input_node(m, MP.MP_BASE_COLOR)
    base_out = MEL.get_material_property_input_node_output_name(m, MP.MP_BASE_COLOR)
    # base * lerp(1, AO, AOStrength)
    one = node(unreal.MaterialExpressionConstant, -2000, 3300); one.set_editor_property("r", 1.0)
    ao_mix = node(unreal.MaterialExpressionLinearInterpolate, -1800, 3300)
    MEL.connect_material_expressions(one, "", ao_mix, "A"); MEL.connect_material_expressions(ao, "R", ao_mix, "B"); MEL.connect_material_expressions(ao_k, "", ao_mix, "Alpha")
    c1 = node(unreal.MaterialExpressionMultiply, -1500, 3300)
    MEL.connect_material_expressions(base, base_out, c1, "A"); MEL.connect_material_expressions(ao_mix, "", c1, "B")
    # wear R (convex edges of the high poly) lightens, wear G (hem / cuff edge) darkens
    lit = node(unreal.MaterialExpressionMultiply, -1300, 3450); MEL.connect_material_expressions(c1, "", lit, "A"); lit.set_editor_property("const_b", 1.8)
    a1 = node(unreal.MaterialExpressionMultiply, -1300, 3550); MEL.connect_material_expressions(wear, "R", a1, "A"); MEL.connect_material_expressions(wear_k, "", a1, "B")
    c2 = node(unreal.MaterialExpressionLinearInterpolate, -1100, 3300)
    MEL.connect_material_expressions(c1, "", c2, "A"); MEL.connect_material_expressions(lit, "", c2, "B"); MEL.connect_material_expressions(a1, "", c2, "Alpha")
    dark = node(unreal.MaterialExpressionMultiply, -1100, 3450); MEL.connect_material_expressions(c2, "", dark, "A"); dark.set_editor_property("const_b", 0.5)
    a2 = node(unreal.MaterialExpressionMultiply, -1100, 3550); MEL.connect_material_expressions(wear, "G", a2, "A"); MEL.connect_material_expressions(hem_k, "", a2, "B")
    c3 = node(unreal.MaterialExpressionLinearInterpolate, -900, 3300)
    MEL.connect_material_expressions(c2, "", c3, "A"); MEL.connect_material_expressions(dark, "", c3, "B"); MEL.connect_material_expressions(a2, "", c3, "Alpha")
    MEL.connect_material_property(c3, "", MP.MP_BASE_COLOR)
    # the AO output: the baked AO (the Dice DetailMap AO is flat on the wave 3 instances)
    MEL.connect_material_property(ao, "R", MP.MP_AMBIENT_OCCLUSION)
    MEL.recompile_material(m)
    assets.save_loaded_asset(m)
    return m


def import_texture(path, name, kind):
    t = unreal.AssetImportTask()
    t.filename = str(path); t.destination_path = DEST; t.destination_name = name
    t.automated = True; t.replace_existing = True; t.replace_existing_settings = True; t.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    tx = unreal.load_asset("%s/%s" % (DEST, name))
    if kind == "N":
        tx.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tx.set_editor_property("flip_green_channel", True)
        tx.set_editor_property("srgb", False)
    else:
        tx.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        tx.set_editor_property("srgb", False)
    tx.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    assets.save_loaded_asset(tx)
    return tx


def flat_mask():
    path = DEST + "/T_Flat_Mask"
    if assets.does_asset_exist(path):
        return
    import struct
    import zlib
    raw = b"".join(b"\x00" + bytes([255, 0, 0]) * 4 for _ in range(4))  # R = 1 (no AO / no edge wear), G = 0
    png = b"\x89PNG\r\n\x1a\n"
    for tag, data in ((b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)), (b"IDAT", zlib.compress(raw)), (b"IEND", b"")):
        png += struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    p = ROOT / "work/gated/characters/M1_pilot/work/T_Flat_Mask.png"
    p.write_bytes(png)
    import_texture(p, "T_Flat_Mask", "M")


def import_mesh(g, s, skeleton):
    name = "SKM_%s_%s" % (g, s)
    path = "%s/%s" % (DEST, name)
    if assets.does_asset_exist(path):
        assets.delete_asset(path)  # nothing references a mesh until a CO does; builders reload by path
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
    data.set_editor_property("update_skeleton_reference_pose", False)
    data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    data.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
    data.set_editor_property("import_morph_targets", False)
    task = unreal.AssetImportTask()
    task.filename = str(FBX / ("SKM_%s_%s_LOD0.fbx" % (g, s)))
    task.destination_path = DEST; task.destination_name = name
    task.automated = True; task.replace_existing = True; task.options = options
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = unreal.load_asset(path)
    if not isinstance(mesh, unreal.SkeletalMesh):
        raise RuntimeError("%s: no skeletal mesh came in" % name)
    if mesh.get_editor_property("skeleton") != skeleton:
        raise RuntimeError("%s: not on the MetaHuman skeleton" % name)
    sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    for lod in (1, 2, 3):
        got = sub.import_lod(mesh, lod, str(FBX / ("SKM_%s_%s_LOD%d.fbx" % (g, s, lod))))
        log(name, "import_lod", lod, "->", got)
    box = mesh.get_bounds()
    log(name, "lods", sub.get_lod_count(mesh), "slots", len(mesh.get_editor_property("materials")), "z %.0f..%.0f cm" % (box.origin.z - box.box_extent.z, box.origin.z + box.box_extent.z))
    return mesh


def import_hide(g, s):
    """SM_hide_<g>_<S>: the closed volume Mutable's Clip With Mesh uses to strip the skin under the garment (bl_hide_proxy.py)."""
    name = "SM_hide_%s_%s" % (g, s)
    options = unreal.FbxImportUI()
    options.import_mesh = True
    options.import_as_skeletal = False
    options.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    options.import_materials = False
    options.import_textures = False
    options.import_animations = False
    data = options.static_mesh_import_data
    data.set_editor_property("combine_meshes", True)
    data.set_editor_property("auto_generate_collision", False)
    for k, v in (("remove_degenerates", False), ("generate_lightmap_u_vs", False), ("build_reversed_index_buffer", False)):  # a clip volume must reach Mutable exactly as exported
        try:
            data.set_editor_property(k, v)
        except Exception as e:
            log("hide import property", k, e)
    task = unreal.AssetImportTask()
    task.filename = str(FBX / (name + ".fbx"))
    task.destination_path = DEST; task.destination_name = name
    task.automated = True; task.replace_existing = True; task.replace_existing_settings = True; task.save = True; task.options = options
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sm = unreal.load_asset("%s/%s" % (DEST, name))
    if not isinstance(sm, unreal.StaticMesh):
        raise RuntimeError("%s: no static mesh" % name)
    b = sm.get_bounds()
    log(name, "tris", unreal.EditorStaticMeshLibrary.get_number_triangles(sm, 0) if hasattr(unreal.EditorStaticMeshLibrary, "get_number_triangles") else "?",
        "z %.0f..%.0f x %.0f..%.0f" % (b.origin.z - b.box_extent.z, b.origin.z + b.box_extent.z, b.origin.x - b.box_extent.x, b.origin.x + b.box_extent.x))


def instance(g, s, mesh):
    fabric, tiles, cols, rough = GARMENTS[g]
    name = "MI_W3_%s_%s" % (g, s)
    path = "%s/%s" % (DEST, name)
    mi = unreal.load_asset(path) if assets.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", unreal.load_asset(DIR + "/M_SurvivorGarment_W3"))
    src = unreal.load_asset(FABRIC + "MI_G_" + fabric)
    for t in ("FabricN", "FabricC", "DetailMap"):
        MEL.set_material_instance_texture_parameter_value(mi, t, MEL.get_material_instance_texture_parameter_value(src, t))
    MEL.set_material_instance_texture_parameter_value(mi, "FoldNormal", unreal.load_asset("%s/T_%s_%s_N" % (DEST, g, s)))
    MEL.set_material_instance_texture_parameter_value(mi, "AOMap", unreal.load_asset("%s/T_%s_%s_AO" % (DEST, g, s)))
    MEL.set_material_instance_texture_parameter_value(mi, "WearMap", unreal.load_asset("%s/T_%s_%s_Wear" % (DEST, g, s)))
    MEL.set_material_instance_texture_parameter_value(mi, "Overlay Noise", unreal.load_asset(DIR + "/T_Survivor_Noise"))
    for k in ("Detail", "DetailStrength", "Dye", "NormalStrength"):
        MEL.set_material_instance_scalar_parameter_value(mi, k, MEL.get_material_instance_scalar_parameter_value(src, k))
    MEL.set_material_instance_scalar_parameter_value(mi, "TilesPerM", tiles)
    MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", rough)
    for k, c in zip(("Colour", "Colour2", "Colour3"), cols):
        MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(c[0], c[1], c[2], 1.0))
    MEL.set_material_instance_vector_parameter_value(mi, "Thread", unreal.LinearColor(cols[0][0] * 0.8, cols[0][1] * 0.8, cols[0][2] * 0.8, 1.0))
    MEL.update_material_instance(mi)
    assets.save_loaded_asset(mi)
    slots = list(mesh.get_editor_property("materials"))
    for sl in slots:
        sl.set_editor_property("material_interface", mi)
    mesh.set_editor_property("materials", slots)
    assets.save_loaded_asset(mesh)
    return mi


if "LIVE" in globals():
    assets.make_directory(DEST)
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    flat_mask()
    master()
    skeleton = unreal.load_asset(SKELETON)
    only = [x for x in os.environ.get("ONLY", "").split(",") if x] or list(GARMENTS)
    for g in only:
        for s in os.environ.get("SEX", "FM"):
            import_hide(g, s)
            if os.environ.get("HIDE_ONLY"):
                continue
            for kind, suffix in (("N", "N"), ("AO", "AO"), ("Wear", "Wear")):
                import_texture(SRC / g / ("T_%s_%s_%s.png" % (g, s, suffix)), "T_%s_%s_%s" % (g, s, suffix), "N" if kind == "N" else "M")
            mesh = import_mesh(g, s, skeleton)
            instance(g, s, mesh)
    log("done")
