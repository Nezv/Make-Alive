"""P342 offline look simulator for the city wrecks (MAVehicleWeathering).

Mirrors the choices MAVehicleWeathering.cpp makes (old and new) and evaluates the existing vehicle materials
(M_VehiclePaint / M_VehicleGlass / M_VehicleGlassFar / M_VehicleInterior, as written in
tools/P202_Vehicles_WaveOne/vehicles_unreal/vehicle_materials.py) on the real assets/vehicles LOD0 meshes and
assets/vehicles/textures atlases. No Unreal involved: a small numpy rasteriser draws an orthographic side view with a
simple key + overcast-sky shading approximation, so before/after sheets show relative change, not the engine's PBR.

    python tools/P342_VehicleLook_WaveOne/look_sim.py --stats
    python tools/P342_VehicleLook_WaveOne/look_sim.py --render

Writes work/gated/P342/{stats.json, stats.md, look_before_after.png, ...}.
"""
import argparse
import json
import math
import struct
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "assets" / "vehicles"
TEX = SRC / "textures"
OUT = ROOT / "work" / "gated" / "P342"

# ------------------------------------------------------------------ the rules (kept in step with MAVehicleWeathering.cpp)

PALETTE = [  # sRGB bytes, weights [sedan, pickup, suv4x4, van]
    ((52, 96, 102), (11, 4, 6, 4)), ((64, 90, 118), (10, 6, 7, 6)), ((120, 148, 166), (5, 3, 2, 5)),
    ((34, 48, 76), (7, 2, 8, 3)), ((42, 46, 52), (12, 10, 12, 8)), ((20, 21, 24), (8, 4, 8, 2)),
    ((86, 94, 54), (8, 9, 12, 3)), ((46, 74, 56), (5, 5, 9, 2)), ((106, 122, 102), (4, 3, 3, 3)),
    ((112, 78, 52), (6, 11, 8, 6)), ((156, 134, 100), (4, 9, 6, 7)), ((104, 108, 112), (12, 12, 8, 10)),
    ((150, 154, 158), (10, 6, 6, 7)), ((208, 206, 196), (7, 14, 5, 18)), ((204, 190, 158), (3, 3, 2, 6)),
    ((136, 52, 46), (6, 7, 5, 4)), ((92, 42, 46), (4, 2, 4, 2)), ((150, 84, 44), (2, 4, 3, 3)),
    ((166, 138, 64), (2, 1, 1, 3)), ((66, 128, 128), (2, 1, 1, 2)), ((78, 58, 42), (2, 4, 4, 2)),
]
FAM_INDEX = {"sedan": 0, "pickup": 1, "suv4x4": 2, "van": 3}
CIVILIAN = set(FAM_INDEX)
FACTORY = {"taxi": (214, 166, 38), "police": (16, 17, 20), "ambulance": (214, 210, 196),
           "firetruck": (150, 30, 26), "bus": (222, 210, 170), "military_truck": (78, 82, 48)}
DEFAULT_COLOUR = {"sedan": "Beige", "taxi": "Taxi", "police": "Police", "van": "White", "ambulance": "OffWhite",
                  "suv4x4": "Khaki", "pickup": "FadedBrown", "firetruck": "FireRed", "bus": "BusCream",
                  "military_truck": "OliveDrab"}
INSTANCE_COLOUR = {"Beige": (190, 168, 128), "Taxi": (214, 166, 38), "Police": (16, 17, 20), "White": (226, 226, 220),
                   "OffWhite": (214, 210, 196), "Khaki": (150, 136, 96), "FadedBrown": (112, 78, 52),
                   "FireRed": (150, 30, 26), "BusCream": (222, 210, 170), "OliveDrab": (78, 82, 48)}
OLD_PALETTE = [((58, 92, 100), 15), ((74, 92, 116), 13), ((104, 122, 132), 6), ((40, 44, 50), 13), ((22, 22, 24), 9),
               ((86, 94, 54), 10), ((112, 78, 52), 9), ((122, 124, 124), 14), ((200, 198, 188), 8), ((96, 52, 48), 4)]
WEATHERS = ["kept", "dusty", "sunbaked", "mudplugged", "rustbucket", "grimed"]
WEATHER_RANGES = [
    (0.22, 0.38, 0.16, 0.30, 0.16, 0.30, 0.10, 0.26),
    (0.72, 0.96, 0.28, 0.44, 0.30, 0.46, 0.32, 0.52),
    (0.44, 0.64, 0.24, 0.40, 0.42, 0.62, 0.72, 1.00),
    (0.48, 0.68, 0.86, 1.18, 0.42, 0.62, 0.28, 0.48),
    (0.48, 0.68, 0.42, 0.64, 0.95, 1.25, 0.56, 0.84),
    (0.86, 1.10, 0.66, 0.94, 0.52, 0.78, 0.32, 0.54),
]
WEATHER_WEIGHTS = [[16, 22, 22, 10, 12, 18], [9, 20, 16, 22, 18, 15], [8, 24, 20, 14, 16, 18]]
GLASS_TINTS = [(0.012, 0.030, 0.022), (0.016, 0.026, 0.036), (0.022, 0.024, 0.026), (0.034, 0.026, 0.016),
               (0.012, 0.032, 0.030), (0.010, 0.011, 0.012)]


def srgb_to_linear(c):
    c = np.asarray(c, dtype=np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def dice_for(key, n=20):
    rng = np.random.default_rng((zlib.crc32(key.encode("utf-8")) ^ 0x51ED27) & 0xFFFFFFFF)
    return rng.random(n)


def old_pick_paint(die):
    total = sum(w for _, w in OLD_PALETTE)
    at = die * total
    for rgb, w in OLD_PALETTE:
        if at < w:
            return srgb_to_linear(rgb)
        at -= w
    return srgb_to_linear((122, 124, 124))


def pick_paint(family, die):
    fi = FAM_INDEX[family]
    total = sum(w[fi] for _, w in PALETTE)
    at = die * total
    for rgb, w in PALETTE:
        if at < w[fi]:
            return srgb_to_linear(rgb)
        at -= w[fi]
    return srgb_to_linear((104, 108, 112))


def jitter_paint(base, sat_die, val_die, warm_die):
    lum = 0.30 * base[0] + 0.59 * base[1] + 0.11 * base[2]
    sat = 0.86 + 0.30 * sat_die
    val = 0.88 + 0.26 * val_die
    warm = (warm_die - 0.5) * 0.14
    out = []
    for ch, (b, k) in enumerate(((base[0], 1.0 + warm), (base[1], 1.0), (base[2], 1.0 - warm))):
        out.append(np.clip((lum + (b - lum) * sat) * val * k, 0.0, 1.0))
    return np.array(out)


def vehicle_class(family):
    if family in ("sedan", "taxi", "police"):
        return 0
    if family in ("pickup", "van", "suv4x4"):
        return 1
    return 2


def pick_weather(cls, die):
    weights = WEATHER_WEIGHTS[cls]
    at = die * 100.0
    for i, w in enumerate(weights):
        if at < w:
            return i
        at -= w
    return 1


def split_model(model):
    if "_" in model:
        fam, state = model.rsplit("_", 1)
        return fam, state
    return model, "intact"


def look_old(model, key):
    family, state = split_model(model)
    d = dice_for(key, 9)
    burned = state == "burned"
    pose_rolled = False  # the preview ignores the pose; glass is picked by state, rolled is simulated by the caller
    civ = family in CIVILIAN
    if burned:
        paint = dict(colour=srgb_to_linear(INSTANCE_COLOUR[DEFAULT_COLOUR[family]]), dirt=0.6, mud=0.3, rust=0.9,
                     fade=1.0, burn=1.0)
    else:
        colour = old_pick_paint(d[4]) if civ else srgb_to_linear(INSTANCE_COLOUR[DEFAULT_COLOUR[family]])
        paint = dict(colour=colour, dirt=0.45 + 0.30 * d[5], mud=0.50 + 0.35 * d[6], rust=0.45 + 0.35 * d[7],
                     fade=(0.30 + 0.20 * d[8]) if civ else (0.30 + 0.15 * d[8]), burn=0.0)
    if burned:
        glass = dict(tint=(0.02, 0.03, 0.03), dirt=0.7, cracks=0.6, soot=0.8)
        interior = dict(dirt=0.5, burn=1.0)
        far = dict(tint=(0.045, 0.055, 0.06), rough=0.09)
    elif state == "crashed":
        glass = dict(tint=(0.02, 0.03, 0.03), dirt=0.6, cracks=1.0, soot=0.0)
        interior = dict(dirt=0.5, burn=0.0)
        far = dict(tint=(0.045, 0.055, 0.06), rough=0.09)
    else:
        glass = dict(tint=(0.02, 0.03, 0.03), dirt=0.9, cracks=0.0, soot=0.0)
        interior = dict(dirt=0.5, burn=0.0)
        far = dict(tint=(0.045, 0.055, 0.06), rough=0.09)
    return dict(paint=paint, glass=glass, interior=interior, far=far, burn=burned, archetype="old")


def look_new(model, key, rolled=False):
    family, state = split_model(model)
    d = dice_for(key, 20)
    pose_die, roll_die, amount_die, sign_die, colour_die, dirt_die, mud_die, rust_die, fade_die = d[:9]
    arche, sat_die, val_die, warm_die, tint_die, bright_die, gdirt_die, crack_die, cracked_die, soot_die, int_die = d[9:20]
    burned = state == "burned"
    wrecked = state == "crashed" or rolled
    cracked_intact = (not burned) and (not wrecked) and family in ("sedan", "taxi", "police", "pickup", "suv4x4", "van") and cracked_die < 0.10
    cls = vehicle_class(family)
    weather = pick_weather(cls, arche)
    r = WEATHER_RANGES[weather]
    if family in CIVILIAN:
        colour = jitter_paint(pick_paint(family, colour_die), sat_die, val_die, warm_die)
    elif family in FACTORY:
        colour = jitter_paint(srgb_to_linear(FACTORY[family]), sat_die, val_die, warm_die)
    else:
        colour = srgb_to_linear((104, 108, 112))
    dirt_bias = mud_bias = rust_bias = 0.0
    if family == "pickup":
        mud_bias, rust_bias = 0.08, 0.06
    elif family == "suv4x4":
        mud_bias, rust_bias = 0.10, 0.04
    elif family == "van":
        dirt_bias, mud_bias = 0.06, 0.04
    elif family == "taxi":
        mud_bias = 0.02
    elif cls == 2:
        dirt_bias, mud_bias, rust_bias = 0.08, 0.06, 0.04
    wm, wd, wr = (0.08, 0.05, 0.05) if wrecked else (0.0, 0.0, 0.0)
    lerp = lambda a, b, t: a + (b - a) * t
    paint = dict(colour=colour,
                 dirt=float(np.clip(lerp(r[0], r[1], dirt_die) + dirt_bias + wd, 0, 1.25)),
                 mud=float(np.clip(lerp(r[2], r[3], mud_die) + mud_bias + wm, 0, 1.25)),
                 rust=float(np.clip(lerp(r[4], r[5], rust_die) + rust_bias + wr, 0, 1.35)),
                 fade=float(np.clip(lerp(r[6], r[7], fade_die), 0, 1.0)), burn=0.0)
    if burned:
        # MAVehicleWeathering leaves a burned car on its imported MI_VehiclePaint_*_Burned instance (Burn = 1)
        paint = dict(colour=srgb_to_linear(INSTANCE_COLOUR[DEFAULT_COLOUR[family]]), dirt=0.6, mud=0.3, rust=0.9,
                     fade=1.0, burn=1.0)
    tint = GLASS_TINTS[min(5, int(tint_die * 6))]
    gain = 0.80 + 0.55 * bright_die
    g_tint = tuple(c * gain for c in tint)
    gw = 0.15 if weather in (1, 2) else (-0.12 if weather == 0 else (0.06 if weather == 5 else 0.0))
    if burned:
        g_dirt = 0.62 + 0.36 * gdirt_die
        cracks = 0.45 + 0.45 * crack_die
        soot = 0.62 + 0.30 * soot_die
        far = dict(tint=(0.016, 0.014, 0.012), rough=0.62 + 0.22 * gdirt_die)
        interior = dict(dirt=0.5, burn=1.0)
    elif wrecked:
        g_dirt = float(np.clip(0.30 + 0.55 * gdirt_die + 0.5 * gw, 0.15, 1.0))
        cracks = 0.62 + 0.38 * crack_die
        soot = 0.0
        dk = float(np.clip((g_dirt - 0.30) / 0.70, 0.0, 1.0))
        far = dict(tint=(lerp(g_tint[0] * 2.0, 0.205, dk), lerp(g_tint[1] * 2.0, 0.172, dk), lerp(g_tint[2] * 2.0, 0.130, dk)),
                   rough=0.08 + 0.30 * g_dirt)
        interior = dict(dirt=float(np.clip(0.25 + 0.62 * int_die + 0.10, 0.1, 1.2)), burn=0.0)
    elif cracked_intact:
        g_dirt = float(np.clip(0.18 + 0.52 * gdirt_die + 0.5 * gw, 0.10, 0.95))
        cracks = 0.42 + 0.34 * crack_die
        soot = 0.0
        dk = float(np.clip((g_dirt - 0.30) / 0.70, 0.0, 1.0))
        far = dict(tint=(lerp(g_tint[0] * 2.0, 0.205, dk), lerp(g_tint[1] * 2.0, 0.172, dk), lerp(g_tint[2] * 2.0, 0.130, dk)),
                   rough=0.08 + 0.30 * g_dirt)
        interior = dict(dirt=float(np.clip(0.25 + 0.62 * int_die, 0.1, 1.2)), burn=0.0)
    else:
        g_dirt = float(np.clip(0.06 + 0.84 * gdirt_die + gw, 0.02, 1.0))
        cracks = 0.0
        soot = 0.0
        dk = float(np.clip((g_dirt - 0.30) / 0.70, 0.0, 1.0))
        far = dict(tint=(lerp(g_tint[0] * 2.0, 0.205, dk), lerp(g_tint[1] * 2.0, 0.172, dk), lerp(g_tint[2] * 2.0, 0.130, dk)),
                   rough=0.08 + 0.30 * g_dirt)
        interior = dict(dirt=float(np.clip(0.25 + 0.62 * int_die, 0.1, 1.2)), burn=0.0)
    glass = dict(tint=g_tint, dirt=g_dirt, cracks=cracks, soot=soot)
    # the broken-glass parent (MI_VehicleGlass_Broken) defaults Cracks = 1.0, dirty = 0; we override; but burned,
    # cracked-intact and wrecked all use _Broken whose Cracks base is 1.0 * Cracks parameter = our value. OK.
    return dict(paint=paint, glass=glass, interior=interior, far=far, burn=burned, archetype=WEATHERS[weather],
                cracked_intact=bool(cracked_intact))


# ------------------------------------------------------------------ textures

class Tex:
    def __init__(self, name, srgb=False):
        im = Image.open(TEX / f"{name}.png").convert("RGBA")
        a = np.asarray(im).astype(np.float32) / 255.0
        if srgb:
            a[..., :3] = np.where(a[..., :3] <= 0.04045, a[..., :3] / 12.92, ((a[..., :3] + 0.055) / 1.055) ** 2.4)
        self.a = a
        self.h, self.w = a.shape[:2]

    def bilinear(self, u, v, wrap):
        a = self.a
        if wrap:
            x = (u % 1.0) * self.w - 0.5
            y = (v % 1.0) * self.h - 0.5
            x0 = np.floor(x).astype(np.int32)
            y0 = np.floor(y).astype(np.int32)
            fx = (x - x0)[:, None]
            fy = (y - y0)[:, None]
            x1 = x0 + 1
            y1 = y0 + 1
            x0m, x1m = x0 % self.w, x1 % self.w
            y0m, y1m = y0 % self.h, y1 % self.h
        else:
            x = np.clip(u, 0.0, 1.0) * self.w - 0.5
            y = np.clip(v, 0.0, 1.0) * self.h - 0.5
            x0 = np.floor(x).astype(np.int32)
            y0 = np.floor(y).astype(np.int32)
            fx = (x - x0)[:, None]
            fy = (y - y0)[:, None]
            x0m = np.clip(x0, 0, self.w - 1)
            x1m = np.clip(x0 + 1, 0, self.w - 1)
            y0m = np.clip(y0, 0, self.h - 1)
            y1m = np.clip(y0 + 1, 0, self.h - 1)
        c00 = a[y0m, x0m]
        c10 = a[y0m, x1m]
        c01 = a[y1m, x0m]
        c11 = a[y1m, x1m]
        return (c00 * (1 - fx) + c10 * fx) * (1 - fy) + (c01 * (1 - fx) + c11 * fx) * fy


def sat(x):
    return np.clip(x, 0.0, 1.0)


def lerp3(a, b, t):
    t = np.asarray(t, dtype=np.float32)
    if t.ndim == 1:
        t = t[:, None]
    return a * (1.0 - t) + b * t


class Shader:
    def __init__(self):
        self.trim_d = Tex("T_VehicleTrim_D", srgb=True)
        self.trim_orm = Tex("T_VehicleTrim_ORM")
        self.grunge = Tex("T_VehicleGrunge")
        self.detail = Tex("T_VehicleDetail")
        self.crack = Tex("T_VehicleGlassCrack")

    def paint(self, uv0, uv1, vc_r, vc_g, up, height, P):
        trim = self.trim_d.bilinear(uv1[:, 0], uv1[:, 1], False)
        orm = self.trim_orm.bilinear(uv1[:, 0], uv1[:, 1], False)
        g = self.grunge.bilinear(uv0[:, 0] * 0.55, uv0[:, 1] * 0.55, True)
        g2 = self.grunge.bilinear(uv0[:, 0] * 0.17 + 0.37, uv0[:, 1] * 0.17 + 0.37, True)
        g3 = self.grunge.bilinear(uv0[:, 0] * 0.9 + 0.2, uv0[:, 1] * 0.08, True)
        dt = self.detail.bilinear(uv0[:, 0] * 1.25, uv0[:, 1] * 1.25, True)
        colour = P["colour"]
        Dirt, Mud, Rust, Fade, Burn = P["dirt"], P["mud"], P["rust"], P["fade"], P["burn"]
        paint_mask = sat(orm[:, 3])
        side = 1.0 - up
        paint = lerp3(np.broadcast_to(colour, trim[:, :3].shape), trim[:, :3], trim[:, 3])
        paint = paint * (1.0 + (g2[:, 0:1] - 0.5) * 0.24 * (1.0 - trim[:, 3:4]))
        lum = paint @ np.array([0.30, 0.59, 0.11], dtype=np.float32)
        fade = sat(Fade * (0.18 + 0.82 * up * up) * (0.55 + 0.45 * g2[:, 3]) * 1.25)
        chalk = lerp3(np.stack([lum, lum, lum], 1), np.array([0.62, 0.60, 0.55], dtype=np.float32), 0.35) * 1.12 + 0.025
        paint = lerp3(paint, chalk, (fade * 0.55)[:, None])
        base = lerp3(trim[:, :3], paint, paint_mask[:, None])
        rough = orm[:, 1] * (1 - paint_mask) + (0.30 + 0.08 * g[:, 0] + 0.30 * fade) * paint_mask
        metal = orm[:, 2] * (1.0 - paint_mask)
        ao = orm[:, 0] * (0.35 + 0.65 * vc_g)
        rust = sat((vc_r * (0.45 + 1.1 * g[:, 2]) * (0.6 + Rust) - 0.42) * 3.2)
        rust = rust * (0.35 + 0.65 * paint_mask)
        rust_col = lerp3(np.broadcast_to(np.array([0.13, 0.05, 0.02], np.float32), base.shape),
                         np.array([0.40, 0.16, 0.05], np.float32), sat(g[:, 2:3] * 1.4 - 0.3))
        peel = sat((g[:, 3] - 1.0 + Fade * 0.45) * 2.2) * paint_mask
        base = lerp3(base, lerp3(base, np.array([0.36, 0.36, 0.34], np.float32), 0.7), (peel * 0.7)[:, None])
        low = sat(1.0 - height / 60.0)
        grime = sat(low * low * 1.1 + vc_r * 0.25 + (g[:, 1] - 0.5) * 0.5) * sat(0.25 + Mud) * side
        mud = sat((g[:, 1] * 0.9 + low * low * 1.3 + vc_r * 0.3 - 1.05 + Mud * 0.7) * 2.5) * side
        dust_k = 0.5 + 0.5 * paint_mask
        dust = sat((g[:, 0] * 0.8 + up * 0.6 + g2[:, 0] * 0.3 - 1.0 + Dirt * 0.9) * 0.8) * 0.7
        runs = sat(g3[:, 0] * 1.5 - 0.65 + Dirt * 0.5) * side * (0.35 + 0.65 * sat(height / 120.0)) * dust_k
        base = lerp3(base, rust_col, rust[:, None])
        dust_col = lerp3(base * 0.8, np.array([0.40, 0.35, 0.28], np.float32), 0.5)
        base = lerp3(base, dust_col, sat(dust * dust_k * 0.6 + runs * 0.3)[:, None])
        base = lerp3(base, np.array([0.11, 0.09, 0.07], np.float32), sat(grime * 0.55 + mud)[:, None])
        rough = rough * (1 - sat(rust + dust * dust_k * 0.8 + runs * 0.5 + grime * 0.6 + mud)) + 0.88 * sat(rust + dust * dust_k * 0.8 + runs * 0.5 + grime * 0.6 + mud)
        metal = metal * (1.0 - sat(rust + (dust * 0.6 + mud) * 0.8))
        b = sat(Burn)
        ash = sat(g[:, 0] * 1.3 + up * 0.7 - 0.85)
        patch = sat((g[:, 2] * 0.8 + g2[:, 3] * 0.6 + g3[:, 1] * 0.3 - 0.8) * 1.8)
        char_col = lerp3(np.broadcast_to(np.array([0.032, 0.029, 0.027], np.float32), base.shape),
                         np.array([0.30, 0.285, 0.27], np.float32), (ash * 0.85)[:, None])
        rust_burn = np.array([0.27, 0.10, 0.035], np.float32) * (0.55 + 0.9 * g2[:, 1:2])
        char_col = lerp3(char_col, rust_burn, sat(patch + sat(vc_r * 1.2) * 0.55)[:, None])
        char_col = char_col * (0.8 + 0.4 * dt[:, 3:4])
        burn_mask = sat(b * 2.0 - g2[:, 1] * 0.3)
        base = lerp3(base, char_col, burn_mask[:, None])
        rough = rough * (1 - burn_mask) + (0.93 * (1 - patch) + 0.55 * patch) * burn_mask
        metal = metal * (1.0 - burn_mask)
        coat = paint_mask * (1.0 - sat(rust + dust * dust_k * 0.9 + mud + grime * 0.5 + peel + burn_mask)) * (1.0 - fade * 0.55)
        coat_rough = 0.03 + 0.24 * fade + 0.14 * dt[:, 2] + 0.04 * g[:, 3]
        return base, rough, metal, coat, coat_rough

    def glass(self, uv0, up, n_dot_v, G):
        # GLASS_CODE with normal/view reduced to the Fresnel term from the side-on normal
        g = self.grunge.bilinear(uv0[:, 0] * 0.55, uv0[:, 1] * 0.55, True)
        ck = self.crack.bilinear(uv0[:, 0] * 0.9, uv0[:, 1] * 0.9, True)
        f = (1.0 - sat(np.abs(n_dot_v))) ** 3
        Dirt, Cracks, Soot = G["dirt"], G["cracks"], G["soot"]
        film = sat((g[:, 0] * 0.9 + ck[:, 1] * 0.5 - 0.55 + Dirt * 0.7) * 1.8)
        streak = ck[:, 2] * sat(Dirt * 1.2 - 0.25)
        crack = sat(ck[:, 0] * 1.6) * Cracks
        soot = sat(Soot)
        dirty = sat(film + streak * 0.4)
        opacity = sat(0.36 + 0.40 * f + dirty * 0.45 + crack * 0.45 + soot * 0.5)
        rough = 0.03 * (1 - sat(dirty + crack * 0.6 + soot)) + 0.55 * sat(dirty + crack * 0.6 + soot)
        spec = 0.75 * (1 - sat(dirty * 0.8 + soot)) + 0.3 * sat(dirty * 0.8 + soot)
        col = lerp3(np.broadcast_to(np.array(G["tint"], np.float32), g[:, :3].shape),
                    np.array([0.30, 0.26, 0.20], np.float32), (dirty * 0.85)[:, None])
        col = lerp3(col, np.array([0.8, 0.82, 0.8], np.float32), (crack * 0.6)[:, None])
        col = lerp3(col, np.array([0.02, 0.018, 0.016], np.float32), soot)
        return col, opacity, rough, spec, f

    def interior(self, uv0, uv1, I):
        c = self._cabin(uv1)
        g = self.grunge.bilinear(uv0[:, 0] * 0.7, uv0[:, 1] * 0.7, True)
        c = lerp3(c, np.array([0.24, 0.21, 0.17], np.float32), sat(g[:, 0] * 0.6 + I["dirt"] * 0.3 - 0.35)[:, None])
        b = sat(I["burn"] * 1.5 - g[:, 1] * 0.4)
        char = lerp3(np.broadcast_to(np.array([0.02, 0.018, 0.016], np.float32), c.shape),
                     np.array([0.14, 0.13, 0.12], np.float32), sat(g[:, 0] * 1.3 - 0.6)[:, None])
        c = lerp3(c, char, b[:, None])
        rough = 0.8 * (1 - b) + 0.95 * b
        return c, rough

    def _cabin(self, uv1):
        if not hasattr(self, "cabin"):
            self.cabin = Tex("T_VehicleInterior_D", srgb=True)
        return self.cabin.bilinear(uv1[:, 0], uv1[:, 1], False)[:, :3]


# ------------------------------------------------------------------ glb loading + rasteriser

def load_glb(path):
    data = Path(path).read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + n])
    rest = data[20 + n:]
    blob = rest[8:8 + struct.unpack_from("<I", rest, 0)[0]] if rest else b""
    return doc, blob


def accessor(doc, blob, i):
    a = doc["accessors"][i]
    v = doc["bufferViews"][a["bufferView"]]
    off = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    ct = {5120: "b", 5121: "B", 5122: "h", 5123: "H", 5125: "I", 5126: "f"}[a["componentType"]]
    nc = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    dt = np.dtype("<" + ct)
    stride = v.get("byteStride", dt.itemsize * nc)
    if stride == dt.itemsize * nc:
        arr = np.frombuffer(blob, dtype=dt, count=a["count"] * nc, offset=off).reshape(a["count"], nc)
    else:
        arr = np.frombuffer(blob, dtype=np.uint8, count=a["count"] * stride, offset=off).reshape(a["count"], stride)
        arr = arr[:, :dt.itemsize * nc].copy().view(dt).reshape(a["count"], nc)
    arr = arr.astype(np.float32)
    if a.get("normalized") and ct in ("B", "H"):
        arr /= (255.0 if ct == "B" else 65535.0)
    return arr


def load_model(name):
    doc, blob = load_glb(SRC / f"{name}.glb")
    prims = []
    for node in doc["nodes"]:
        if "mesh" not in node or node.get("name", "").startswith("UCX_"):
            continue
        for p in doc["meshes"][node["mesh"]]["primitives"]:
            mat = doc["materials"][p["material"]]["name"].lower()
            if mat.startswith("glass_far"):
                continue
            attrs = p["attributes"]
            idx = accessor(doc, blob, p["indices"]).astype(np.int32).reshape(-1, 3) if "indices" in p else \
                np.arange(len(accessor(doc, blob, attrs["POSITION"])), dtype=np.int32).reshape(-1, 3)
            prims.append(dict(
                mat=mat, tris=idx, pos=accessor(doc, blob, attrs["POSITION"]), nrm=accessor(doc, blob, attrs["NORMAL"]),
                uv0=accessor(doc, blob, attrs["TEXCOORD_0"]), uv1=accessor(doc, blob, attrs["TEXCOORD_1"]),
                col=accessor(doc, blob, attrs["COLOR_0"])[:, :2]))
    return prims


def render(prims, look, shader, W=620, H=250):
    """Orthographic side view from +X. Returns RGB float image (H,W,3) and per-pixel material masks."""
    allpos = np.concatenate([p["pos"] for p in prims])
    lo = allpos.min(0)
    hi = allpos.max(0)
    span_z = max(hi[2] - lo[2], 1e-3)
    span_y = max(hi[1] - lo[1], 1e-3)
    scale = min((W - 30) / span_z, (H - 30) / span_y)
    cx = (lo[2] + hi[2]) * 0.5
    cy = (lo[1] + hi[1]) * 0.5
    depth = np.full((H, W), -1e9, np.float32)
    mat_id = np.full((H, W), -1, np.int8)
    # interpolated attributes: uv0(2) uv1(2) vc(2) nrm(3) pos(3)
    NA = 12
    attrib = np.zeros((H, W, NA), np.float32)
    mat_order = []
    for p in prims:
        mat = "paint" if p["mat"].startswith(("paint", "trim")) else ("glass" if p["mat"].startswith("glass") else
                                                                     ("interior" if p["mat"].startswith("interior") else p["mat"]))
        is_trim = p["mat"].startswith("trim")
        mid = {"paint": 0, "trim": 1, "glass": 2, "interior": 3}.get(mat, -1)
        if mid < 0:
            continue
        V = np.concatenate([p["uv0"], p["uv1"], p["col"], p["nrm"], p["pos"]], axis=1).astype(np.float32)
        px = (p["pos"][:, 2] - cx) * scale + W * 0.5
        py = H * 0.5 - (p["pos"][:, 1] - cy) * scale
        depthv = p["pos"][:, 0]
        tri = p["tris"]
        for t in tri:
            x = px[t]; y = py[t]
            x0 = max(int(math.floor(x.min())), 0); x1 = min(int(math.ceil(x.max())), W - 1)
            y0 = max(int(math.floor(y.min())), 0); y1 = min(int(math.ceil(y.max())), H - 1)
            if x1 < x0 or y1 < y0:
                continue
            den = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
            if abs(den) < 1e-9:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1, dtype=np.float32) + 0.5, np.arange(y0, y1 + 1, dtype=np.float32) + 0.5)
            b0 = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / den
            b1 = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / den
            b2 = 1.0 - b0 - b1
            inside = (b0 >= -1e-4) & (b1 >= -1e-4) & (b2 >= -1e-4)
            if not inside.any():
                continue
            d = b0 * depthv[t[0]] + b1 * depthv[t[1]] + b2 * depthv[t[2]]
            sub = depth[y0:y1 + 1, x0:x1 + 1]
            upd = inside & (d > sub)
            if not upd.any():
                continue
            sub[upd] = d[upd]
            mat_id[y0:y1 + 1, x0:x1 + 1][upd] = mid
            src = t if is_trim is False else t
            tri_attr = V[t]
            a = (b0[..., None] * tri_attr[0] + b1[..., None] * tri_attr[1] + b2[..., None] * tri_attr[2])
            attrib[y0:y1 + 1, x0:x1 + 1][upd] = a[upd]
            # trim is selected by slot name, not by primitive material (LOD0 paint and trim share the M_VehiclePaint
            # instance); both evaluate the same shader, so paint/trim id distinction is only for stats
            if is_trim:
                mat_id[y0:y1 + 1, x0:x1 + 1][upd] = 1

    img = np.zeros((H, W, 3), np.float32)
    # overcast sky backdrop with a dark ground strip (like the city street)
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    sky = np.array([0.52, 0.56, 0.60], np.float32) * (0.9 + 0.2 * yy[..., None])
    img[:] = sky
    ground_y = int(H * 0.5 - (0.0 - cy) * scale) if cy < 0 else H - 12
    ground_y = int(np.clip(H * 0.5 - (0.0 - cy) * scale, 0, H))
    img[ground_y:, :, :] = np.array([0.24, 0.24, 0.25], np.float32)

    L = np.array([0.30, 0.78, 0.55], np.float32); L /= np.linalg.norm(L)
    Vdir = np.array([1.0, 0.0, 0.0], np.float32)
    stat = {}
    for mid, name in ((0, "paint"), (1, "trim"), (2, "glass"), (3, "interior")):
        m = mat_id == mid
        n = int(m.sum())
        if n == 0:
            continue
        a = attrib[m]
        uv0, uv1, vc, nrm, pos = a[:, 0:2], a[:, 2:4], a[:, 4:6], a[:, 6:9], a[:, 9:12]
        nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-6)
        n_dot_l = np.clip(nrm @ L, 0.0, 1.0)
        n_dot_v = np.clip(nrm @ Vdir, 0.0, 1.0)
        # reflected sky: cheap hemisphere
        refl_y = 2.0 * nrm[:, 1] * n_dot_v - Vdir[1]
        sky_k = np.clip(refl_y * 0.5 + 0.5, 0.0, 1.0)
        env = (np.array([0.30, 0.30, 0.31], np.float32) * (1 - sky_k[:, None]) +
               np.array([0.62, 0.68, 0.75], np.float32) * sky_k[:, None])
        fres = 0.04 + 0.96 * (1.0 - n_dot_v) ** 5
        amb = 0.42 + 0.20 * np.clip(nrm[:, 1], -1, 1)
        key = 0.95 * n_dot_l
        if name in ("paint", "trim"):
            P = look["paint"]
            base, rough, metal, coat, coat_rough = shader.paint(uv0, uv1, vc[:, 0], vc[:, 1], np.clip(nrm[:, 1], 0, 1),
                                                                pos[:, 1] * 100.0, P)
            diff = base * (1 - metal[:, None]) * (amb + key)[:, None]
            f0 = 0.04 * (1 - metal[:, None]) + base * metal[:, None]
            spec = env * (f0 * (1.0 - rough[:, None] * 0.85) + 0.06 * (1 - rough[:, None]) ** 3 * (n_dot_l ** 8)[:, None])
            coat_spec = coat[:, None] * (env * (0.04 + 0.96 * fres[:, None]) * (1.0 - coat_rough[:, None] * 0.8) +
                                         0.25 * (n_dot_l ** 24)[:, None] * (1 - coat_rough[:, None]))
            col = diff * (0.75 + 0.25 * np.ones_like(amb))[:, None] + spec + coat_spec
            if name == "paint":
                stat["paint"] = dict(base=float(base.mean()), rough=float(rough.mean()), coat=float(coat.mean()),
                                     lum=float(base.mean(1).mean()))
            else:
                stat["trim"] = dict(base=float(base.mean()), metal=float(metal.mean()), rough=float(rough.mean()))
        elif name == "glass":
            G = look["glass"]
            col_g, opacity, rough, spec, f = shader.glass(uv0, np.clip(nrm[:, 1], 0, 1), n_dot_v, G)
            behind = np.array([0.06, 0.06, 0.065], np.float32)
            lit = col_g * (0.45 + 0.55 * np.clip(nrm[:, 1], 0, 1) + 0.3 * n_dot_l)[:, None]
            refl = env * (spec * (0.10 + 0.90 * f) * (1.0 - rough * 0.8))[:, None]
            col = lit * opacity[:, None] + behind * (1 - opacity[:, None]) + refl
            stat["glass"] = dict(opacity=float(opacity.mean()), rough=float(rough.mean()), dirt=float(look["glass"]["dirt"]))
        else:
            c, rough = shader.interior(uv0, uv1, look["interior"])
            col = c * (0.35 + 0.55 * amb)[:, None]
            stat["interior"] = dict(lum=float(c.mean()))
        img[m] = np.clip(col, 0.0, 4.0)
    # filmic-ish tonemap + gamma
    img = 1.0 - np.exp(-img * 1.35)
    img = np.clip(img, 0.0, 1.0) ** (1.0 / 2.2)
    info = dict(stat=stat, mat_coverage={n: float((mat_id == i).mean()) for i, n in enumerate(("paint", "trim", "glass", "interior"))})
    return (img * 255).astype(np.uint8), info


# ------------------------------------------------------------------ stats

def stats(keys=1500):
    rng = np.random.default_rng(342)
    families = ["sedan", "sedan", "sedan", "sedan", "pickup", "pickup", "suv4x4", "suv4x4", "van", "van", "van",
                "taxi", "police", "ambulance", "firetruck", "bus", "military_truck"]
    out = {"families": {}, "old": {}, "new": {}}
    for fam in sorted(set(families)):
        out["families"][fam] = {}
    olds, news = [], []
    for i in range(keys):
        fam = families[int(rng.integers(len(families)))]
        state = ["intact", "intact", "crashed", "burned"][int(rng.integers(4))] if fam not in ("military_truck",) else "intact"
        model = f"{fam}_{state}"
        key = f"veh_{i:05d}"
        lo = look_old(model, key)
        ln = look_new(model, key, rolled=False)
        olds.append(lo); news.append(ln)
        for tag, lk in (("old", lo), ("new", ln)):
            p = lk["paint"]
            out[tag].setdefault("dirt", []).append(p["dirt"])
            out[tag].setdefault("mud", []).append(p["mud"])
            out[tag].setdefault("rust", []).append(p["rust"])
            out[tag].setdefault("fade", []).append(p["fade"])
            out[tag].setdefault("glass_dirt", []).append(lk["glass"]["dirt"])
            out[tag].setdefault("glass_opacity_proxy", []).append(lk["glass"]["dirt"])
            if tag == "new":
                out["families"][fam].setdefault("archetypes", {})
                a = lk["archetype"]
                out["families"][fam]["archetypes"][a] = out["families"][fam]["archetypes"].get(a, 0) + 1
                out["families"][fam]["cracked_intact"] = out["families"][fam].get("cracked_intact", 0) + int(lk.get("cracked_intact", False))
    summary = {}
    for tag in ("old", "new"):
        summary[tag] = {}
        for k, v in out[tag].items():
            if k == "glass_opacity_proxy":
                continue
            v = np.array(v)
            summary[tag][k] = dict(mean=round(float(v.mean()), 3), p10=round(float(np.percentile(v, 10)), 3),
                                   p50=round(float(np.percentile(v, 50)), 3), p90=round(float(np.percentile(v, 90)), 3),
                                   min=round(float(v.min()), 3), max=round(float(v.max()), 3))
    return dict(summary=summary, families=out["families"])


# ------------------------------------------------------------------ preview

PREVIEW = [
    # (key, model, rolled)
    ("P342-sedan-01", "sedan_intact", False),
    ("P342-sedan-02", "sedan_intact", False),
    ("P342-sedan-03", "sedan_crashed", False),
    ("P342-sedan-04", "sedan_intact", False),
    ("P342-pickup-01", "pickup_intact", False),
    ("P342-pickup-02", "pickup_crashed", False),
    ("P342-suv-01", "suv4x4_intact", False),
    ("P342-van-01", "van_intact", False),
    ("P342-van-02", "van_burned", False),
    ("P342-taxi-01", "taxi_intact", False),
    ("P342-police-01", "police_intact", False),
    ("P342-bus-01", "bus_intact", False),
]


def choose_preview(n_per=3):
    """Pick keys that between them cover every archetype for the sedan, so the sheet shows the spread."""
    rng = np.random.default_rng(7)
    chosen = []
    seen = set()
    for i in range(400):
        key = f"P342-{i:03d}"
        ln = look_new("sedan_intact", key)
        if ln["archetype"] not in seen:
            seen.add(ln["archetype"])
            chosen.append((key, "sedan_intact", False))
        if len(chosen) >= 6:
            break
    for fam, state in (("pickup", "intact"), ("pickup", "crashed"), ("suv4x4", "intact"), ("van", "intact"),
                       ("taxi", "intact"), ("police", "intact"), ("van", "burned"), ("bus", "intact")):
        chosen.append((f"P342-{fam}-{state}", f"{fam}_{state}", False))
    return chosen


def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.ndarray):
        return [round(float(v), 4) for v in o.ravel()]
    if isinstance(o, (np.floating, np.integer)):
        return round(float(o), 4)
    return o


def render_sheet(items, path, title):
    shader = Shader()
    cache = {}
    rows = []
    panel_stats = []
    for key, model, rolled in items:
        if model not in cache:
            cache[model] = load_model(model)
        lo = look_old(model, key)
        ln = look_new(model, key, rolled=rolled)
        img_o, st_o = render(cache[model], lo, shader)
        img_n, st_n = render(cache[model], ln, shader)
        rows.append((f"{key}  |  OLD: glass dirt {lo['glass']['dirt']:.2f}", img_o))
        if model.endswith("_burned"):
            desc = "NEW: burned (charred instance) glass soot %.2f cracks %.2f" % (ln["glass"]["soot"], ln["glass"]["cracks"])
        else:
            desc = (f"NEW: {ln['archetype']}  Dirt {ln['paint']['dirt']:.2f} Mud {ln['paint']['mud']:.2f} "
                    f"Rust {ln['paint']['rust']:.2f} Fade {ln['paint']['fade']:.2f}  glass {ln['glass']['dirt']:.2f}"
                    + ("  cracked-intact" if ln.get("cracked_intact") else "")
                    + ("  colour #%02x%02x%02x" % tuple(int(round(float(c) ** (1 / 2.2) * 255)) for c in ln["paint"]["colour"])))
        rows.append((f"{model}  |  " + desc, img_n))
        panel_stats.append(dict(key=key, model=model, old=lo, new=ln, old_eval=st_o, new_eval=st_n))
    W = rows[0][1].shape[1]
    H = rows[0][1].shape[0]
    bar = 20
    sheet = np.zeros((len(rows) * (H + bar) + 26, W * 2 + 8, 3), np.uint8)
    sheet[:] = 24
    im = Image.fromarray(sheet)
    dr = ImageDraw.Draw(im)
    dr.text((6, 6), title, fill=(235, 235, 235))
    for i, (label, img) in enumerate(rows):
        y = 26 + i * (H + bar)
        col = 0 if i % 2 == 0 else W + 8
        im.paste(Image.fromarray(img), (col, y + bar))
        dr.text((col + 4, y + 5), label[:96], fill=(225, 225, 225) if i % 2 else (190, 190, 190))
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)
    return panel_stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--render", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.stats:
        st = stats()
        (OUT / "stats.json").write_text(json.dumps(st, indent=1), encoding="utf-8")
        lines = ["# P342 look simulator stats", "", "## Old vs new parameter distribution (1500 random wreck keys)", "",
                 "| param | old mean [p10..p90] | new mean [p10..p90] |", "|---|---|---|"]
        for k in ("dirt", "mud", "rust", "fade", "glass_dirt"):
            o = st["summary"]["old"][k]; n = st["summary"]["new"][k]
            lines.append(f"| {k} | {o['mean']} [{o['p10']}..{o['p90']}] | {n['mean']} [{n['p10']}..{n['p90']}] |")
        lines += ["", "## New weathering archetypes by family", "", "| family | archetypes | cracked intact |", "|---|---|---|"]
        for fam, d in st["families"].items():
            lines.append(f"| {fam} | {d.get('archetypes', {})} | {d.get('cracked_intact', 0)} |")
        (OUT / "stats.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\n".join(lines))
    if args.render:
        items = choose_preview()
        all_ps = []
        per_sheet = 3
        for si in range(0, len(items), per_sheet):
            chunk = items[si:si + per_sheet]
            dst = OUT / f"look_{si // per_sheet + 1:02d}.png"
            ps = render_sheet(chunk, dst, f"P342 vehicle look simulator (offline approx of M_VehiclePaint/Glass): OLD vs NEW  [{si // per_sheet + 1}]")
            all_ps.extend(ps)
            print("wrote", dst)
        for old in OUT.glob("look_before_after_*.png"):
            old.unlink()
        (OUT / "preview_eval.json").write_text(json.dumps(clean(all_ps), indent=1), encoding="utf-8")
        old_eval = OUT / "preview_eval_1.json"
        if old_eval.exists():
            old_eval.unlink()


if __name__ == "__main__":
    main()
