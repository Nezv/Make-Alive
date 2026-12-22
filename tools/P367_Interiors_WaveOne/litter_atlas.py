#!/usr/bin/env python3
"""P367: the one picture every litter model is painted from: assets/litter/atlas.png, 8 x 8 cells of 128 px.

    python -I tools\\P367_Interiors_WaveOne\\litter_atlas.py

Drawn here (no brands, no real people); the cardboard cell is ambientCG's Cardboard001 (CC0). CELLS names each cell by
its number; make_litter.py gives each model the cell it shows. Alpha cuts the outline of torn paper.
"""
import io
import math
import random
import urllib.request
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "litter"
N, C = 8, 128

CELLS = [
    "paper_text", "paper_form", "paper_lined", "receipt", "photo_land", "photo_room", "folder_manila", "folder_blue",
    "can_red", "can_blue", "can_green", "can_top", "bottle_green", "bottle_brown", "bottle_water", "cap",
    "packet_red", "packet_yellow", "packet_blue", "cardboard", "cereal_box", "book_red", "book_blue", "book_pages",
    "cloth_denim", "cloth_check", "cloth_white", "cloth_grey", "cloth_olive", "plate", "mug", "toy_red",
    "toy_yellow", "toy_fur", "ball", "bandage", "glove", "medbox", "plaster", "wood",
    "glass", "pillow",
]


def speckle(img, rng, amount):
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            d = rng.randint(-amount, amount)
            r, g, b, a = px[x, y]
            px[x, y] = (max(0, min(255, r + d)), max(0, min(255, g + d)), max(0, min(255, b + d)), a)


def solid(colour):
    return Image.new("RGBA", (C, C), colour + (255,))


def lines(d, rng, x0, x1, y0, y1, step, ink, thick=2):
    y = y0
    while y < y1:
        x = x0
        end = x0 + (x1 - x0) * rng.uniform(0.55, 1.0)
        while x < end:
            w = rng.randint(3, 11)
            d.rectangle([x, y, min(x + w, end), y + thick], fill=ink)
            x += w + 3
        y += step


def ragged(img, rng, step=8, depth=4):
    """Torn edges: alpha cut along the border."""
    mask = Image.new("L", img.size, 0)
    d = ImageDraw.Draw(mask)
    w, h = img.size
    pts = [(x, rng.randint(0, depth)) for x in range(0, w, step)]
    pts += [(w - rng.randint(0, depth), y) for y in range(0, h, step)]
    pts += [(x, h - rng.randint(0, depth)) for x in range(w - 1, 0, -step)]
    pts += [(rng.randint(0, depth), y) for y in range(h - 1, 0, -step)]
    d.polygon(pts, fill=255)
    img.putalpha(mask)


def cell(name, rng, cardboard):
    img = solid((200, 200, 200))
    d = ImageDraw.Draw(img)
    ink = (70, 70, 78, 255)
    if name.startswith("paper") or name == "receipt":
        base = (228, 224, 212) if name != "receipt" else (236, 234, 228)
        img = solid(base)
        d = ImageDraw.Draw(img)
        if name == "paper_text":
            d.rectangle([14, 10, 70, 17], fill=ink)
            lines(d, rng, 14, 114, 28, 116, 7, ink)
        elif name == "paper_form":
            d.rectangle([10, 8, 118, 22], fill=(120, 130, 150, 255))
            for y in range(32, 118, 17):
                d.rectangle([10, y, 118, y + 13], outline=(110, 110, 120, 255))
                lines(d, rng, 14, 60, y + 5, y + 8, 9, ink)
        elif name == "paper_lined":
            for y in range(20, 122, 10):
                d.line([4, y, 124, y], fill=(130, 160, 190, 255))
            d.line([22, 4, 22, 124], fill=(190, 110, 110, 255))
            lines(d, rng, 28, 112, 24, 100, 10, (40, 50, 110, 255))
        else:
            lines(d, rng, 30, 98, 8, 100, 6, (90, 90, 90, 255), 1)
            d.rectangle([30, 108, 98, 118], fill=(60, 60, 60, 255))
        ragged(img, rng)
    elif name.startswith("photo"):
        img = solid((235, 232, 224))
        d = ImageDraw.Draw(img)
        if name == "photo_land":
            d.rectangle([9, 9, 119, 119], fill=(140, 170, 196, 255))
            d.polygon([(9, 90), (40, 55), (72, 84), (96, 62), (119, 86), (119, 119), (9, 119)], fill=(96, 118, 80, 255))
            d.ellipse([84, 20, 104, 40], fill=(232, 214, 150, 255))
        else:
            d.rectangle([9, 9, 119, 119], fill=(150, 126, 108, 255))
            for x, tall, col in ((34, 56, (70, 80, 110)), (66, 46, (130, 66, 60)), (96, 70, (80, 96, 76))):
                d.ellipse([x - 11, 119 - tall - 22, x + 11, 119 - tall], fill=(196, 164, 140, 255))
                d.polygon([(x - 18, 119), (x - 12, 119 - tall), (x + 12, 119 - tall), (x + 18, 119)], fill=col + (255,))
        img = img.filter(ImageFilter.GaussianBlur(0.6))
    elif name.startswith("folder"):
        col = (206, 176, 112) if name == "folder_manila" else (66, 98, 140)
        img = solid(col)
        d = ImageDraw.Draw(img)
        d.rectangle([20, 30, 96, 58], fill=(230, 228, 218, 255))
        lines(d, rng, 26, 90, 36, 54, 8, ink)
        speckle(img, rng, 7)
    elif name.startswith("can_") and name != "can_top":
        col = {"can_red": (168, 44, 36), "can_blue": (40, 78, 150), "can_green": (52, 122, 66)}[name]
        img = solid(col)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, 128, 10], fill=(176, 178, 180, 255))
        d.rectangle([0, 118, 128, 128], fill=(176, 178, 180, 255))
        for x in (14, 78):
            d.ellipse([x, 34, x + 36, 76], fill=(226, 214, 170, 255))
            lines(d, rng, x, x + 40, 86, 106, 9, (235, 232, 224, 255), 4)
        speckle(img, rng, 8)
    elif name == "can_top":
        img = solid((160, 164, 168))
        d = ImageDraw.Draw(img)
        for r in (58, 46, 22):
            d.ellipse([64 - r, 64 - r, 64 + r, 64 + r], outline=(110, 112, 118, 255), width=4)
        speckle(img, rng, 10)
    elif name.startswith("bottle"):
        col = {"bottle_green": (48, 98, 58), "bottle_brown": (102, 64, 34), "bottle_water": (168, 196, 208)}[name]
        img = solid(col)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 48, 128, 92], fill=(222, 218, 204, 255))
        lines(d, rng, 6, 122, 58, 86, 10, (90, 60, 60, 255), 3)
        d.rectangle([20, 0, 30, 128], fill=tuple(min(255, c + 50) for c in col) + (255,))
    elif name == "cap":
        img = solid((190, 60, 50))
    elif name.startswith("packet"):
        col = {"packet_red": (182, 52, 42), "packet_yellow": (214, 170, 40), "packet_blue": (46, 96, 166)}[name]
        img = solid(col)
        d = ImageDraw.Draw(img)
        d.ellipse([26, 30, 102, 92], fill=(238, 232, 206, 255))
        lines(d, rng, 40, 90, 46, 80, 12, col + (255,), 5)
        for x in range(0, 128, 8):
            d.rectangle([x, 0, x + 3, 9], fill=(200, 200, 204, 255))
            d.rectangle([x, 119, x + 3, 128], fill=(200, 200, 204, 255))
        for _ in range(14):
            x, y = rng.randint(0, 100), rng.randint(0, 120)
            d.line([x, y, x + rng.randint(8, 30), y + rng.randint(-8, 8)], fill=(245, 245, 240, 70), width=2)
    elif name == "cardboard":
        img = cardboard.resize((C, C), Image.LANCZOS).convert("RGBA")
        ImageDraw.Draw(img).rectangle([0, 56, 128, 70], fill=(168, 140, 96, 255))
    elif name == "cereal_box":
        img = solid((226, 158, 46))
        d = ImageDraw.Draw(img)
        d.rectangle([10, 10, 118, 44], fill=(150, 40, 34, 255))
        d.ellipse([30, 62, 98, 118], fill=(238, 232, 220, 255))
        for _ in range(40):
            x, y = rng.randint(40, 86), rng.randint(70, 104)
            d.ellipse([x, y, x + 8, y + 6], fill=(182, 124, 54, 255))
    elif name.startswith("book") and name != "book_pages":
        img = solid((126, 40, 36) if name == "book_red" else (38, 62, 100))
        d = ImageDraw.Draw(img)
        d.rectangle([12, 12, 116, 116], outline=(196, 168, 100, 255), width=3)
        lines(d, rng, 26, 100, 34, 64, 12, (214, 190, 130, 255), 4)
        speckle(img, rng, 9)
    elif name == "book_pages":
        img = solid((222, 214, 190))
        d = ImageDraw.Draw(img)
        lines(d, rng, 8, 60, 14, 118, 6, ink, 1)
        lines(d, rng, 70, 122, 14, 118, 6, ink, 1)
        d.line([64, 0, 64, 128], fill=(150, 140, 120, 255), width=3)
    elif name.startswith("cloth") or name == "pillow":
        col = {"cloth_denim": (66, 92, 130), "cloth_check": (140, 52, 46), "cloth_white": (208, 204, 194),
               "cloth_grey": (108, 110, 114), "cloth_olive": (104, 106, 70), "pillow": (214, 208, 196)}[name]
        img = solid(col)
        d = ImageDraw.Draw(img, "RGBA")
        if name == "cloth_check":
            for k in range(0, 128, 22):
                d.rectangle([k, 0, k + 8, 128], fill=(20, 24, 30, 90))
                d.rectangle([0, k, 128, k + 8], fill=(20, 24, 30, 90))
        if name == "pillow":
            for k in range(8, 128, 20):
                d.rectangle([k, 0, k + 5, 128], fill=(140, 160, 180, 110))
        speckle(img, rng, 12)
    elif name == "plate":
        img = solid((222, 222, 216))
        d = ImageDraw.Draw(img)
        d.ellipse([8, 8, 120, 120], outline=(80, 110, 150, 255), width=5)
    elif name == "mug":
        img = solid((86, 122, 156))
        speckle(img, rng, 5)
    elif name == "toy_red":
        img = solid((186, 46, 40))
    elif name == "toy_yellow":
        img = solid((222, 178, 36))
    elif name == "toy_fur":
        img = solid((150, 108, 70))
        speckle(img, rng, 28)
    elif name == "ball":
        img = solid((214, 214, 208))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 40, 128, 88], fill=(180, 52, 46, 255))
        d.rectangle([0, 56, 128, 72], fill=(46, 80, 140, 255))
    elif name == "bandage":
        img = solid((222, 214, 196))
        d = ImageDraw.Draw(img)
        for k in range(0, 128, 6):
            d.line([0, k, 128, k], fill=(196, 188, 170, 255))
            d.line([k, 0, k, 128], fill=(206, 198, 182, 255))
        d.ellipse([70, 50, 100, 80], fill=(122, 40, 34, 255))
    elif name == "glove":
        img = solid((120, 160, 196))
        speckle(img, rng, 9)
    elif name == "medbox":
        img = solid((230, 230, 224))
        d = ImageDraw.Draw(img)
        d.rectangle([52, 20, 76, 72], fill=(54, 130, 90, 255))
        d.rectangle([40, 32, 88, 60], fill=(54, 130, 90, 255))
        lines(d, rng, 14, 114, 86, 116, 10, ink, 3)
    elif name == "plaster":
        img = solid((196, 192, 182))
        speckle(img, rng, 26)
    elif name == "wood":
        img = solid((128, 92, 56))
        d = ImageDraw.Draw(img)
        for _ in range(30):
            y = rng.randint(0, 127)
            d.line([0, y, 128, y + rng.randint(-6, 6)], fill=(96, 66, 40, 255))
        speckle(img, rng, 10)
    elif name == "glass":
        img = solid((182, 204, 204))
        speckle(img, rng, 14)
    return img


def cardboard_picture():
    keep = OUT / "cardboard.jpg"
    if not keep.is_file():
        req = urllib.request.Request("https://ambientcg.com/get?file=Cardboard001_1K-JPG.zip",
                                     headers={"User-Agent": "asset-fetch/1.0"})
        with urllib.request.urlopen(req, timeout=180) as r:
            data = r.read()
        with zipfile.ZipFile(io.BytesIO(data)) as z:  # read by name into memory
            name = next(n for n in z.namelist() if n.endswith("_Color.jpg"))
            Image.open(io.BytesIO(z.read(name))).convert("RGB").resize((256, 256), Image.LANCZOS).save(keep, quality=90)
    return Image.open(keep)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cardboard = cardboard_picture()
    atlas = Image.new("RGBA", (N * C, N * C), (128, 128, 128, 255))
    for i, name in enumerate(CELLS):
        atlas.paste(cell(name, random.Random(36700 + i), cardboard), ((i % N) * C, (i // N) * C))
    atlas.save(OUT / "atlas.png", optimize=True)
    (OUT / "SOURCES.md").write_text(
        "# Litter (P367)\n\n"
        "Models (`*.glb`) and `atlas.png` are our own, made by `tools/P367_Interiors_WaveOne/make_litter.py` and\n"
        "`litter_atlas.py`. `cardboard.jpg`: Cardboard001, ambientCG (https://ambientcg.com/a/Cardboard001), CC0.\n",
        encoding="utf-8")
    print(f"atlas: {len(CELLS)} cells -> {OUT / 'atlas.png'}")


if __name__ == "__main__":
    main()
