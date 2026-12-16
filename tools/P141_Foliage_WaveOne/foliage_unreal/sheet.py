"""P142's gate sheet: the six game pictures of views_p142.txt as 3 columns x 2 rows with a caption each.

    python tools/P141_Foliage_WaveOne/foliage_unreal/sheet.py <folder with 1_rest.png ...> <out.png>
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

NAMES = [("1_rest", "1  at rest (no wind)"), ("2_breeze", "2  breeze 4 m/s"), ("3_gale", "3  gale 10 m/s, gusting"),
         ("4_walker_outside", "4  walker 2.3 m away: untouched"), ("5_walker_edge", "5  walker at the edge: parting"),
         ("6_walker_inside", "6  walker inside: parted round the body")]


def main():
    folder, out = Path(sys.argv[1]), Path(sys.argv[2])
    w, h = 960, 540
    sheet = Image.new("RGB", (w * 3, h * 2), (20, 20, 20))
    draw = ImageDraw.Draw(sheet)
    for i, (name, caption) in enumerate(NAMES):
        pic = Image.open(folder / f"{name}.png").convert("RGB").resize((w, h), Image.LANCZOS)
        x, y = (i % 3) * w, (i // 3) * h
        sheet.paste(pic, (x, y))
        draw.rectangle((x, y, x + 520, y + 30), fill=(0, 0, 0))
        draw.text((x + 8, y + 8), caption, fill=(255, 255, 255))
    sheet.save(out)
    print(f"{out} {sheet.size}")


main()
