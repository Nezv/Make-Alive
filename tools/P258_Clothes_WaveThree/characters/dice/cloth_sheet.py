"""S118: the two sheets of step 1 from the pictures the game takes (-MADiceSheet=<folder> -MAClothShots). Plain Python with Pillow.

    python tools/P258_Clothes_WaveThree/characters/dice/cloth_sheet.py <shots_folder> [out_folder]

Out: fabrics_4x2.png (the eight fabrics, close up, a tile's real size in the caption) and before_after_3x2.png (three rolled groups of
three: wave 1's clothes above, wave 2's below, the same people). Every sheet is N columns by 2 rows (SPECS 7.17).
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[4]
FABRICS = ["denim", "twill", "canvas", "jersey", "rib", "flannel", "fleece", "leather"]
FONT = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 26)


def label(sheet, x, y, text):
    d = ImageDraw.Draw(sheet)
    w = d.textlength(text, font=FONT)
    d.rectangle((x + 8, y + 8, x + 24 + w, y + 46), fill=(0, 0, 0))
    d.text((x + 16, y + 10), text, fill=(235, 235, 235), font=FONT)


def main():
    shots = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else shots.parent
    out.mkdir(parents=True, exist_ok=True)
    tiles = json.loads((ROOT / "unreal/Source_models/fabric/fabric.json").read_text(encoding="utf-8"))

    side = 540
    sheet = Image.new("RGB", (side * 4, side * 2))
    for i, name in enumerate(FABRICS):
        im = Image.open(shots / ("swatch%d_%s.png" % (i, name))).convert("RGB")
        w, h = im.size
        im = im.crop(((w - h) // 2, 0, (w + h) // 2, h)).resize((side, side), Image.LANCZOS)
        x, y = (i % 4) * side, (i // 4) * side
        sheet.paste(im, (x, y))
        label(sheet, x, y, "%s  ·  a tile is %d cm" % (name, round(tiles[name]["tile_m"] * 100)))
    sheet.save(out / "fabrics_4x2.png")

    cw, ch = 960, 540
    sheet = Image.new("RGB", (cw * 3, ch * 2))
    for col in range(3):
        for row, kind in enumerate(("before", "after")):
            im = Image.open(shots / ("%s%d.png" % (kind, col + 1))).convert("RGB")
            im = im.crop((310, 90, 1670, 855)).resize((cw, ch), Image.LANCZOS)
            sheet.paste(im, (col * cw, row * ch))
            label(sheet, col * cw, row * ch, "wave 1: one flat colour" if kind == "before" else "wave 2: fabrics and palettes")
    sheet.save(out / "before_after_3x2.png")
    print("SHEETS", out)


main()
