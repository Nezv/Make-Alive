"""P129 (WAT-01 / S058): the single-layer-water master shader, its two instances, a test map.

Run in the open editor:  python tools/unreal/live.py run tools/P129_Water_WaveOne/water/build_water_materials.py [WATER_TEST_MAP=1]
(WATER_ONLY_MAP=1: only the map; WATER_ONLY_MATERIAL=1: only the master and the instances.) Safe to run again: assets are
rebuilt in place (never deleted), so nothing that points at them breaks.

    /Game/Authored/Environment/Water/M_MAWater_Master          SingleLayerWater master (opaque, WPO)
    /Game/Authored/Environment/Water/MI_Water_BarkheadBay      calm rolling harbour swell, slate-green, drifting ripples
    /Game/Authored/Environment/Water/MI_Water_InlandRiver      flat directional flow downstream, browner, quicker ripples
    /Game/Authored/Environment/Water/Textures/T_WaterRipple_N  assets/water/textures/T_WaterRipple_N.png (tools/P129_Water_WaveOne/water/make_ripple_texture.py)
    /Game/Authored/Environment/Water/Meshes/SM_WaterGrid_100m  a 100 m x 100 m grid, 128 x 128 quads (WPO needs vertices)
    /Game/Authored/Environment/Water/Maps/WaterTest            a bay, a river and a beach on three tiles, the lighting rig, lamps

The master (all in cm, world-space, so tiles meet without a seam and any mesh can wear it):
  * WPO: four Gerstner octaves (lengths x1, .55, .31, .17; amplitudes x1, .5, .24, .11; directions spread over +-47 degrees)
    round WaveDirDeg; FlowCmS carries the whole pattern along FlowDirDeg (a river), the swell travels at sqrt(g k);
  * normal (world space, not tangent): the analytic Gerstner slope plus two scrolling normal-map ripples (one drifting with the
    wind, one across it, 1.73x finer) that fade a little with the distance; the map tiles 1 / RippleScale cm;
  * single-layer water output: absorption and scattering by the depth of water behind the surface (SceneDepthWithoutWater - PixelDepth):
    clear under ClearDepthCm, opaque past OpaqueDepthCm; the slate-green tint is AbsorbTint / ScatterTint;
  * surface: black base colour (the water is all in the volume) except for the shoreline foam, a narrow band lapping at the edge;
    roughness is low so the moon and the street lamps glint in the ripple normals.
"""
import json
import math
import os
import struct
from pathlib import Path

import unreal

ROOT = Path(__file__).resolve().parents[3]
DIR = "/Game/Authored/Environment/Water"
MASTER = f"{DIR}/M_MAWater_Master"
TEXTURE_SRC = ROOT / "assets/water/textures/T_WaterRipple_N.png"
SCRATCH = ROOT / "unreal/Saved/Water"

assets = unreal.EditorAssetLibrary
lib = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
MP = unreal.MaterialProperty
F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3


def log(msg):
    unreal.log(f"WATER {msg}")


# ---- the shader code -----------------------------------------------------------------------------------------------
# the four octaves, shared by the vertex and the pixel code
OCTAVES = """
float2 FD = float2(cos(radians(FlowDirDeg)), sin(radians(FlowDirDeg)));
float2 Flow = FD * FlowCmS * T;
float OLen[4] = {1.0, 0.55, 0.31, 0.17};
float OAmp[4] = {1.0, 0.5, 0.24, 0.11};
float OOff[4] = {0.0, 23.0, -31.0, 47.0};
"""

WPO_CODE = OCTAVES + """
float3 Disp = float3(0.0, 0.0, 0.0);
[unroll]
for (int i = 0; i < 4; i++)
{
    float L = max(SwellLenCm * OLen[i], 60.0);
    float K = 6.2831853 / L;
    float Ang = radians(WaveDirDeg + OOff[i]);
    float2 D = float2(cos(Ang), sin(Ang));
    float A = SwellAmpCm * OAmp[i];
    float Ph = K * dot(D, P.xy - Flow) - sqrt(981.0 * K) * T * WaveSpeed + 1.7 * i;
    Disp.xy += D * (Choppy * A * cos(Ph));
    Disp.z += A * sin(Ph);
}
return Disp;
"""

NORMAL_CODE = OCTAVES + """
float2 Slope = float2(0.0, 0.0);
float Pinch = 0.0;
[unroll]
for (int i = 0; i < 4; i++)
{
    float L = max(SwellLenCm * OLen[i], 60.0);
    float K = 6.2831853 / L;
    float Ang = radians(WaveDirDeg + OOff[i]);
    float2 D = float2(cos(Ang), sin(Ang));
    float A = SwellAmpCm * OAmp[i];
    float Ph = K * dot(D, P.xy - Flow) - sqrt(981.0 * K) * T * WaveSpeed + 1.7 * i;
    Slope += D * (K * A * cos(Ph));
    Pinch += Choppy * K * A * sin(Ph);
}
float3 N = normalize(float3(-Slope.x, -Slope.y, max(0.3, 1.0 - Pinch)));

// two layers of ripples: one drifts with the wind, one across it and 1.73x finer; a river carries both downstream
float2 W1 = float2(cos(radians(RippleDirDeg)), sin(radians(RippleDirDeg)));
float2 W2 = float2(cos(radians(RippleDirDeg + 75.0)), sin(radians(RippleDirDeg + 75.0)));
float2 UV1 = (P.xy - (W1 * RippleDriftCmS + FD * FlowCmS) * T) * RippleScale;
float2 UV2 = (P.xy - (W2 * RippleDriftCmS * 0.7 + FD * FlowCmS * 0.85) * T) * (RippleScale * 1.73) + float2(0.31, 0.57);
float2 R1 = Texture2DSample(RippleTex, RippleTexSampler, UV1).xy * 2.0 - 1.0;
float2 R2 = Texture2DSample(RippleTex, RippleTexSampler, UV2).xy * 2.0 - 1.0;
float Fade = lerp(1.0, 0.35, saturate(Depth / FadeFarCm));
N.xy += (R1 + R2) * (0.5 * RippleStrength * Fade);
return normalize(N);
"""

FOAM_CODE = """
float D = max(0.0, SceneDepthBehind - Depth);
float Lap = FoamLapCm * (0.5 + 0.5 * sin(T * 1.1 + dot(P.xy, float2(0.011, 0.007))));
float Edge = saturate(1.0 - max(0.0, D - Lap) / max(FoamDepthCm, 1.0));
float2 UV = P.xy * (RippleScale * 0.55) + float2(T * 0.006, -T * 0.004);
float Lace = saturate(abs(Texture2DSample(RippleTex, RippleTexSampler, UV).x * 2.0 - 1.0) * 3.2);
return saturate(Edge * Edge * (0.3 + 0.7 * Lace) * FoamAmount);
"""

# depth of the water along the view, from the scene behind it: the shallows are clear, the deep is opaque
DEPTH_SHAPE = """
float D = max(0.0, SceneDepthBehind - Depth);
float S = smoothstep(ClearDepthCm * 0.35, OpaqueDepthCm * 0.95, D);
"""
ABSORB_CODE = DEPTH_SHAPE + "return AbsorbTint.rgb * lerp(ClearAbsorb, DeepAbsorb, S);\n"
SCATTER_CODE = DEPTH_SHAPE + "return ScatterTint.rgb * lerp(ScatterClear, ScatterDeep, S);\n"

# ---- the parameters of the master (the bay's values are the defaults) ----------------------------------------------
SCALARS = {
    "WaveDirDeg": 70.0,        # the swell's direction (degrees from +X towards +Y)
    "FlowDirDeg": 0.0,         # downstream (degrees from +X towards +Y)
    "FlowCmS": 4.0,            # cm/s the water itself moves; ripples and the swell's pattern ride on it
    "WaveSpeed": 1.0,          # 1 is the real sqrt(g k) phase speed
    "SwellAmpCm": 11.0,        # the longest wave's amplitude
    "SwellLenCm": 3200.0,      # the longest wave's length (the other three are .55, .31 and .17 of it)
    "Choppy": 0.5,             # horizontal Gerstner push, 0..1 (sharper crests)
    "RippleScale": 0.0045,     # 1 / cm: the ripple map tiles every 1/RippleScale cm
    "RippleStrength": 0.9,
    "RippleDriftCmS": 12.0,    # the wind's drift of the ripples
    "RippleDirDeg": 60.0,
    "FadeFarCm": 12000.0,      # ripples are 35% as strong at this distance
    "Roughness": 0.05,
    "FoamRoughness": 0.6,
    "ClearAbsorb": 0.0058,     # 1/cm in the shallows ...
    "DeepAbsorb": 0.019,       # ... and in the deep
    "ClearDepthCm": 60.0,      # the bottom shows through to about here
    "OpaqueDepthCm": 220.0,    # nothing shows through from here
    "ScatterClear": 0.0012,
    "ScatterDeep": 0.0060,
    "PhaseG": 0.35,
    "FoamDepthCm": 22.0,
    "FoamAmount": 0.9,
    "FoamLapCm": 7.0,
}
VECTORS = {
    "AbsorbTint": (2.2, 0.8, 1.15),    # red goes first, then blue, so the deep is green-grey
    "ScatterTint": (0.30, 0.55, 0.42),
    "FoamTint": (0.8, 0.82, 0.8),
}
# the river: nearly flat, the whole pattern moves downstream, browner and murkier, quicker finer ripples
RIVER = {
    "WaveDirDeg": 0.0, "FlowDirDeg": 0.0, "FlowCmS": 85.0, "SwellAmpCm": 2.6, "SwellLenCm": 900.0, "Choppy": 0.3,
    "RippleScale": 0.0065, "RippleStrength": 1.25, "RippleDriftCmS": 6.0, "RippleDirDeg": 0.0, "Roughness": 0.07,
    "ClearAbsorb": 0.0075, "DeepAbsorb": 0.026, "ClearDepthCm": 50.0, "OpaqueDepthCm": 180.0, "ScatterDeep": 0.0085,
    "FoamDepthCm": 30.0, "FoamAmount": 1.0, "FoamLapCm": 3.0,
}
RIVER_VECTORS = {"AbsorbTint": (2.0, 0.85, 1.35), "ScatterTint": (0.34, 0.5, 0.33)}


class Graph:
    def __init__(self, mat):
        self.mat = mat
        self.y = 0
        self.params = {}

    def node(self, cls, x=-900, y=None, **props):
        if y is None:
            y = self.y
            self.y += 120
        n = lib.create_material_expression(self.mat, cls, x, y)
        for key, value in props.items():
            n.set_editor_property(key, value)
        return n

    def scalar(self, name):
        if name not in self.params:
            self.params[name] = self.node(unreal.MaterialExpressionScalarParameter, -1900, parameter_name=name, default_value=SCALARS[name])
        return self.params[name]

    def vector(self, name):
        if name not in self.params:
            r, g, b = VECTORS[name]
            self.params[name] = self.node(unreal.MaterialExpressionVectorParameter, -1900, parameter_name=name,
                                          default_value=unreal.LinearColor(r, g, b, 1.0))
        return self.params[name]

    def wire(self, src, dst, pin, out=""):
        if not lib.connect_material_expressions(src, out, dst, pin):
            raise RuntimeError(f"{self.mat.get_name()}: cannot wire {src.get_name()}.{out} to {dst.get_name()}.{pin}")

    def custom(self, x, code, inputs, out):
        """inputs: [(name, node, output pin)]"""
        pins = []
        for name, _src, _pin in inputs:
            one = unreal.CustomInput()
            one.set_editor_property("input_name", name)
            pins.append(one)
        n = self.node(unreal.MaterialExpressionCustom, x, output_type=out, code=code, inputs=pins)
        for name, src, pin in inputs:
            self.wire(src, n, name, pin)
        return n


def asset(path, cls, factory):
    """The asset at path, made if it is not there (never deleted: instances and the map point at it)."""
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    folder, name = path.rsplit("/", 1)
    made = tools.create_asset(name, folder, cls, factory)
    if not made:
        raise RuntimeError(f"cannot make {path}")
    return made


def import_texture():
    name = "T_WaterRipple_N"
    assets.make_directory(f"{DIR}/Textures")
    task = unreal.AssetImportTask()
    task.filename = str(TEXTURE_SRC)
    task.destination_path = f"{DIR}/Textures"
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    tools.import_asset_tasks([task])
    tex = assets.load_asset(f"{DIR}/Textures/{name}")
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("flip_green_channel", False)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_WRAP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_WRAP)
    assets.save_loaded_asset(tex)
    return tex


def master(ripple_tex):
    mat = asset(MASTER, unreal.Material, unreal.MaterialFactoryNew())
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("tangent_space_normal", False)  # the normal below is in the world
    mat.set_editor_property("two_sided", False)
    g = Graph(mat)

    time = g.node(unreal.MaterialExpressionTime, -1700)
    pos_abs = g.node(unreal.MaterialExpressionWorldPosition, -1700)  # with the offset, for the vertex shader's input
    pos_flat = g.node(unreal.MaterialExpressionWorldPosition, -1700)  # without any offset: the wave's phase, in the pixel shader
    try:
        pos_flat.set_editor_property("world_position_shader_offset", unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    except Exception as err:
        log(f"WARNING: world position without offsets unavailable ({err}); the normal uses the displaced position")
    pixel_depth = g.node(unreal.MaterialExpressionPixelDepth, -1700)
    behind = g.node(unreal.MaterialExpressionSceneDepthWithoutWater, -1700)
    tex = g.node(unreal.MaterialExpressionTextureObjectParameter, -1700, parameter_name="RippleTex", texture=ripple_tex,
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    wave = [(n, g.scalar(n), "") for n in ("FlowDirDeg", "FlowCmS", "WaveDirDeg", "WaveSpeed", "SwellAmpCm", "SwellLenCm", "Choppy")]
    # --- world position offset
    wpo = g.custom(-1200, WPO_CODE, [("P", pos_flat, ""), ("T", time, "")] + wave, F3)
    lib.connect_material_property(wpo, "", MP.MP_WORLD_POSITION_OFFSET)

    # --- the surface normal (world space)
    ripple = [(n, g.scalar(n), "") for n in ("RippleScale", "RippleStrength", "RippleDriftCmS", "RippleDirDeg", "FadeFarCm")]
    normal = g.custom(-1200, NORMAL_CODE,
                      [("P", pos_flat, ""), ("T", time, ""), ("RippleTex", tex, ""), ("Depth", pixel_depth, "")] + wave + ripple, F3)
    lib.connect_material_property(normal, "", MP.MP_NORMAL)

    # --- the shoreline foam: base colour and roughness
    foam = g.custom(-1200, FOAM_CODE,
                    [("P", pos_flat, ""), ("T", time, ""), ("RippleTex", tex, ""), ("Depth", pixel_depth, ""),
                     ("SceneDepthBehind", behind, ""), ("RippleScale", g.scalar("RippleScale"), "")] +
                    [(n, g.scalar(n), "") for n in ("FoamDepthCm", "FoamAmount", "FoamLapCm")], F1)
    base = g.node(unreal.MaterialExpressionMultiply, -900)
    g.wire(foam, base, "A")
    g.wire(g.vector("FoamTint"), base, "B")
    lib.connect_material_property(base, "", MP.MP_BASE_COLOR)
    rough = g.node(unreal.MaterialExpressionLinearInterpolate, -900)
    g.wire(g.scalar("Roughness"), rough, "A")
    g.wire(g.scalar("FoamRoughness"), rough, "B")
    g.wire(foam, rough, "Alpha")
    lib.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    lib.connect_material_property(g.node(unreal.MaterialExpressionConstant, -900, r=0.0), "", MP.MP_METALLIC)
    lib.connect_material_property(g.node(unreal.MaterialExpressionConstant, -900, r=0.5), "", MP.MP_SPECULAR)

    # --- the volume: absorption and scattering by the depth behind
    shape = [("SceneDepthBehind", behind, ""), ("Depth", pixel_depth, ""), ("ClearDepthCm", g.scalar("ClearDepthCm"), ""),
             ("OpaqueDepthCm", g.scalar("OpaqueDepthCm"), "")]
    absorb = g.custom(-1200, ABSORB_CODE, shape + [("AbsorbTint", g.vector("AbsorbTint"), ""), ("ClearAbsorb", g.scalar("ClearAbsorb"), ""),
                                                  ("DeepAbsorb", g.scalar("DeepAbsorb"), "")], F3)
    scatter = g.custom(-1200, SCATTER_CODE, shape + [("ScatterTint", g.vector("ScatterTint"), ""), ("ScatterClear", g.scalar("ScatterClear"), ""),
                                                    ("ScatterDeep", g.scalar("ScatterDeep"), "")], F3)
    out = g.node(unreal.MaterialExpressionSingleLayerWaterMaterialOutput, -600)
    hooked = []
    for src, names in ((scatter, ("ScatteringCoefficients", "Scattering Coefficients")), (absorb, ("AbsorptionCoefficients", "Absorption Coefficients")),
                       (g.scalar("PhaseG"), ("PhaseG", "Phase G"))):
        for pin in names:
            if lib.connect_material_expressions(src, "", out, pin):
                hooked.append(pin)
                break
        else:
            raise RuntimeError(f"cannot wire into the water output node: {names}")
    log(f"water output wired: {hooked}")

    errors = lib.recompile_material(mat)
    assets.save_loaded_asset(mat)
    stats = lib.get_statistics(mat)
    log(f"master compiled: {stats.num_vertex_shader_instructions} vertex, {stats.num_pixel_shader_instructions} pixel "
        f"instructions, {stats.num_samplers} samplers, {stats.num_vertex_texture_samples} vertex texture samples; errors: {list(errors) if errors else 'none'}")
    if errors:
        raise RuntimeError(f"{MASTER} does not compile: {list(errors)}")
    return mat


def instance(parent, name, scalars, vectors):
    path = f"{DIR}/{name}"
    mi = asset(path, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    lib.set_material_instance_parent(mi, parent)
    for key, value in scalars.items():
        lib.set_material_instance_scalar_parameter_value(mi, key, value)
    for key, (r, g, b) in vectors.items():
        lib.set_material_instance_vector_parameter_value(mi, key, unreal.LinearColor(r, g, b, 1.0))
    lib.update_material_instance(mi)
    assets.save_loaded_asset(mi)
    return mi


def materials():
    tex = import_texture()
    parent = master(tex)
    bay = instance(parent, "MI_Water_BarkheadBay", {}, {})
    river = instance(parent, "MI_Water_InlandRiver", RIVER, RIVER_VECTORS)
    return parent, bay, river


# ---- the grids (glTF, y up, metres; Unreal makes (x, z, y) * 100 of it) -------------------------------------------------

def grid_glb(path, cells, size_m, height, uv_tiles=1.0):
    """A square grid of cells x cells quads, size_m wide, centred on the origin, height(x_cm, y_cm) in cm: a binary glTF."""
    n = cells + 1
    pos, nrm, uvs = [], [], []
    heights = {}
    for j in range(n):
        for i in range(n):
            x = (i / cells - 0.5) * size_m
            z = (j / cells - 0.5) * size_m
            # glTF (x, y, z) -> Unreal (x, z, y): Unreal's y is the glTF's -z? the importer flips; the height is what matters
            heights[(i, j)] = height(x * 100.0, z * 100.0) / 100.0
    for j in range(n):
        for i in range(n):
            x = (i / cells - 0.5) * size_m
            z = (j / cells - 0.5) * size_m
            pos += [x, heights[(i, j)], z]
            # a normal by central differences
            hx = heights[(min(i + 1, cells), j)] - heights[(max(i - 1, 0), j)]
            hz = heights[(i, min(j + 1, cells))] - heights[(i, max(j - 1, 0))]
            step = size_m / cells * (2.0 if 0 < i < cells else 1.0)
            vx, vy, vz = -hx / step, 1.0, -hz / (size_m / cells * (2.0 if 0 < j < cells else 1.0))
            ln = math.sqrt(vx * vx + vy * vy + vz * vz)
            nrm += [vx / ln, vy / ln, vz / ln]
            uvs += [i / cells * uv_tiles, j / cells * uv_tiles]
    idx = []
    for j in range(cells):
        for i in range(cells):
            a, b, c, d = j * n + i, j * n + i + 1, (j + 1) * n + i, (j + 1) * n + i + 1
            idx += [a, c, b, b, c, d]  # counter-clockwise seen from +y
    pb = struct.pack(f"<{len(pos)}f", *pos)
    nb = struct.pack(f"<{len(nrm)}f", *nrm)
    ub = struct.pack(f"<{len(uvs)}f", *uvs)
    ib = struct.pack(f"<{len(idx)}I", *idx)
    blob = pb + nb + ub + ib
    xs, ys, zs = pos[0::3], pos[1::3], pos[2::3]
    gltf = {
        "asset": {"version": "2.0"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2}, "indices": 3, "mode": 4}]}],
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pb), "target": 34962},
            {"buffer": 0, "byteOffset": len(pb), "byteLength": len(nb), "target": 34962},
            {"buffer": 0, "byteOffset": len(pb) + len(nb), "byteLength": len(ub), "target": 34962},
            {"buffer": 0, "byteOffset": len(pb) + len(nb) + len(ub), "byteLength": len(ib), "target": 34963}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(pos) // 3, "type": "VEC3", "min": [min(xs), min(ys), min(zs)], "max": [max(xs), max(ys), max(zs)]},
            {"bufferView": 1, "componentType": 5126, "count": len(nrm) // 3, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": len(uvs) // 2, "type": "VEC2"},
            {"bufferView": 3, "componentType": 5125, "count": len(idx), "type": "SCALAR"}],
    }
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    blob += b"\0" * (-len(blob) % 4)
    gltf["buffers"][0]["byteLength"] = len(blob)
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js +
                     struct.pack("<II", len(blob), 0x004E4942) + blob)


def import_mesh(name, folder, glb):
    scratch = f"{folder}/_import_{name}"
    task = unreal.AssetImportTask()
    task.filename = str(glb)
    task.destination_path = scratch
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    found = [assets.load_asset(p) for p in assets.list_assets(scratch, recursive=True)]
    meshes = [a for a in found if isinstance(a, unreal.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError(f"{name}: expected one static mesh, got {len(meshes)}")
    final = f"{folder}/{name}"
    if assets.does_asset_exist(final):
        assets.delete_asset(final)
    if not assets.rename_asset(meshes[0].get_path_name().split(".")[0], final):
        raise RuntimeError(f"{name}: cannot move the mesh to {final}")
    mesh = assets.load_asset(final)
    assets.delete_directory(scratch)
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)
    mesh.set_editor_property("nanite_settings", nanite)
    sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    sub.remove_collisions(mesh)
    return mesh


# the test beds (cm): the bay shelves from -450 to a beach at +60 (the shore at y ~ 3060), the river is a 2.5 m deep channel
def bay_bed(x, y):
    t = min(max((y - 500.0) / 2900.0, 0.0), 1.0)
    return -450.0 + 510.0 * t


def river_bed(x, y):
    t = min(max((abs(y) - 300.0) / 800.0, 0.0), 1.0)
    return -300.0 + 360.0 * (t * t * (3.0 - 2.0 * t)) + 12.0 * math.sin(x * 0.011) * math.sin(y * 0.013)


def test_materials():
    """Sand and stones for the beds: a pattern, so the clear shallows show the water's depth."""
    bed = asset(f"{DIR}/Maps/M_TestBed", unreal.Material, unreal.MaterialFactoryNew())
    lib.delete_all_material_expressions(bed)
    pos = lib.create_material_expression(bed, unreal.MaterialExpressionWorldPosition, -800, 0)
    code = lib.create_material_expression(bed, unreal.MaterialExpressionCustom, -500, 0)
    pin = unreal.CustomInput()
    pin.set_editor_property("input_name", "P")
    code.set_editor_property("inputs", [pin])
    code.set_editor_property("output_type", F3)
    code.set_editor_property("code", """
float a = sin(P.x * 0.037) * sin(P.y * 0.041) + 0.5 * sin(P.x * 0.113 + P.y * 0.071);
float s = smoothstep(0.35, 0.6, a);
float3 sand = float3(0.065, 0.055, 0.04);
float3 stone = float3(0.018, 0.017, 0.016);
float check = (fmod(floor(P.x / 100.0) + floor(P.y / 100.0), 2.0) < 1.0) ? 1.0 : 0.82;
return lerp(sand, stone, s) * check;
""")
    lib.connect_material_expressions(pos, "", code, "P")
    lib.connect_material_property(code, "", MP.MP_BASE_COLOR)
    lib.connect_material_property(lib.create_material_expression(bed, unreal.MaterialExpressionConstant, -500, 200), "", MP.MP_SPECULAR)
    rough = lib.create_material_expression(bed, unreal.MaterialExpressionConstant, -500, 300)
    rough.set_editor_property("r", 0.9)
    lib.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    lib.recompile_material(bed)
    assets.save_loaded_asset(bed)
    lamp = asset(f"{DIR}/Maps/M_TestLamp", unreal.Material, unreal.MaterialFactoryNew())
    lib.delete_all_material_expressions(lamp)
    glow = lib.create_material_expression(lamp, unreal.MaterialExpressionConstant3Vector, -400, 0)
    glow.set_editor_property("constant", unreal.LinearColor(40.0, 24.0, 8.0, 1))
    lib.connect_material_property(glow, "", MP.MP_EMISSIVE_COLOR)
    lib.recompile_material(lamp)
    assets.save_loaded_asset(lamp)
    return bed, lamp


def test_map(bay, river):
    path = f"{DIR}/Maps/WaterTest"
    assets.make_directory(f"{DIR}/Maps")
    assets.make_directory(f"{DIR}/Meshes")
    bed_mat, lamp_mat = test_materials()
    SCRATCH.mkdir(parents=True, exist_ok=True)
    again = bool(os.environ.get("WATER_REBUILD_MESHES"))
    meshes = []
    for name, folder, cells, height in (("SM_WaterGrid_100m", f"{DIR}/Meshes", 128, lambda x, y: 0.0),
                                        ("SM_WaterTestBed_Bay", f"{DIR}/Maps", 100, bay_bed),
                                        ("SM_WaterTestBed_River", f"{DIR}/Maps", 100, river_bed)):
        if assets.does_asset_exist(f"{folder}/{name}") and not again:
            meshes.append(assets.load_asset(f"{folder}/{name}"))
            continue
        grid_glb(SCRATCH / f"{name}.glb", cells, 100.0, height)
        meshes.append(import_mesh(name, folder, SCRATCH / f"{name}.glb"))
        assets.save_loaded_asset(meshes[-1])
    water, bed_a, bed_b = meshes
    level = unreal.EditorLevelLibrary
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)

    def put(mesh, x, y, z, label, material=None, scale=(1, 1, 1)):
        a = level.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, z))
        a.static_mesh_component.set_static_mesh(mesh)
        a.set_actor_label(label)
        a.set_actor_scale3d(unreal.Vector(*scale))
        if material is not None:
            a.static_mesh_component.set_material(0, material)
        return a

    BAY, RIVER_Y = 0.0, 12000.0
    put(bed_a, 0, BAY, 0, "Bed_Bay", bed_mat)
    put(water, 0, BAY, 0, "Water_Bay", bay)
    put(bed_b, 0, RIVER_Y, 0, "Bed_River", bed_mat)
    # the river is 20 m across: the grid squeezed along y keeps its cells square enough (0.78 x 0.16 m)
    put(water, 0, RIVER_Y, 0, "Water_River", river, scale=(1.0, 0.2, 1.0))
    # (the river bed mesh is the full 100 m wide: the banks beyond 11 m from the centre are dry, above the water)
    sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
    cyl = unreal.load_asset("/Engine/BasicShapes/Cylinder")
    lamps = [(800, 3350, bay_bed(0, 3350) + 20), (-1800, 3350, bay_bed(0, 3350) + 20),
             (-3000, RIVER_Y - 1250, 60), (0, RIVER_Y - 1250, 60), (3000, RIVER_Y - 1250, 60)]
    for k, (x, y, z) in enumerate(lamps):
        pole = put(cyl, x, y, z + 220, f"LampPole_{k}")
        pole.set_actor_scale3d(unreal.Vector(0.08, 0.08, 4.4))
        head = put(sphere, x, y, z + 450, f"LampHead_{k}", lamp_mat, scale=(0.3, 0.3, 0.3))
        light = level.spawn_actor_from_class(unreal.PointLight, unreal.Vector(x, y, z + 440))
        light.set_actor_label(f"LampLight_{k}")
        comp = light.point_light_component
        comp.set_editor_property("intensity", 2500.0)
        comp.set_editor_property("light_color", unreal.Color(255, 190, 120, 255))
        comp.set_editor_property("attenuation_radius", 4000.0)
        comp.set_editor_property("source_radius", 12.0)
    # the rig brings its own sun, moon, sky and exposure, and it is what starts the picture runner (MALightingShots)
    rig = level.spawn_actor_from_class(unreal.MALightingRig, unreal.Vector())
    rig.set_actor_label("Lighting")
    saved = unreal.EditorLoadingAndSavingUtils.save_map(unreal.EditorLevelLibrary.get_editor_world(), path)
    log(f"test map {path} saved={saved} on disk={assets.does_asset_exist(path)}")


def main():
    only_map = os.environ.get("WATER_ONLY_MAP")
    if only_map:
        bay = unreal.load_asset(f"{DIR}/MI_Water_BarkheadBay")
        river = unreal.load_asset(f"{DIR}/MI_Water_InlandRiver")
    else:
        _, bay, river = materials()
    if os.environ.get("WATER_ONLY_MATERIAL"):
        return
    if only_map or os.environ.get("WATER_TEST_MAP"):
        test_map(bay, river)
    log("done")


main()
