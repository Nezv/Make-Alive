"""Pictures in a grid with a heading per column and the measured brightness under each tile.

    python tools/P245_Lighting_WaveThree/lighting/sheet.py <out.png> <columns> "<heading 1>|<heading 2>|..." <picture> <picture> ... [--rows "<row 1>|<row 2>"] [--tile 960]

Pictures run row by row. --rows puts a word in front of each row's captions.
"""
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def measure(img):
    a = np.asarray(img, dtype=np.float64) / 255.0
    h, w = a.shape[:2]
    my, mx = int(h * 0.04), int(w * 0.04)
    y = a[my:h - my, mx:w - mx] @ np.array([0.2126, 0.7152, 0.0722])
    return float(np.median(y)), float((y > 0.5).mean()), float((y < 0.1).mean())


def main():
    argv = sys.argv[1:]
    rows_text, tw, captions = [], 960, []
    for flag in ("--rows", "--tile", "--captions"):
        if flag in argv:
            i = argv.index(flag)
            val = argv[i + 1]
            del argv[i:i + 2]
            if flag == "--rows":
                rows_text = val.split("|")
            elif flag == "--captions":
                captions = val.split("|")      # one per picture, in front of its numbers
            else:
                tw = int(val)
    out, cols, heads = argv[0], int(argv[1]), argv[2].split("|")
    files = argv[3:]
    rows = (len(files) + cols - 1) // cols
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
        med, over, under = measure(im)
        y0 = head + r * (th + cap)
        sheet.paste(im.resize((tw, th), Image.LANCZOS), (c * tw, y0))
        prefix = captions[i] + "   " if i < len(captions) else (rows_text[r] + "   ") if r < len(rows_text) else ""
        d.text((c * tw + 14, y0 + th + 6), f"{prefix}median {med:.3f}   under 0.1: {under * 100:.0f}%   over 0.5: {over * 100:.1f}%",
               fill=(190, 190, 195), font=small)
    sheet.save(out)
    print("sheet", sheet.size, "->", out)


main()
