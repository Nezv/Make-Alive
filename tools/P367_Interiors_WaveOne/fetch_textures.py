#!/usr/bin/env python3
"""P367: the interior surfaces and stains from ambientCG (CC0) into assets/textures/interior/, plus the patterned
wallpapers and the wear mask this project draws itself. Nothing is downloaded that is already there.

    python -I tools\\P367_Interiors_WaveOne\\fetch_textures.py

The list and its order are LAYERS: the slice of each surface in the two texture arrays that make_kit.py builds and
MACityInteriorLook.cpp names by the same number. Sources and licence go to assets/textures/interior/sources.json.
"""
import io
import json
import random
import sys
import urllib.request
import zipfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "textures" / "interior"
SIZE = 1024

# name: (ambientCG id or None = drawn here, note)
LAYERS = [
    ("plaster", "PaintedPlaster017"),        # 0 painted walls and ceilings, tinted per room
    ("wallpaper_stripes", None),             # 1
    ("wallpaper_floral", None),              # 2
    ("wallpaper_dots", None),                # 3
    ("tile_white", "Tiles107"),              # 4 kitchen, bath, hospital walls
    ("tile_small", "Tiles133A"),             # 5
    ("wood_panel", "Planks037A"),            # 6
    ("brick", "Bricks059"),                  # 7
    ("concrete_wall", "Concrete034"),        # 8
    ("floor_oak", "WoodFloor040"),           # 9
    ("floor_laminate", "WoodFloor051"),      # 10
    ("floor_plank", "WoodFloor043"),         # 11
    ("floor_tile", "Tiles040"),              # 12
    ("floor_checker", "Tiles074"),           # 13
    ("floor_terrazzo", "Terrazzo004"),       # 14 vinyl, hospital and supermarket floors
    ("floor_carpet", "Carpet016"),           # 15 tinted
    ("floor_concrete", "Concrete031"),       # 16
    ("ceiling_tile", "OfficeCeiling001"),    # 17
    ("plaster_peeled", "PaintedPlaster006"), # 18 shows through at the worst wear
]
# roughness where the source has none or for a drawn one (0..1)
FLAT_ROUGH = {"wallpaper_stripes": 0.85, "wallpaper_floral": 0.85, "wallpaper_dots": 0.85}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "asset-fetch/1.0"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


def save(img, name):
    img.save(OUT / name, quality=88, optimize=True)


def from_ambientcg(name, aid):
    wanted = {f"{name}_colour.jpg": "_Color.jpg", f"{name}_normal.jpg": "_NormalDX.jpg",
              f"{name}_rough.jpg": "_Roughness.jpg"}
    if all((OUT / k).is_file() for k in wanted):
        return
    data = fetch(f"https://ambientcg.com/get?file={aid}_1K-JPG.zip")
    with zipfile.ZipFile(io.BytesIO(data)) as z:  # read by name into memory: nothing is unpacked to disk
        names = z.namelist()
        for out, suffix in wanted.items():
            member = next((n for n in names if n.endswith(suffix)), None)
            if member is None:
                if suffix == "_Roughness.jpg":
                    save(Image.new("L", (SIZE, SIZE), int(0.8 * 255)), out)
                    continue
                raise RuntimeError(f"{aid}: no {suffix}")
            img = Image.open(io.BytesIO(z.read(member)))
            img = img.convert("L" if suffix == "_Roughness.jpg" else "RGB").resize((SIZE, SIZE), Image.LANCZOS)
            save(img, out)
    print("fetched", aid)


def paper_grain(rng):
    """Faint paper grain, tileable: what a plain wall paper has under its print."""
    small = Image.new("L", (256, 256))
    small.putdata([rng.randint(232, 250) for _ in range(256 * 256)])
    return small.resize((SIZE, SIZE), Image.BILINEAR)


def wallpaper(kind):
    rng = random.Random({"stripes": 11, "floral": 23, "dots": 37}[kind])
    grain = paper_grain(rng)
    img = Image.merge("RGB", (grain, grain, grain))
    d = ImageDraw.Draw(img, "RGBA")
    ink = (150, 158, 150, 120)
    soft = (185, 170, 150, 110)
    if kind == "stripes":
        for x in range(0, SIZE, 128):
            d.rectangle([x, 0, x + 46, SIZE], fill=ink)
            d.rectangle([x + 58, 0, x + 64, SIZE], fill=soft)
    elif kind == "dots":
        for j in range(16):
            for i in range(16):
                x, y = i * 64 + (32 if j % 2 else 0), j * 64 + 20
                for ox in (-SIZE, 0, SIZE):
                    d.ellipse([x - 7 + ox, y - 7, x + 7 + ox, y + 7], fill=ink)
    else:  # floral: a half-drop repeat of small flowers with leaves
        def flower(x, y, turn):
            for k in range(5):
                import math
                a = turn + k * 2 * math.pi / 5
                cx, cy = x + 20 * math.cos(a), y + 20 * math.sin(a)
                d.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], fill=soft)
            d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=(170, 130, 95, 160))
            d.ellipse([x + 26, y + 22, x + 58, y + 36], fill=ink)
            d.ellipse([x - 60, y + 30, x - 30, y + 44], fill=ink)

        for j in range(4):
            for i in range(4):
                x, y = i * 256 + 80, j * 256 + 80 + (128 if i % 2 else 0)
                for ox in (-SIZE, 0, SIZE):
                    for oy in (-SIZE, 0, SIZE):
                        flower(x + ox, y + oy, (i + j) * 0.7)
    return img.filter(ImageFilter.GaussianBlur(0.8))


def noise_field(rng, cells, size=SIZE):
    """Tileable value noise 0..255."""
    base = Image.new("L", (cells, cells))
    base.putdata([rng.randint(0, 255) for _ in range(cells * cells)])
    tiled = Image.new("L", (cells * 3, cells * 3))
    for i in range(3):
        for j in range(3):
            tiled.paste(base, (i * cells, j * cells))
    big = tiled.resize((size * 3, size * 3), Image.BICUBIC)
    return big.crop((size, size, size * 2, size * 2))


def wear_mask():
    """R = blotches and runs of dirt, G = scratches and scuffs, B = patches where the finish has peeled. Tileable."""
    rng = random.Random(367)
    a, b, c = noise_field(rng, 6), noise_field(rng, 17), noise_field(rng, 61)
    blot = ImageChops.add(ImageChops.multiply(a, b), c.point(lambda v: v // 5))
    blot = blot.point(lambda v: max(0, min(255, int((v - 45) * 2.2))))
    runs = noise_field(rng, 90).resize((SIZE, SIZE // 8)).resize((SIZE, SIZE), Image.BILINEAR)
    runs = ImageChops.multiply(runs.point(lambda v: max(0, (v - 150) * 3)), noise_field(rng, 7))
    dirt = ImageChops.lighter(blot, runs)
    scratch = Image.new("L", (SIZE, SIZE), 0)
    d = ImageDraw.Draw(scratch)
    for _ in range(260):
        x, y = rng.uniform(0, SIZE), rng.uniform(0, SIZE)
        dx, dy = rng.uniform(-90, 90), rng.uniform(-25, 25)
        shade = rng.randint(90, 255)
        for ox in (-SIZE, 0, SIZE):
            for oy in (-SIZE, 0, SIZE):
                d.line([x + ox, y + oy, x + dx + ox, y + dy + oy], fill=shade, width=rng.choice((1, 1, 2, 3)))
    peel = ImageChops.add(noise_field(rng, 9), noise_field(rng, 43).point(lambda v: v // 3), scale=1.25)
    peel = peel.point(lambda v: max(0, min(255, int((v - 150) * 7))))
    Image.merge("RGB", (dirt, scratch, peel)).save(OUT / "wear.jpg", quality=92)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, aid in LAYERS:
        if aid:
            from_ambientcg(name, aid)
        else:
            colour = wallpaper(name.split("_", 1)[1])
            save(colour, f"{name}_colour.jpg")
            flat = Image.new("RGB", (SIZE, SIZE), (128, 128, 255))
            save(flat, f"{name}_normal.jpg")
            save(Image.new("L", (SIZE, SIZE), int(FLAT_ROUGH[name] * 255)), f"{name}_rough.jpg")
    wear_mask()
    sources = {"license": "CC0", "from": "https://ambientcg.com", "resolution": "1k", "format": "jpg",
               "layers": [n for n, _ in LAYERS],
               "sets": {n: a for n, a in LAYERS if a},
               "pages": {n: f"https://ambientcg.com/a/{a}" for n, a in LAYERS if a},
               "drawn_here": [n for n, a in LAYERS if not a] + ["wear"]}
    (OUT / "sources.json").write_text(json.dumps(sources, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
