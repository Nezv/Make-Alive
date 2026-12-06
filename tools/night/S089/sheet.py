"""The pictures for the report, from models/night/S089/shots into library/gated/S089:
sheet.png (noon, sunrise, night side by side, then the night's details) and switch.gif (day to night and back).
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
SHOTS = ROOT / "models/night/S089/shots"
OUT = ROOT / "library/gated/S089"
CELL = (480, 270)

ROWS = [  # (picture, label); None leaves the cell empty
    [("street_noon", "Noon, from the start"), ("street_sunrise", "Sunrise"), ("street_night", "Night")],
    [("mid_noon", "Noon, mid street"), ("mid_sunrise", "Sunrise"), ("mid_night", "Night")],
    [("above_noon", "Noon from above"), ("lamp_night", "Night: a lamp"), ("above_night", "Night from above")],
    [("inside_noon", "Ground floor, noon"), ("inside_night", "Ground floor, night"), None],
    [("upper_noon", "Upstairs, noon"), ("upper_night", "Upstairs, night"), None],
]


def label(image, text):
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=16)
    box = draw.textbbox((8, 6), text, font=font)
    draw.rectangle((box[0] - 5, box[1] - 4, box[2] + 5, box[3] + 4), fill=(0, 0, 0))
    draw.text((8, 6), text, fill=(255, 255, 255), font=font)


def sheet():
    rows = [r for r in ROWS if any(c and (SHOTS / f"{c[0]}.png").exists() for c in r)]
    out = Image.new("RGB", (CELL[0] * 3 + 8, CELL[1] * len(rows) + 4 * (len(rows) - 1)), (255, 255, 255))
    for y, row in enumerate(rows):
        for x, cell in enumerate(row):
            if cell and (SHOTS / f"{cell[0]}.png").exists():
                im = Image.open(SHOTS / f"{cell[0]}.png").convert("RGB").resize(CELL, Image.LANCZOS)
                label(im, cell[1])
                out.paste(im, (x * (CELL[0] + 4), y * (CELL[1] + 4)))
    out.save(OUT / "sheet.png", optimize=True)


def gif():
    frames = [Image.open(p).convert("RGB").resize((640, 360), Image.LANCZOS) for p in sorted(SHOTS.glob("switch_*.png"))]
    if not frames:
        return
    there_and_back = frames + frames[::-1]
    times = [120] * len(there_and_back)
    times[0] = times[len(frames) - 1] = times[len(frames)] = times[-1] = 700
    pal = [f.quantize(colors=160, method=Image.MEDIANCUT, dither=Image.FLOYDSTEINBERG) for f in there_and_back]
    pal[0].save(OUT / "switch.gif", save_all=True, append_images=pal[1:], duration=times, loop=0, optimize=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    sheet()
    gif()
    for f in sorted(OUT.iterdir()):
        print(f.name, f.stat().st_size // 1024, "KB")
