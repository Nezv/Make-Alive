"""S118: the survivors' fabrics as tiles, from nothing but numbers. Plain Python with numpy and Pillow, about 20 s.

    python tools/P258_Clothes_WaveThree/characters/garments/fabric/make.py [out_folder] [fabric ...]

Out (default unreal/Source_models/fabric/, generated, not in git): for each fabric two 1024 px pictures that tile without a seam,
and fabric.json, which says how big a tile is in real life and the material's settings for it (dice/fabrics.py reads it).

  <fabric>_c.png  R: where the second dye shows (denim's weft, a plaid's first stripe, a melange's other tone)
                  G: where the third dye shows (a plaid's second stripe)
                  B: the thread's own shade, 0.5 as the dye is
                  A: slubs and uneven dye, 0.5 as the dye is
  <fabric>_n.png  the weave's normal map (OpenGL: green up; the importer flips it)

Why a script: it gives the real scale of a thread, a perfect tile, and the colour kept apart from the structure, so one tile serves
every colour in the palette. Eight fabrics: denim, twill, canvas, jersey, rib, flannel, fleece, leather.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[5]
N = 1024
# tile_m: the tile's side in real life. Then how the material reads it (dice/fabrics.py): roughness, how much the weave bends the
# light (normal), how much the thread's shade shows (detail), how uneven the dye is (dye).
FABRICS = {
    "denim":   dict(tile_m=0.10, rough=0.80, normal=0.9, detail=0.35, dye=0.16),
    "twill":   dict(tile_m=0.10, rough=0.88, normal=0.8, detail=0.30, dye=0.14),
    "canvas":  dict(tile_m=0.10, rough=0.92, normal=1.0, detail=0.40, dye=0.2),
    "jersey":  dict(tile_m=0.06, rough=0.90, normal=0.9, detail=0.35, dye=0.18),
    "rib":     dict(tile_m=0.04, rough=0.90, normal=1.0, detail=0.40, dye=0.15),
    "flannel": dict(tile_m=0.04, rough=0.92, normal=0.7, detail=0.30, dye=0.14),
    "fleece":  dict(tile_m=0.08, rough=0.95, normal=0.6, detail=0.25, dye=0.2),
    "leather": dict(tile_m=0.12, rough=0.55, normal=1.1, detail=0.45, dye=0.26),
    "pique":   dict(tile_m=0.03, rough=0.90, normal=0.9, detail=0.30, dye=0.12),  # last: a fabric's noise is seeded by its place
}


def noise(scale_px, seed, size=N):
    """Noise that tiles, with features about scale_px across: white noise through a Gaussian in the frequency domain. 0 to 1."""
    rng = np.random.default_rng(seed)
    spectrum = np.fft.rfft2(rng.standard_normal((size, size)))
    fy = np.fft.fftfreq(size)[:, None] * size
    fx = np.fft.rfftfreq(size)[None, :] * size
    keep = size / (2 * np.pi * max(scale_px, 1.0))
    spectrum *= np.exp(-(fx ** 2 + fy ** 2) / (2 * keep ** 2))
    out = np.fft.irfft2(spectrum, s=(size, size))
    out -= out.mean()
    out /= max(out.std(), 1e-9) * 4.0
    return np.clip(out + 0.5, 0.0, 1.0)


def smooth(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def grid(pitch):
    """Which thread each pixel is on, along x and y, and where in the thread (0 to 1)."""
    y, x = np.mgrid[0:N, 0:N]
    return x // pitch, y // pitch, (x % pitch + 0.5) / pitch, (y % pitch + 0.5) / pitch


def threads(count, seed, spread):
    """One random number a thread, round 1: the slub of each thread."""
    return 1.0 + (np.random.default_rng(seed).random(count) - 0.5) * 2 * spread


def woven(pitch, warp_up, seed, slub=0.5):
    """Warp and weft crossing: warp_up(i, j) says which is on top at the crossing of warp i and weft j. Height and the per-thread slub."""
    count = N // pitch
    i, j, u, v = grid(pitch)
    up = warp_up(i, j)
    across_warp = np.sin(np.pi * u) ** 0.6   # a warp thread is round across its width...
    along_warp = 0.55 + 0.45 * np.sin(np.pi * v)  # ...and arches where it goes over
    across_weft = np.sin(np.pi * v) ** 0.6
    along_weft = 0.55 + 0.45 * np.sin(np.pi * u)
    h = np.where(up, across_warp * along_warp, 0.85 * across_weft * along_weft)
    wa, we = threads(count, seed, slub), threads(count, seed + 1, slub)
    shade = np.where(up, wa[i], we[j])
    return h, up, np.clip(0.5 + (shade - 1.0) * 0.5, 0.0, 1.0)


def denim(seed):
    h, up, slub = woven(8, lambda i, j: (i - j) % 4 != 0, seed, 0.6)  # 3/1 twill, warp on the face
    weft = np.where(up, 0.0, 0.5)  # the lighter weft shows at one crossing in four
    return h, weft + 0.08 * noise(3, seed + 5) * (~up), np.zeros((N, N)), slub


def twill(seed):
    h, up, slub = woven(8, lambda i, j: (i - j) % 3 != 0, seed, 0.4)  # 2/1
    return h, np.where(up, 0.0, 0.55), np.zeros((N, N)), slub


def canvas(seed):
    h, up, slub = woven(16, lambda i, j: (i + j) % 2 == 0, seed, 0.9)  # plain weave, thick and uneven yarn (a pitch must divide 1024)
    return h, np.zeros((N, N)), np.zeros((N, N)), slub


def jersey(seed):
    wale, course = 16, 16  # both divide 1024, or the tile would show a seam
    y, x = np.mgrid[0:N, 0:N]
    u, v = (x % wale + 0.5) / wale, (y % course + 0.5) / course
    leg_a = np.exp(-(((u - (0.25 + 0.25 * v)) / 0.14) ** 2))  # a stitch is a V of two slanted legs
    leg_b = np.exp(-(((u - (0.75 - 0.25 * v)) / 0.14) ** 2))
    h = np.maximum(leg_a, leg_b) * (0.5 + 0.5 * np.sin(np.pi * v) ** 0.6)
    fibre = noise(2.5, seed)
    melange = np.clip((fibre - 0.5) * 4 + 0.5, 0, 1) * 0.8  # two tones of fibre, spun together
    return h, melange, np.zeros((N, N)), 0.5 + (noise(12, seed + 1) - 0.5) * 0.6


def rib(seed):
    """S118 tops v3 (Nez, 12-10): the henley's fine 1x1 rib, its wales running down. 64 px a rib (2.5 mm at 4 cm a tile): a raised
    knit wale of V stitches, then the purl between, sunk."""
    pitch, course = 64, 32  # both divide 1024
    y, x = np.mgrid[0:N, 0:N]
    u, v = (x % pitch + 0.5) / pitch, (y % course + 0.5) / course
    wale = np.exp(-(((u - 0.3) / 0.2) ** 2))  # the knit wale's round back, 0.6 of the rib
    w = (u - 0.3) / 0.3  # across the wale, -1 to 1
    leg_a = np.exp(-(((w - (-0.5 + 0.45 * v)) / 0.28) ** 2))  # its stitches: a V of two slanted legs a course
    leg_b = np.exp(-(((w - (0.5 - 0.45 * v)) / 0.28) ** 2))
    stitch = np.maximum(leg_a, leg_b) * (0.6 + 0.4 * np.sin(np.pi * v) ** 0.6)
    purl = 0.25 * np.exp(-(((u - 0.8) / 0.09) ** 2)) * (0.6 + 0.4 * np.cos(np.pi * 2 * v) ** 2)  # the purl loops, deep down
    h = np.where(np.abs(u - 0.3) < 0.32, 0.55 * wale + 0.45 * wale * stitch, purl)
    fibre = noise(2.5, seed)
    return h, np.clip((fibre - 0.5) * 4 + 0.5, 0, 1) * 0.6, np.zeros((N, N)), 0.5 + (noise(14, seed + 1) - 0.5) * 0.5


# A plaid's sett in threads (128 to the tile, 4 cm since tops v3, Nez 12-10: "the pattern is too big, make it more detailed"): which
# dye each run of threads is. 0 ground, 1 first stripe, 2 second. A dark band split by thin lines, then the ground crossed by lines
# of three weights.
SETT = [(1, 14), (0, 2), (2, 2), (0, 2), (1, 14), (0, 9), (2, 4), (0, 6), (1, 2), (0, 3), (1, 2), (0, 6), (2, 4), (0, 9),
        (2, 1), (0, 14), (1, 6), (0, 14), (2, 1), (0, 13)]


def flannel(seed):
    pitch = 8
    ground = np.concatenate([np.full(n, d) for d, n in SETT])
    assert len(ground) == N // pitch
    i, j, u, v = grid(pitch)
    h, up, slub = woven(pitch, lambda a, b: (a - b) % 4 < 2, seed, 0.3)  # 2/2 twill
    dye = np.where(up, ground[i], ground[j])  # the dye of whichever thread is on top
    brushed = noise(2.0, seed + 3)
    h = 0.75 * h + 0.25 * brushed  # napped: the weave is soft under it
    return h, (dye == 1).astype(float), (dye == 2).astype(float), 0.5 + (noise(10, seed + 4) - 0.5) * 0.5 + (slub - 0.5) * 0.3


def fleece(seed):
    fuzz = noise(2.2, seed)
    clumps = noise(6.0, seed + 1)
    h = 0.6 * fuzz + 0.4 * clumps
    melange = np.clip((noise(3.0, seed + 2) - 0.5) * 4 + 0.5, 0, 1) * 0.8
    return h, melange, np.zeros((N, N)), 0.5 + (noise(16, seed + 3) - 0.5) * 0.7


def leather(seed):
    cells = 56
    rng = np.random.default_rng(seed)
    pts = (rng.random((cells, cells, 2)) * 0.8 + 0.1)
    size = N / cells
    y, x = np.mgrid[0:N, 0:N]
    cx, cy = (x / size).astype(int), (y / size).astype(int)
    fx, fy = x / size - cx, y / size - cy
    d1 = np.full((N, N), 9.0)
    d2 = np.full((N, N), 9.0)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            px = pts[(cy + oy) % cells, (cx + ox) % cells]
            dx = (ox + px[..., 0]) - fx
            dy = (oy + px[..., 1]) - fy
            d = np.sqrt(dx * dx + dy * dy)
            d2 = np.minimum(d2, np.maximum(d, d1))
            d1 = np.minimum(d1, d)
    edge = d2 - d1  # small on the creases between grains
    h = smooth(edge, 0.0, 0.32) * 0.8 + 0.2 * noise(2.0, seed + 1)
    scuff = smooth(noise(70, seed + 2), 0.5, 0.9) * 0.4  # lighter where it rubs
    return h, scuff, np.zeros((N, N)), 0.5 + (noise(30, seed + 3) - 0.5) * 0.9


def pique(seed):
    """The polo's knit (S118, Nez 12-10): small raised diamonds in rows, each row half a cell along from the one above. 64 px a
    cell, 1.9 mm at 3 cm a tile."""
    cell = 64
    y, x = np.mgrid[0:N, 0:N]
    row = y // (cell // 2)
    u = ((x + (row % 2) * (cell // 2)) % cell + 0.5) / cell
    v = (y % (cell // 2) + 0.5) / (cell // 2)
    bump = np.clip(1.0 - (np.abs(u - 0.5) * 2.0) ** 2 - (np.abs(v - 0.5) * 1.7) ** 2, 0.0, 1.0) ** 0.6
    fibre = noise(2.5, seed)
    return bump, np.clip((fibre - 0.5) * 4 + 0.5, 0, 1) * 0.5, np.zeros((N, N)), 0.5 + (noise(14, seed + 1) - 0.5) * 0.4


MAKE = {"denim": denim, "twill": twill, "canvas": canvas, "jersey": jersey, "rib": rib, "flannel": flannel, "fleece": fleece,
        "leather": leather, "pique": pique}


def normal_of(h, strength):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5  # down the picture
    n = np.stack([-gx * strength * 12, gy * strength * 12, np.ones_like(h)], -1)  # OpenGL: green is up the picture
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def to8(a):
    return (np.clip(a, 0.0, 1.0) * 255 + 0.5).astype(np.uint8)


def main():
    args = sys.argv[1:]
    out = Path(args[0]) if args and not args[0] in FABRICS else ROOT / "unreal/Source_models/fabric"
    wanted = [a for a in args if a in FABRICS] or list(FABRICS)
    out.mkdir(parents=True, exist_ok=True)
    for k, name in enumerate(wanted):
        h, m2, m3, slub = MAKE[name](100 + 10 * k)
        span = h.max() - h.min()
        h = (h - h.min()) / max(span, 1e-9)
        detail = 0.5 + (h - h.mean()) * 0.8
        rgba = np.stack([m2, m3, detail, slub], -1)
        Image.fromarray(to8(rgba), "RGBA").save(out / f"{name}_c.png")
        Image.fromarray(to8(normal_of(h, FABRICS[name]["normal"])), "RGB").save(out / f"{name}_n.png")
        print("FABRIC", name, "%.2f m a tile" % FABRICS[name]["tile_m"], flush=True)
    (out / "fabric.json").write_text(json.dumps(FABRICS, indent=1), encoding="utf-8")
    # the detail map of a garment with no construction: flat (R, G), no thread (B), no cavity (A)
    Image.new("RGBA", (4, 4), (128, 128, 0, 255)).save(out / "detail_flat.png")
    print("FABRIC done:", out)


main()
