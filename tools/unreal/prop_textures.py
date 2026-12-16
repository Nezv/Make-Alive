"""The furniture's tiling textures (S133, wave 2 of S107): six surfaces, three pictures each, made here and not painted.

    python tools/unreal/prop_textures.py [folder]        default assets/props/textures (deterministic: the same bytes every run)
    python tools/unreal/prop_textures.py --audit [md]     UV check of every assets/props/*.glb against props.json (P007)
    python tools/unreal/prop_textures.py --sheet out.png  one picture of the six (colour, normal, roughness / metal / AO)

Every surface tiles (the noise is made in the frequency domain, so its edges meet) and is looked up with the props' own UVs, which
are in metres (tools/P168_Props_WaveThree/props/common.py `_box_uv`): `TILE_M` says how many metres one tile covers. Per surface:

    <kind>_c.png   colour, sRGB: neutral and worn, a little dirty (SPECS 6.12, the grimy night rooms)
    <kind>_n.png   normal map, Unreal's way (green down), from a height made with it
    <kind>_m.png   linear mask: R roughness, G metallic, B ambient occlusion (the cavities: grain, pores, weave, scratches)

The colour's average is the grey tone of tools/P168_Props_WaveThree/props/common.py `SLOTS` for that kind, lifted a little where the game's night light
is darker than the studio light of the Blender sheets, so a prop keeps its look from one to the other. No random seed changes
between runs: the same files come out every time.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter1d

ROOT = Path(__file__).resolve().parents[2]
KINDS = ["wood", "fabric", "paper", "metal", "plastic", "enamel"]
# metres one tile covers, and the size in pixels
TILE_M = {"wood": 1.2, "fabric": 0.4, "paper": 0.6, "metal": 0.7, "plastic": 0.3, "enamel": 1.0}
SIZE = {"wood": 1024, "fabric": 1024, "paper": 512, "metal": 1024, "plastic": 512, "enamel": 1024}


def noise(n, seed, beta=2.0, fx=1.0, fy=1.0):
    """Tiling noise, zero mean and unit spread. beta: how much the large shapes win (0 is grain, 3 is clouds). fx and fy below 1
    stretch the shapes along that axis: fx 0.05 makes streaks that run along x (long in x, thin in y)."""
    rng = np.random.default_rng(seed)
    f = np.fft.fft2(rng.standard_normal((n, n)))
    kx = np.fft.fftfreq(n)[None, :] * n
    ky = np.fft.fftfreq(n)[:, None] * n
    k = np.sqrt((kx / fx) ** 2 + (ky / fy) ** 2)
    k[0, 0] = 1.0
    f *= np.maximum(k, 0.5) ** (-beta / 2.0)  # (an axis with a small f is penalised hard: the shapes grow long along it)
    f[0, 0] = 0.0
    out = np.fft.ifft2(f).real
    return (out - out.mean()) / (out.std() + 1e-9)


def streak(n, seed, sx, sy=0.7):
    """Tiling streaks along x: white noise blurred sx pixels along x and sy across, zero mean and unit spread."""
    a = np.random.default_rng(seed).standard_normal((n, n))
    a = gaussian_filter1d(a, sx, axis=1, mode="wrap")
    a = gaussian_filter1d(a, sy, axis=0, mode="wrap")
    return (a - a.mean()) / (a.std() + 1e-9)


def unit(x, lo=-2.5, hi=2.5):
    """Noise to 0..1."""
    return np.clip((x - lo) / (hi - lo), 0.0, 1.0)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def normal_of(h, strength):
    """A tangent-space normal map from a height (in 0..1): +x to the right, +y DOWN the picture, as Unreal reads it."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    n = np.stack([-dx * strength, -dy * strength, np.ones_like(h)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def srgb(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def tint(mean, tone):
    """A colour (linear) whose luminance is `mean` and whose hue is `tone` (rgb, any scale)."""
    tone = np.asarray(tone, dtype=float)
    return tone * (mean / (tone @ [0.2126, 0.7152, 0.0722]))


def pack(colour, normal, mask):
    """colour: linear rgb 0..1 (n, n, 3); normal: 0..1; mask: R roughness, G metallic, B AO (n, n, 3)."""
    return (Image.fromarray((srgb(colour) * 255 + 0.5).astype(np.uint8)),
            Image.fromarray((np.clip(normal, 0, 1) * 255 + 0.5).astype(np.uint8)),
            Image.fromarray((np.clip(mask, 0, 1) * 255 + 0.5).astype(np.uint8)))


def wood(n=1024):
    y = np.arange(n)[:, None] / n
    warp = noise(n, 11, 3.0, 0.15, 1.0)  # the rings wander slowly along the board
    rings = 0.5 + 0.5 * np.sin(2 * np.pi * (9 * y + 0.5 * warp))  # boards along x: the rings run along it
    grain = noise(n, 12, 1.0, 0.025, 1.0)  # long fine streaks
    fine = noise(n, 13, 0.4, 0.012, 1.0)
    pores = smooth(1.2, 2.2, noise(n, 14, 0.0, 0.05, 1.0))  # short dark flecks along the grain
    blotch = noise(n, 15, 3.0)
    dirt = unit(noise(n, 16, 2.4), -1.5, 2.5)
    light = np.array([0.30, 0.205, 0.130])
    dark = np.array([0.150, 0.095, 0.058])
    t = np.clip(0.28 * rings + 0.42 * unit(grain) + 0.14 * unit(blotch) + 0.2 * unit(fine), 0, 1)[..., None]
    col = dark + (light - dark) * t
    col = col * (1 - 0.4 * pores[..., None]) * (0.8 + 0.25 * (1 - dirt))[..., None]
    col *= 0.17 / (col @ [0.2126, 0.7152, 0.0722]).mean()
    h = 0.3 * rings + 0.5 * unit(grain) + 0.4 * unit(fine) - 0.7 * pores
    rough = np.clip(0.50 + 0.18 * unit(grain) + 0.12 * rings + 0.2 * dirt + 0.1 * pores, 0.35, 0.92)
    ao = np.clip(1.0 - 0.6 * pores - 0.2 * (1 - unit(grain)) - 0.1 * smooth(0.55, 1, 1 - rings), 0, 1)
    return pack(col, normal_of(h, 5.0), np.stack([rough, np.zeros_like(rough), ao], -1))


def fabric(n=1024, cell=16):
    yy, xx = np.mgrid[0:n, 0:n]
    px = (xx % (2 * cell)) / (2 * cell)
    py = (yy % (2 * cell)) / (2 * cell)
    over = (((xx // cell) + (yy // cell)) % 2) == 0  # which thread is on top, a plain weave
    hx = 0.5 + 0.5 * np.cos(2 * np.pi * px * 1.0 + np.pi)  # a thread along y crossing at x
    hy = 0.5 + 0.5 * np.cos(2 * np.pi * py * 1.0 + np.pi)
    # each thread is a cylinder: high in the middle of its cell, low at the edges
    cx = np.sin(np.pi * ((xx % cell) + 0.5) / cell)
    cy = np.sin(np.pi * ((yy % cell) + 0.5) / cell)
    h = np.where(over, 0.55 + 0.45 * cx, 0.55 + 0.45 * cy) * (1.0 - 0.0 * (hx + hy))
    thread = noise(n, 21, 0.2)  # every thread a little different
    fuzz = noise(n, 22, 0.6)
    h = h + 0.07 * fuzz
    wear = unit(noise(n, 23, 3.0))  # rubbed and stained, in patches
    dirt = unit(noise(n, 24, 2.6), -1.0, 2.8)
    base = tint(0.27, [0.27, 0.25, 0.23])  # warm grey, as in SPECS 5.23's neutral palette
    var = 0.86 + 0.28 * unit(thread)[..., None]
    col = base * var * (0.62 + 0.55 * wear[..., None]) * (1.15 - 0.4 * dirt[..., None])
    col = col * (0.72 + 0.4 * h[..., None])  # the weave shows in the colour: threads light, the gaps between dark
    col *= 0.30 / (col @ [0.2126, 0.7152, 0.0722]).mean()
    gap = 1.0 - np.minimum(cx, cy) ** 0.5
    ao = np.clip(1.0 - 0.55 * gap - 0.10 * (1 - wear), 0, 1)
    rough = np.clip(0.9 - 0.12 * wear + 0.04 * fuzz, 0.7, 1.0)
    return pack(col, normal_of(h, 3.2), np.stack([rough, np.zeros_like(rough), ao], -1))


def paper(n=512):
    fibre = noise(n, 31, 1.0)
    fibre_x = noise(n, 32, 0.8, 0.12, 1.0)
    fibre_y = noise(n, 33, 0.8, 1.0, 0.12)
    stain = smooth(0.5, 1.8, noise(n, 34, 3.2))
    foxing = smooth(1.9, 2.6, noise(n, 35, 0.6))  # small brown specks
    dirt = unit(noise(n, 36, 2.8), -1.5, 2.6)
    base = tint(0.50, [0.52, 0.49, 0.43])
    col = base * (0.93 + 0.07 * unit(fibre)[..., None]) * (1 - 0.32 * stain[..., None]) * (1 - 0.35 * foxing[..., None])
    col *= (1.0 - 0.25 * dirt[..., None])
    col *= 0.52 / (col @ [0.2126, 0.7152, 0.0722]).mean()
    h = 0.5 * unit(fibre) + 0.3 * unit(fibre_x) + 0.3 * unit(fibre_y)
    rough = np.clip(0.78 + 0.1 * dirt + 0.04 * fibre, 0.6, 0.95)
    ao = np.clip(1.0 - 0.15 * (1 - unit(fibre)), 0, 1)
    return pack(col, normal_of(h, 1.6), np.stack([rough, np.zeros_like(rough), ao], -1))


def metal(n=1024):
    brush = streak(n, 41, 70, 0.8)  # brushed along x
    brush2 = streak(n, 42, 18, 0.6)
    scratch = smooth(2.0, 3.0, noise(n, 43, -0.3, 0.02, 1.0))  # a few long scratches
    wear = smooth(-0.2, 1.2, noise(n, 44, 3.0))  # where hands wore it clean
    grime = unit(noise(n, 45, 2.6), -1.2, 2.6)
    spots = smooth(2.1, 3.0, noise(n, 46, 0.4))  # small dark corrosion spots
    base = tint(0.30, [0.30, 0.31, 0.32])
    col = base * (0.7 + 0.5 * unit(brush)[..., None] + 0.15 * unit(brush2)[..., None]) * (1.0 + 0.2 * wear[..., None]) * (1.0 - 0.22 * grime[..., None])
    col = col * (1 - 0.5 * spots[..., None]) + 0.35 * scratch[..., None] * base
    col *= 0.30 / (col @ [0.2126, 0.7152, 0.0722]).mean()
    h = 0.5 * unit(brush) + 0.35 * unit(brush2) - 0.5 * scratch - 0.3 * spots
    rough = np.clip(0.34 + 0.16 * unit(brush) + 0.30 * grime + 0.14 * scratch - 0.1 * wear + 0.2 * spots, 0.18, 0.9)
    metallic = np.clip(0.92 - 0.35 * grime - 0.5 * spots, 0.35, 1.0)
    ao = np.clip(1.0 - 0.25 * grime - 0.3 * spots, 0, 1)
    return pack(col, normal_of(h, 2.4), np.stack([rough, metallic, ao], -1))


def plastic(n=512):
    peel = noise(n, 51, 0.2)  # the moulding's fine texture
    mould = noise(n, 52, 2.0)
    scuff = smooth(1.9, 2.8, noise(n, 53, -0.2, 0.05, 0.6))  # light scuffs
    dust = unit(noise(n, 54, 2.8), -1.2, 2.6)
    base = tint(0.085, [0.085, 0.085, 0.09])
    col = base * (0.88 + 0.22 * unit(mould)[..., None]) * (1.0 + 1.1 * dust[..., None] * 0.35) + 0.07 * scuff[..., None]
    col *= 0.10 / (col @ [0.2126, 0.7152, 0.0722]).mean()
    h = 0.45 * unit(peel) + 0.3 * unit(mould) - 0.2 * scuff
    rough = np.clip(0.42 + 0.12 * unit(peel) + 0.2 * dust + 0.15 * scuff, 0.3, 0.85)
    ao = np.clip(1.0 - 0.12 * (1 - unit(peel)), 0, 1)
    return pack(col, normal_of(h, 1.4), np.stack([rough, np.zeros_like(rough), ao], -1))


def enamel(n=1024):
    peel = noise(n, 61, 0.7)  # orange peel
    drips = noise(n, 62, 1.5, 1.0, 0.03)  # vertical streaks of grime
    stain = unit(noise(n, 63, 3.0), -1.4, 2.4)
    chips = smooth(2.9, 3.5, noise(n, 64, 0.9))  # a few tiny chips down to the dark metal
    spots = smooth(1.8, 2.8, noise(n, 65, 0.5))
    scratch = smooth(2.2, 3.1, noise(n, 66, -0.2, 0.03, 0.9))
    base = tint(0.58, [0.60, 0.58, 0.54])
    col = base * (1 - 0.35 * unit(drips)[..., None] * stain[..., None]) * (1 - 0.30 * stain[..., None] * 0.7)
    col = col * (1 - 0.18 * spots[..., None]) * (0.96 + 0.06 * unit(peel)[..., None])
    col = col * (1 - chips[..., None]) + tint(0.05, [0.05, 0.05, 0.055]) * chips[..., None]
    col *= 0.60 / (col @ [0.2126, 0.7152, 0.0722]).mean()
    h = 0.35 * unit(peel) - 0.9 * chips - 0.25 * scratch
    rough = np.clip(0.20 + 0.34 * stain * unit(drips) + 0.12 * spots + 0.18 * scratch + 0.1 * (1 - unit(peel)), 0.12, 0.8)
    ao = np.clip(1.0 - 0.35 * chips - 0.18 * stain * unit(drips), 0, 1)
    return pack(col, normal_of(h, 1.1), np.stack([rough, np.zeros_like(rough), ao], -1))


MAKE = {"wood": wood, "fabric": fabric, "paper": paper, "metal": metal, "plastic": plastic, "enamel": enamel}


def write(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for kind in KINDS:
        c, nrm, m = MAKE[kind](SIZE[kind])
        for tag, img in (("c", c), ("n", nrm), ("m", m)):
            img.save(folder / f"{kind}_{tag}.png", optimize=True)
        out[kind] = (c, nrm, m)
    return out


def sheet(path, made):
    """One picture of the six: colour, normal, roughness / metal / AO, each 256 px, tiled twice to show the seams."""
    t = 256
    img = Image.new("RGB", (t * 3 * 2, t * len(KINDS)), (20, 20, 20))
    for row, kind in enumerate(KINDS):
        for col, im in enumerate(made[kind]):
            tiled = Image.new("RGB", (im.width * 2, im.height * 2))
            for dx in (0, im.width):
                for dy in (0, im.height):
                    tiled.paste(im, (dx, dy))
            img.paste(tiled.resize((t * 2, t * 2)).crop((0, 0, t * 2, t)), (col * t * 2, row * t))
    img.save(path)


_NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
_DTYPE = {5120: "i1", 5121: "u1", 5122: "i2", 5123: "u2", 5125: "u4", 5126: "f4"}


def _glb(path):
    data = Path(path).read_bytes()
    jlen = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + jlen])
    off = 20 + jlen + 8
    return doc, data[off:]


def _acc(doc, blob, i):
    a = doc["accessors"][i]
    bv = doc["bufferViews"][a["bufferView"]]
    n = _NCOMP[a["type"]]
    dt = np.dtype(_DTYPE[a["componentType"]])
    stride = bv.get("byteStride") or n * dt.itemsize
    start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    raw = np.frombuffer(blob, np.uint8, count=stride * (a["count"] - 1) + n * dt.itemsize, offset=start)
    rows = np.lib.stride_tricks.as_strided(raw, (a["count"], n * dt.itemsize), (stride, 1))
    out = np.ascontiguousarray(rows).view(dt).reshape(a["count"], n)
    if a.get("normalized"):
        out = out / float(np.iinfo(dt).max)
    return out.astype(np.float64)


def audit_glb(path):
    """Per seen primitive: the material (slot) name, whether it has UVs, the UV density (UV area / surface area, 1.0 = one UV unit
    per metre; the props' `_box_uv` gives 1) and the UV extent. The unseen `*col` collision meshes are skipped."""
    doc, blob = _glb(path)
    rows = []
    for node in doc.get("nodes", []):
        if "mesh" not in node or node.get("name", "").lower().endswith(("col", "colonly")):
            continue
        scale = np.array(node.get("scale", [1, 1, 1]), float)
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            mat = doc["materials"][prim["material"]]["name"] if "material" in prim else "(none)"
            pos = _acc(doc, blob, prim["attributes"]["POSITION"]) * scale
            idx = _acc(doc, blob, prim["indices"]).astype(int).ravel() if "indices" in prim else np.arange(len(pos))
            tri = idx[:len(idx) // 3 * 3].reshape(-1, 3)
            if "TEXCOORD_0" not in prim["attributes"]:
                rows.append((node.get("name", "?"), mat, False, len(tri), 0.0, 0.0, 0.0, 0.0))
                continue
            uv = _acc(doc, blob, prim["attributes"]["TEXCOORD_0"])
            a3 = 0.5 * np.linalg.norm(np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]]), axis=1)
            d1, d2 = uv[tri[:, 1]] - uv[tri[:, 0]], uv[tri[:, 2]] - uv[tri[:, 0]]
            a2 = 0.5 * np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0])
            ok = a3 > 1e-9
            dens = np.sqrt(a2[ok] / a3[ok]) if ok.any() else np.zeros(1)
            w = a3[ok] / a3[ok].sum() if ok.any() else np.ones(1)
            order = np.argsort(dens)
            med = float(dens[order][np.searchsorted(np.cumsum(w[order]), 0.5)])  # area-weighted median
            bad = float(w[(dens < 0.5) | (dens > 2.0)].sum())  # share of the surface off by more than 2x
            rows.append((node.get("name", "?"), mat, True, len(tri), med, bad, float(np.abs(uv).max()), float(np.isfinite(uv).all())))
    return rows


def audit(md_path):
    props = json.loads((ROOT / "assets/props/props.json").read_text(encoding="utf-8"))
    files = sorted((ROOT / "assets/props").glob("*.glb"))
    ids = {p["id"]: p for p in props}
    lines, issues, kinds_seen = [], [], {}
    n_prim = n_uv = 0
    worst = []
    glb_slots = {}
    for f in files:
        rows = audit_glb(f)
        slots = set()
        for node, mat, has_uv, ntri, med, bad, ext, finite in rows:
            n_prim += 1
            n_uv += has_uv
            slots.add(mat)
            if not has_uv:
                issues.append(f"{f.name}: `{node}` ({mat}) has NO UVs")
            elif not finite:
                issues.append(f"{f.name}: `{node}` has non-finite UVs")
            elif not 0.8 <= med <= 1.25 or bad > 0.1:
                issues.append(f"{f.name}: `{node}` ({mat}) UV density median {med:.2f}, {bad:.0%} of area off by >2x")
            if has_uv:
                worst.append((bad, med, f.name, node, mat))
        glb_slots[f.stem] = slots
    missing = sorted(set(ids) - set(glb_slots))
    extra = sorted(set(glb_slots) - set(ids))
    slot_mismatch = []
    for pid, p in ids.items():
        if pid in glb_slots and set(p["slots"]) != glb_slots[pid]:
            slot_mismatch.append(f"{pid}: props.json {sorted(p['slots'])} vs glb {sorted(glb_slots[pid])}")
    all_slots = sorted({s for p in props for s in p["slots"]})
    count = {k: sum(k in p["slots"] for p in props) for k in all_slots}
    pair_bad = [pid for pid, p in ids.items() if p["pair"] and (p["pair"] not in ids or ids[p["pair"]]["pair"] != pid)]
    unmapped = [s for s in all_slots if s not in KINDS]
    folder = ROOT / "assets/props/textures"
    have = {k: all((folder / f"{k}_{t}.png").exists() for t in "cnm") for k in KINDS}
    worst.sort(reverse=True)
    out = ["# UV and texture audit of the furniture (P007, S133 wave 2)", "",
           "Made by `python tools/unreal/prop_textures.py --audit`; read `tools/P168_Props_WaveThree/props/common.py` `_box_uv` for how the UVs are made.", "",
           f"- GLBs: **{len(files)}** (props.json lists {len(props)}); missing from disk: {missing or 'none'}; not in props.json: {extra or 'none'}",
           f"- Seen primitives: **{n_prim}**, with TEXCOORD_0: **{n_uv}**" + ("" if n_uv == n_prim else f" ({n_prim - n_uv} WITHOUT)"),
           f"- Open/closed pairs consistent: **{'yes' if not pair_bad else pair_bad}**",
           f"- props.json slot kinds: {', '.join(f'`{k}` ({count[k]} props)' for k in all_slots)}",
           f"- Slot kinds without a texture set: **{unmapped or 'none'}** (`MP2_<slot>` falls back to plastic for any unknown name)",
           f"- props.json slots vs the GLB's material names: **{'all match' if not slot_mismatch else str(len(slot_mismatch)) + ' differ'}**",
           f"- UV density = sqrt(UV area / surface area), area-weighted median per mesh; the `_box_uv` contract is 1.0 (UVs in metres, so a texture's `TILE_M` is its real size). Flagged: median outside 0.8-1.25 or more than 10% of the area off by >2x.",
           "", "## Texture sets (`assets/props/textures/<slot>_c|n|m.png`)", "",
           "| slot | size px | tile m | texel density px/m | files |", "|---|---|---|---|---|"]
    for k in KINDS:
        out.append(f"| {k} | {SIZE[k]} | {TILE_M[k]} | {SIZE[k] / TILE_M[k]:.0f} | {'present' if have[k] else '**MISSING**'} |")
    out += ["", "`_c` colour (sRGB), `_n` normal (Unreal, green down), `_m` R roughness, G metallic, B AO. All numpy, own code, seeded: no external asset.", ""]
    out += ["## Result", ""]
    out += [f"- {i}" for i in issues + slot_mismatch] or ["- No prop lacks UVs; every mesh is metre-scaled; every slot maps to a texture set."]
    out += ["", "## Fallback if a prop ever lacks UVs", "",
            "Regenerate it with `tools/P168_Props_WaveThree/props` (`_box_uv` runs in `build()` for every part). A mesh imported without UVs would be fixed in Blender by a "
            "world-aligned box projection in metres (the same function), never by stretching a unit-square UV: the tile sizes above assume 1 UV unit = 1 m.", "",
            "## Worst five by off-density area", "", "| share off | median | file | node | slot |", "|---|---|---|---|---|"]
    out += [f"| {b:.1%} | {m:.2f} | {f} | {n} | {s} |" for b, m, f, n, s in worst[:5]]
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("AUDIT", md_path, f"{len(files)} glb, {n_prim} prims, {n_uv} with UVs, {len(issues)} issues, {len(slot_mismatch)} slot mismatches")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--audit" in sys.argv:
        audit(Path(args[0]) if args else ROOT / "work/gated/props_textures/uv_audit.md")
        sys.exit(0)
    folder = Path(args[0]) if args and "--sheet" not in sys.argv else ROOT / "assets/props/textures"
    made = write(folder)
    if "--sheet" in sys.argv:
        sheet(sys.argv[sys.argv.index("--sheet") + 1], made)
    print("PROPTEX", folder, ", ".join(f"{k} {SIZE[k]}px {TILE_M[k]} m" for k in KINDS))
