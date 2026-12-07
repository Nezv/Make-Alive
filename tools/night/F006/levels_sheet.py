"""The three darkness levels, flashlight off (top) and on (bottom), in one 3x2 picture, each tile with its measured brightness.

    python tools/night/F006/levels_sheet.py <folder with lvl1_off.png ... lvl3_on.png> <out.png> [tile width]
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import importlib.util

spec = importlib.util.spec_from_file_location("measure_mod", Path(__file__).resolve().parent / "measure.py")

LEVELS = [("1", "Dim: a lamp lit"), ("2", "Dark: almost no light"), ("3", "Black: none at all")]


def measure(path):
    import numpy as np
    img = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64) / 255.0
    h, w = img.shape[:2]
    my, mx = int(h * 0.04), int(w * 0.04)
    y = img[my:h - my, mx:w - mx] @ np.array([0.2126, 0.7152, 0.0722])
    return float(np.median(y)), float((y > 0.5).mean())


def main():
    folder, out = Path(sys.argv[1]), sys.argv[2]
    tw = int(sys.argv[3]) if len(sys.argv) > 3 else 960
    first = Image.open(folder / "lvl1_off.png")
    th = int(tw * first.height / first.width)
    head = 44
    sheet = Image.new("RGB", (tw * 3, (th + 34) * 2 + head), (14, 14, 16))
    d = ImageDraw.Draw(sheet)
    try:
        big, small = ImageFont.truetype("arial.ttf", 26), ImageFont.truetype("arial.ttf", 20)
    except OSError:
        big = small = ImageFont.load_default()
    for c, (n, title) in enumerate(LEVELS):
        d.text((c * tw + 14, 8), f"{n}. {title}", fill=(235, 235, 235), font=big)
        for r, state in enumerate(("off", "on")):
            p = folder / f"lvl{n}_{state}.png"
            im = Image.open(p).convert("RGB").resize((tw, th), Image.LANCZOS)
            y0 = head + r * (th + 34)
            sheet.paste(im, (c * tw, y0))
            med, over = measure(p)
            d.text((c * tw + 14, y0 + th + 6), f"flashlight {state.upper()}   median {med:.3f}   bright pool {over * 100:.1f}%",
                   fill=(190, 190, 195), font=small)
    sheet.save(out)
    print("sheet", sheet.size, "->", out)


main()
