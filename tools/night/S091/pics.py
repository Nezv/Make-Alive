"""The pictures for Nez: python tools/night/S091/pics.py
models/night/S091/shots -> library/gated/S091/scopes_sheet.png, qualities.png and scope.gif."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
SHOTS = ROOT / "models/night/S091/shots"
OUT = ROOT / "library/gated/S091"
OUT.mkdir(parents=True, exist_ok=True)


def font(size):
    try:
        return ImageFont.truetype("arialbd.ttf", size)
    except OSError:
        return ImageFont.load_default()


def sheet(name, rows, width=480):
    """rows: lists of (shot, label). Each tile `width` wide, 16:9."""
    height = width * 9 // 16
    page = Image.new("RGB", (width * max(len(r) for r in rows), height * len(rows)), (20, 20, 20))
    draw = ImageDraw.Draw(page)
    for y, row in enumerate(rows):
        for x, (shot, label) in enumerate(row):
            picture = Image.open(SHOTS / f"{shot}.png").convert("RGB").resize((width, height), Image.LANCZOS)
            page.paste(picture, (x * width, y * height))
            at = (x * width + 8, y * height + 6)
            box = draw.textbbox(at, label, font=font(16))
            draw.rectangle((box[0] - 4, box[1] - 3, box[2] + 4, box[3] + 3), fill=(0, 0, 0))
            draw.text(at, label, font=font(16), fill=(255, 255, 255))
    page.save(OUT / name, optimize=True)
    print(OUT / name, page.size)


sheet("scopes_sheet.png", [
    [("t5000_hip", "T-5000, hip"), ("t5000_raising", "raising"), ("t5000_aimed", "aimed, 6x")],
    [("dragunov_hip", "Dragunov, hip"), ("dragunov_raising", "raising"), ("dragunov_aimed", "aimed, 4x PSO-1")],
    [("night_naked", "night, naked eye"), ("night_t5000", "night, 6x, lit"), ("night_dragunov", "night, 4x, lit")],
], width=320)  # 960 wide at most
sheet("qualities.png", [
    [("quality_zoom", "0 zoom: no second camera"), ("quality_low", "1 low")],
    [("quality_medium", "2 medium (default)"), ("quality_high", "3 high")],
], width=480)

frames = sorted(SHOTS.glob("gif_*.png"))
if frames:
    pictures = [Image.open(p).convert("RGB").resize((640, 360), Image.LANCZOS) for p in frames]
    palette = pictures[len(pictures) // 2].quantize(colors=255, method=Image.MEDIANCUT)
    small = [p.quantize(palette=palette, dither=Image.FLOYDSTEINBERG) for p in pictures]
    small[0].save(OUT / "scope.gif", save_all=True, append_images=small[1:], duration=66, loop=0, optimize=True)
    print(OUT / "scope.gif", len(small), "frames", (OUT / "scope.gif").stat().st_size // 1024, "KB")
