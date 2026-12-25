"""Pictures of a run side by side. python sheet.py <out.jpg> <columns> <w>x<h>[@zoom] <run/shot[:label]> ...   (cut from the middle, zoom 1 = as drawn)"""
import pathlib
import sys

from PIL import Image, ImageDraw

RUNS = pathlib.Path(__file__).resolve().parents[3] / "work/gated/P374/runs"
out, cols, size, *names = sys.argv[1:]
cols = int(cols)
size, _, zoom = size.partition("@")
w, h = map(int, size.split("x"))
zoom = float(zoom or 1)
sheet = Image.new("RGB", (w * cols, h * -(-len(names) // cols)))
for i, name in enumerate(names):
    name, _, label = name.partition(":")
    f = RUNS / f"{name}.png"
    if f.exists():
        im = Image.open(f).convert("RGB")
        cw, ch = w / zoom, h / zoom
        x, y = (im.width - cw) / 2, (im.height - ch) / 2
        im = im.crop((int(x), int(y), int(x + cw), int(y + ch))).resize((w, h), Image.LANCZOS)
        sheet.paste(im, (i % cols * w, i // cols * h))
    ImageDraw.Draw(sheet).text((i % cols * w + 8, i // cols * h + 6), label or name.split("/")[-1], fill="white", stroke_width=2, stroke_fill="black", font_size=20)
sheet.save(out, quality=88)
