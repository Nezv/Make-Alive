"""Wave 2 / S109 / P156: Parametric anisotropic hair shader M_MAHair_Parametric + per-style continuous length trim
and Unreal roster importer across all 26 survivor hairstyles (15 Female, 11 Male).

Two runtimes, one file:
  1. System Python (numpy + PIL, no engine):
       python tools/P155_Hair_WaveThree/hair/build_hair_material.py tex
     Writes tiling strand detail & normal textures into assets/hair/textures/ (tracked in git)
     and builds the per-style roster manifest assets/hair/hair_roster.json (calibrated FallFull per style).

  2. Unreal Editor (via tools/unreal/live.py or commandlet):
       python tools/unreal/live.py run tools/P155_Hair_WaveThree/hair/build_hair_material.py [ONLY=F|M] [SKIP_MESHES=0|1]
     Imports T_MAHair_Strands & T_MAHair_StrandN, builds /Game/Authored/Characters/Hair/M_MAHair_Parametric,
     MI_MAHair_Parametric, MI_MAHair_Zombie, per-style MI_MAHair_<style>_<F|M> (with calibrated FallFull),
     and imports all 26 SKM_Hair_<style>_<F|M> SkeletalMeshes (LOD0..3) into /Game/Authored/Characters/Hair/Roster/{F,M}/.

Material controls kept 100% consistent with Dice.cpp (UMASurvivorPresetData::HairTones) and P156/P156b:
  Colour (Dice.cpp):  hairMelanin (0..1), hairRedness (0..1), WhiteAmount (0..1), hairDye (RGB)
  Length & trim:      HairLength (0..1, continuous), FallFull (per-style fall span), CrownTrim (0..1, crown/updo locks),
                      TipFeather, StrandCut, RootFeather, ShellDensity
  Strands & look:     Roughness, Scatter, Specular, Backlit, FlipStrandAxis, Scraggle, StrandNormalStrength,
                      RootDarken, RootAOLen, ShellDarken, StrandTint, RootAO, ShellAO, HairlineSharp, EdgeStrand, TipStart
  Zombie & wind:      ZombieRagged (0..1), WindStrength, WindCm
  Debug:              UnpackVC (1 = undo UE sRGB decode on FBX Col.RGB), DebugView (0..5)
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] if "__file__" in globals() else Path(".")
TEXDIR = ROOT / "assets/hair/textures"
ROSTER_JSON = ROOT / "assets/hair/hair_roster.json"
STATS = ROOT / "work/gated/S109/_work/hair_material_stats.json"

# Official 10-slot survivor roll order per sex (matches build_gallery.py), followed by extra sculpt variants.
ROSTER_F_10 = ["spirals", "loose", "side_pony", "round_bob", "wolf", "straight", "short", "braids", "twin_tails", "buzz"]
SCULPT_F_EXTRA = ["bob", "blunt", "crop", "pixie", "wave"]
ROSTER_M_10 = ["quiff", "ember", "side_sweep", "curtains", "razor_shag", "mullet", "topknot", "half_tail", "tide", "locs"]
SCULPT_M_EXTRA = ["buzz"]

# Calibrated sRGB-decoded Col.G max values from verify_fbx.py (LOD0); unpacked via Linear->sRGB to recover authored 0..1 fall.
VERIFY_COL_G_MAX = {
    ("F", "braids"): 0.451,
    ("F", "buzz"): 0.082,
    ("F", "loose"): 0.434,
    ("F", "round_bob"): 0.130,
    ("F", "short"): 0.087,
    ("F", "side_pony"): 0.381,
    ("F", "spirals"): 0.144,
    ("F", "straight"): 0.644,
    ("F", "twin_tails"): 0.571,
    ("F", "wolf"): 0.120,
    ("F", "blunt"): 0.159,
    ("F", "bob"): 0.216,
    ("F", "crop"): 0.130,
    ("F", "pixie"): 0.093,
    ("F", "wave"): 0.337,
    ("M", "curtains"): 0.102,
    ("M", "ember"): 0.102,
    ("M", "half_tail"): 0.328,
    ("M", "locs"): 0.309,
    ("M", "mullet"): 0.283,
    ("M", "quiff"): 0.102,
    ("M", "razor_shag"): 0.198,
    ("M", "side_sweep"): 0.102,
    ("M", "tide"): 0.474,
    ("M", "topknot"): 0.102,
    ("M", "buzz"): 0.109,
}

# Styles with prominent crown/upward locks (spikes, topknot, high spirals/buns) use higher CrownTrim so HairLength trims tips smoothly.
CROWN_TRIM_BY_STYLE = {
    "topknot": 1.0,
    "ember": 1.0,
    "quiff": 0.95,
    "side_sweep": 0.92,
    "curtains": 0.92,
    "spirals": 0.95,
    "twin_tails": 0.90,
    "pixie": 0.95,
    "crop": 0.92,
    "short": 0.92,
}


def linear_to_srgb_val(v):
    v = max(0.0, min(1.0, float(v)))
    return 12.92 * v if v <= 0.0031308 else 1.055 * (v ** (1.0 / 2.4)) - 0.055


def build_roster_manifest():
    """Write assets/hair/hair_roster.json with canonical FBX source paths and calibrated FallFull / CrownTrim per style."""
    merged_verify = {}
    for rel in ("work/gated/S109/reference/verify.json", "work/gated/S109/sculpt/verify.json"):
        vf = ROOT / rel
        if vf.is_file():
            try:
                merged_verify.update(json.loads(vf.read_text(encoding="utf-8")))
            except Exception:
                pass

    entries = []
    for sex, primary, extra in (("F", ROSTER_F_10, SCULPT_F_EXTRA), ("M", ROSTER_M_10, SCULPT_M_EXTRA)):
        for idx, style in enumerate(primary + extra):
            in_roll = idx < len(primary)
            is_buzz = style == "buzz"
            group = "sculpt" if (is_buzz or style in extra) else "reference"
            rel_dir = f"assets/hair/{group}/{sex}"
            stem = f"SKM_Hair_{style}_{sex}"
            vkey = f"{sex}/{stem}_LOD0.fbx"
            raw_g = merged_verify.get(vkey, {}).get("col_max", [0, VERIFY_COL_G_MAX.get((sex, style), 0.25)])[1]
            unpacked_g = round(max(0.12, linear_to_srgb_val(raw_g)), 4)
            crown_trim = CROWN_TRIM_BY_STYLE.get(style, 0.82)
            lods = [f"{rel_dir}/{stem}_LOD{i}.fbx" for i in range(4)]
            entries.append({
                "sex": sex,
                "style": style,
                "asset_name": stem,
                "material_instance": f"MI_MAHair_{style}_{sex}",
                "group": group,
                "roll_slot": idx if in_roll else -1,
                "is_buzz": is_buzz,
                "fall_full": unpacked_g,
                "crown_trim": crown_trim,
                "lods": lods,
            })
    manifest = {
        "master_material": "/Game/Authored/Characters/Hair/M_MAHair_Parametric",
        "default_instance": "/Game/Authored/Characters/Hair/MI_MAHair_Parametric",
        "zombie_instance": "/Game/Authored/Characters/Hair/MI_MAHair_Zombie",
        "roster_root": "/Game/Authored/Characters/Hair/Roster",
        "dice_roll_female": [f"SKM_Hair_{s}_F" for s in ROSTER_F_10],
        "dice_roll_male": [f"SKM_Hair_{s}_M" for s in ROSTER_M_10],
        "styles": entries,
    }
    ROSTER_JSON.parent.mkdir(parents=True, exist_ok=True)
    ROSTER_JSON.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def make_textures():
    """Generate tiling strand detail RGBA and strand normal textures into assets/hair/textures/."""
    import numpy as np
    from PIL import Image

    rng = np.random.default_rng(156)
    W, H = 256, 512

    def smooth_noise_1d(n, cells, r):
        v = r.random(cells)
        x = np.arange(n) / n * cells
        i = x.astype(int) % cells
        f = x - np.floor(x)
        f = f * f * (3 - 2 * f)
        return v[i] * (1 - f) + v[(i + 1) % cells] * f

    height = np.zeros((H, W), np.float32)
    cutmask = np.ones((H, W), np.float32)
    bright = np.zeros((H, W), np.float32)
    wiggle = np.zeros((H, W), np.float32)

    n_strands = 64
    xs = np.arange(W)[None, :] / W
    for s in range(n_strands):
        cx = (s + rng.random() * 0.8) / n_strands
        width = (0.52 + rng.random() * 0.85) / n_strands
        sway = (smooth_noise_1d(H, 6, rng) - 0.5) * 1.1 / n_strands
        d = (xs - cx - sway[:, None] + 0.5) % 1.0 - 0.5
        prof = np.clip(1 - (d / width) ** 2, 0, 1) ** 0.58
        height = np.maximum(height, prof * (0.72 + 0.28 * rng.random()))
        b = 0.65 + 0.35 * rng.random()
        bright = np.maximum(bright, np.where(prof > 0.02, b, 0.0))
        gap = smooth_noise_1d(H, 5, rng)
        thin = (gap > 0.78 + 0.18 * rng.random()).astype(np.float32)
        cutmask = np.minimum(cutmask, 1.0 - thin[:, None] * (prof > 0.05))
        wig = (smooth_noise_1d(H, 7, rng) - 0.5) * 2.0
        wiggle = np.where(prof > 0.05, wig[:, None], wiggle)

    gapmask = 0.32 + 0.68 * np.clip(height * 3.0, 0, 1)
    cutmask = np.minimum(cutmask, 1.0) * gapmask
    bright = np.where(height > 0.02, bright, 0.52)

    def to8(a):
        return (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)

    TEXDIR.mkdir(parents=True, exist_ok=True)
    rgba = np.stack([to8(height), to8(cutmask), to8(bright), to8(wiggle * 0.5 + 0.5)], axis=-1)
    Image.fromarray(rgba, "RGBA").save(TEXDIR / "T_MAHair_Strands.png")

    hx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 0.5 * W / 20.0
    hy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 0.5 * H / 24.0
    nx, ny, nz = -hx, -hy, np.ones_like(hx)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.stack([to8(nx / ln * 0.5 + 0.5), to8(ny / ln * 0.5 + 0.5), to8(nz / ln * 0.5 + 0.5), np.full((H, W), 255, np.uint8)], axis=-1)
    Image.fromarray(nrm, "RGBA").save(TEXDIR / "T_MAHair_StrandN.png")
    manifest = build_roster_manifest()
    print(f"HAIR textures -> {TEXDIR} | roster styles -> {len(manifest['styles'])} ({ROSTER_JSON})")


# ================================================================================================================== Unreal
try:
    import unreal
except ImportError:
    unreal = None

DIR = "/Game/Authored/Characters/Hair"
MASTER = f"{DIR}/M_MAHair_Parametric"
INSTANCE = f"{DIR}/MI_MAHair_Parametric"
ZOMBIE_INSTANCE = f"{DIR}/MI_MAHair_Zombie"
LOG_LINES = []


def log(msg):
    LOG_LINES.append(str(msg))
    if unreal:
        unreal.log(f"HAIRMAT {msg}")


# Unreal's FBX importer decodes 8-bit FBX vertex color RGB as sRGB -> Linear while leaving Alpha linear.
# UnpackVC=1.0 (default) applies Linear -> sRGB to recover the authored linear 0..1 R (arc U), G (fall height), and B (feather).
DECODE = """
float4 C = float4(VCr, VCg, VCb, VCa);
float3 Srgb = lerp(C.rgb * 12.92, 1.055 * pow(max(C.rgb, 0.0), 1.0 / 2.4) - 0.055, step(0.0031308, C.rgb));
C.rgb = saturate(lerp(C.rgb, Srgb, UnpackVC));
float Lock = step(0.02, C.a);
"""

CODE_STRAND_UV = DECODE + """
float2 p = UV - float2(0.25, 0.5);
float Ang = atan2(p.x, p.y) / 6.2831853;
float Rad = saturate(length(p) / 0.25);
float2 Shell = float2(Ang * ShellAcross, Rad * ShellAlong);
float2 Lk = float2(UV.x * LockAcross, UV.y * LockAlong);
return lerp(Shell, Lk, Lock);
"""

CODE_MASK = DECODE + """
float Id = C.a;
float Rnd = frac(sin(Id * 437.58) * 43758.5453);
float Thr = saturate((SB - 0.52) / 0.48);

// 1. Continuous length trim across all styles:
//    Normalize Col.G by the style's FallFull, and blend/bound with Col.R * CrownTrim so high buns/spikes trim cleanly too.
float NormFall = saturate(C.g / max(FallFull, 0.08));
float TrimCoord = max(NormFall, C.r * CrownTrim);
float Cut = HairLength * (1.0 + TipFeather) - ZombieRagged * 0.28 * Rnd;
float Len = 1.0 - smoothstep(Cut - max(TipFeather, 0.01), Cut, TrimCoord);
float ByStrand = saturate((Len - Thr * 0.9) * 5.0);
float LockKeep = lerp(Len, ByStrand, StrandCut);

// 2. Lock root feathering (P156b: avoids harsh root step where locks emerge from scalp shell)
float RootFade = saturate((C.r / max(RootFeather, 0.001) + (1.0 - Thr * 0.75)));
LockKeep *= lerp(1.0, RootFade, step(0.001, RootFeather));
float A = lerp(1.0, LockKeep, Lock);

// 3. Lock tip & side strand-by-strand breakup
float Cross = abs(frac((UV.x - 0.5) * 8.0) * 2.0 - 1.0);
float Edge = max(smoothstep(TipStart, 1.0, C.r), smoothstep(0.55, 1.0, Cross) * 0.85);
float Survive = saturate(((1.0 - Edge) - Thr * 0.85) * 6.0);
A *= lerp(1.0, Survive, Lock * EdgeStrand);

// 4. Scalp shell hairline & buzz stubble density (Col.B)
float ShellCov = saturate((C.b * ShellDensity - Thr * 0.85) * HairlineSharp);
A *= lerp(ShellCov, 1.0, Lock);

// 5. Zombie patchy ragged cutouts
float Patch = frac(sin(dot(floor(float2(UV.x * 37.0, UV.y * 29.0)), float2(12.9898, 78.233))) * 43758.5453);
A *= lerp(1.0, step(ZombieRagged * 0.55, Patch), saturate(ZombieRagged * 4.0));

// 6. Temporal interleaved gradient noise dither (averaged smoothly by TSR/TAA/DLSS)
float2 Sp = Parameters.SvPosition.xy;
float N = frac(52.9829189 * frac(dot(Sp + ResolvedView.StateFrameIndexMod8 * 5.588238, float2(0.06711056, 0.00583715))));
return A > N ? 1.0 : 0.0;
"""

# P156b finding: UE 5.8's MSM_HAIR shading model reads the strand tangent axis from the Normal pin!
# Feeding surface normal caused two-tone blown-out highlights; feeding the tangent axis (with FlipStrandAxis=1 default) fixes shading.
CODE_STRAND_AXIS = DECODE + """
float2 p = UV - float2(0.25, 0.5);
float Ang = atan2(p.x, p.y);
float3 Rad = float3(sin(Ang), cos(Ang), 0.0);
float3 Dir = lerp(Rad, float3(0.0, 1.0, 0.0), Lock);
float3 Perp = lerp(float3(cos(Ang), -sin(Ang), 0.0), float3(1.0, 0.0, 0.0), Lock);
float Wiggle = (SW - 0.5) * 2.0 * Scraggle + (N.x * 2.0 - 1.0) * StrandNormalStrength * 0.25;
float3 T = normalize(Dir + Perp * Wiggle + float3(0.0, 0.0, 0.18));
float Sgn = lerp(1.0, -1.0, FlipStrandAxis);
return normalize(float3(T.xy * Sgn, T.z));
"""

CODE_COLOUR = DECODE + """
float Root = lerp(RootDarken, 1.0, smoothstep(0.0, max(RootAOLen, 0.01), C.r));
float K = lerp(ShellDarken, Root, Lock);
float B = lerp(1.0, lerp(0.76, 1.22, SB), StrandTint);
return HairCol * K * B;
"""

CODE_AO = DECODE + """
float Root = lerp(RootAO, 1.0, smoothstep(0.0, max(RootAOLen * 1.3, 0.01), C.r));
return lerp(ShellAO, Root, Lock);
"""

CODE_WPO = DECODE + """
float W = Lock * C.r * C.r * (0.35 + 0.65 * C.a);
float Ph = C.a * 13.37 + dot(ObjPos.xy, float2(0.013, 0.017));
float3 M = float3(sin(Time * 1.7 + Ph), cos(Time * 1.3 + Ph * 1.3), 0.35 * sin(Time * 2.3 + Ph * 0.7));
return M * (WindCm * WindStrength * W);
"""

CODE_DEBUG = DECODE + """
float NormFall = saturate(C.g / max(FallFull, 0.08));
float V = DebugView < 1.5 ? C.r : (DebugView < 2.5 ? NormFall : (DebugView < 3.5 ? C.b : C.a));
float3 Band = DebugView > 4.5 ? float3(frac(NormFall * 10.0), floor(NormFall * 10.0) / 10.0, Lock) : float3(V, V, V);
return DebugView > 0.5 ? Band : float3(0.0, 0.0, 0.0);
"""


def _unreal_helpers():
    return unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools()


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

    def scalar(self, name, default, x=-1600, group=""):
        return self.node(unreal.MaterialExpressionScalarParameter, x, parameter_name=name, default_value=float(default), group=group)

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
    assets.make_directory(folder)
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
    tex.set_editor_property(
        "compression_settings",
        unreal.TextureCompressionSettings.TC_NORMALMAP if normal else unreal.TextureCompressionSettings.TC_MASKS,
    )
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    tex.set_editor_property("filter", unreal.TextureFilter.TF_TRILINEAR)
    if normal:
        tex.set_editor_property("flip_green_channel", False)
    assets.save_loaded_asset(tex)
    return tex


def build_master(tex_strand, tex_normal):
    assets, lib, _tools = _unreal_helpers()
    MP = unreal.MaterialProperty
    F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
    F2 = unreal.CustomMaterialOutputType.CMOT_FLOAT2
    F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3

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
    vc = g.node(unreal.MaterialExpressionVertexColor, -2100, 0)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate, -2100, 140, coordinate_index=0)
    tme = g.node(unreal.MaterialExpressionTime, -2100, 280)
    obj = g.node(unreal.MaterialExpressionObjectPositionWS, -2100, 420)
    unpack = g.scalar("UnpackVC", 1.0, -1800, "Debug")
    dbg = g.scalar("DebugView", 0.0, -1800, "Debug")
    vcin = [("VCr", vc, "R"), ("VCg", vc, "G"), ("VCb", vc, "B"), ("VCa", vc, "A"), ("UnpackVC", unpack, "")]

    # Strand UVs + detail textures
    suv = g.custom(
        -1450,
        CODE_STRAND_UV,
        vcin
        + [
            ("UV", uv, ""),
            ("ShellAcross", g.scalar("ShellAcross", 14.0, -1800, "Strands"), ""),
            ("ShellAlong", g.scalar("ShellAlong", 3.0, -1800, "Strands"), ""),
            ("LockAcross", g.scalar("LockAcross", 6.0, -1800, "Strands"), ""),
            ("LockAlong", g.scalar("LockAlong", 2.0, -1800, "Strands"), ""),
        ],
        F2,
    )
    ts = g.node(
        unreal.MaterialExpressionTextureSampleParameter2D,
        -1150,
        parameter_name="StrandTex",
        texture=tex_strand,
        sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS,
    )
    g.wire(suv, ts, "UVs")
    tn = g.node(
        unreal.MaterialExpressionTextureSampleParameter2D,
        -1150,
        parameter_name="StrandNormalTex",
        texture=tex_normal,
        sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
    )
    g.wire(suv, tn, "UVs")

    # Colour chain (exact Dice.cpp parameter names + P156b mid-brown calibrated curve)
    mel = g.scalar("hairMelanin", 0.52, group="Colour (Dice.cpp)")
    red = g.scalar("hairRedness", 0.25, group="Colour (Dice.cpp)")
    white = g.scalar("WhiteAmount", 0.0, group="Colour (Dice.cpp)")
    dye = g.node(
        unreal.MaterialExpressionVectorParameter,
        -1600,
        parameter_name="hairDye",
        group="Colour (Dice.cpp)",
        default_value=unreal.LinearColor(1, 1, 1, 1),
    )
    mvr = g.scalar("MelaninVariationRough", 0.15, group="Colour variation")
    mvf = g.scalar("MelaninVariationFine", 0.35, group="Colour variation")
    rvar = g.scalar("RedVariation", 0.08, group="Colour variation")
    _hrough = g.scalar("HairRoughness", 0.44, group="Colour variation")

    base_col = g.custom(
        -900,
        DECODE
        + """
float LockVar = (C.a - 0.5) * MelVarRough + (SB - 0.5) * MelVarFine * 0.35;
float m = saturate(Mel + LockVar * 0.35);
float r = saturate(Rd + (C.a - 0.5) * RedVar);
float3 Blond = float3(0.46, 0.31, 0.14);
float3 MidBrown = float3(0.085, 0.052, 0.032);
float3 Black = float3(0.012, 0.009, 0.008);
float3 Base = m < 0.5 ? lerp(Blond, MidBrown, pow(saturate(m * 2.0), 0.75))
                      : lerp(MidBrown, Black, pow(saturate((m - 0.5) * 2.0), 0.85));
float3 Ginger = float3(0.34, 0.095, 0.028);
float3 Auburn = float3(0.14, 0.036, 0.014);
float3 RedCol = lerp(Ginger, Auburn, saturate(m * 1.3));
float3 Natural = lerp(Base, RedCol, r * (1.0 - 0.52 * m));
float W = saturate(WhiteAmount);
float3 Grey = float3(0.56, 0.54, 0.51) * lerp(0.72, 1.12, SB);
float GreyMask = W * lerp(0.35, 1.0, W) * step(1.0 - W * 1.15, 0.2 + 0.8 * SB);
return lerp(Natural, Grey, GreyMask) * Dye.rgb;
""",
        vcin
        + [
            ("Mel", mel, ""),
            ("Rd", red, ""),
            ("WhiteAmount", white, ""),
            ("Dye", dye, ""),
            ("SB", ts, "B"),
            ("MelVarRough", mvr, ""),
            ("MelVarFine", mvf, ""),
            ("RedVar", rvar, ""),
        ],
        F3,
    )

    root_ao_len = g.scalar("RootAOLen", 0.35, -1800, "Look")
    col = g.custom(
        -550,
        CODE_COLOUR,
        vcin
        + [
            ("HairCol", base_col, ""),
            ("SB", ts, "B"),
            ("RootDarken", g.scalar("RootDarken", 0.62, -1800, "Look"), ""),
            ("RootAOLen", root_ao_len, ""),
            ("ShellDarken", g.scalar("ShellDarken", 0.84, -1800, "Look"), ""),
            ("StrandTint", g.scalar("StrandTint", 0.75, -1800, "Look"), ""),
        ],
        F3,
    )
    lib.connect_material_property(col, "", MP.MP_BASE_COLOR)

    # Length & trim scalars (shared between opacity mask & debug view)
    hair_len = g.scalar("HairLength", 1.0, -1800, "Length")
    fall_full = g.scalar("FallFull", 0.60, -1800, "Length")
    crown_trim = g.scalar("CrownTrim", 0.85, -1800, "Length")
    tip_feather = g.scalar("TipFeather", 0.12, -1800, "Length")
    strand_cut = g.scalar("StrandCut", 0.75, -1800, "Length")
    root_feather = g.scalar("RootFeather", 0.16, -1800, "Length")
    shell_density = g.scalar("ShellDensity", 1.0, -1800, "Length")

    dbgn = g.custom(-550, CODE_DEBUG, vcin + [("DebugView", dbg, ""), ("FallFull", fall_full, "")], F3)
    lib.connect_material_property(dbgn, "", MP.MP_EMISSIVE_COLOR)

    # Hair BxDF shading inputs (P156b tuned: lower Specular + Backlit + strand axis on MP_NORMAL & MP_TANGENT)
    rough = g.custom(
        -550,
        "return saturate(Rough * lerp(0.82, 1.18, SB));",
        [("Rough", g.scalar("Roughness", 0.46, -1800, "Look"), ""), ("SB", ts, "B")],
        F1,
    )
    lib.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    lib.connect_material_property(g.scalar("Scatter", 0.24, -1800, "Look"), "", MP.MP_METALLIC)
    lib.connect_material_property(g.scalar("Specular", 0.18, -1800, "Look"), "", MP.MP_SPECULAR)
    try:
        lib.connect_material_property(g.scalar("Backlit", 0.35, -1800, "Look"), "", MP.MP_SUBSURFACE_COLOR)
    except Exception:
        pass

    axis = g.custom(
        -550,
        CODE_STRAND_AXIS,
        vcin
        + [
            ("UV", uv, ""),
            ("SW", ts, "A"),
            ("N", tn, ""),
            ("Scraggle", g.scalar("Scraggle", 0.22, -1800, "Strands"), ""),
            ("StrandNormalStrength", g.scalar("StrandNormalStrength", 0.45, -1800, "Strands"), ""),
            ("FlipStrandAxis", g.scalar("FlipStrandAxis", 1.0, -1800, "Strands"), ""),
        ],
        F3,
    )
    lib.connect_material_property(axis, "", MP.MP_NORMAL)
    try:
        lib.connect_material_property(axis, "", MP.MP_TANGENT)
    except Exception as err:
        log(f"MP_TANGENT optional wire: {err}")

    ao = g.custom(
        -550,
        CODE_AO,
        vcin
        + [
            ("RootAO", g.scalar("RootAO", 0.45, -1800, "Look"), ""),
            ("ShellAO", g.scalar("ShellAO", 0.80, -1800, "Look"), ""),
            ("RootAOLen", root_ao_len, ""),
        ],
        F1,
    )
    lib.connect_material_property(ao, "", MP.MP_AMBIENT_OCCLUSION)

    mask = g.custom(
        -550,
        CODE_MASK,
        vcin
        + [
            ("SR", ts, "R"),
            ("SG", ts, "G"),
            ("SB", ts, "B"),
            ("UV", uv, ""),
            ("HairLength", hair_len, ""),
            ("FallFull", fall_full, ""),
            ("CrownTrim", crown_trim, ""),
            ("TipFeather", tip_feather, ""),
            ("StrandCut", strand_cut, ""),
            ("RootFeather", root_feather, ""),
            ("ShellDensity", shell_density, ""),
            ("TipStart", g.scalar("TipStart", 0.72, -1800, "Strands"), ""),
            ("EdgeStrand", g.scalar("EdgeStrand", 1.0, -1800, "Strands"), ""),
            ("HairlineSharp", g.scalar("HairlineSharp", 2.5, -1800, "Strands"), ""),
            ("ZombieRagged", g.scalar("ZombieRagged", 0.0, -1800, "Zombie"), ""),
        ],
        F1,
    )
    lib.connect_material_property(mask, "", MP.MP_OPACITY_MASK)

    wpo = g.custom(
        -550,
        CODE_WPO,
        vcin
        + [
            ("Time", tme, ""),
            ("ObjPos", obj, ""),
            ("WindStrength", g.scalar("WindStrength", 1.0, -1800, "Wind"), ""),
            ("WindCm", g.scalar("WindCm", 0.9, -1800, "Wind"), ""),
        ],
        F3,
    )
    lib.connect_material_property(wpo, "", MP.MP_WORLD_POSITION_OFFSET)

    lib.recompile_material(mat)
    assets.save_loaded_asset(mat)
    stats = {}
    try:
        st = lib.get_statistics(mat)
        stats = dict(
            vertex=st.num_vertex_shader_instructions,
            pixel=st.num_pixel_shader_instructions,
            samplers=st.num_samplers,
        )
        log(f"master {MASTER}: {stats}")
    except Exception as err:
        log(f"statistics unavailable: {err}")
    return mat, stats


def make_instance(path, parent, scalars):
    assets, lib, _tools = _unreal_helpers()
    mi = asset(path, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    lib.set_material_instance_parent(mi, parent)
    for k, v in scalars.items():
        lib.set_material_instance_scalar_parameter_value(mi, k, float(v))
    lib.update_material_instance(mi)
    assets.save_loaded_asset(mi)
    return mi


def import_roster_meshes(manifest, base_mi, only_sex=None):
    assets, _lib, tools = _unreal_helpers()
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    shared_skel = {"F": None, "M": None}
    imported = []

    for entry in manifest["styles"]:
        sex = entry["sex"]
        if only_sex and sex != only_sex:
            continue
        lod_paths = [ROOT / p for p in entry["lods"]]
        if not lod_paths[0].is_file():
            log(f"MISSING FBX {lod_paths[0]}")
            continue

        dest = f"{DIR}/Roster/{sex}"
        mi_dir = f"{DIR}/Instances/{sex}"
        assets.make_directory(dest)
        assets.make_directory(mi_dir)

        style_mi = make_instance(
            f"{mi_dir}/{entry['material_instance']}",
            base_mi,
            {
                "FallFull": entry["fall_full"],
                "CrownTrim": entry["crown_trim"],
                "HairLength": 1.0,
                "ShellDensity": 1.0,
            },
        )

        name = entry["asset_name"]
        asset_path = f"{dest}/{name}"
        ui = unreal.FbxImportUI()
        ui.set_editor_property("import_mesh", True)
        ui.set_editor_property("import_as_skeletal", True)
        ui.set_editor_property("import_materials", False)
        ui.set_editor_property("import_textures", False)
        ui.set_editor_property("import_animations", False)
        ui.set_editor_property("create_physics_asset", False)
        ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
        # Keep one shared hair skeleton per sex (22 bones: root..head + 12 hair_* sway chains) instead of 26 duplicate skeletons!
        if shared_skel[sex] is not None:
            ui.set_editor_property("skeleton", shared_skel[sex])
        data = ui.skeletal_mesh_import_data
        data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        data.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
        data.set_editor_property("import_morph_targets", False)
        data.set_editor_property("update_skeleton_reference_pose", False)

        task = unreal.AssetImportTask()
        task.filename = str(lod_paths[0])
        task.destination_path = dest
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        task.options = ui
        tools.import_asset_tasks([task])

        sk = assets.load_asset(asset_path)
        if not isinstance(sk, unreal.SkeletalMesh):
            raise RuntimeError(f"Hair import failed: {asset_path}")

        if shared_skel[sex] is None:
            sk_asset = sk.get_editor_property("skeleton")
            shared_skel[sex] = sk_asset

        for lod_idx in (1, 2, 3):
            if lod_paths[lod_idx].is_file():
                try:
                    unreal.EditorSkeletalMeshLibrary.import_lod(sk, lod_idx, str(lod_paths[lod_idx]))
                except Exception as err:
                    log(f"LOD{lod_idx} {name}: {err}")

        mats = list(sk.get_editor_property("materials"))
        for slot in mats:
            slot.set_editor_property("material_interface", style_mi)
        sk.set_editor_property("materials", mats)
        assets.save_loaded_asset(sk)
        lods_n = sk.get_num_lods() if hasattr(sk, "get_num_lods") else len(list(unreal.MutableGraphLib.triangle_counts(sk)))
        tris = list(unreal.MutableGraphLib.triangle_counts(sk))
        imported.append(dict(name=name, sex=sex, fall_full=entry["fall_full"], lods=lods_n, tris=tris))
        log(f"IMPORTED {name}: fall_full={entry['fall_full']} lods={lods_n} tris={tris}")

    return imported


def build_all():
    assets, _lib, _tools = _unreal_helpers()
    for d in (DIR, f"{DIR}/Textures", f"{DIR}/Roster/F", f"{DIR}/Roster/M", f"{DIR}/Instances/F", f"{DIR}/Instances/M"):
        assets.make_directory(d)

    manifest = json.loads(ROSTER_JSON.read_text(encoding="utf-8")) if ROSTER_JSON.is_file() else build_roster_manifest()
    if not (TEXDIR / "T_MAHair_Strands.png").is_file():
        raise RuntimeError(f"Missing {TEXDIR / 'T_MAHair_Strands.png'}: run `python tools/P155_Hair_WaveThree/hair/build_hair_material.py tex` first")

    t1 = import_texture(TEXDIR / "T_MAHair_Strands.png", "T_MAHair_Strands")
    t2 = import_texture(TEXDIR / "T_MAHair_StrandN.png", "T_MAHair_StrandN", normal=True)
    master, stats = build_master(t1, t2)
    base_mi = make_instance(INSTANCE, master, {"hairMelanin": 0.55, "hairRedness": 0.22, "WhiteAmount": 0.0, "HairLength": 1.0})
    zombie_mi = make_instance(
        ZOMBIE_INSTANCE,
        master,
        {"hairMelanin": 0.65, "hairRedness": 0.08, "WhiteAmount": 0.25, "ZombieRagged": 0.65, "Roughness": 0.68, "Specular": 0.10},
    )

    imported = []
    if os.environ.get("SKIP_MESHES", "0") != "1":
        only_sex = os.environ.get("ONLY")
        imported = import_roster_meshes(manifest, base_mi, only_sex=only_sex)

    assets.save_directory(DIR, only_if_is_dirty=False, recursive=True)
    STATS.parent.mkdir(parents=True, exist_ok=True)
    STATS.write_text(json.dumps(dict(stats=stats, imported_count=len(imported), imported=imported, log=LOG_LINES), indent=2), encoding="utf-8")
    log(f"HAIR DONE: {len(imported)} styles imported")
    return master, base_mi, zombie_mi, imported


if __name__ == "__main__" or "LIVE" in globals():
    if len(sys.argv) > 1 and sys.argv[1] == "tex":
        make_textures()
    elif unreal is not None:
        build_all()
        if "LIVE" not in globals():
            unreal.SystemLibrary.quit_editor()
