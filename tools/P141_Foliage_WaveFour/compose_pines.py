"""System Python (PIL): composes the P335 preview sheets from work/gated/P335/renders/ into work/gated/P335/.

    python tools/P141_Foliage_WaveFour/compose_pines.py

Writes pine_01_{a,b,c}_{front,side}.png (copies of the renders) and two labelled sheets:
    pine_01_overview.png  - 3 variants x front/side (LOD0)
    pine_01_lod_sheet.png - 3 variants x LOD0/LOD1/LOD2 with triangle counts
"""
import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
RENDERS = ROOT / "work/gated/P335/renders"
OUT = ROOT / "work/gated/P335"
IDS = [("pine_01_a", "Pine 01 A (tall)"), ("pine_01_b", "Pine 01 B"), ("pine_01_c", "Pine 01 C")]


def font(size):
    for p in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def grid(tiles, labels, cols, out_path, title, subtitle):
    tw, th = tiles[0].size
    pad, hdr, lbl = 12, 66, 34
    rows = (len(tiles) + cols - 1) // cols
    W = cols * tw + (cols + 1) * pad
    H = hdr + rows * (th + lbl) + (rows + 1) * pad
    canvas = Image.new("RGB", (W, H), (16, 18, 22))
    d = ImageDraw.Draw(canvas)
    d.text((pad, 10), title, fill=(235, 238, 242), font=font(22))
    d.text((pad, 40), subtitle, fill=(158, 166, 178), font=font(14))
    f = font(15)
    for i, (im, text) in enumerate(zip(tiles, labels)):
        r, c = divmod(i, cols)
        x, y = pad + c * (tw + pad), hdr + pad + r * (th + lbl + pad)
        canvas.paste(im, (x, y))
        d.rectangle([x, y + th, x + tw, y + th + lbl], fill=(24, 28, 34))
        d.text((x + 10, y + th + 7), text, fill=(220, 224, 232), font=f)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    print(f"SHEET {out_path.name} {W}x{H}")


def main():
    meta = {e["id"]: e for e in json.loads((ROOT / "assets/trees/trees.json").read_text(encoding="utf-8"))}
    tiles, labels = [], []
    for tid, nice in IDS:
        for view in ("front", "side"):
            src = RENDERS / f"{tid}_{view}.png"
            dst = OUT / f"{tid}_{view}.png"
            shutil.copyfile(src, dst)
            tiles.append(Image.open(src).convert("RGB"))
            b = meta[tid]["bounds"]
            labels.append(f"{nice} · {view} · LOD0 {meta[tid]['lods']['lod0']['triangles']} tris · "
                          f"{b['height_m']} m · {b['width_m']}x{b['depth_m']} m")
    grid(tiles, labels, 2, OUT / "pine_01_overview.png",
         "Make Alive · P335 Poly Haven pine_tree_01 card trees (front / side, LOD0, Pine atlas)",
         "Slots trunk (decimated Poly Haven trunk) + needles (folded card boughs, T_Pine_Cards) · 1.75 m scale post")

    tiles, labels = [], []
    for tid, nice in IDS:
        for lod in (0, 1, 2):
            src = RENDERS / f"{tid}_lod{lod}.png"
            if not src.exists():
                continue
            tiles.append(Image.open(src).convert("RGB"))
            labels.append(f"{nice} · LOD{lod} ({meta[tid]['lods'][f'lod{lod}']['triangles']} tris)")
    grid(tiles, labels, 3, OUT / "pine_01_lod_sheet.png",
         "Make Alive · P335 pine_01 LOD0 / LOD1 / LOD2 silhouette continuity",
         "Rows: pine_01_a, pine_01_b, pine_01_c · columns: LOD0, LOD1, LOD2")


main()
