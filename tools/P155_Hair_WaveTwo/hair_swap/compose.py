"""HS01: the 3x2 sheets from dice_shots.py's frames (3 women on the top row, 3 men below).

  python tools/P155_Hair_WaveTwo/hair_swap/compose.py <seed:slot,...six picks, women first> [NAME=dice_3x2:head|dice_full_3x2:full]
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[3] / "work/gated/hair_swap"
picks = [tuple(p.split(":")) for p in sys.argv[1].split(",")]
for name, kind, cell in (("dice_3x2.png", "head", (700, 700)), ("dice_full_3x2.png", "full", (480, 720))):
    sheet = Image.new("RGB", (cell[0] * 3, cell[1] * 2), (20, 20, 22))
    for i, (seed, slot) in enumerate(picks):
        f = OUT / "frames" / ("%s_%s_%s.png" % (seed, slot, kind))
        im = Image.open(f).convert("RGB")
        im.thumbnail(cell, Image.LANCZOS)
        x, y = (i % 3) * cell[0] + (cell[0] - im.width) // 2, (i // 3) * cell[1] + (cell[1] - im.height) // 2
        sheet.paste(im, (x, y))
        ImageDraw.Draw(sheet).text(((i % 3) * cell[0] + 8, (i // 3) * cell[1] + 6), "seed %s #%s" % (seed, slot), fill=(230, 230, 230))
    sheet.save(OUT / name)
    print("wrote", OUT / name)
