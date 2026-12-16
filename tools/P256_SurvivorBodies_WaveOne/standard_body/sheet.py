"""The pictures Nez judges: the body beside each reference and its outline drawn over it, all round,
close up and with its triangles; and how far its outline is from the references'.

    python tools/P256_SurvivorBodies_WaveOne/standard_body/sheet.py --renders models/standard_body/renders --out work/gated/S029/standard
"""
import argparse
import json
import os

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
BACK = (26, 28, 34)
INK = (232, 232, 236)
DIM = (150, 152, 162)
LINE = (255, 150, 40)


def font(size):
    for name in ("segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def flat(path, back=BACK):
    im = Image.open(path).convert("RGBA")
    base = Image.new("RGBA", im.size, back + (255,))
    base.alpha_composite(im)
    return base.convert("RGB"), im.getchannel("A")


def captioned(images, labels, title, note="", height=None, pad=14):
    """Pictures side by side at one height, each with its name under a title."""
    h = height or max(i.height for i in images)
    images = [i.resize((round(i.width * h / i.height), h), Image.LANCZOS) for i in images]
    top = 78 if note else 56
    width = max(sum(i.width for i in images) + pad * (len(images) + 1), 900)
    sheet = Image.new("RGB", (width, top + 30 + h + pad), (18, 19, 23))
    d = ImageDraw.Draw(sheet)
    d.text((pad, 10), title, font=font(26), fill=INK)
    if note:
        d.text((pad, 46), note, font=font(17), fill=DIM)
    x = pad
    for im, label in zip(images, labels):
        d.text((x, top + 4), label, font=font(17), fill=DIM)
        sheet.paste(im, (x, top + 30))
        x += im.width + pad
    return sheet


def outline_over(ref, alpha):
    """The reference with the body's outline drawn on it."""
    alpha = alpha.resize(ref.size, Image.LANCZOS).point(lambda v: 255 if v > 127 else 0)
    edge = ImageChops.difference(alpha, alpha.filter(ImageFilter.MinFilter(3)))
    edge = edge.filter(ImageFilter.MaxFilter(3))
    out = ref.copy()
    out.paste(Image.new("RGB", ref.size, LINE), (0, 0), edge)
    return out


def outline_error(refs, name, alpha):
    """Mean distance, in centimetres, between the measured outline points and the body's outline on the
    same rows of the same picture."""
    cam = refs["cameras"][name]
    w, h = cam["size"]
    mask = np.array(alpha.resize((w * 4, h * 4), Image.LANCZOS)) > 127
    rows = refs["front_outline" if name == "front" else "side_outline"]
    per_metre = cam["focal"] / cam["distance"]
    errors = []
    for v, left, right in rows:
        line = np.nonzero(mask[min(h * 4 - 1, int(v * 4))])[0]
        if not len(line):
            continue
        if left is not None:
            errors.append((v, "left", (line[0] / 4 - left) / per_metre * 100))
        if right is not None:
            errors.append((v, "right", ((line[-1] + 1) / 4 - right) / per_metre * 100))
    return errors


FORM_ROWS = [("form_torso", "chest and belly"), ("form_torso34", "three-quarter"), ("form_torso_side", "side"),
             ("form_hips_front", "hips"), ("form_hips_back", "buttocks"), ("form_hips_back34", "buttocks, three-quarter")]


def forms(renders, out, tris):
    """The shapes without lights or shadows, all round and close."""
    names = ["form_front", "form_34", "form_side", "form_back34", "form_back"]
    top = captioned([flat(os.path.join(renders, n + ".png"))[0] for n in names],
                    ["front", "three-quarter", "left side", "back three-quarter", "back"], "The forms, without shadows",
                    tris, 1180)
    close = [flat(os.path.join(renders, n + ".png"))[0] for n, _ in FORM_ROWS]
    labels = [label for _, label in FORM_ROWS]
    low = captioned(close[:3], labels[:3], "Close", "", 860)
    seat = captioned(close[3:], labels[3:], "Hips", "", 860)
    sheet = Image.new("RGB", (max(top.width, low.width, seat.width), top.height + low.height + seat.height),
                      (18, 19, 23))
    y = 0
    for part in (top, low, seat):
        sheet.paste(part, (0, y))
        y += part.height
    sheet.save(out)


def before_after(before, after, out):
    """Each close view twice: the pass before, and this one."""
    rows = []
    for name, label in FORM_ROWS:
        pair = [flat(os.path.join(d, name + ".png"))[0] for d in (before, after)]
        rows.append(captioned(pair, ["pass 1", "pass 2"], label, "", 760))
    cols = 2
    width = max(r.width for r in rows)
    height = max(r.height for r in rows)
    sheet = Image.new("RGB", (width * cols, height * ((len(rows) + 1) // cols)), (18, 19, 23))
    for i, r in enumerate(rows):
        sheet.paste(r, ((i % cols) * width, (i // cols) * height))
    sheet.save(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--renders", default=os.path.join(ROOT, "models", "standard_body", "renders"))
    ap.add_argument("--out", default=os.path.join(ROOT, "work", "gated", "S029", "standard"))
    ap.add_argument("--stats", default="")
    ap.add_argument("--print", action="store_true", help="the outline's misses row by row")
    ap.add_argument("--before", default="", help="form renders of an earlier pass: draw before_after.png")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(HERE, "refs.json")) as f:
        refs = json.load(f)
    r = lambda n: os.path.join(a.renders, n + ".png")  # noqa: E731
    stats = {}
    if a.stats and os.path.exists(a.stats):
        with open(a.stats) as f:
            stats = json.load(f)
    tris = "%s triangles" % f"{stats['triangles']:,}" if stats else "dense preview"
    means = {}
    for name, label in (("front", "front"), ("diagonal", "diagonal"), ("side", "side")):
        if not os.path.exists(r("ref_" + name)):
            continue
        ref = Image.open(os.path.join(ROOT, refs["cameras"][name]["file"])).convert("RGB")
        mine, alpha = flat(r("ref_" + name), BACK if name != "side" else (14, 22, 30))
        scale = mine.width / ref.width
        big = ref.resize(mine.size, Image.LANCZOS)
        over = outline_over(big, alpha)
        note = tris + "; orange: our outline drawn on your picture"
        if name != "diagonal":
            errors = outline_error(refs, name, alpha)
            means[name] = float(np.mean([abs(e) for _, _, e in errors]))
            note += "; outline off by %.1f cm on average" % means[name]
            if a.print:
                for v, side, e in errors:
                    print("%s row %d %-5s %+5.1f cm" % (name, v, side, e))
        height = min(1332, mine.height) if scale > 1 else 1300
        captioned([big, mine, over], ["your reference", "our body (no head)", "outline over yours"],
                  "Standard male body against the %s reference" % label, note, height).save(
            os.path.join(a.out, "vs_%s.png" % name))
    if os.path.exists(r("round_front")):
        names = ["round_front", "round_34", "round_side", "round_back34", "round_back"]
        captioned([flat(r(n))[0] for n in names], ["front", "three-quarter", "left side", "back three-quarter", "back"],
                  "All round", tris, 1180).save(os.path.join(a.out, "turnaround.png"))
    if os.path.exists(r("close_torso")):
        top = [flat(r(n))[0] for n in ("close_torso", "close_back")]
        low = [flat(r(n))[0] for n in ("close_hand", "close_hand_front", "close_foot", "close_legs")]
        one = captioned(top, ["torso", "back"], "Close up", tris, 900)
        two = captioned(low, ["fist", "fist from the front", "foot", "legs"], "Hands, feet, legs", "", 640)
        both = Image.new("RGB", (max(one.width, two.width), one.height + two.height), (18, 19, 23))
        both.paste(one, (0, 0))
        both.paste(two, (0, one.height))
        both.save(os.path.join(a.out, "closeups.png"))
    if os.path.exists(r("wire")):
        captioned([flat(r("wire"), (170, 172, 178))[0], flat(r("wire_torso"), (170, 172, 178))[0]],
                  ["whole body", "torso"], "The triangles", tris, 1100).save(os.path.join(a.out, "wire.png"))
    if os.path.exists(r("form_front")):
        forms(a.renders, os.path.join(a.out, "forms.png"), tris)
        if a.before:
            before_after(a.before, a.renders, os.path.join(a.out, "before_after.png"))
    print("outline error cm: " + ", ".join("%s %.2f" % kv for kv in means.items()))


if __name__ == "__main__":
    main()
