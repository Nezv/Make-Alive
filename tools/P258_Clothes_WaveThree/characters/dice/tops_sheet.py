"""S118 step 3: the inner tops' sheets, N columns by 2 rows (her above, him below), from the pictures the game takes. Plain Python, Pillow.

    python tools/P258_Clothes_WaveThree/characters/dice/tops_sheet.py <shots folder> <out folder>

The shots are `-MADiceSheet=<folder> -MATopShots` pictures (top_tee_her_front.png ... top_flannel_his_shoulders.png). Out:
  tops_whole_6x2.png         the front and the three quarters of the tee, the henley, the shirt
  tops_back_3x2.png          the backs
  tops_closeups_<g>_5x2.png  the collar, the placket and chest, the cuff, the hem, the back of the shoulders
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

GARMENTS = ["tee", "henley", "flannel"]
CLOSE = [("collar", "collar"), ("placket", "placket and chest"), ("cuff", "cuff"), ("hem", "hem"), ("shoulders", "back of the shoulders")]


def tile(cells, cols, out, cell, crop):
    """cells: [[(path, label)] per row]; every row has `cols` pictures."""
    sheet = Image.new("RGB", (cell[0] * cols, cell[1] * len(cells)), (8, 8, 10))
    draw = ImageDraw.Draw(sheet)
    for r, row in enumerate(cells):
        for c, (path, label) in enumerate(row):
            img = Image.open(path).convert("RGB").crop(crop)
            sheet.paste(img.resize(cell, Image.LANCZOS), (c * cell[0], r * cell[1]))
            draw.text((c * cell[0] + 8, r * cell[1] + 6), label, fill=(210, 210, 205))
    sheet.save(out)


def main():
    shots, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    pic = lambda g, who, v: shots / f"top_{g}_{who}_{v}.png"
    whole = (560, 0, 1360, 1080)  # a 1920x1080 frame holds one person: the middle of it, upright
    tile([[(pic(g, who, v), f"{who} {g} {v}") for g in GARMENTS for v in ("front", "three")] for who in ("her", "his")],
         6, out / "tops_whole_6x2.png", (300, 405), whole)
    tile([[(pic(g, who, "back"), f"{who} {g} back") for g in GARMENTS] for who in ("her", "his")],
         3, out / "tops_back_3x2.png", (420, 567), whole)
    for g in GARMENTS:
        tile([[(pic(g, who, v), f"{who} {g} {label}") for v, label in CLOSE] for who in ("her", "his")],
             5, out / f"tops_closeups_{g}_5x2.png", (480, 360), (240, 0, 1680, 1080))
    print("SHEETS", out)


if __name__ == "__main__":
    main()
