"""P370: the two textures of the facades' material, drawn here from numbers (own work, nothing downloaded).

    python tools/P370_City_WaveFive/facade_textures.py [--sheet work/gated/P370/facade.png]

T_FacadeNoise.png    512 x 512, tiles: R stains, G patches, B grain, A rain streaks. It takes the place of twelve octaves
                     of noise the shader worked out for every pixel of every wall.
T_FacadePattern.png  1024 x 1024, tiles: R brick (2.0 m across), G cut stone (4 m), B concrete panels (6 m), A boards (1.6 m).
                     0.5 leaves the wall's colour as it is; rebuild_city_materials.py says which wall takes which channel.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "textures" / "facade"


def value_noise(rng, size, cells_x, cells_y, octaves, fall=0.5):
    """Gradient noise that tiles, 0..1 around 0.5."""
    total, weight, amp = np.zeros((size, size)), 0.0, 1.0
    for o in range(octaves):
        cx, cy = cells_x << o, cells_y << o
        angle = rng.random((cy, cx)) * 2 * np.pi
        gx, gy = np.cos(angle), np.sin(angle)
        x = (np.arange(size) + 0.5) * cx / size
        y = (np.arange(size) + 0.5) * cy / size
        xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
        xf, yf = np.meshgrid(x - xi, y - yi)
        sx, sy = xf * xf * xf * (xf * (xf * 6 - 15) + 10), yf * yf * yf * (yf * (yf * 6 - 15) + 10)
        ix, iy = np.meshgrid(xi, yi)

        def dot(dx, dy):
            a, b = gx[(iy + dy) % cy, (ix + dx) % cx], gy[(iy + dy) % cy, (ix + dx) % cx]
            return a * (xf - dx) + b * (yf - dy)
        top = dot(0, 0) * (1 - sx) + dot(1, 0) * sx
        low = dot(0, 1) * (1 - sx) + dot(1, 1) * sx
        total += amp * (top * (1 - sy) + low * sy)
        weight += amp
        amp *= fall
    out = total / weight
    return np.clip(0.5 + out / out.std() * 0.145, 0, 1)


def noise(rng, size=512):
    return np.dstack([value_noise(rng, size, 8, 8, 4), value_noise(rng, size, 8, 8, 4), value_noise(rng, size, 16, 16, 3, 0.7),
                      value_noise(rng, size, 24, 3, 3)])


def grain(rng, size, amount):
    return (value_noise(rng, size, 64, 64, 3, 0.8) - 0.5) * amount


def courses(rng, size, rows, across, joint, joint_value, spread, odd=0.0, odd_value=0.3, bevel=0.0):
    """Blocks in courses, every second course shifted half a block."""
    h, w = size // rows, size // across
    tone = 0.5 + rng.normal(0, spread, (rows, across))
    tone[rng.random((rows, across)) < odd] = odd_value
    y, x = np.mgrid[0:size, 0:size]
    row = np.minimum(y * rows // size, rows - 1)
    shifted = (x + (row % 2) * (w // 2)) % size
    col = np.minimum(shifted * across // size, across - 1)
    out = tone[row, col]
    fy, fx = y - row * size / rows, shifted - col * size / across
    if bevel:
        edge = np.minimum(np.minimum(fx, w - fx), np.minimum(fy, h - fy))
        out = out + bevel * np.clip(1 - fy / (joint * 2.5), 0, 1) - bevel * np.clip(1 - (h - fy) / (joint * 3), 0, 1) * (edge >= 0)
    gap = (fy < joint) | (fx < joint)
    return np.where(gap, joint_value, out)


def brick(rng, size=1024):
    return courses(rng, size, 32, 8, 4, 0.70, 0.075, odd=0.06, odd_value=0.27) + grain(rng, size, 0.25)


def ashlar(rng, size=1024):
    return courses(rng, size, 8, 4, 3, 0.20, 0.045, bevel=0.10) + grain(rng, size, 0.16)


def panels(rng, size=1024):
    y, x = np.mgrid[0:size, 0:size]
    tone = 0.5 + rng.normal(0, 0.035, (4, 2))
    out = tone[y // 256, x // 512]
    out = out + (((y % 256) // 32) % 2 - 0.5) * 0.02                                       # the shuttering's boards
    dirt = value_noise(rng, size, 48, 2, 3)
    out -= np.clip(dirt - 0.55, 0, 1) * np.clip(1 - (y % 256) / 190.0, 0, 1) * 0.9          # runs from each joint down
    out[((y % 256) < 4) | ((x % 512) < 4)] = 0.16
    for cy in (64, 192):
        for cx in (100, 412):
            d = np.hypot((y % 256) - cy, (x % 512) - cx)
            out[d < 4] = 0.24                                                              # tie holes
    return out + grain(rng, size, 0.14)


def boards(rng, size=1024, laps=8):
    y, x = np.mgrid[0:size, 0:size]
    h = size // laps
    row, fy = y // h, (y % h) / h
    tone = 0.5 + rng.normal(0, 0.03, laps)
    out = tone[row] + 0.07 * (0.5 - fy)
    out = np.where(fy > 0.93, 0.62, out)                                                   # the lit lower lip
    out = np.where(fy < 0.075, 0.12 + fy * 3.0, out)                                       # the shadow under the board above
    ends = rng.integers(0, size, laps)
    out = np.where((np.abs(x - ends[row]) < 2) & (fy > 0.07), 0.25, out)
    return out + grain(rng, size, 0.12)


def even(a):
    """Its mean on 0.5, so that a far wall keeps the colour of its palette."""
    for _ in range(4):
        a = np.clip(a + 0.5 - a.mean(), 0, 1)
    return a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", default="")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(370)
    n = noise(rng)
    p = np.dstack([even(f(rng)) for f in (brick, ashlar, panels, boards)])
    for name, img in (("T_FacadeNoise", n), ("T_FacadePattern", p)):
        Image.fromarray((img * 255 + 0.5).astype(np.uint8), "RGBA").save(OUT / f"{name}.png", optimize=True)
        print(name, [f"mean {img[..., c].mean():.3f} sd {img[..., c].std():.3f}" for c in range(4)])
    (OUT / "sources.json").write_text(json.dumps({
        "T_FacadeNoise.png": {"source": "tools/P370_City_WaveFive/facade_textures.py", "author": "Make Alive", "licence": "own work"},
        "T_FacadePattern.png": {"source": "tools/P370_City_WaveFive/facade_textures.py", "author": "Make Alive", "licence": "own work"},
    }, indent=1) + "\n", encoding="utf-8")
    if a.sheet:
        cells = [np.kron(n[:256, :256, c], np.ones((2, 2))) for c in range(4)] + [p[:512, :512, c] for c in range(4)]
        sheet = np.vstack([np.hstack(cells[:4]), np.hstack(cells[4:])])
        Image.fromarray((sheet * 255).astype(np.uint8)).save(ROOT / a.sheet)


if __name__ == "__main__":
    main()
