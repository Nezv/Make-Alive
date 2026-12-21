"""P339 checks: photo asphalt road material (M_CityRoad), pavements/lots/park/land tuning, C++/Python sync, and CPU
previews rendered from the real ground textures into work/gated/P339/.

    python -I tools/P339_Surface_WaveOne/check.py
"""
import ast
import importlib.util
import json
import py_compile
import re
import sys
import types
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
TEX = ROOT / "assets/textures/ground"
OUT = ROOT / "work/gated/P339"
CITY_LAND = ROOT / "tools/unreal/city_land.py"
CITY_KIT = ROOT / "tools/unreal/city_kit.py"
CPP_PARTS = ROOT / "unreal/Source/MakeAlive/City/Runtime/MACityRuntimeParts.cpp"
CPP_GROUND = ROOT / "unreal/Source/MakeAlive/City/Generate/MACityGroundMap.cpp"

fails, notes, stats = [], [], {}


def check(ok, msg):
    (notes if ok else fails).append(("ok " if ok else "FAIL ") + msg)
    return ok


class _Dummy:
    def __getattr__(self, name):
        return self

    def __call__(self, *args, **kwargs):
        return self


class FakeUnreal(types.ModuleType):
    def __getattr__(self, name):
        return _Dummy()


def load_city_land():
    sys.modules["unreal"] = FakeUnreal("unreal")
    spec = importlib.util.spec_from_file_location("city_land_p339", CITY_LAND)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def kit_tables():
    """GROUNDS / GROUND_EXTRAS / GROUND_DEFAULT from city_kit.py without importing unreal."""
    src = CITY_KIT.read_text(encoding="utf-8")
    a = src.index("EARTH = (")
    b = src.index("# Shared by both ground materials")
    ns = {}
    exec(src[a:b], ns)
    return ns["GROUNDS"], ns["GROUND_EXTRAS"], ns["GROUND_DEFAULT"]


def cpp_ground_looks():
    src = CPP_PARTS.read_text(encoding="utf-8")
    a = src.index("GroundLooks[] = {")
    b = src.index("};", a)
    block = src[a:b]
    out = {}
    for m in re.finditer(r'\{\s*TEXT\("(\w+)"\),\s*(\{[^}]*\})\s*,\s*(\{[^}]*\})\s*,\s*(\{[^}]*\})\s*,\s*(\{[^}]*\})\s*,([^}]*)\}', block):
        name = m.group(1)
        cols = [[float(x.replace("f", "")) for x in g.strip()[1:-1].split(",")] for g in m.groups()[1:5]]
        nums = [float(x.strip().replace("f", "")) for x in m.group(6).split(",")]
        out[name] = {"cols": cols, "nums": nums}
    return out


def lin(a):
    a = np.asarray(a, dtype=np.float32) / 255.0
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4).astype(np.float32)


def srgb(a):
    a = np.clip(np.asarray(a, dtype=np.float32), 0.0, 1.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1.0 / 2.4) - 0.055).astype(np.float32)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ----- CPU mirror of ROAD_CODE's HLSL noise and sampling -----

def H(cx, cy):
    cy = np.asarray(cy, dtype=np.int64)
    cx = np.asarray(cx, dtype=np.int64)
    qx = ((cx & 0xFFFFFFFF) * 1597334673) & 0xFFFFFFFF
    qy = ((cy & 0xFFFFFFFF) * 3812015801) & 0xFFFFFFFF
    return (((qx ^ qy) * 1597334673) & 0xFFFFFFFF) / 4294967295.0


def N(P):
    I = np.floor(P)
    F = P - I
    F = F * F * (3.0 - 2.0 * F)
    ix, iy = I[..., 0], I[..., 1]
    return (H(ix, iy) * (1 - F[..., 0]) + H(ix + 1, iy) * F[..., 0]) * (1 - F[..., 1]) + \
        (H(ix, iy + 1) * (1 - F[..., 0]) + H(ix + 1, iy + 1) * F[..., 0]) * F[..., 1]


class Tex:
    def __init__(self, surface, kind, linear=True, size=1024):
        img = Image.open(TEX / f"{surface}_{kind}.jpg").convert("RGB")
        img = img.resize((size, size), Image.LANCZOS)
        arr = np.asarray(img)
        self.a = lin(arr) if linear else arr.astype(np.float32) / 255.0
        self.h, self.w = self.a.shape[:2]

    def sample(self, u, v):
        x = (u % 1.0) * self.w
        y = (v % 1.0) * self.h
        x0 = np.floor(x).astype(np.int32) % self.w
        y0 = np.floor(y).astype(np.int32) % self.h
        x1 = (x0 + 1) % self.w
        y1 = (y0 + 1) % self.h
        fx = (x - np.floor(x))[..., None]
        fy = (y - np.floor(y))[..., None]
        top = self.a[y0, x0] * (1 - fx) + self.a[y0, x1] * fx
        bot = self.a[y1, x0] * (1 - fx) + self.a[y1, x1] * fx
        return top * (1 - fy) + bot * fy


# ----- checks -----

def check_code():
    land = load_city_land()
    code = land.ROAD_CODE
    names = [s for s, _, _ in land.LAYERS]
    check(names[8] == "asphalt_worn" and names[9] == "asphalt_damaged", "LAYERS 8/9 are worn/damaged asphalt")
    check(code.count(".SampleGrad(") == 6, f"ROAD_CODE uses 6 texture-array samples (found {code.count('.SampleGrad(')})")
    check("float3(UvA, 8.0)" in code and "float3(UvB, 9.0)" in code, "ROAD_CODE samples slice 8 (worn) and slice 9 (damaged)")
    check("TintWorn" in code and "TintDamaged" in code, "ROAD_CODE applies the layer tints")
    check("OutNormal" in code and "OutRough" in code and "OutSpec" in code, "ROAD_CODE outputs world normal, roughness, specular")
    check("abs(Local.y) / 50.0" in code and "Track" in code, "ROAD_CODE has across-road wheel tracks from local Y")
    check("smoothstep(0.60, 0.68" in code, "ROAD_CODE has a damaged-patch mask")
    check("float2(400.0, 520.0)" in code and "float2(400.0, 520.0)" != "450.0", "ROAD_CODE uses a turned, elongated tile")
    src = CITY_LAND.read_text(encoding="utf-8")
    check("def road(textures):" in src and "M_CityRoad" in src, "city_land.py builds M_CityRoad")
    check("textures = arrays()\n    land(textures)\n    road(textures)" in src.replace("\r\n", "\n"),
          "build() reuses one arrays() build for land + road")
    check("mel.set_material_instance_scalar_parameter_value(mi, \"Park\", 1.0)" in src,
          "MI_CityLawn gets Park = 1 (park forest floor / paths)")
    check(mod_has_park(land), "LAND_CODE has the Park blend branch")
    # road defaults in road() match LAYERS 8/9 tints
    check('worn, damaged = LAYERS[8], LAYERS[9]' in src and 'g.vector("TintWorn", worn[2])' in src
          and 'g.vector("TintDamaged", damaged[2])' in src, "M_CityRoad tints come from LAYERS 8/9")
    # city_kit ground()
    ground = src_ground = CITY_KIT.read_text(encoding="utf-8")
    check("def ground():" in ground and ground.count("GROUND_CODE") >= 2, "city_kit.py ground() keeps M_CityGround")
    check("GROUND_CODE" in ground and ".Sample" not in src_ground[src_ground.index("GROUND_CODE = NOISE_CODE"):src_ground.index("ROAD_MARK_CODE =")],
          "M_CityGround adds no texture samples (procedural only)")
    # C++ dress + constants
    parts = CPP_PARTS.read_text(encoding="utf-8")
    i_city = parts.index("M_CityRoad.M_CityRoad")
    i_road = parts.index("M_Road.M_Road")
    check(i_city < i_road, "MACityRuntimeParts.cpp Dress prefers M_CityRoad, M_Road fallback")
    check("Weather" in parts and "Pavement" in parts, "runtime GroundLooks still weathers pavements")
    cpp = CPP_GROUND.read_text(encoding="utf-8")
    consts = {m.group(1): float(m.group(2)) for m in re.finditer(r"const double (\w+) = ([0-9.]+);", cpp)}
    old = {"GravelFullM": 0.7, "GravelFadeM": 1.9, "TrackGravelM": 0.5, "KerbWornFullM": 0.2, "KerbWornFadeM": 0.55,
           "EdgeWornFullM": 0.9, "EdgeWornFadeM": 2.4, "LotWornFullM": 0.35, "LotWornFadeM": 1.35}
    for k, v in old.items():
        check(k in consts and consts[k] > v, f"C++ {k} widened {v} -> {consts.get(k)}")
    check("GravelFullM + 0.75 * (GravelFadeM - GravelFullM)" in cpp and
          "EdgeWornFullM + 0.75 * (EdgeWornFadeM - EdgeWornFullM)" in cpp and
          "LotWornFullM + 0.75 * (LotWornFadeM - LotWornFullM)" in cpp,
          "C++ grass-clearance formulas kept")
    check("KerbWornFullM + 0.75 * (KerbWornFadeM - KerbWornFullM)" in cpp, "C++ keeps grass off worn kerb lip too")
    check("FMath::Clamp((DmgNoise - 0.02f) * 2.8f, 0.f, 1.f)" in cpp, "C++ damaged-patch mask broadened")
    stats["city_land"] = {"samples": code.count(".SampleGrad("), "red_layers_used": [6, 7, 8, 9]}


def mod_has_park(land):
    return "if (Park > 0.5)" in land.LAND_CODE and "W[7] = Leaf * (1.0 - Path)" in land.LAND_CODE


def check_sync():
    grounds, extras, default = kit_tables()
    looks = cpp_ground_looks()
    order_cpp = ["PatchCm", "GrainCm", "GrainAmount", "BareAt", "JointCm", "Rough"]
    order_ext = ["NormalStrength", "RoughVar", "CrackAmount", "OilAmount", "WearAmount"]
    check(set(looks) == set(extras) and set(looks) <= set(grounds), f"GroundLooks surfaces match GROUND_EXTRAS ({sorted(looks)})")
    for surface, look in looks.items():
        g = grounds[surface]
        ex = {**default, **extras.get(surface, {})}
        want_vec = [list(g[0]), list(g[1]), list(g[2]), list(g[3])]
        for ci, wv in enumerate(want_vec):
            got = look["cols"][ci][:3]
            check(max(abs(a - b) for a, b in zip(got, wv)) < 1e-6, f"{surface} colour {ci} city_kit == C++")
        num_map = dict(zip(order_cpp, g[4:10]))
        num_map.update({k: ex[k] for k in order_ext})
        for k, v in zip(order_cpp + order_ext, look["nums"]):
            check(abs(num_map[k] - v) < 1e-6, f"{surface} {k}: city_kit {num_map[k]} == C++ {v}")
    stats["ground_looks"] = {s: {"nums": l["nums"]} for s, l in looks.items()}


# ----- previews -----

def render_road():
    """Top-down 28 m x 12 m road strip: worn-only (flat) beside the M_CityRoad composite mirror."""
    W, Hh = 960, 420
    length_cm, width_cm = 2800.0, 1200.0
    xs = (np.arange(W, dtype=np.float32) + 0.5) / W * length_cm
    ys = ((np.arange(Hh, dtype=np.float32) + 0.5) / Hh - 0.5) * width_cm
    PX, PY = np.meshgrid(xs, ys)
    Pcm = np.stack([PX, PY], axis=-1).astype(np.float64)
    land = load_city_land()
    tint_w = np.array(land.LAYERS[8][2], dtype=np.float32)
    tint_d = np.array(land.LAYERS[9][2], dtype=np.float32)
    worn_c, worn_n, worn_r = Tex("asphalt_worn", "colour"), Tex("asphalt_worn", "normal", False), Tex("asphalt_worn", "rough", False)
    dmg_c, dmg_n, dmg_r = Tex("asphalt_damaged", "colour"), Tex("asphalt_damaged", "normal", False), Tex("asphalt_damaged", "rough", False)
    UvA_x = (PX * 0.82 - PY * 0.57) / 400.0
    UvA_y = (PX * 0.57 + PY * 0.82) / 520.0
    UvB_x = (PX * 0.50 + PY * 0.87) / 450.0 + 0.37
    UvB_y = (-PX * 0.87 + PY * 0.50) / 450.0 + 0.37
    Wc = worn_c.sample(UvA_x, UvA_y)
    Wn = worn_n.sample(UvA_x, UvA_y)[..., :2] * 2.0 - 1.0
    Wr = worn_r.sample(UvA_x, UvA_y)[..., 0]
    Dc = dmg_c.sample(UvB_x, UvB_y)
    Dn = dmg_n.sample(UvB_x, UvB_y)[..., :2] * 2.0 - 1.0
    Dr = dmg_r.sample(UvB_x, UvB_y)[..., 0]
    V = np.abs(ys)[:, None] / (width_cm * 0.5)  # 0 crown .. 1 kerb (matches |Local.y|/50)
    V = np.broadcast_to(V, PX.shape)
    Off0 = (V - 0.22) / 0.085
    Off1 = (V - 0.78) / 0.085
    Track = (np.exp(-Off0 * Off0) + np.exp(-Off1 * Off1)) * (0.7 + 0.3 * N(Pcm / 300.0 + 41.0))
    Broad = N(Pcm / 1700.0 + 71.0) * 0.6 + N(Pcm / 480.0 + 13.0) * 0.4
    DmgN = N(Pcm / 820.0 + 17.0) * 0.55 + N(Pcm / 260.0 + 43.0) * 0.45 + (N(Pcm / 47.0 + 61.0) - 0.5) * 0.12
    EdgePush = smoothstep(0.52, 0.95, V) * 0.10 + Track * 0.09
    Dmg = smoothstep(0.60, 0.68, DmgN + EdgePush)
    Oil = smoothstep(0.62, 0.80, N(Pcm / 460.0 + 300.0)) * (0.6 + 0.4 * N(Pcm / 37.0 + 9.0)) * (1.0 - Dmg * 0.6)
    # new composite
    C = Wc * tint_w * (1 - Dmg[..., None]) + Dc * tint_d * Dmg[..., None]
    lo = np.array([0.80, 0.82, 0.84], dtype=np.float32)
    hi = np.array([1.16, 1.14, 1.10], dtype=np.float32)
    C *= lo + (hi - lo) * Broad[..., None]
    C *= (1 - 0.12 * Track)[..., None]
    C *= (1 - 0.30 * Oil)[..., None]
    Dust = smoothstep(0.82, 1.0, V) * (0.55 + 0.45 * N(Pcm / 90.0 + 8.0))
    dusty = C * np.array([1.35, 1.25, 1.08], dtype=np.float32) + np.array([0.012, 0.011, 0.009], dtype=np.float32)
    C = C * (1 - (Dust * 0.55)[..., None]) + dusty * (Dust * 0.55)[..., None]
    Rr = Wr * 0.88 * (1 - Dmg) + Dr * 0.94 * Dmg
    Rr += (N(Pcm / 650.0 + 31.0) - 0.5) * 0.30 + (N(Pcm / 95.0 + 77.0) - 0.5) * 0.10
    Rr -= Track * 0.22 + Oil * 0.30
    Rr = np.clip(Rr, 0.20, 0.97)
    Lean2x = Wn[..., 0] * (1 - Dmg) + Dn[..., 0] * Dmg
    Lean2y = Wn[..., 1] * (1 - Dmg) + Dn[..., 1] * Dmg
    strength = 1.35 + (1.9 - 1.35) * Dmg
    L = 0.55 + 0.45 * np.clip(0.7 + 0.4 * Lean2x * strength - 0.5 * Lean2y * strength, 0.0, 1.4) / 1.4
    shaded = C * (0.65 + 0.35 * L[..., None]) * (1.0 + (1.0 - Rr[..., None]) * 0.15)
    old = Wc * tint_w * 0.95  # worn photo alone, the flat grey look
    out_new = srgb(np.clip(shaded, 0, 2))
    out_old = srgb(old)
    gap = np.full((8, W, 3), 20 / 255.0, dtype=np.float32)
    top = np.concatenate([out_old, gap, out_new], axis=0)
    img = Image.fromarray(np.clip(top * 255.0, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img)
    f = ImageFont.load_default()
    d.rectangle((0, 0, 330, 16), fill=(15, 15, 15))
    d.text((4, 3), "worn asphalt layer alone (flat)", fill=(235, 235, 235), font=f)
    d.rectangle((0, Hh + 8, 360, Hh + 24), fill=(15, 15, 15))
    d.text((4, Hh + 11), "P339 M_CityRoad: worn + damaged patches + wear", fill=(255, 230, 150), font=f)
    img.save(OUT / "road_preview.png")
    stats["road_preview"] = {"damaged_fraction": float((Dmg > 0.5).mean()), "rough_mean": float(Rr.mean()),
                             "rough_std": float(Rr.std()), "albedo_mean_linear": [float(x) for x in C.reshape(-1, 3).mean(axis=0)]}
    check(0.05 < stats["road_preview"]["damaged_fraction"] < 0.45,
          f"road preview damaged coverage {stats['road_preview']['damaged_fraction']:.2f} in 5-45%")
    check(stats["road_preview"]["rough_std"] > 0.05,
          f"road preview roughness varies (std {stats['road_preview']['rough_std']:.3f})")


def render_park():
    """Park greensward mirror: lawn + forest_floor leaf litter + dirt/gravel paths (30 m square, top-down)."""
    S = 640
    span = 3000.0
    xs = (np.arange(S, dtype=np.float32) + 0.5) / S * span
    PX, PY = np.meshgrid(xs, xs)
    Pcm = np.stack([PX, PY], axis=-1).astype(np.float64)
    land = load_city_land()
    tints = {s: np.array(t, dtype=np.float32) for s, _, t in land.LAYERS}
    Ragged = (N(Pcm / 420.0) - 0.5) * 0.7 + (N(Pcm / 110.0 + 31.0) - 0.5) * 0.4
    Leaf = smoothstep(0.50, 0.70, N(Pcm / 190.0 + 5.0) * 0.55 + N(Pcm / 52.0 + 11.0) * 0.45 + Ragged * 0.45)
    Path = smoothstep(0.60, 0.72, N(Pcm / 110.0 + 29.0) * 0.60 + N(Pcm / 26.0 + 7.0) * 0.40 + Ragged * 0.25)
    W = {"lawn": (1 - Leaf) * (1 - Path), "forest_floor": Leaf * (1 - Path), "dirt": Path * 0.70, "gravel": Path * 0.30}
    C = np.zeros((S, S, 3), dtype=np.float32)
    for name, wgt in W.items():
        tile = next(t for s, t, _ in land.LAYERS if s == name)
        tex = Tex(name, "colour")
        uv = Pcm / (tile * 100.0)
        C += (wgt[..., None].astype(np.float32)) * tints[name] * tex.sample(uv[..., 0], uv[..., 1])
    check(np.allclose(sum(W.values()), 1.0, atol=1e-6), "park mirror weights sum to 1")
    img = Image.fromarray(np.clip(srgb(C) * 255.0, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img)
    f = ImageFont.load_default()
    d.rectangle((0, 0, 420, 16), fill=(15, 15, 15))
    d.text((4, 3), "P339 park greensward: lawn, forest-floor leaf litter, dirt/gravel paths", fill=(235, 235, 235), font=f)
    img.save(OUT / "park_preview.png")
    stats["park_preview"] = {k: float(v.mean()) for k, v in W.items()}


def check_compile():
    for rel in ("tools/unreal/city_land.py", "tools/unreal/city_kit.py", "tools/P339_Surface_WaveOne/check.py"):
        try:
            py_compile.compile(str(ROOT / rel), doraise=True)
            check(True, f"py_compile {rel}")
        except py_compile.PyCompileError as exc:
            check(False, f"py_compile {rel}: {exc}")


def write_stats():
    stats["passes"] = len(notes)
    stats["fails"] = fails
    (OUT / "stats.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    md = ["# P339 surface look check", "", f"- checks passed: {len(notes)}", f"- failures: {len(fails)}", ""]
    if "road_preview" in stats:
        rp = stats["road_preview"]
        md += ["## Road preview mirror (M_CityRoad)", "",
               f"- damaged coverage: {rp['damaged_fraction']:.1%}",
               f"- roughness mean/std: {rp['rough_mean']:.3f} / {rp['rough_std']:.3f}",
               f"- albedo mean (linear): {np.round(rp['albedo_mean_linear'], 4)}", ""]
    if "park_preview" in stats:
        md += ["## Park preview mean weights", "", ", ".join(f"{k} {v:.2f}" for k, v in stats["park_preview"].items()), ""]
    md += ["## Checks", ""] + [f"- {n}" for n in notes] + [f"- {n}" for n in fails]
    (OUT / "stats.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    check_code()
    check_sync()
    render_road()
    render_park()
    check_compile()
    write_stats()
    for line in notes:
        print(line)
    for line in fails:
        print(line)
    for p in ("road_preview.png", "park_preview.png", "stats.json", "stats.md"):
        f = OUT / p
        print(f"wrote {f.relative_to(ROOT)}  {f.stat().st_size / 1024:.1f} KB")
    print(f"P339 CHECK: {len(notes)} passed, {len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
