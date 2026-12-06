"""The picture chores threads kept writing scripts for (S036): sheets, crops, differences, numbers.

    python tools/pics.py sheet out.png a.png b.png "renders/*.png" [--cols 3] [--labels "before,after"]
                          [--width 1600] [--crop X,Y,W,H]   one labelled sheet; --crop cuts every picture first
    python tools/pics.py crop in.png out.png X,Y,W,H [--zoom 4]
    python tools/pics.py diff before.png after.png [heat.png]   how much changed and where
    python tools/pics.py stats a.png b.png ...                  size, brightness, near-black, near-white

One sheet read once costs less than the same pictures read one by one. Sheets stay at most --width wide."""
import argparse
import glob
import math
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

BACK, INK, GAP, LABEL = (24, 24, 28), (235, 235, 235), 8, 22


def expand(patterns):
    out = []
    for p in patterns:
        hits = sorted(glob.glob(p, recursive=True)) if any(c in p for c in "*?[") else [p]
        if not hits or not Path(hits[0]).is_file():
            raise SystemExit("no picture: %s" % p)
        out += hits
    return out


def box(text):
    x, y, w, h = (int(v) for v in text.split(","))
    return (x, y, x + w, y + h)


def load(path, crop=None):
    with Image.open(path) as opened:
        opened.load()
        im = opened
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        base = Image.new("RGBA", im.size, BACK + (255,))
        base.alpha_composite(im)
        im = base
    im = im.convert("RGB")
    return im.crop(box(crop)) if crop else im


def font():
    try:
        return ImageFont.truetype("arial.ttf", 15)
    except OSError:
        return ImageFont.load_default()


def sheet(out, paths, cols=None, labels=None, width=1600, crop=None):
    images = [load(p, crop) for p in paths]
    names = labels or [Path(p).stem for p in paths]
    if len(names) != len(images):
        raise SystemExit("%d labels for %d pictures" % (len(names), len(images)))
    cols = max(1, min(cols or math.ceil(math.sqrt(len(images))), len(images)))
    cell_w = min((width - GAP * (cols + 1)) // cols, max(i.width for i in images))
    scaled = [i.resize((cell_w, max(1, round(i.height * cell_w / i.width))), Image.LANCZOS) for i in images]
    rows = [scaled[i:i + cols] for i in range(0, len(scaled), cols)]
    heights = [max(i.height for i in row) for row in rows]
    page = Image.new("RGB", (GAP + cols * (cell_w + GAP), GAP + sum(h + LABEL + GAP for h in heights)), BACK)
    draw, f = ImageDraw.Draw(page), font()
    y = GAP
    for r, row in enumerate(rows):
        for c, im in enumerate(row):
            x = GAP + c * (cell_w + GAP)
            draw.text((x, y + 2), names[r * cols + c], fill=INK, font=f)
            page.paste(im, (x, y + LABEL))
        y += heights[r] + LABEL + GAP
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    page.save(out)
    return "%s  %dx%d, %d pictures" % (out, page.width, page.height, len(images))


def crop_to(src, out, region, zoom=1):
    im = load(src, region)
    if zoom != 1:
        im = im.resize((round(im.width * zoom), round(im.height * zoom)), Image.NEAREST if zoom > 1 else Image.LANCZOS)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    im.save(out)
    return "%s  %dx%d" % (out, im.width, im.height)


def diff(a, b, out=None, tolerance=8):
    x, y = load(a), load(b)
    if x.size != y.size:
        return "different sizes: %s is %dx%d, %s is %dx%d" % (a, *x.size, b, *y.size)
    d = ImageChops.difference(x, y)
    r, g, bl = d.split()
    worst = ImageChops.lighter(ImageChops.lighter(r, g), bl)
    mask = worst.point(lambda v: 255 if v > tolerance else 0)
    changed = mask.histogram()[255]
    line = "changed %.2f%% of pixels (above %d of 255), mean difference %.2f" % (
        100 * changed / (x.width * x.height), tolerance, sum(ImageStat.Stat(d).mean) / 3)
    if changed:
        left, top, right, bottom = mask.getbbox()
        line += ", inside x=%d y=%d w=%d h=%d" % (left, top, right - left, bottom - top)
    if out:
        grey = x.convert("L").point(lambda v: v // 3).convert("RGB")
        grey.paste((255, 40, 40), mask=mask)
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        grey.save(out)
        line += "\n%s  (changed pixels in red)" % out
    return line


def stats(path):
    grey = load(path).convert("L")
    h, n = grey.histogram(), grey.width * grey.height
    return "%s  %dx%d  mean %.0f/255  near-black %.1f%%  near-white %.1f%%" % (
        path, grey.width, grey.height, ImageStat.Stat(grey).mean[0], 100 * sum(h[:8]) / n, 100 * sum(h[248:]) / n)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sheet")
    p.add_argument("out")
    p.add_argument("pictures", nargs="+")
    p.add_argument("--cols", type=int)
    p.add_argument("--labels")
    p.add_argument("--width", type=int, default=1600)
    p.add_argument("--crop")
    p = sub.add_parser("crop")
    p.add_argument("src")
    p.add_argument("out")
    p.add_argument("region")
    p.add_argument("--zoom", type=float, default=1)
    p = sub.add_parser("diff")
    p.add_argument("a")
    p.add_argument("b")
    p.add_argument("out", nargs="?")
    p = sub.add_parser("stats")
    p.add_argument("pictures", nargs="+")
    a = ap.parse_args(argv)
    for name in ("a", "b", "src"):   # a missing picture is one line, not a traceback
        if getattr(a, name, None):
            expand([getattr(a, name)])
    if a.cmd == "sheet":
        print(sheet(a.out, expand(a.pictures), a.cols, a.labels.split(",") if a.labels else None, a.width, a.crop))
    elif a.cmd == "crop":
        print(crop_to(a.src, a.out, a.region, a.zoom))
    elif a.cmd == "diff":
        print(diff(a.a, a.b, a.out))
    else:
        print("\n".join(stats(p) for p in expand(a.pictures)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
