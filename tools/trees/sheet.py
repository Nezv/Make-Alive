"""Composes 3x2 contact sheets from renders/trees/*.png into library/gated/S051/ (system Python + PIL)."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets" / "trees"
RENDERS = ROOT / "renders" / "trees"
OUT = ROOT / "library" / "gated" / "S051"

SPECIES_ORDER = [
    ("spruce_tall", "1. Tall Northern Spruce"),
    ("pine_tall", "2. Tall Woodland Pine"),
    ("fir_dense", "3. Dense Forest Fir"),
    ("oak_broad", "4. Broadleaf Woodland Oak"),
    ("birch_slender", "5. Slender Twin Birch"),
    ("pine_sapling", "6. Young Pine Sapling"),
]


def get_font(size):
    for p in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def compose_grid(tiles, labels, cols, rows, out_path, title, subtitle):
    tw, th = tiles[0].size
    pad = 12
    hdr = 66
    lbl_h = 34
    W = cols * tw + (cols + 1) * pad
    H = hdr + rows * (th + lbl_h) + (rows + 1) * pad
    canvas = Image.new("RGB", (W, H), (16, 18, 22))
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 10), title, fill=(235, 238, 242), font=get_font(22))
    draw.text((pad, 40), subtitle, fill=(158, 166, 178), font=get_font(14))

    f_lbl = get_font(15)
    for idx, (im, text) in enumerate(zip(tiles, labels)):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = hdr + pad + r * (th + lbl_h + pad)
        canvas.paste(im, (x, y))
        draw.rectangle([x, y + th, x + tw, y + th + lbl_h], fill=(24, 28, 34))
        draw.text((x + 10, y + th + 7), text, fill=(220, 224, 232), font=f_lbl)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    print(f"SHEET written: {out_path}")


def main():
    meta = {e["id"]: e for e in json.loads((ASSETS / "trees.json").read_text(encoding="utf-8"))}

    # 1. Main 3x2 tree species showcase
    tiles, labels = [], []
    for tid, nice in SPECIES_ORDER:
        info = meta[tid]
        h = info["bounds"]["height_m"]
        l0 = info["lods"]["lod0"]["triangles"]
        l1 = info["lods"]["lod1"]["triangles"]
        l2 = info["lods"]["lod2"]["triangles"]
        tiles.append(Image.open(RENDERS / f"{tid}.png").convert("RGB"))
        labels.append(f"{nice} · {h:.1f}m · LOD {l0} / {l1} / {l2} tris")

    compose_grid(
        tiles, labels, 3, 2, OUT / "trees_sheet.png",
        "Make Alive · S051 Outskirts Trees (Wave 1 · Grey Models, 1.75 m scale post)",
        "Sculpted solid foliage clusters + outward crown normals (zero alpha overdraw) · RGBA vertex-color WPO wind baked",
    )

    # 2. 3x2 LOD & Wind-Weights diagnostic
    diag_tiles, diag_labels = [], []
    sp = meta["spruce_tall"]
    for lod_i in (0, 1, 2):
        diag_tiles.append(Image.open(RENDERS / f"diag_spruce_lod{lod_i}.png").convert("RGB"))
        diag_labels.append(f"spruce_tall · LOD{lod_i} ({sp['lods'][f'lod{lod_i}']['triangles']} tris)")
    for tid in ("spruce_tall", "oak_broad", "pine_tall"):
        diag_tiles.append(Image.open(RENDERS / f"diag_wind_{tid}.png").convert("RGB"))
        diag_labels.append(f"Wind COLOR_0 · {tid} (R=trunk, G=branch, B=flutter)")

    compose_grid(
        diag_tiles, diag_labels, 3, 2, OUT / "trees_lod_wind.png",
        "Make Alive · S051 LOD Silhouette Continuity & Baked Vertex-Color Wind Weights",
        "Top: LOD0 -> LOD1 -> LOD2 silhouette match · Bottom: COLOR_0 channels driving zero-CPU GPU WPO wind",
    )


if __name__ == "__main__":
    main()
