"""P156 (CHAR-02 / S109): the parametric anisotropic hair shader  M_MAHair_Parametric  (+ MI_MAHair_Parametric) for the P155 pilot hair.

Two runtimes, one file:
  python tools/hair/build_hair_material.py tex
      plain Python (numpy + PIL, no engine): the tiling strand-detail textures into library/gated/S109/_work/tex/
        T_MAHair_Strands   linear RGBA  R strand height  G strand cut mask (thin gaps, ragged ends)  B per-strand brightness  A tangent wiggle
        T_MAHair_StrandN   normal map of the same strands (across x along, tileable)
  python tools/unreal/live.py run tools/hair/build_hair_material.py      (the open editor; reads and writes /Game/Authored/Characters/Hair)
      imports the textures, builds M_MAHair_Parametric, MI_MAHair_Parametric, imports the pilot FBX (SKM_Hair_*), writes the
      shader's instruction counts to library/gated/S109/_work/hair_material_stats.json

The colour roll is not touched: Dice.cpp sets the scalars hairMelanin, hairRedness and WhiteAmount on the hair material by those names
(UMASurvivorPresetData::HairTones). They keep their names and ranges here (MF_Hair_Color / MF_Hair_SaltAndPeper of the MetaHuman set).
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] if "__file__" in globals() else Path(".")
TEXDIR = ROOT / "library/gated/S109/_work/tex"


# ================================================================================================================== textures
def make_textures():
    import numpy as np
    from PIL import Image

    rng = np.random.default_rng(156)
    W, H = 256, 512   # across x along the strand (the shader stretches V along the lock)

    def smooth_noise_1d(n, cells, rng):
        v = rng.random(cells)
        x = np.arange(n) / n * cells
        i = x.astype(int) % cells
        f = x - np.floor(x)
        f = f * f * (3 - 2 * f)
        return v[i] * (1 - f) + v[(i + 1) % cells] * f

    height = np.zeros((H, W), np.float32)
    cutmask = np.ones((H, W), np.float32)
    bright = np.zeros((H, W), np.float32)
    wiggle = np.zeros((H, W), np.float32)

    # strands: a cylinder profile across, ~48 per tile, the width and brightness random, a gentle sway along
    n_strands = 56
    xs = np.arange(W)[None, :] / W
    ys = np.arange(H)
    for s in range(n_strands):
        cx = (s + rng.random() * 0.8) / n_strands
        width = (0.55 + rng.random() * 0.9) / n_strands
        sway = (smooth_noise_1d(H, 6, rng) - 0.5) * 1.1 / n_strands   # periodic along V so the tile closes
        d = (xs - cx - sway[:, None] + 0.5) % 1.0 - 0.5
        prof = np.clip(1 - (d / width) ** 2, 0, 1) ** 0.6
        height = np.maximum(height, prof * (0.75 + 0.25 * rng.random()))
        b = 0.7 + 0.3 * rng.random()
        bright = np.maximum(bright, np.where(prof > 0.02, b, 0.0))
        # ragged: a strand may be missing for a stretch (the lock thins at the edge)
        gap = smooth_noise_1d(H, 5, rng)
        thin = (gap > 0.78 + 0.18 * rng.random()).astype(np.float32)
        cutmask = np.minimum(cutmask, 1.0 - thin[:, None] * (prof > 0.05))
        wig = (smooth_noise_1d(H, 7, rng) - 0.5) * 2.0
        wiggle = np.where(prof > 0.05, wig[:, None], wiggle)
    # the gaps between strands are dark in height and cut a little in the mask (not a hole: 0.35 floor)
    gapmask = 0.35 + 0.65 * np.clip(height * 3.0, 0, 1)
    cutmask = np.minimum(cutmask, 1.0) * gapmask
    bright = np.where(height > 0.02, bright, 0.55)

    def to8(a):
        return (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)

    rgba = np.stack([to8(height), to8(cutmask), to8(bright), to8(wiggle * 0.5 + 0.5)], axis=-1)
    TEXDIR.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, "RGBA").save(TEXDIR / "T_MAHair_Strands.png")

    # normal from the height across the strand (x); a little along (y)
    hx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 0.5 * W / 24.0
    hy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 0.5 * H / 24.0
    nx, ny, nz = -hx, -hy, np.ones_like(hx)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.stack([to8(nx / ln * 0.5 + 0.5), to8(ny / ln * 0.5 + 0.5), to8(nz / ln * 0.5 + 0.5), np.full((H, W), 255, np.uint8)], axis=-1)
    Image.fromarray(nrm, "RGBA").save(TEXDIR / "T_MAHair_StrandN.png")
    print("textures ->", TEXDIR)


# ================================================================================================================== Unreal
try:
    import unreal
except ImportError:
    unreal = None

DIR = "/Game/Authored/Characters/Hair"
MHM = "/Game/Characters/Hero/MetaHumans/Common/Materials"
MASTER = f"{DIR}/M_MAHair_Parametric"
INSTANCE = f"{DIR}/MI_MAHair_Parametric"
STATS = ROOT / "library/gated/S109/_work/hair_material_stats.json"
PILOT = ROOT / "assets/hair/wave2/pilot"
LOG_LINES = []


def log(msg):
    LOG_LINES.append(str(msg))
    if unreal:
        unreal.log(f"HAIRMAT {msg}")


# The vertex colour of the pilot FBX is linear in the file (tools/hair/build_hair.py); UE reads FBX bytes and its VertexColor node
# may hand them back sRGB-decoded or not. DecodeVC (0 or 1) undoes an sRGB decode/encode mismatch; the debug views decide (DebugView).
DECODE = """
float4 C = float4(VCr, VCg, VCb, VCa);
float3 Lin = lerp(C.rgb / 12.92, pow((C.rgb + 0.055) / 1.055, 2.4), step(0.04045, C.rgb));
C.rgb = lerp(C.rgb, Lin, DecodeVC);
float Lock = step(0.02, C.a);
"""

CODE_STRAND_UV = DECODE + """
float2 p = UV - float2(0.25, 0.5);
float Ang = atan2(p.x, p.y) / 6.2831853;           // the shell's polar disc: round the crown (integer tile counts: no seam)
float Rad = saturate(length(p) / 0.25);
float2 Shell = float2(Ang * ShellAcross, Rad * ShellAlong);
float2 Lk = float2(UV.x * LockAcross, UV.y * LockAlong);
return lerp(Shell, Lk, Lock);
"""

CODE_MASK = DECODE + """
float Id = C.a;
float Rnd = frac(sin(Id * 437.58) * 43758.5453);
float Thr = saturate((SB - 0.55) / 0.45);          // a random number per strand (the texture's brightness), 0..1
// 1. length: a smooth level cut on the fall height (G), only on the locks; the scalp shell stays. The last TipFeather of the way
//    down is eaten strand by strand (each strand has its own threshold), so the trim is feathered, not a clean line.
float Cut = HairLength * (1.0 + TipFeather) - ZombieRagged * 0.28 * Rnd;
float Len = 1.0 - smoothstep(Cut - TipFeather, Cut, C.g);
float ByStrand = saturate((Len - Thr * 0.9) * 5.0);
float A = lerp(1.0, lerp(Len, ByStrand, StrandCut), Lock);
// 2. the lock's own tip and side edges: strands end one by one (alpha-dithered lock edges)
float Cross = abs(frac((UV.x - 0.5) * 8.0) * 2.0 - 1.0);
float Edge = max(smoothstep(TipStart, 1.0, C.r), smoothstep(0.55, 1.0, Cross) * 0.85);
float Survive = saturate(((1.0 - Edge) - Thr * 0.85) * 6.0);
A *= lerp(1.0, Survive, Lock * EdgeStrand);
// 3. the hairline: the shell's border fades (B 1 -> 0) strand by strand
float Hair = saturate((C.b - Thr * 0.85) * HairlineSharp);
A *= lerp(Hair, 1.0, Lock);
// 4. zombie: patchy ragged cut-outs and moth-eaten locks
float Patch = frac(sin(dot(floor(float2(UV.x * 37.0, UV.y * 29.0)), float2(12.9898, 78.233))) * 43758.5453);
A *= lerp(1.0, step(ZombieRagged * 0.55, Patch), saturate(ZombieRagged * 4.0));
// 5. the dither: interleaved gradient noise shifted by the frame (TAA / DLSS average it out); opaque pixels stay opaque
float2 Sp = Parameters.SvPosition.xy;
float N = frac(52.9829189 * frac(dot(Sp + ResolvedView.StateFrameIndexMod8 * 5.588238, float2(0.06711056, 0.00583715))));
return A > N ? 1.0 : 0.0;
"""

CODE_TANGENT = DECODE + """
float2 p = UV - float2(0.25, 0.5);
float Ang = atan2(p.x, p.y);
float3 Rad = float3(sin(Ang), cos(Ang), 0.0);      // the strand runs out from the crown on the shell ...
float3 Dir = lerp(Rad, float3(0.0, 1.0, 0.0), Lock); // ... and along V (root to tip) on a lock
float3 Perp = lerp(float3(cos(Ang), -sin(Ang), 0.0), float3(1.0, 0.0, 0.0), Lock);
return normalize(Dir + Perp * ((SW - 0.5) * 2.0 * Scraggle));
"""

CODE_NORMAL = DECODE + """
float2 p = UV - float2(0.25, 0.5);
float Ang = atan2(p.x, p.y);
float2 n = N.xy * Strength;
float2 Rot = float2(cos(Ang), -sin(Ang)) * n.x + float2(sin(Ang), cos(Ang)) * n.y;
float2 Nxy = lerp(Rot, n, Lock);
return float3(Nxy, sqrt(max(0.0, 1.0 - dot(Nxy, Nxy))));
"""

CODE_COLOUR = DECODE + """
float Root = lerp(RootDarken, 1.0, smoothstep(0.0, RootAOLen, C.r));
float K = lerp(ShellDarken, Root, Lock);
float B = lerp(1.0, SB * 1.15, StrandTint);
return HairCol * K * B;
"""

CODE_AO = DECODE + """
float Root = lerp(RootAO, 1.0, smoothstep(0.0, RootAOLen * 1.3, C.r));
return lerp(ShellAO, Root, Lock);
"""

CODE_WPO = DECODE + """
float W = Lock * C.r * C.r * (0.35 + 0.65 * C.a);   // the tips, the outer (higher id) wisps most
float Ph = C.a * 13.37 + dot(ObjPos.xy, float2(0.013, 0.017));
float3 M = float3(sin(Time * 1.7 + Ph), cos(Time * 1.3 + Ph * 1.3), 0.35 * sin(Time * 2.3 + Ph * 0.7));
return M * (WindCm * WindStrength * W);
"""

CODE_DEBUG = DECODE + """
float V = DebugView < 1.5 ? C.r : (DebugView < 2.5 ? C.g : (DebugView < 3.5 ? C.b : C.a));
// G as bands: a fall height of 0.1 steps, so a cut line can be read off a picture
float3 Band = DebugView > 4.5 ? float3(frac(C.g * 10.0), floor(C.g * 10.0) / 10.0, Lock) : float3(V, V, V);
return DebugView > 0.5 ? Band : float3(0.0, 0.0, 0.0);
"""


def _unreal_helpers():
    assets = unreal.EditorAssetLibrary
    lib = unreal.MaterialEditingLibrary
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    return assets, lib, tools


class Graph:
    def __init__(self, mat, lib):
        self.mat, self.lib, self.y = mat, lib, 0

    def node(self, cls, x=-900, y=None, **props):
        if y is None:
            y = self.y
            self.y += 140
        n = self.lib.create_material_expression(self.mat, cls, x, y)
        for key, value in props.items():
            n.set_editor_property(key, value)
        return n

    def scalar(self, name, default, x=-1500, group=""):
        return self.node(unreal.MaterialExpressionScalarParameter, x, parameter_name=name, default_value=default, group=group)

    def wire(self, src, dst, pin, out="", soft=False):
        ok = self.lib.connect_material_expressions(src, out, dst, pin)
        if not ok:
            msg = f"{self.mat.get_name()}: cannot wire {src.get_class().get_name()}.{out} to {dst.get_class().get_name()}.{pin}"
            if soft:
                log("SOFT " + msg)
                return False
            raise RuntimeError(msg)
        return True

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
    assets, _lib, tools = _unreal_helpers()
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    folder, name = path.rsplit("/", 1)
    made = tools.create_asset(name, folder, cls, factory)
    if not made:
        raise RuntimeError(f"cannot make {path}")
    return made


def import_texture(png, name, normal=False):
    assets, _lib, tools = _unreal_helpers()
    assets.make_directory(f"{DIR}/Textures")
    task = unreal.AssetImportTask()
    task.filename = str(png)
    task.destination_path = f"{DIR}/Textures"
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    tex = assets.load_asset(f"{DIR}/Textures/{name}")
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if normal else unreal.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    tex.set_editor_property("filter", unreal.TextureFilter.TF_TRILINEAR)
    if normal:
        tex.set_editor_property("flip_green_channel", False)
    assets.save_loaded_asset(tex)
    return tex


# MF_Hair_Color wires (all 8 inputs) but its output is a MetaHuman-internal value (renders near white here); the direct
# formula below gives the same hairMelanin/hairRedness/hairDye/WhiteAmount interface and reads as hair colour.
USE_MF_COLOUR = False


def colour_chain(g, lib, seed_node):
    """The MetaHuman colour roll: hairMelanin / hairRedness / hairDye / the variations / HairRoughness feed MF_Hair_Color as in M_hair_v4
    (same names, same defaults), WhiteAmount feeds MF_Hair_SaltAndPeper. Returns (colour node, output pin). The pin names of the
    functions are tried one by one (the probe could not read them); what did not wire is logged and the direct formula takes over."""
    mel = g.scalar("hairMelanin", 0.28190499544143677, group="Colour (Dice.cpp)")
    red = g.scalar("hairRedness", 0.25, group="Colour (Dice.cpp)")
    white = g.scalar("WhiteAmount", 0.0, group="Colour (Dice.cpp)")
    dye = g.node(unreal.MaterialExpressionVectorParameter, -1500, parameter_name="hairDye", group="Colour (Dice.cpp)",
                 default_value=unreal.LinearColor(1, 1, 1, 1))
    mvr = g.scalar("MelaninVariationRough", 0.15, group="Colour variation")
    mvf = g.scalar("MelaninVariationFine", 0.5, group="Colour variation")
    rvar = g.scalar("RedVariation", 0.0, group="Colour variation")
    hrough = g.scalar("HairRoughness", 0.10476099699735641, group="Colour variation")
    # direct formula (always built: the fallback, and a reference to compare the MetaHuman function against)
    direct = g.custom(-1000, """
float m = saturate(Mel);
float3 Blond = float3(0.62, 0.44, 0.22);
float3 Dark = float3(0.022, 0.015, 0.011);
float3 Base = lerp(Blond, Dark, pow(m, 0.38));
float3 Red = Base * float3(1.55, 0.62, 0.38);
float3 C = lerp(Base, Red, saturate(Rd) * (1.0 - 0.55 * m));
return C * Dye.rgb;
""", [("Mel", mel, ""), ("Rd", red, ""), ("Dye", dye, "")], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    chosen, pin = direct, ""
    try:
        fn = unreal.load_asset(f"{MHM}/MF_Hair_Color")
        call = g.node(unreal.MaterialExpressionMaterialFunctionCall, -1000)
        call.set_editor_property("material_function", fn)
        # trial wiring: every candidate name for each input; the first that connects wins
        wired = {}
        cands = [("hairMelanin", mel), ("Melanin", mel), ("hairRedness", red), ("Redness", red), ("DyeColor", dye), ("HairDyeColor", dye),
                 ("hairDye", dye), ("MelaninVariationRough", mvr), ("MelaninVariationFine", mvf), ("RedVariation", rvar),
                 ("HairRoughness", hrough), ("Seed", seed_node)]
        for name, src in cands:
            if name not in wired and lib.connect_material_expressions(src, "", call, name):
                wired[name] = True
        log(f"MF_Hair_Color inputs wired: {sorted(wired)}")
        if len(wired) >= 4 and USE_MF_COLOUR:
            chosen, pin = call, ""
            # the white / salt-and-pepper blend
            try:
                sp = g.node(unreal.MaterialExpressionMaterialFunctionCall, -1000)
                sp.set_editor_property("material_function", unreal.load_asset(f"{MHM}/MF_Hair_SaltAndPeper"))
                spw = {}
                for name, src in (("WhiteAmount", white), ("Amount", white), ("hairMelanin", mel), ("Melanin", mel), ("Seed", seed_node), ("Signal", seed_node)):
                    if name not in spw and lib.connect_material_expressions(src, "", sp, name):
                        spw[name] = True
                log(f"MF_Hair_SaltAndPeper inputs wired: {sorted(spw)}")
                chosen_sp = sp
            except Exception as err:
                log(f"SaltAndPeper skipped: {err}")
                chosen_sp = None
            return chosen, pin, white, direct, chosen_sp
        log("MF_Hair_Color: too few inputs wired, using the direct formula")
    except Exception as err:
        log(f"MF_Hair_Color call failed ({err}): using the direct formula")
    return chosen, pin, white, direct, None


def build_master(tex_strand, tex_normal):
    assets, lib, _tools = _unreal_helpers()
    MP = unreal.MaterialProperty
    F1, F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    F2 = unreal.CustomMaterialOutputType.CMOT_FLOAT2
    mat = asset(MASTER, unreal.Material, unreal.MaterialFactoryNew())
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_HAIR)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("opacity_mask_clip_value", 0.5)
    mat.set_editor_property("dithered_lod_transition", False)
    lib.set_base_material_usage(mat, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH, True)
    try:
        lib.set_base_material_usage(mat, unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS, True)
    except Exception:
        pass
    g = Graph(mat, lib)

    vc = g.node(unreal.MaterialExpressionVertexColor, -2000, 0)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate, -2000, 140, coordinate_index=0)
    tme = g.node(unreal.MaterialExpressionTime, -2000, 280)
    obj = g.node(unreal.MaterialExpressionObjectPositionWS, -2000, 420)
    decode = g.scalar("DecodeVC", 0.0, -1700, "Debug")
    dbg = g.scalar("DebugView", 0.0, -1700, "Debug")
    vcin = [("VCr", vc, "R"), ("VCg", vc, "G"), ("VCb", vc, "B"), ("VCa", vc, "A"), ("DecodeVC", decode, "")]

    # --- strand texture coordinates and the two textures
    suv = g.custom(-1400, CODE_STRAND_UV, vcin + [("UV", uv, ""), ("ShellAcross", g.scalar("ShellAcross", 12.0, -1700, "Strands"), ""),
                                                  ("ShellAlong", g.scalar("ShellAlong", 3.0, -1700, "Strands"), ""),
                                                  ("LockAcross", g.scalar("LockAcross", 6.0, -1700, "Strands"), ""),
                                                  ("LockAlong", g.scalar("LockAlong", 2.0, -1700, "Strands"), "")], F2)
    ts = g.node(unreal.MaterialExpressionTextureSampleParameter2D, -1100, parameter_name="StrandTex", texture=tex_strand,
                sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    g.wire(suv, ts, "UVs")
    tn = g.node(unreal.MaterialExpressionTextureSampleParameter2D, -1100, parameter_name="StrandNormalTex", texture=tex_normal,
                sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    g.wire(suv, tn, "UVs")
    sin = [("SR", ts, "R"), ("SG", ts, "G"), ("SB", ts, "B"), ("SW", ts, "A")]

    # --- colour
    seed = g.node(unreal.MaterialExpressionConstant, -1400, r=0.5)
    chosen, pin, white, direct, sp = colour_chain(g, lib, seed)
    # WhiteAmount: grey/white strands mixed in (the MetaHuman salt-and-pepper function's output is a 0..1 pattern in M_hair_v4)
    greyed = g.custom(-700, """
float W = saturate(WhiteAmount);
float3 Grey = float3(0.62, 0.60, 0.57) * lerp(0.7, 1.15, SB);
float Mix = W * lerp(0.35, 1.0, W) * step(1.0 - W * 1.15, 0.2 + 0.8 * SB);   // more strands go grey as W grows
return lerp(Base, Grey, Mix);
""", [("Base", chosen, pin), ("WhiteAmount", white, ""), ("SB", ts, "B")], F3)
    # if SaltAndPeper wired, the pattern is exposed for inspection only (not used: its output meaning is not documented)
    col = g.custom(-500, CODE_COLOUR, vcin + [("HairCol", greyed, ""), ("SB", ts, "B"),
                                              ("RootDarken", g.scalar("RootDarken", 0.62, -1700, "Look"), ""),
                                              ("RootAOLen", g.scalar("RootAOLen", 0.35, -1700, "Look"), ""),
                                              ("ShellDarken", g.scalar("ShellDarken", 0.82, -1700, "Look"), ""),
                                              ("StrandTint", g.scalar("StrandTint", 0.8, -1700, "Look"), "")], F3)
    lib.connect_material_property(col, "", MP.MP_BASE_COLOR)

    # --- debug (emissive on, base colour is still lit but dark when DebugView > 0)
    dbgn = g.custom(-500, CODE_DEBUG, vcin + [("DebugView", dbg, "")], F3)
    lib.connect_material_property(dbgn, "", MP.MP_EMISSIVE_COLOR)

    # --- shading inputs
    rough = g.custom(-500, "return saturate(Rough * lerp(0.75, 1.25, SB));", [("Rough", g.scalar("Roughness", 0.5, -1700, "Look"), ""), ("SB", ts, "B")], F1)
    lib.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    lib.connect_material_property(g.scalar("Scatter", 0.35, -1700, "Look"), "", MP.MP_METALLIC)   # the Hair model's Scatter input
    lib.connect_material_property(g.scalar("Specular", 0.28, -1700, "Look"), "", MP.MP_SPECULAR)
    tan = g.custom(-500, CODE_TANGENT, vcin + [("UV", uv, ""), ("SW", ts, "A"), ("Scraggle", g.scalar("Scraggle", 0.25, -1700, "Strands"), "")], F3)
    try:
        lib.connect_material_property(tan, "", MP.MP_TANGENT)
    except Exception as err:
        log(f"MP_TANGENT not connected: {err}")
    nrm = g.custom(-500, CODE_NORMAL, vcin + [("UV", uv, ""), ("N", tn, ""), ("Strength", g.scalar("StrandNormalStrength", 0.55, -1700, "Strands"), "")], F3)
    lib.connect_material_property(nrm, "", MP.MP_NORMAL)
    ao = g.custom(-500, CODE_AO, vcin + [("RootAO", g.scalar("RootAO", 0.45, -1700, "Look"), ""),
                                         ("ShellAO", g.scalar("ShellAO", 0.8, -1700, "Look"), ""),
                                         ("RootAOLen", g.scalar("RootAOLen", 0.35, -1700, "Look"), "")], F1)
    lib.connect_material_property(ao, "", MP.MP_AMBIENT_OCCLUSION)

    # --- opacity: length trim, strand edges, hairline, zombie rag, dither
    mask = g.custom(-500, CODE_MASK, vcin + sin[:3] + [("UV", uv, ""),
                    ("HairLength", g.scalar("HairLength", 1.0, -1700, "Length"), ""),
                    ("TipFeather", g.scalar("TipFeather", 0.11, -1700, "Length"), ""),
                    ("StrandCut", g.scalar("StrandCut", 0.7, -1700, "Length"), ""),
                    ("TipStart", g.scalar("TipStart", 0.72, -1700, "Strands"), ""),
                    ("EdgeStrand", g.scalar("EdgeStrand", 1.0, -1700, "Strands"), ""),
                    ("HairlineSharp", g.scalar("HairlineSharp", 4.0, -1700, "Strands"), ""),
                    ("ZombieRagged", g.scalar("ZombieRagged", 0.0, -1700, "Zombie"), "")], F1)
    lib.connect_material_property(mask, "", MP.MP_OPACITY_MASK)

    # --- wind on the outer wisps' tips
    wpo = g.custom(-500, CODE_WPO, vcin + [("Time", tme, ""), ("ObjPos", obj, ""),
                                           ("WindStrength", g.scalar("WindStrength", 1.0, -1700, "Wind"), ""),
                                           ("WindCm", g.scalar("WindCm", 0.9, -1700, "Wind"), "")], F3)
    lib.connect_material_property(wpo, "", MP.MP_WORLD_POSITION_OFFSET)

    lib.recompile_material(mat)
    assets.save_loaded_asset(mat)
    stats = {}
    try:
        st = lib.get_statistics(mat)
        stats = dict(vertex=st.num_vertex_shader_instructions, pixel=st.num_pixel_shader_instructions, samplers=st.num_samplers,
                     vertex_texture_samples=st.num_vertex_texture_samples, virtual_texture_samples=st.num_virtual_texture_samples)
        log(f"master {MASTER}: {stats}")
    except Exception as err:
        log(f"statistics unavailable: {err}")
    return mat, stats


def build_instance(master, tex_strand, tex_normal):
    assets, lib, _tools = _unreal_helpers()
    mi = asset(INSTANCE, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    lib.set_material_instance_parent(mi, master)
    lib.set_material_instance_scalar_parameter_value(mi, "hairMelanin", 0.55)
    lib.set_material_instance_scalar_parameter_value(mi, "hairRedness", 0.22)
    lib.set_material_instance_scalar_parameter_value(mi, "WhiteAmount", 0.0)
    lib.update_material_instance(mi)
    assets.save_loaded_asset(mi)
    return mi


def import_pilot_meshes(mi):
    assets, lib, tools = _unreal_helpers()
    out = {}
    for sex, style in (("F", "bob_sweep_F"), ("M", "quiff_short_M")):
        dest = f"{DIR}/Pilot"
        assets.make_directory(dest)
        name = f"SKM_Hair_{style}"
        lod0 = PILOT / sex / f"{name}_LOD0.fbx"
        ui = unreal.FbxImportUI()
        ui.set_editor_property("import_mesh", True)
        ui.set_editor_property("import_as_skeletal", True)
        ui.set_editor_property("import_materials", False)
        ui.set_editor_property("import_textures", False)
        ui.set_editor_property("import_animations", False)
        ui.set_editor_property("create_physics_asset", False)
        ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
        try:
            ui.skeletal_mesh_import_data.set_editor_property("import_morph_targets", False)
            ui.skeletal_mesh_import_data.set_editor_property("import_meshes_in_bone_hierarchy", False)
        except Exception as err:
            log(f"import data options: {err}")
        task = unreal.AssetImportTask()
        task.filename = str(lod0)
        task.destination_path = dest
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        task.options = ui
        tools.import_asset_tasks([task])
        sk = assets.load_asset(f"{dest}/{name}")
        if not sk:
            log(f"IMPORT FAILED {lod0}")
            continue
        for i in (1, 2, 3):
            try:
                unreal.EditorSkeletalMeshLibrary.import_lod(sk, i, str(PILOT / sex / f"{name}_LOD{i}.fbx"))
            except Exception as err:
                log(f"LOD{i} of {name}: {err}")
        try:
            mats = sk.get_editor_property("materials")
            for m in mats:
                m.set_editor_property("material_interface", mi)
            sk.set_editor_property("materials", mats)
        except Exception as err:
            log(f"default material of {name}: {err}")
        assets.save_loaded_asset(sk)
        try:
            log(f"{name}: lods={sk.get_num_lods() if hasattr(sk, 'get_num_lods') else '?'} bounds={sk.get_bounds()}")
        except Exception:
            pass
        out[sex] = sk
    return out


def build_all():
    assets, lib, _tools = _unreal_helpers()
    for d in (DIR, f"{DIR}/Textures"):
        assets.make_directory(d)
    if not (TEXDIR / 'T_MAHair_Strands.png').exists():
        make_textures()      # needs numpy + PIL: run `python tools/hair/build_hair_material.py tex` first (the editor's Python has no numpy)
    t1 = import_texture(TEXDIR / "T_MAHair_Strands.png", "T_MAHair_Strands")
    t2 = import_texture(TEXDIR / "T_MAHair_StrandN.png", "T_MAHair_StrandN", normal=True)
    master, stats = build_master(t1, t2)
    mi = build_instance(master, t1, t2)
    meshes = import_pilot_meshes(mi)
    assets.save_directory(DIR, only_if_is_dirty=False, recursive=True)    # the skeletons the imports made, too
    STATS.parent.mkdir(parents=True, exist_ok=True)
    STATS.write_text(json.dumps(dict(stats=stats, log=LOG_LINES), indent=1), encoding="utf-8")
    return master, mi, meshes


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "tex":
        make_textures()
    elif unreal is not None:
        build_all()
        if "LIVE" not in globals():
            unreal.SystemLibrary.quit_editor()
