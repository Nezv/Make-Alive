"""python sheet.py <out.jpg> <view> <columns> <run>/<index>=<label> ...: pictures of shoot.py's runs on one labelled sheet."""
import sys

from PIL import Image, ImageDraw, ImageFont

from pathlib import Path

RUNS = Path(__file__).resolve().parents[3] / "work/gated/P374/runs"
out, view, cols, *items = sys.argv[1:]
cols = int(cols)
W = 1400 // cols
H, bar = W, 26
rows = (len(items) + cols - 1) // cols
sheet = Image.new("RGB", (W * cols, (H + bar) * rows), (18, 18, 20))
pen, font = ImageDraw.Draw(sheet), ImageFont.truetype("segoeui.ttf", 16)
for i, item in enumerate(items):
    where, label = item.replace("_", " ").split("=")
    run, k = where.split("/")
    im = Image.open(RUNS / run / f"{k}_{view}.png").convert("RGB")
    im = im.crop((0, 0, im.width, im.width)).resize((W, H), Image.LANCZOS)
    x, y = i % cols * W, i // cols * (H + bar)
    sheet.paste(im, (x, y))
    pen.text((x + 8, y + H + 2), label, (235, 235, 235), font)
sheet.save(out, quality=90)
print("PICTURE", out)
