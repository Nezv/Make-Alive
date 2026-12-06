"""The pictures of the scopes in the packed game: python tools/night/S091/game_pics.py [shots folder]
models/night/S091/gameshots (the run `-ScopeShots=<folder>` of the game, see INTEGRATE.md) ->
library/gated/S091/game_scopes_sheet.png, game_qualities.png, game_scope.gif, and the frame times in REPORT form."""
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "models/night/S091/gameshots"
OUT = ROOT / "library/gated/S091"
OUT.mkdir(parents=True, exist_ok=True)


def font(size):
    try:
        return ImageFont.truetype("arialbd.ttf", size)
    except OSError:
        return ImageFont.load_default()


def sheet(name, rows, width):
    height = width * 9 // 16
    page = Image.new("RGB", (width * max(len(r) for r in rows), height * len(rows)), (20, 20, 20))
    draw = ImageDraw.Draw(page)
    for y, row in enumerate(rows):
        for x, (shot, label) in enumerate(row):
            file = SHOTS / f"{shot}.png"
            if not file.exists():
                continue
            picture = Image.open(file).convert("RGB").resize((width, height), Image.LANCZOS)
            page.paste(picture, (x * width, y * height))
            at = (x * width + 8, y * height + 6)
            box = draw.textbbox(at, label, font=font(16))
            draw.rectangle((box[0] - 4, box[1] - 3, box[2] + 4, box[3] + 3), fill=(0, 0, 0))
            draw.text(at, label, font=font(16), fill=(255, 255, 255))
    page.save(OUT / name, optimize=True)
    print(OUT / name, page.size)


sheet("game_scopes_sheet.png", [
    [("day_t5000_hip", "T-5000, hip, day"), ("day_t5000_aimed", "aimed, 6x"), ("night_t5000_aimed", "night, 6x, lit reticle")],
    [("day_dragunov_hip", "Dragunov, hip, day"), ("day_dragunov_aimed", "aimed, 4x PSO-1"), ("night_dragunov_aimed", "night, 4x, lit reticle")],
], width=320)
sheet("game_qualities.png", [
    [("quality_zoom", "0 zoom: no second camera"), ("quality_low", "1 low")],
    [("quality_medium", "2 medium (default)"), ("quality_high", "3 high")],
], width=480)

frames = sorted(SHOTS.glob("gif_*.png"))
if frames:
    pictures = [Image.open(p).convert("RGB").resize((640, 360), Image.LANCZOS) for p in frames]
    palette = pictures[len(pictures) // 2].quantize(colors=255, method=Image.MEDIANCUT)
    small = [p.quantize(palette=palette, dither=Image.FLOYDSTEINBERG) for p in pictures]
    small[0].save(OUT / "game_scope.gif", save_all=True, append_images=small[1:], duration=66, loop=0, optimize=True)
    print(OUT / "game_scope.gif", len(small), "frames", (OUT / "game_scope.gif").stat().st_size // 1024, "KB")
