"""S118 step 2: the jeans sheets, 4 columns by 2 rows (her, then him), from the pictures the game takes. Plain Python with Pillow.

    python tools/P258_Clothes_WaveThree/characters/dice/jeans_sheet.py <shots folder> <out folder> [grey prefix her] [grey prefix his]

The shots are `-MADiceSheet=<folder> -MAJeansShots` pictures (jeans_her_front.png ... jeans_his_hem.png). Out:
  jeans_whole_4x2.png    front, side, back, three quarters (textured, in the game's lighting)
  jeans_closeups_4x2.png the front pocket, the fly, a back pocket, the hem
  jeans_grey_4x2.png     only when two prefixes are given: review.py's grey renders (`<prefix>_front.png` ...)
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw


def tile(pictures, labels, out, cell, crop=None):
    sheet = Image.new("RGB", (cell[0] * 4, cell[1] * 2), (8, 8, 10))
    draw = ImageDraw.Draw(sheet)
    for i, (path, label) in enumerate(zip(pictures, labels)):
        img = Image.open(path).convert("RGB")
        if crop:
            img = img.crop(crop)
        sheet.paste(img.resize(cell, Image.LANCZOS), ((i % 4) * cell[0], (i // 4) * cell[1]))
        draw.text(((i % 4) * cell[0] + 10, (i // 4) * cell[1] + 8), label, fill=(210, 210, 205))
    sheet.save(out)


def main():
    shots, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    whole = ["front", "side", "back", "three quarters"]
    wfiles = ["front", "side", "back", "three"]
    close = ["front pocket", "fly", "back pocket", "hem"]
    cfiles = ["pocket", "fly", "backpocket", "hem"]
    pics = lambda who, names: [shots / f"jeans_{who}_{n}.png" for n in names]
    # a 1920x1080 frame holds one person: the middle of it, upright
    tile(pics("her", wfiles) + pics("his", wfiles), [f"her {w}" for w in whole] + [f"his {w}" for w in whole],
         out / "jeans_whole_4x2.png", (450, 810), crop=(660, 0, 1260, 1080))
    tile(pics("her", cfiles) + pics("his", cfiles), [f"her {w}" for w in close] + [f"his {w}" for w in close],
         out / "jeans_closeups_4x2.png", (600, 450), crop=(240, 0, 1680, 1080))
    if len(sys.argv) >= 5:
        views = ["front", "side", "back", "three"]
        grey = [Path(f"{sys.argv[3]}_{v}.png") for v in views] + [Path(f"{sys.argv[4]}_{v}.png") for v in views]
        tile(grey, [f"her {w}" for w in whole] + [f"his {w}" for w in whole], out / "jeans_grey_4x2.png", (450, 600))
    print("SHEETS", out)


if __name__ == "__main__":
    main()
