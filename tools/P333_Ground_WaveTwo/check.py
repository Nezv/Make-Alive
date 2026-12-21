"""P333 checks: textures, sources.json, city_land.py table/shader, and a CPU mirror of the bare-ground axis
(FMACityGroundMap::Blend packing + M_CityLand decode). Renders work/gated/P333/{contact_sheet.png,
ground_preview.png, stats.json, stats.md}.

    python -I tools/P333_Ground_WaveTwo/check.py
"""
import hashlib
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
OUT = ROOT / "work/gated/P333"
LANDS = ("meadow", "lawn", "dirt", "forest", "shore", "rock",
         "gravel", "forest_floor", "asphalt_worn", "asphalt_damaged")
NEW = ("gravel", "forest_floor", "asphalt_worn", "asphalt_damaged")
# what the layers' tints aim at after linearising the photo's mean (city_land.py comments, linear daylight albedo)
TARGET = {"gravel": (0.26, 0.24, 0.205), "forest_floor": (0.115, 0.108, 0.062),
          "asphalt_worn": (0.088, 0.084, 0.078), "asphalt_damaged": (0.125, 0.120, 0.112)}
# shader axis thresholds (M_CityLand): gravel fade 0.70-0.74, gravel 0.74-0.84, worn fade 0.84-0.88,
# worn 0.88-0.94, damaged fade 0.94-0.955, damaged 0.955-1
AXIS = dict(gravel=(0.70, 0.74, 0.84, 0.88), worn=(0.84, 0.88, 0.94, 0.955), broken=(0.94, 0.955))
# C++ plateau targets written by FMACityGroundMap::Blend
PLATEAU = dict(earth=0.70, gravel=0.80, worn=0.90, damaged=0.98)
CPP = ROOT / "unreal/Source/MakeAlive/City/Generate/MACityGroundMap.cpp"
CPP_H = ROOT / "unreal/Source/MakeAlive/City/Generate/MACityGroundMap.h"
CITY_LAND = ROOT / "tools/unreal/city_land.py"

fails, notes, stats = [], [], {}


def check(ok, msg):
    (notes if ok else fails).append(("ok " if ok else "FAIL ") + msg)
    return ok


def md5(p):
    return hashlib.md5(p.read_bytes()).hexdigest()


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
    spec = importlib.util.spec_from_file_location("city_land_check", CITY_LAND)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def lin(a):
    a = np.asarray(a, dtype=np.float32) / 255.0
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def srgb(a):
    a = np.clip(np.asarray(a, dtype=np.float32), 0.0, 1.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1.0 / 2.4) - 0.055)


def ss(a, b, x):
    t = np.clip((np.asarray(x, dtype=np.float64) - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ----- the CPU mirror of M_CityLand's bare axis + FMACityGroundMap's packing -----

def encode_axis(earth, gv, asphalt, dmg=0.0, mask=1.0):
    """C++ FMACityGroundMap::Blend: earth 0..0.70, then lerp to 0.80 gravel, 0.90 worn, 0.98 damaged; 8-bit byte."""
    earth = np.clip(np.asarray(earth, dtype=np.float64), 0.0, 0.70) * mask
    gv = np.clip(np.asarray(gv, dtype=np.float64), 0.0, 1.0) * mask
    asphalt = np.clip(np.asarray(asphalt, dtype=np.float64), 0.0, 1.0) * mask
    dmg = np.clip(np.asarray(dmg, dtype=np.float64), 0.0, 1.0)
    e = earth
    e = e + (PLATEAU["gravel"] - e) * gv
    e = e + (PLATEAU["worn"] - e) * asphalt
    e = e + (PLATEAU["damaged"] - e) * dmg
    return np.round(np.clip(e, 0.0, 1.0) * 255.0) / 255.0


def decode_axis(bare, ragged=0.0, bn=0.0, nvz=1.0):
    """M_CityLand (Only = -1) with Lawn = Wood = Shore = Rock = 0: (meadow, dirt, gravel, worn, damaged)."""
    bare = np.asarray(bare, dtype=np.float64)
    v = np.clip(bare, 0.0, 1.0) + bn
    gravel = ss(0.70, 0.74, v) * (1.0 - ss(0.84, 0.88, v))
    worn = ss(0.84, 0.88, v) * (1.0 - ss(0.94, 0.955, v))
    broken = ss(0.94, 0.955, v)
    dirt = ss(0.3, 0.7, bare + ragged) * (1.0 - ss(0.70, 0.74, v))
    dirt = np.maximum(dirt, ss(0.90, 0.80, nvz + ragged * 0.05) * (1.0 - np.clip(gravel + worn + broken, 0.0, 1.0)))
    left = 1.0
    out = []
    for w in (dirt, gravel, worn, broken):
        w = w * left
        out.append(w)
        left = left - w
    return np.stack([left, out[0], out[1], out[2], out[3]], axis=-1)


# ----- 1. textures and sources.json -----

def check_textures():
    data = json.loads((TEX / "sources.json").read_text(encoding="utf-8"))
    check(data.get("license") == "CC0", "sources.json license CC0")
    check(set(LANDS) <= set(data.get("sets", {})), "sources.json sets has all 10 surfaces")
    missing_pages = [s for s in LANDS if s not in data.get("pages", {})]
    check(not missing_pages, f"sources.json pages has all 10 surfaces ({missing_pages})")
    wave = data.get("wave_two", {})
    check(all(s in wave for s in NEW), "sources.json wave_two block lists the four new sets")
    tex_stats, hashes = {}, {}
    for surface in LANDS:
        tex_stats[surface] = {}
        for kind, mode in (("colour", "RGB"), ("normal", "RGB"), ("rough", None)):
            path = TEX / f"{surface}_{kind}.jpg"
            if not check(path.is_file(), f"{path.name} exists"):
                continue
            img = Image.open(path)
            arr = np.asarray(img)
            check(img.size == (2048, 2048), f"{path.name} is 2048x2048 ({img.size[0]}x{img.size[1]})")
            check(mode is None or img.mode == mode, f"{path.name} mode {img.mode} ({mode or 'any'})")
            h = md5(path)
            check(data.get("md5", {}).get(path.name) == h, f"{path.name} md5 matches sources.json")
            hashes.setdefault(h, []).append(path.name)
            entry = {"bytes": path.stat().st_size, "size": list(img.size), "mode": img.mode, "md5": h}
            if kind == "colour":
                m = lin(arr.astype(np.float32)).reshape(-1, 3).mean(axis=0)
                entry.update(mean_linear=[float(x) for x in m], mean_rgb=[float(x) for x in arr.reshape(-1, 3).mean(axis=0)])
            elif kind == "normal":
                n = arr.astype(np.float32) / 127.5 - 1.0
                length = np.sqrt((n * n).sum(axis=-1))
                entry.update(mean_rgb=[float(x) for x in arr.reshape(-1, 3).mean(axis=0)],
                             blue_mean=float(arr[..., 2].mean()), green_mean=float(n[..., 1].mean()),
                             len_mean=float(length.mean()), z_mean=float(n[..., 2].mean()))
                check(entry["blue_mean"] > 210, f"{path.name} normal blue dominant ({entry['blue_mean']:.1f})")
                check(abs(entry["green_mean"]) < 0.12, f"{path.name} green centred ({entry['green_mean']:+.3f})")
                check(0.85 < entry["len_mean"] < 1.02, f"{path.name} unit length ({entry['len_mean']:.3f})")
            else:
                g = arr if arr.ndim == 2 else arr[..., 0]
                entry.update(mean=float(g.mean()), std=float(g.std()), min=int(g.min()), max=int(g.max()))
                check(entry["std"] > 1.0, f"{path.name} has roughness variation (std {entry['std']:.1f})")
            tex_stats[surface][kind] = entry
    dup = {h: names for h, names in hashes.items() if len(names) > 1}
    check(not dup, f"no duplicate texture files ({list(dup.values())})")
    for surface in NEW:
        if "colour" in tex_stats[surface]:
            mean = np.array(tex_stats[surface]["colour"]["mean_linear"])
            tint = TINT.get(surface)
            if tint is not None:
                alb = mean * np.array(tint)
                tex_stats[surface]["albedo"] = [float(x) for x in alb]
                err = float(np.abs(alb - np.array(TARGET[surface])).max())
                tex_stats[surface]["albedo_err"] = err
                check(err < 0.025, f"{surface} tinted albedo {np.round(alb, 3)} matches target {TARGET[surface]} (max err {err:.3f})")
    stats["textures"] = tex_stats


# ----- 2. city_land.py table, material wiring and shader -----

TINT = {}


def check_city_land():
    mod = load_city_land()
    layers = list(mod.LAYERS)
    names = [s for s, _, _ in layers]
    check(names == list(LANDS), f"city_land.LAYERS has the 10 layers in order ({names})")
    for surface, tile, tint in layers:
        check(tile > 0 and len(tint) == 3, f"LAYERS {surface}: tile {tile} m, tint {tuple(round(x, 2) for x in tint)}")
    TINT.update({s: t for s, _, t in layers})
    for surface, _, _ in layers:
        for kind in ("colour", "normal", "rough"):
            check((TEX / f"{surface}_{kind}.jpg").is_file(), f"LAYERS {surface} has {kind} jpg")
    check(mod.SLABS == {"Grass": -1, "Lawn": 1, "Pasture": 0, "Dirt": 6} or
          (set(mod.SLABS) == {"Grass", "Lawn", "Pasture", "Dirt"} and mod.SLABS["Dirt"] == 6 and
           all(v == -1 or 0 <= v < len(layers) for v in mod.SLABS.values())),
          f"SLABS layers valid and Dirt = gravel layer 6 ({mod.SLABS})")
    code = mod.LAND_CODE
    checks = [
        ("float W[10] = {" in code, "shader has 10 layer weights"),
        ("float Tile[10] = { Tile0, Tile1, Tile2, Tile3, Tile4, Tile5, Tile6, Tile7, Tile8, Tile9 };" in code, "shader takes Tile0..9"),
        ("float3 Tint[10] = { Tint0, Tint1, Tint2, Tint3, Tint4, Tint5, Tint6, Tint7, Tint8, Tint9 };" in code, "shader takes Tint0..9"),
        ("for (int i = 0; i < 10; i++)" in code, "shader loops over 10 layers"),
        ("W[clamp(int(Only + 0.5), 0, 9)] = 1.0;" in code, "Only clamps to layers 0-9"),
        ("W[6]" in code and "W[7]" in code and "W[8]" in code and "W[9]" in code, "shader uses layers 6-9 (gravel, forest floor, worn, damaged)"),
        ("i == 4 ? lerp(0.78, 0.88, Ri)" in code, "shore (layer 4) keeps its matt tweak"),
    ]
    for ok, msg in checks:
        check(ok, msg)
    m = re.search(r"float Gravel = smoothstep\(([\d.]+), ([\d.]+), V\) \* \(1\.0 - smoothstep\(([\d.]+), ([\d.]+), V\)\)", code)
    check(m is not None, "shader gravel thresholds found")
    shader_axis = {}
    if m:
        shader_axis["gravel"] = tuple(float(x) for x in m.groups())
        check(shader_axis["gravel"] == AXIS["gravel"], f"shader gravel thresholds {shader_axis['gravel']} == {AXIS['gravel']}")
    m = re.search(r"float Worn = smoothstep\(([\d.]+), ([\d.]+), V\) \* \(1\.0 - smoothstep\(([\d.]+), ([\d.]+), V\)\)", code)
    check(m is not None, "shader worn thresholds found")
    if m:
        shader_axis["worn"] = tuple(float(x) for x in m.groups())
        check(shader_axis["worn"] == AXIS["worn"], f"shader worn thresholds {shader_axis['worn']} == {AXIS['worn']}")
    m = re.search(r"float Broken = smoothstep\(([\d.]+), ([\d.]+), V\)", code)
    check(m is not None, "shader damaged thresholds found")
    if m:
        shader_axis["broken"] = tuple(float(x) for x in m.groups())
        check(shader_axis["broken"] == AXIS["broken"], f"shader damaged thresholds {shader_axis['broken']} == {AXIS['broken']}")
    # C++ constants and lerp chain agree with the shader axis
    cpp = CPP.read_text(encoding="utf-8")
    values = {}
    for name in ("EarthMax", "GravelFullM", "GravelFadeM", "TrackGravelM", "KerbWornFullM", "KerbWornFadeM",
                 "EdgeWornFullM", "EdgeWornFadeM", "LotWornFullM", "LotWornFadeM"):
        mm = re.search(rf"const double {name} = ([0-9.]+);", cpp)
        if check(mm is not None, f"MACityGroundMap.cpp defines {name}"):
            values[name] = float(mm.group(1))
    if "EarthMax" in values:
        check(abs(values["EarthMax"] - PLATEAU["earth"]) < 1e-9, f"C++ EarthMax {values['EarthMax']} == earth plateau {PLATEAU['earth']}")
    for label, target in (("gravel", "0.80f"), ("worn", "0.90f"), ("damaged", "0.98f")):
        check(f"FMath::Lerp(E, {target}," in cpp, f"C++ packs {label} plateau via lerp to {target}")
    check("FMath::Clamp(EarthRaw, 0.f, static_cast<float>(EarthMax))" in cpp, "C++ earth clamped once to EarthMax (not squared)")
    check("FMath::Clamp(Gravel[N], 0.f, 1.f)" in cpp and "FMath::Clamp(Asphalt[N], 0.f, 1.f)" in cpp,
          "C++ gravel/asphalt fields clamped 0..1")
    for fn in ("Paint", "Stamp"):
        check(f"auto {fn} =" in cpp, f"MACityGroundMap.cpp has {fn}")
    check("GravelFullM + 0.75 * (GravelFadeM - GravelFullM)" in cpp,
          "C++ keeps grass off 75% of the gravel shoulder")
    check("EdgeWornFullM + 0.75 * (EdgeWornFadeM - EdgeWornFullM)" in cpp,
          "C++ keeps grass off 75% of the worn asphalt lip")
    check("LotWornFullM + 0.75 * (LotWornFadeM - LotWornFullM)" in cpp,
          "C++ keeps grass off 75% of the lot worn asphalt lip")
    h = CPP_H.read_text(encoding="utf-8")
    check("0.70-0.74 fade to gravel" in h and "0.94-0.955 fade to damaged asphalt" in h,
          "MACityGroundMap.h documents the same axis thresholds")
    stats["city_land"] = {"layers": [{"name": s, "tile_m": t, "tint": list(c)} for s, t, c in layers],
                          "slabs": mod.SLABS, "shader_axis": shader_axis, "cpp_constants": values}


# ----- 3. CPU mirror tests of the axis -----

def check_axis():
    cases = [
        ("grass", encode_axis(0, 0, 0, 0), 0),
        ("earth", encode_axis(1, 0, 0, 0), 1),
        ("gravel", encode_axis(0, 1, 0, 0), 2),
        ("worn", encode_axis(0, 1, 1, 0), 3),
        ("damaged", encode_axis(0, 1, 1, 1), 4),
    ]
    table = {}
    for label, e, dominant in cases:
        w = decode_axis(e)
        table[label] = {"byte": int(round(float(e) * 255)), "alpha": round(float(e), 4),
                        "weights": [float(x) for x in np.round(w, 4)]}
        check(abs(float(w.sum()) - 1.0) < 1e-9, f"axis {label}: weights sum to 1 ({float(w.sum()):.6f})")
        check(w[dominant] > 0.999, f"axis {label}: layer {dominant} dominant ({w[dominant]:.4f}) at alpha {float(e):.3f}")
    # fades are continuous along the whole alpha byte (no jump at a layer's outer edge)
    alpha = np.linspace(0.0, 1.0, 257)   # one 8-bit vertex-alpha step (1/255)
    w = decode_axis(alpha)
    step = float(np.abs(np.diff(w, axis=0)).max())
    # the narrowest fade (worn -> damaged, 0.94-0.955) spans ~4 of the 256 byte levels, so one level moves its weight
    # by up to ~0.4; a plateau jump (the old packing bug) moves it by ~0.5+ across a layer edge
    check(step < 0.5, f"axis decode has no plateau jump over 0..1 in 1/256 steps (max weight step {step:.4f})")
    # specifically: a barely-started asphalt fade over grass must still be grass, not worn asphalt (old jump bug)
    w = decode_axis(encode_axis(0.0, 0.0, 1e-4, 0.0))
    check(w[1] + w[2] + w[3] + w[4] < 0.01, f"tiny asphalt weight over grass stays grass (bare weights {float(w[1:].sum()):.4f})")
    w = decode_axis(encode_axis(0.0, 0.0, 0.05, 0.0))
    check(w[3] < 0.05 and w[4] < 1e-6, f"5% asphalt over grass has almost no worn asphalt ({w[3]:.4f})")
    # sweeps of each overlay weight from 0..1 are continuous
    sweeps = {}
    for label, fn in (
        ("gravel over earth", lambda t: encode_axis(1, t, 0, 0)),
        ("gravel over grass", lambda t: encode_axis(0, t, 0, 0)),
        ("asphalt over gravel", lambda t: encode_axis(0, 1, t, 0)),
        ("damaged over worn", lambda t: encode_axis(0, 1, 1, t)),
    ):
        t = np.linspace(0.0, 1.0, 201)
        e = fn(t)
        ww = decode_axis(e)
        d = float(np.abs(np.diff(ww, axis=0)).max())
        sweeps[label] = {"max_step": d, "start": [float(x) for x in np.round(ww[0], 3)], "end": [float(x) for x in np.round(ww[-1], 3)]}
        check(d < 0.5, f"sweep {label}: max weight step {d:.4f} over 200 steps (8-bit alpha)")
    # random combinations with Ragged, Bn noise and slope north: weights valid (>= 0, sum <= 1)
    rng = np.random.default_rng(7)
    n = 20000
    earth = rng.uniform(0, 1, n)
    gv = rng.uniform(0, 1, n)
    asp = rng.uniform(0, 1, n)
    dmg = rng.uniform(0, 1, n)
    ragged = rng.uniform(-0.55, 0.55, n)
    bn = rng.uniform(-0.017, 0.017, n)
    nvz = rng.uniform(0.7, 1.0, n)
    e = encode_axis(earth, gv, asp, dmg)
    ww = decode_axis(e, ragged, bn, nvz)
    check(float(ww.min()) >= -1e-9, f"random decode weights non-negative (min {float(ww.min()):.2e})")
    check(float(ww.sum(axis=1).max()) <= 1.0 + 1e-9, f"random decode weights sum <= 1 (max {float(ww.sum(axis=1).max()):.6f})")
    # plateau holds under the shader's ragged noise
    rock_plateaus = {}
    for label, base_e in (("gravel", 0.80), ("worn", 0.90), ("damaged", 0.98)):
        for noise in (-0.017, 0.017):
            ww = decode_axis(base_e, bn=noise)
            idx = {"gravel": 2, "worn": 3, "damaged": 4}[label]
            rock_plateaus[f"{label}{noise:+.3f}"] = float(ww[idx])
            check(ww[idx] > 0.999, f"{label} plateau holds at Bn {noise:+.3f} (weight {ww[idx]:.4f})")
    stats["axis"] = {"cases": table, "max_step_0_1": step, "sweeps": sweeps, "plateaus": rock_plateaus}


# ----- 4. outputs: contact sheet, preview, stats files -----

def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def tinted(surface, size):
    arr = np.asarray(Image.open(TEX / f"{surface}_colour.jpg").convert("RGB"), dtype=np.uint8)
    t = np.array(TINT[surface], dtype=np.float32)
    # a 512 px crop of the photo, the material's linear tint applied, back to sRGB
    crop = arr[:512, :512].astype(np.float32) / 255.0
    out = srgb(lin(crop * 255.0) * t)
    img = Image.fromarray(np.clip(out * 255.0, 0, 255).astype(np.uint8), "RGB").resize((size, size), Image.LANCZOS)
    return img


def render_contact_sheet():
    cell, pad, label_w, label_h = 256, 6, 128, 26
    W = pad + label_w + 3 * (cell + pad)
    H = pad + label_h + len(NEW) * (cell + pad + 4)
    sheet = Image.new("RGB", (W, H), (24, 24, 24))
    d = ImageDraw.Draw(sheet)
    f, fs = font(16), font(13)
    for c, kind in enumerate(("colour", "normal", "rough")):
        d.text((pad + label_w + c * (cell + pad) + 4, pad), kind, fill=(230, 230, 230), font=f)
    for r, surface in enumerate(NEW):
        y = pad + label_h + r * (cell + pad + 4)
        d.text((pad, y + 10), surface, fill=(230, 230, 230), font=f)
        for c, kind in enumerate(("colour", "normal", "rough")):
            img = Image.open(TEX / f"{surface}_{kind}.jpg").convert("RGB").resize((cell, cell), Image.LANCZOS)
            sheet.paste(img, (pad + label_w + c * (cell + pad), y))
    sheet.save(OUT / "contact_sheet.png")
    return sheet


def render_preview():
    W = 1024
    f, fs = font(15), font(12)
    layers = [s for s in LANDS]
    # -- tiled tinted swatches of all ten layers
    sw = 192
    grid_h = 2 * (sw + 22) + 8
    axis_h = 70
    fade_h = 56
    strip_h = 46
    H = 28 + grid_h + 24 + axis_h + 26 + fade_h + 26 + strip_h + 16
    img = Image.new("RGB", (W, H), (22, 22, 22))
    d = ImageDraw.Draw(img)
    d.text((8, 6), "P333 ground layers: the ten photo layers, tinted by M_CityLand's linear tints", fill=(235, 235, 235), font=f)
    for i, surface in enumerate(layers):
        r, c = divmod(i, 5)
        x = (W - 5 * sw) // 2 + c * sw
        y = 28 + r * (sw + 22)
        img.paste(tinted(surface, sw - 4), (x + 2, y))
        mark = "  [new]" if surface in NEW else ""
        d.text((x + 4, y + sw - 2), f"{i} {surface}{mark}", fill=(220, 220, 220) if surface not in NEW else (255, 230, 140), font=fs)
    # -- the decoded bare-ground axis (alpha 0..255) using each layer's tinted mean albedo
    y0 = 28 + grid_h + 24
    d.text((8, y0 - 20), "bare-ground axis in vertex alpha (noise off): 0-0.70 earth | 0.74-0.84 gravel | 0.88-0.94 worn asphalt | 0.955-1 damaged",
           fill=(235, 235, 235), font=f)
    albedo = {}
    for surface in layers:
        mean = lin(np.asarray(Image.open(TEX / f"{surface}_colour.jpg").convert("RGB"), dtype=np.float32)).reshape(-1, 3).mean(axis=0)
        albedo[surface] = mean * np.array(TINT[surface], dtype=np.float32)
    a = np.linspace(0.0, 1.0, W - 16)
    w = decode_axis(a)
    # map layer indices [meadow, dirt, gravel, worn, damaged] -> names
    names = ["meadow", "dirt", "gravel", "asphalt_worn", "asphalt_damaged"]
    cols = np.array([albedo[n] for n in names], dtype=np.float32)
    rgb = srgb(w @ cols)
    strip = np.clip(rgb * 255.0, 0, 255).astype(np.uint8)[None, :, :].repeat(axis_h, axis=0)
    img.paste(Image.fromarray(strip, "RGB"), (8, y0))
    for v, lab in ((0.0, "0"), (0.70, "0.70"), (0.74, "0.74"), (0.84, "0.84"), (0.88, "0.88"),
                   (0.94, "0.94"), (0.955, "0.955"), (1.0, "1")):
        x = 8 + int(v * (W - 17))
        d.line((x, y0, x, y0 + axis_h), fill=(255, 255, 255), width=1)
        d.text((min(x + 2, W - 32), y0 + axis_h + 1), lab, fill=(210, 210, 210), font=fs)
    # -- worn asphalt fading out through gravel and earth to grass (the lerp chain)
    y1 = y0 + axis_h + 26
    d.text((8, y1 - 20), "asphalt weight fades 1 -> 0 over gravel (Earth 0, gravel 1): wears through worn -> gravel -> grass, no jump",
           fill=(235, 235, 235), font=f)
    t = np.linspace(1.0, 0.0, W - 16)
    rgb = srgb(decode_axis(encode_axis(0.0, 1.0, t)) @ cols)
    strip = np.clip(rgb * 255.0, 0, 255).astype(np.uint8)[None, :, :].repeat(fade_h, axis=0)
    img.paste(Image.fromarray(strip, "RGB"), (8, y1))
    # -- weight graph of the same sweep
    y2 = y1 + fade_h + 26
    d.text((8, y2 - 20), "layer weights along that fade (meadow, dirt, gravel, worn, damaged)", fill=(235, 235, 235), font=f)
    ww = decode_axis(encode_axis(0.0, 1.0, t))
    graph_cols = [(80, 130, 60), (170, 130, 90), (200, 200, 200), (80, 80, 80), (230, 120, 50)]
    cum = np.zeros_like(t)
    bars = np.zeros((strip_h, W - 16, 3), dtype=np.uint8)
    for k in range(5):
        lo = cum.copy()
        cum = cum + ww[:, k]
        for x in range(W - 16):
            top = (strip_h - 1) - int(round(cum[x] * (strip_h - 1)))
            bot = (strip_h - 1) - int(round(lo[x] * (strip_h - 1)))
            bars[max(top, 0):bot + 1, x] = graph_cols[k]
    img.paste(Image.fromarray(bars, "RGB"), (8, y2))
    img.save(OUT / "ground_preview.png")
    return img


def write_stats():
    OUT.mkdir(parents=True, exist_ok=True)
    stats["passes"] = len(notes)
    stats["fails"] = fails
    (OUT / "stats.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    md = ["# P333 ground layers check", "", f"- checks passed: {len(notes)}", f"- failures: {len(fails)}", ""]
    md += ["## New textures (2K JPG, linear albedo = mean x tint)", "",
           "| surface | colour mean (lin) | tint | albedo | target | max err | normal B / len | rough mean +- std |",
           "|---|---|---|---|---|---|---|---|"]
    for s in NEW:
        t = stats["textures"][s]
        c, n, r = t.get("colour", {}), t.get("normal", {}), t.get("rough", {})
        md.append(f"| {s} | {np.round(c.get('mean_linear', [0, 0, 0]), 3)} | {np.round(TINT.get(s, (0, 0, 0)), 2)} | "
                  f"{np.round(c.get('albedo', [0, 0, 0]), 3)} | {TARGET[s]} | {c.get('albedo_err', 0):.3f} | "
                  f"{n.get('blue_mean', 0):.1f} / {n.get('len_mean', 0):.3f} | {r.get('mean', 0):.1f} +- {r.get('std', 0):.1f} |")
    md += ["", "## Axis cases (FMACityGroundMap packing -> M_CityLand decode, noise off)", "",
           "| case | alpha | byte | meadow | dirt | gravel | worn | damaged |", "|---|---|---|---|---|---|---|---|"]
    for label, row in stats["axis"]["cases"].items():
        w = row["weights"]
        md.append(f"| {label} | {row['alpha']:.4f} | {row['byte']} | {w[0]:.4f} | {w[1]:.4f} | {w[2]:.4f} | {w[3]:.4f} | {w[4]:.4f} |")
    md += ["", f"- decode max weight step over 0..1 (257 samples): {stats['axis']['max_step_0_1']:.4f}",
           f"- sweeps: " + "; ".join(f"{k}: max step {v['max_step']:.4f}" for k, v in stats["axis"]["sweeps"].items()),
           f"- plateaus under +/-0.017 Bn: " + ", ".join(f"{k} {v:.4f}" for k, v in stats["axis"]["plateaus"].items()),
           "", "## Checks", ""] + [f"- {n}" for n in notes] + [f"- {n}" for n in fails]
    (OUT / "stats.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def check_compile():
    for rel in ("tools/unreal/city_land.py", "tools/P333_Ground_WaveTwo/convert.py",
                "tools/P333_Ground_WaveTwo/exr_to_npy.py", "tools/P333_Ground_WaveTwo/check.py"):
        try:
            py_compile.compile(str(ROOT / rel), doraise=True)
            check(True, f"py_compile {rel}")
        except py_compile.PyCompileError as exc:
            check(False, f"py_compile {rel}: {exc}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    check_city_land()   # fills TINT for the texture albedo checks
    check_textures()
    check_axis()
    check_compile()
    render_contact_sheet()
    render_preview()
    write_stats()
    for line in notes:
        print(line)
    for line in fails:
        print(line)
    for p in ("contact_sheet.png", "ground_preview.png", "stats.json", "stats.md"):
        f = OUT / p
        print(f"wrote {f.relative_to(ROOT)}  {f.stat().st_size / 1024:.1f} KB")
    print(f"P333 CHECK: {len(notes)} passed, {len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
