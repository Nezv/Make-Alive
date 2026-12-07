"""Pictures in a grid with a heading per column and the measured brightness under each tile.

    python tools/night/F006/grid_sheet.py <out.png> <columns> "<heading 1>|<heading 2>|..." <picture> <picture> ...

Pictures run row by row. Tile width 960.
"""
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def measure(img):
    a = np.asarray(img, dtype=np.float64) / 255.0
    h, w = a.shape[:2]
    my, mx = int(h * 0.04), int(w * 0.04)
    y = a[my:h - my, mx:w - mx] @ np.array([0.2126, 0.7152, 0.0722])
    return float(np.median(y)), float((y > 0.5).mean())


def main():
    out, cols, heads = sys.argv[1], int(sys.argv[2]), sys.argv[3].split("|")
    files = sys.argv[4:]
    rows = (len(files) + cols - 1) // cols
    tw = 960
    first = Image.open(files[0])
    th = int(tw * first.height / first.width)
    head, cap = 44, 34
    sheet = Image.new("RGB", (tw * cols, head + rows * (th + cap)), (14, 14, 16))
    d = ImageDraw.Draw(sheet)
    try:
        big, small = ImageFont.truetype("arial.ttf", 26), ImageFont.truetype("arial.ttf", 20)
    except OSError:
        big = small = ImageFont.load_default()
    for c, text in enumerate(heads[:cols]):
        d.text((c * tw + 14, 8), text, fill=(235, 235, 235), font=big)
    for i, f in enumerate(files):
        r, c = divmod(i, cols)
        im = Image.open(f).convert("RGB")
        med, over = measure(im)
        y0 = head + r * (th + cap)
        sheet.paste(im.resize((tw, th), Image.LANCZOS), (c * tw, y0))
        d.text((c * tw + 14, y0 + th + 6), f"median {med:.3f}   bright pool {over * 100:.1f}%", fill=(190, 190, 195), font=small)
    sheet.save(out)
    print("sheet", sheet.size, "->", out)


main()
