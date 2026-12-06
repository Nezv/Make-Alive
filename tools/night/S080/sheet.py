"""The S080 sheet and turntable from render.py's pictures. Plain Python (Pillow):

    python tools/night/S080/sheet.py

library/gated/S080/melee_sheet.png: the five at one scale with their anchors marked, then each close up.
library/gated/S080/melee_turntable.gif: all five turning."""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "models" / "night" / "S080"
OUT = ROOT / "library" / "gated" / "S080"
NAMES = ["kitchen_knife", "machete", "baseball_bat", "fire_axe", "crowbar"]
INK, BACK = (235, 235, 238), (24, 24, 28)
GRIP, SUPPORT, EDGE = (90, 225, 110), (90, 170, 255), (255, 170, 40)


def font(size):
    try:
        return ImageFont.truetype("arialbd.ttf", size)
    except OSError:
        return ImageFont.load_default()


def dot(d, at, colour, r=5):
    x, y = at
    d.ellipse((x - r, y - r, x + r, y + r), fill=colour, outline=(10, 10, 10))


def lineup(info):
    shot = Image.open(SRC / "renders" / "lineup.png").convert("RGB")
    im = Image.new("RGB", (960, 1080), shot.getpixel((2, 2)))
    im.paste(shot, (0, 0))
    marks = json.loads((SRC / "renders" / "lineup.json").read_text(encoding="utf-8"))
    d = ImageDraw.Draw(im)
    for name in NAMES:
        m, i = marks[name], info[name]
        dot(d, m["grip"], GRIP)
        if "support" in m:
            dot(d, m["support"], SUPPORT)
        for k, r in (("edge_start", 3), ("edge_end", 3), ("edge", 5)):
            dot(d, m[k], EDGE, r)
        y = m["grip"][1]
        d.text((790, y - 18), i["title"], fill=INK, font=font(18))
        d.text((790, y + 4), "%d cm, %d tris" % (round(i["length"] * 100), i["triangles"]), fill=(185, 185, 190),
               font=font(14))
    x = 14
    for label, colour in (("main hand", GRIP), ("other hand", SUPPORT), ("striking edge", EDGE)):
        dot(d, (x + 5, 1042), colour)
        d.text((x + 16, 1033), label, fill=INK, font=font(15))
        x += 40 + int(d.textlength(label, font=font(15)))
    # a 20 cm ruler at the pictures' scale
    px = 840 * 0.2
    d.line((920 - px, 1042, 920, 1042), fill=INK, width=2)
    for at in (920 - px, 920):
        d.line((at, 1036, at, 1048), fill=INK, width=2)
    d.text((920 - px / 2 - 20, 1018), "20 cm", fill=INK, font=font(14))
    return im


def main():
    info = json.loads((SRC / "melee.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    cells = []
    for name, title in [(n, info[n]["title"]) for n in NAMES] + [("ends", "The striking ends")]:
        im = Image.open(SRC / "renders" / f"{name}.png").convert("RGB")
        ImageDraw.Draw(im).text((14, 10), title, fill=INK, font=font(26))
        cells.append(im)
    # the lineup fills two cells at the top left; the close-ups run round it
    sheet = Image.new("RGB", (1920, 2160), BACK)
    sheet.paste(lineup(info), (0, 0))
    for im, at in zip(cells, ((960, 0), (960, 540), (0, 1080), (960, 1080), (0, 1620), (960, 1620))):
        sheet.paste(im, at)
    sheet.save(OUT / "melee_sheet.png", optimize=True)
    frames = sorted((SRC / "renders").glob("turn_*.png"))
    if frames:
        ims = []
        for f in frames:
            im = Image.open(f).convert("RGB").resize((720, 630), Image.LANCZOS)
            ims.append(im.quantize(colors=192, method=Image.MEDIANCUT, dither=Image.NONE))
        ims[0].save(OUT / "melee_turntable.gif", save_all=True, append_images=ims[1:], duration=100, loop=0,
                    optimize=True)
    print("sheet and turntable in", OUT)


if __name__ == "__main__":
    main()
