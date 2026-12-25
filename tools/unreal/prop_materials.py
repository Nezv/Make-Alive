"""The furniture's wave 2 materials (S133): one master, six instances, the textures of prop_textures.py.

Called by rooms.py `surface(slot)` for every material slot of every prop mesh. Safe to run again; assets that exist are kept.
`MA_PROPS_REBUILD=1` deletes the textures, the master and the instances first (then every mesh must be assigned again:
run prop_room.py or -Night).

    /Game/Props/Materials/MPC_Props     scalar PropTex (1): MA.PropTex 0|1 sets it (PropTex.cpp)
    /Game/Props/Materials/MP2_Surface   the master: colour, roughness, metal, normal and AO from the three textures
    /Game/Props/Materials/MP2_<slot>    wood, fabric, paper, metal, plastic, enamel
    /Game/Props/Textures/T_Prop_<slot>_c|n|m
    /Game/Props/Materials/MP3_Paint   P373: one colour (common.PAINTS through colours.py), the grain and normal of a kind;
                                      Glow (0: no building has power) lights the neon tubes
    /Game/Props/Materials/MP3_Glass   P373: clear glass, translucent, no planar reflection
    /Game/Props/Materials/MP2_<colour>  their instances, one a colour, shared by every model that wears it

PropTex 0 gives wave 1's grey back exactly (the instance's GreyColor and GreyRough are rooms.py's GREY and ROUGH): colour,
roughness and metal are lerped between wave 1's constants and the textures, and the normal and AO between flat and the
textures. UVs: the props' own (in metres, tools/P168_Props_WaveThree/props/common.py `_box_uv`), divided by the tile's size in metres.
"""
import os
import sys
from pathlib import Path

import unreal

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "P168_Props_WaveThree" / "props"))
import colours  # noqa: E402  (plain data: the colour slots and which model wears which)

# the editor's Python has no numpy, so prop_textures.py (which makes the pictures: `python tools/unreal/prop_textures.py`)
# cannot be imported here: its KINDS and TILE_M (metres one tile covers) are repeated, P007's textures are in TEX_DIR.
KINDS = ["wood", "fabric", "paper", "metal", "plastic", "enamel"]
TILE_M = {"wood": 1.2, "fabric": 0.4, "paper": 0.6, "metal": 0.7, "plastic": 0.3, "enamel": 1.0}

ROOT = HERE.parents[1]
TEX_DIR = ROOT / "assets/props/textures"
MATS = "/Game/Props/Materials"
TEXS = "/Game/Props/Textures"
MPC_PATH = f"{MATS}/MPC_Props"
MASTER_PATH = f"{MATS}/MP2_Surface"
PAINT_PATH = f"{MATS}/MP3_Paint"
GLASS_PATH = f"{MATS}/MP3_Glass"
# a colour slot's grain: which kind's textures it takes, that colour texture's linear mean (the grain keeps the colour),
# and how strong its normal map is
GRAIN = {"cloth_red": ("fabric", 0.297, 1.0), "cloth_tan": ("fabric", 0.297, 1.0), "felt_green": ("fabric", 0.297, 0.5),
         "straw": ("paper", 0.518, 1.0), "mirror": ("enamel", 0.599, 0.0), "neon_red": ("enamel", 0.599, 0.0),
         "neon_blue": ("enamel", 0.599, 0.0), "glass_green": ("enamel", 0.599, 0.0), "glass_brown": ("enamel", 0.599, 0.0),
         "leaf_green": ("plastic", 0.100, 0.5), "terracotta": ("plastic", 0.100, 0.5)}
PAINTED = ("enamel", 0.599, 0.3)          # paint on metal, the rest

tools = unreal.AssetToolsHelpers.get_asset_tools()
assets = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty

_cache = {}


def _wipe():
    for kind in KINDS:
        for path in [f"{MATS}/MP2_{kind}"] + [f"{TEXS}/T_Prop_{kind}_{t}" for t in "cnm"]:
            if assets.does_asset_exist(path):
                assets.delete_asset(path)
    for slot in colours.PAINTS:
        if assets.does_asset_exist(f"{MATS}/MP2_{slot}"):
            assets.delete_asset(f"{MATS}/MP2_{slot}")
    for path in (MASTER_PATH, PAINT_PATH, GLASS_PATH, MPC_PATH):
        if assets.does_asset_exist(path):
            assets.delete_asset(path)


def _ensure_textures():
    """Imports assets/props/textures/*.png as textures; makes the pictures first if they are not there."""
    if not (TEX_DIR / "wood_c.png").exists():
        raise RuntimeError(f"no textures in {TEX_DIR}: python tools/unreal/prop_textures.py")
    assets.make_directory(TEXS)
    out = {}
    for kind in KINDS:
        for tag in "cnm":
            name = f"T_Prop_{kind}_{tag}"
            path = f"{TEXS}/{name}"
            if not assets.does_asset_exist(path):
                task = unreal.AssetImportTask()
                task.filename = str(TEX_DIR / f"{kind}_{tag}.png")
                task.destination_path = TEXS
                task.destination_name = name
                task.automated = True
                task.replace_existing = True
                tools.import_asset_tasks([task])
                tex = assets.load_asset(path)
                if tag == "c":
                    tex.set_editor_property("srgb", True)
                elif tag == "n":
                    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
                    tex.set_editor_property("flip_green_channel", False)  # prop_textures writes Unreal's green (down)
                else:
                    tex.set_editor_property("srgb", False)
                    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
                    tex.set_editor_property("compression_no_alpha", True)
                assets.save_loaded_asset(tex)
            out[(kind, tag)] = assets.load_asset(path)
    return out


def _collection():
    if assets.does_asset_exist(MPC_PATH):
        return assets.load_asset(MPC_PATH)
    mpc = tools.create_asset("MPC_Props", MATS, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    p = unreal.CollectionScalarParameter()
    p.set_editor_property("parameter_name", "PropTex")
    p.set_editor_property("default_value", 1.0)
    mpc.set_editor_property("scalar_parameters", [p])
    assets.save_loaded_asset(mpc)
    return mpc


class Graph:
    def __init__(self, mat):
        self.mat = mat

    def node(self, cls, x, y, **props):
        n = mel.create_material_expression(self.mat, cls, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def wire(self, src, dst, pin, out=""):
        if not mel.connect_material_expressions(src, out, dst, pin):
            raise RuntimeError(f"cannot wire {src.get_name()}.{out} to {dst.get_name()}.{pin}")

    def custom(self, x, y, code, inputs, out=unreal.CustomMaterialOutputType.CMOT_FLOAT1):
        """inputs: [(name, node, output pin)]"""
        pins = []
        for name, _src, _out in inputs:
            one = unreal.CustomInput()
            one.set_editor_property("input_name", name)
            pins.append(one)
        n = self.node(unreal.MaterialExpressionCustom, x, y, output_type=out, code=code)
        n.set_editor_property("inputs", pins)
        for name, src, pin in inputs:
            self.wire(src, n, name, pin)
        return n


def _master(mpc, textures):
    if assets.does_asset_exist(MASTER_PATH):
        return assets.load_asset(MASTER_PATH)
    mat = tools.create_asset("MP2_Surface", MATS, unreal.Material, unreal.MaterialFactoryNew())
    g = Graph(mat)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate, -1500, 0, coordinate_index=0)
    per_m = g.node(unreal.MaterialExpressionScalarParameter, -1500, 200, parameter_name="TilesPerM", default_value=1.0)
    uvs = g.node(unreal.MaterialExpressionMultiply, -1250, 50)
    g.wire(uv, uvs, "A")
    g.wire(per_m, uvs, "B")
    SMP = unreal.MaterialSamplerType
    tc = g.node(unreal.MaterialExpressionTextureSampleParameter2D, -950, -250, parameter_name="TexC", texture=textures[("plastic", "c")],
                sampler_type=SMP.SAMPLERTYPE_COLOR)
    tn = g.node(unreal.MaterialExpressionTextureSampleParameter2D, -950, 0, parameter_name="TexN",
                texture=textures[("plastic", "n")], sampler_type=SMP.SAMPLERTYPE_NORMAL)
    tm = g.node(unreal.MaterialExpressionTextureSampleParameter2D, -950, 250, parameter_name="TexM", texture=textures[("plastic", "m")],
                sampler_type=SMP.SAMPLERTYPE_MASKS)
    for t in (tc, tn, tm):
        g.wire(uvs, t, "UVs")
    prop = g.node(unreal.MaterialExpressionCollectionParameter, -950, 500, collection=mpc, parameter_name="PropTex")
    grey_c = g.node(unreal.MaterialExpressionVectorParameter, -950, 620, parameter_name="GreyColor",
                    default_value=unreal.LinearColor(0.3, 0.3, 0.3, 1))
    grey_r = g.node(unreal.MaterialExpressionScalarParameter, -950, 740, parameter_name="GreyRough", default_value=0.8)

    F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
    F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
    colour = g.custom(-500, -250, "return lerp(G, T, saturate(P));", [("G", grey_c, ""), ("T", tc, "RGB"), ("P", prop, "")], F3)
    rough = g.custom(-500, -50, "return lerp(G, T.r, saturate(P));", [("G", grey_r, ""), ("T", tm, "RGBA"), ("P", prop, "")], F1)
    metal = g.custom(-500, 100, "return T.g * saturate(P);", [("T", tm, "RGBA"), ("P", prop, "")], F1)
    ao = g.custom(-500, 250, "return lerp(1, T.b, saturate(P));", [("T", tm, "RGBA"), ("P", prop, "")], F1)
    normal = g.custom(-500, 400, "return normalize(lerp(float3(0, 0, 1), N, saturate(P)));", [("N", tn, "RGB"), ("P", prop, "")], F3)
    mel.connect_material_property(colour, "", MP.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    mel.connect_material_property(metal, "", MP.MP_METALLIC)
    mel.connect_material_property(ao, "", MP.MP_AMBIENT_OCCLUSION)
    mel.connect_material_property(normal, "", MP.MP_NORMAL)
    mel.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def _paint_master(mpc, textures):
    if assets.does_asset_exist(PAINT_PATH):
        return assets.load_asset(PAINT_PATH)
    mat = tools.create_asset("MP3_Paint", MATS, unreal.Material, unreal.MaterialFactoryNew())
    g = Graph(mat)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate, -1500, 0, coordinate_index=0)
    per_m = g.node(unreal.MaterialExpressionScalarParameter, -1500, 200, parameter_name="TilesPerM", default_value=1.0)
    uvs = g.node(unreal.MaterialExpressionMultiply, -1250, 50)
    g.wire(uv, uvs, "A")
    g.wire(per_m, uvs, "B")
    SMP = unreal.MaterialSamplerType
    tc = g.node(unreal.MaterialExpressionTextureSampleParameter2D, -950, -250, parameter_name="TexC",
                texture=textures[("enamel", "c")], sampler_type=SMP.SAMPLERTYPE_COLOR)
    tn = g.node(unreal.MaterialExpressionTextureSampleParameter2D, -950, 0, parameter_name="TexN",
                texture=textures[("enamel", "n")], sampler_type=SMP.SAMPLERTYPE_NORMAL)
    for t in (tc, tn):
        g.wire(uvs, t, "UVs")
    prop = g.node(unreal.MaterialExpressionCollectionParameter, -950, 500, collection=mpc, parameter_name="PropTex")
    colour = g.node(unreal.MaterialExpressionVectorParameter, -950, 620, parameter_name="Color",
                    default_value=unreal.LinearColor(0.3, 0.3, 0.3, 1))

    def scalar(name, value, y):
        return g.node(unreal.MaterialExpressionScalarParameter, -950, y, parameter_name=name, default_value=value)

    mean, bump, rough = scalar("Mean", 0.6, 740), scalar("Bump", 1.0, 840), scalar("Rough", 0.5, 940)
    metal, glow = scalar("Metal", 0.0, 1040), scalar("Glow", 0.0, 1140)
    F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
    F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
    base = g.custom(-500, -250, "return C * lerp(1, T.g / max(M, 0.01), saturate(P));",
                    [("C", colour, ""), ("T", tc, "RGB"), ("M", mean, ""), ("P", prop, "")], F3)
    normal = g.custom(-500, 100, "return normalize(lerp(float3(0, 0, 1), N, saturate(P) * B));",
                      [("N", tn, "RGB"), ("P", prop, ""), ("B", bump, "")], F3)
    light = g.custom(-500, 300, "return C * G;", [("C", colour, ""), ("G", glow, "")], F3)
    mel.connect_material_property(base, "", MP.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    mel.connect_material_property(metal, "", MP.MP_METALLIC)
    mel.connect_material_property(normal, "", MP.MP_NORMAL)
    mel.connect_material_property(light, "", MP.MP_EMISSIVE_COLOR)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mel.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def _glass_master():
    """Clear glass: a thin pane, mostly see-through, its edge-on sheen from the fresnel. Lit on the surface."""
    if assets.does_asset_exist(GLASS_PATH):
        return assets.load_asset(GLASS_PATH)
    mat = tools.create_asset("MP3_Glass", MATS, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    g = Graph(mat)
    colour = g.node(unreal.MaterialExpressionVectorParameter, -700, -200, parameter_name="Color",
                    default_value=unreal.LinearColor(0.55, 0.65, 0.68, 1))
    rough = g.node(unreal.MaterialExpressionScalarParameter, -700, 0, parameter_name="Rough", default_value=0.05)
    fresnel = g.node(unreal.MaterialExpressionFresnel, -700, 200)
    opacity = g.custom(-400, 200, "return lerp(0.16, 0.6, saturate(F));", [("F", fresnel, "")],
                       unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    mel.connect_material_property(colour, "", MP.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    mel.connect_material_property(opacity, "", MP.MP_OPACITY)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mel.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def _colour(slot, textures, mpc):
    """The instance of a colour slot (colours.PAINTS)."""
    path = f"{MATS}/MP2_{slot}"
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    rgb, rough, metal = colours.PAINTS[slot]
    parent = _glass_master() if slot == "glass" else _paint_master(mpc, textures)
    inst = tools.create_asset(f"MP2_{slot}", MATS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(inst, parent)
    mel.set_material_instance_vector_parameter_value(inst, "Color", unreal.LinearColor(*rgb, 1.0))
    mel.set_material_instance_scalar_parameter_value(inst, "Rough", rough)
    if slot != "glass":
        kind, mean, bump = GRAIN.get(slot, PAINTED)
        mel.set_material_instance_texture_parameter_value(inst, "TexC", textures[(kind, "c")])
        mel.set_material_instance_texture_parameter_value(inst, "TexN", textures[(kind, "n")])
        for name, value in (("TilesPerM", 1.0 / TILE_M[kind]), ("Mean", mean), ("Bump", bump), ("Metal", metal)):
            mel.set_material_instance_scalar_parameter_value(inst, name, value)
    assets.save_loaded_asset(inst)
    return inst


def surface(slot, grey, grey_rough):
    """The wave 2 material instance of a slot kind (wood, fabric, paper, metal, plastic, enamel)."""
    if slot in _cache:
        return _cache[slot]
    if not _cache and os.environ.get("MA_PROPS_REBUILD"):
        _wipe()
    if "_" not in _cache:
        assets.make_directory(MATS)
        _cache["_"] = (_ensure_textures(), _collection())
        _cache["__master"] = _master(_cache["_"][1], _cache["_"][0])
    textures, _mpc = _cache["_"]
    if slot in colours.PAINTS:
        _cache[slot] = _colour(slot, textures, _mpc)
        return _cache[slot]
    kind = slot if slot in KINDS else "plastic"
    path = f"{MATS}/MP2_{slot}"
    if assets.does_asset_exist(path):
        inst = assets.load_asset(path)
    else:
        inst = tools.create_asset(f"MP2_{slot}", MATS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(inst, _cache["__master"])
        mel.set_material_instance_texture_parameter_value(inst, "TexC", textures[(kind, "c")])
        mel.set_material_instance_texture_parameter_value(inst, "TexN", textures[(kind, "n")])
        mel.set_material_instance_texture_parameter_value(inst, "TexM", textures[(kind, "m")])
        mel.set_material_instance_scalar_parameter_value(inst, "TilesPerM", 1.0 / TILE_M[kind])
        mel.set_material_instance_scalar_parameter_value(inst, "GreyRough", grey_rough)
        mel.set_material_instance_vector_parameter_value(inst, "GreyColor", unreal.LinearColor(grey, grey, grey, 1.0))
        assets.save_loaded_asset(inst)
    _cache[slot] = inst
    return inst
