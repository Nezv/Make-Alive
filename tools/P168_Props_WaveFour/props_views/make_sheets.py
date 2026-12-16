"""Nx2 sheets of the furniture's in-game pictures (S133 / P008): grey wave 1 (top row) against wave 2 (bottom row).

    python tools/P168_Props_WaveFour/props_views/make_sheets.py <pictures folder> <out folder>

Reads <pictures>/{grey,wave2}_<view>.png (shots.py's pictures of rooms.txt and closeups.txt, MA.PropTex 0 and 1) and writes
rooms_3x2.png (living, bedroom, kitchen, view a), rooms_b_3x2.png (view b), closeups_*_3x2.png (three close-ups each), and
gallery_<n>_ab.png (wave 1 above wave 2, 6x... of the gallery under the open sky)."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W = 960


def font(size):
    for name in ("segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def tile(path, label):
    img = Image.open(path).convert("RGB")
    img = img.resize((W, round(img.height * W / img.width)), Image.LANCZOS)
    d = ImageDraw.Draw(img)
    f = font(26)
    box = d.textbbox((12, 10), label, font=f)
    d.rectangle((box[0] - 6, box[1] - 4, box[2] + 6, box[3] + 4), fill=(0, 0, 0))
    d.text((12, 10), label, font=f, fill=(255, 255, 255))
    return img


def sheet(pics, out, cols=3):
    """pics: top row [(path, label)], bottom row [(path, label)] -> one image of `cols` columns by 2 rows."""
    top, bottom = pics
    tiles = [[tile(p, l) for p, l in row] for row in (top, bottom)]
    h = max(t.height for row in tiles for t in row)
    img = Image.new("RGB", (W * cols, h * 2), (10, 10, 10))
    for r, row in enumerate(tiles):
        for c, t in enumerate(row):
            img.paste(t, (c * W, r * h))
    img.save(out)
    print("wrote", out)


def main():
    pics, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)

    def row(word, names):
        return [(pics / f"{word}_{n}.png", f"{'wave 1 (grey)' if word == 'grey' else 'wave 2 (textures)'} · {n}") for n in names]

    for stem, names in (("rooms_a", ["living_a", "bedroom_a", "kitchen_a"]), ("rooms_b", ["living_b", "bedroom_b", "kitchen_b"]),
                        ("closeups_1", ["bed", "sofa", "desk"]), ("closeups_2", ["cabinet", "fridge", "toilet"])):
        sheet((row("grey", names), row("wave2", names)), out / f"{stem}_3x2.png")
    for n in range(1, 7):
        if (pics / f"grey_g{n}.png").exists():
            sheet((row("grey", [f"g{n}"]), row("wave2", [f"g{n}"])), out / f"gallery_{n}_1x2.png", cols=1)


main()
