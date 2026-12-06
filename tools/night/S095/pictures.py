"""The shots run's pictures (models/night/S095/shots) into library/gated/S095/: sheets and GIFs.

    python tools/night/S095/pictures.py
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SHOTS = ROOT / "models/night/S095/shots"
OUT = ROOT / "library/gated/S095"
NAMES = ["p19", "p90", "type95", "ak47", "asval", "usas12", "spas12", "t5000", "dragunov"]


def sheet(name, files, columns, width=520):
    tiles = []
    for f in files:
        img = Image.open(SHOTS / f"{f}.png").convert("RGB")
        img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
        ImageDraw.Draw(img).text((8, 6), f, fill=(255, 255, 255))
        tiles.append(img)
    h = tiles[0].height
    rows = (len(tiles) + columns - 1) // columns
    out = Image.new("RGB", (columns * width, rows * h), (16, 16, 20))
    for i, t in enumerate(tiles):
        out.paste(t, ((i % columns) * width, (i // columns) * h))
    OUT.mkdir(parents=True, exist_ok=True)
    out.save(OUT / f"{name}.png", optimize=True)
    print(name, out.size)


def gif(name, prefix, width=480, ms=66):
    files = sorted(SHOTS.glob(f"{prefix}_*.png"))
    frames = []
    for f in files:
        img = Image.open(f).convert("RGB")
        frames.append(img.resize((width, round(img.height * width / img.width)), Image.LANCZOS).quantize(96, dither=Image.Dither.NONE))
    OUT.mkdir(parents=True, exist_ok=True)
    frames[0].save(OUT / f"{name}.gif", save_all=True, append_images=frames[1:], duration=ms, loop=0, optimize=True)
    print(name, len(frames), "frames")


if __name__ == "__main__":
    sheet("guns_hip", [f"hip_{n}" for n in NAMES], 3)
    sheet("guns_aimed", [f"aim_{n}" for n in NAMES], 3)
    night = [f"night_{k}_{n}" for n in ("ak47", "spas12", "dragunov", "asval") for k in ("dark", "flash")]
    sheet("night_flash", night, 2, 640)
    gif("ak47_day_burst_reload", "day")
    gif("spas12_pump_reload", "pump")
    gif("ak47_night_bursts", "night")
