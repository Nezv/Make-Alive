#!/usr/bin/env python3
"""P370: pictures of the same places before and after, side by side, from two folders of tools\\verify.py --views.

    python tools/P370_City_WaveFive/before_after.py <out.jpg> <view> [<view> ...] --runs <before> <after> [<before> <after> ...]
                                                    [--titles Haleford ...] [--width 700]

One row per city and view, the before on the left. Or --single <run> <run> ...: one
picture per cell, --columns wide."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def shot(run, view):
    found = sorted(Path(run).glob(f"*_{view}.png"))
    if not found:
        raise SystemExit(f"no picture of {view} in {run}")
    return Image.open(found[0]).convert("RGB")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("out")
    p.add_argument("views", nargs="+")
    p.add_argument("--runs", nargs="+", default=[])
    p.add_argument("--single", nargs="+", default=[])
    p.add_argument("--columns", type=int, default=3)
    p.add_argument("--titles", nargs="+", default=[])
    p.add_argument("--labels", nargs=2, default=["before", "now"])
    p.add_argument("--width", type=int, default=700)
    o = p.parse_args()
    cells = []
    if o.runs:
        for i in range(0, len(o.runs), 2):
            title = o.titles[i // 2] if i // 2 < len(o.titles) else Path(o.runs[i + 1]).name
            for view in o.views:
                cells += [(shot(o.runs[i], view), f"{title}, {view.replace('_', ' ')}: {o.labels[0]}"),
                          (shot(o.runs[i + 1], view), f"{title}, {view.replace('_', ' ')}: {o.labels[1]}")]
        columns = 2
    else:
        for run in o.single:
            for view in o.views:
                if list(Path(run).glob(f"*_{view}.png")):
                    cells.append((shot(run, view), view.replace("_", " ")))
        columns = o.columns
    w, gap, band = o.width, 6, 26
    h = max(round(im.height * w / im.width) for im, _ in cells)
    rows = -(-len(cells) // columns)
    sheet = Image.new("RGB", (columns * w + (columns - 1) * gap, rows * (h + band) + (rows - 1) * gap), (24, 24, 24))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("segoeui.ttf", 16)
    for i, (im, text) in enumerate(cells):
        x, y = (i % columns) * (w + gap), (i // columns) * (h + band + gap)
        draw.text((x + 8, y + 2), text, font=font, fill=(235, 235, 235))
        sheet.paste(im.resize((w, round(im.height * w / im.width)), Image.LANCZOS), (x, y + band))
    sheet.save(o.out, quality=86)
    print(o.out, sheet.size)


if __name__ == "__main__":
    main()
