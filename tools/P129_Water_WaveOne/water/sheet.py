"""P129's gate sheet: the six pictures of views_p129.txt as 3 columns x 2 rows (top night, bottom dusk) with a caption each.

    python tools/P129_Water_WaveOne/water/sheet.py <folder with 1_bay_night.png ...> <out.png>
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

NAMES = [("1_bay_night", "1  calm bay, night"), ("2_river_night", "2  river flow, night"), ("3_shallow_night", "3  shallow edge, night"),
         ("4_bay_dusk", "4  calm bay, dusk"), ("5_river_dusk", "5  river flow, dusk"), ("6_shallow_dusk", "6  shallow edge, dusk")]


def main():
    folder, out = Path(sys.argv[1]), Path(sys.argv[2])
    w, h = 960, 540
    sheet = Image.new("RGB", (w * 3, h * 2), (20, 20, 20))
    draw = ImageDraw.Draw(sheet)
    for i, (name, caption) in enumerate(NAMES):
        pic = Image.open(folder / f"{name}.png").convert("RGB").resize((w, h), Image.LANCZOS)
        x, y = (i % 3) * w, (i // 3) * h
        sheet.paste(pic, (x, y))
        draw.rectangle((x, y, x + 400, y + 30), fill=(0, 0, 0))
        draw.text((x + 8, y + 8), caption, fill=(255, 255, 255))
    sheet.save(out)
    print(f"{out} {sheet.size}")


main()
