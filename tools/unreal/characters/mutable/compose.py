"""Sheets from the frames verify_pilot.py took: skin_8B_compare_2x2.png and mutable_pilot_3x2.png (library/gated/characters/M1_mutable_foundation)."""
from pathlib import Path
from PIL import Image, ImageDraw

D = Path(__file__).resolve().parents[4] / "library/gated/characters/M1_mutable_foundation"
F = D / "frames"


def sheet(rows, cols, labels_cols, labels_rows, cell, out):
    w, h = cell
    img = Image.new("RGB", (w * len(cols[0]) , h * len(rows)), (18, 18, 18))
    dr = ImageDraw.Draw(img)
    for r, row in enumerate(rows):
        for c, name in enumerate(row):
            p = F / (name + ".png")
            if p.exists():
                im = Image.open(p).convert("RGB")
                im.thumbnail((w, h))
                img.paste(im, (c * w + (w - im.width) // 2, r * h + (h - im.height) // 2))
            dr.text((c * w + 8, r * h + 6), "%s  %s" % (labels_rows[r], labels_cols[c]), fill=(235, 235, 235))
    img.save(D / out)
    print("wrote", D / out, img.size)


sheet([["F_stock_close", "F_bare_close"], ["M_stock_close", "M_bare_close"]], [[0, 0]], ["stock MetaHuman skin", "8B smooth skin"], ["Female", "Male"], (600, 600), "skin_8B_compare_2x2.png")
sheet([["F_bare_full", "F_dressed_full", "F_worn_full"], ["M_bare_full", "M_dressed_full", "M_worn_full"]], [[0, 0, 0]],
      ["Mutable body, bare", "dressed: polo, jeans, boots", "worn: jacket, dirt, blood, tear, arm cut"], ["Female", "Male"], (500, 780), "mutable_pilot_3x2.png")
