"""Sheets of the standard survivors for Nez: each beside its reference, and a turntable. Plain Python (PIL).

    python tools/P256_SurvivorBodies_WaveTwo/standard_survivor/sheet.py compare <out.png> <render.png> <crown m> <chin m> <reference> <crown px>
                                            <chin px> [<sole px> <heel px>]
    python tools/P256_SurvivorBodies_WaveTwo/standard_survivor/sheet.py gif <out.gif> <frames glob> [<frames glob>...]

compare: a body render of shots.py (1.95 m over its height, centred 0.93 m up; crown and chin from its MARKS line)
beside the reference (crown and chin in pixels), both scaled to one head, crowns level, a line at every head down.
With the sole and heel, a mark where the reference's sole would be barefoot.
gif: one turntable, the frames of each glob (sorted) side by side.
"""
import glob
import sys

from PIL import Image, ImageDraw, ImageFont

HEAD = 120                  # pixels a head on the sheet
FRAME = (1.95, 0.93)        # shots.py's body frame: metres over the picture's height, metres up at its middle
INK, LINE, MARK = (230, 230, 230), (110, 160, 230), (230, 150, 90)


def font(size):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def panel(img, crown, head, heads):
    """The picture scaled to HEAD a head and cropped from half a head above the crown to `heads` below it."""
    s = HEAD / head
    img = img.convert("RGB").resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    top = round(crown * s - HEAD / 2)
    return img.crop((0, top, img.width, top + round(HEAD * (heads + 1)))), s


def compare(out, render, crown_m, chin_m, ref, crown_px, chin_px, sole_px=None, heel_px=None):
    r = Image.open(render)
    per_m = r.height / FRAME[0]
    crown_r = r.height / 2 - (float(crown_m) - FRAME[1]) * per_m
    head_r = (float(crown_m) - float(chin_m)) * per_m
    heads = 9
    a, _ = panel(Image.open(ref), float(crown_px), float(chin_px) - float(crown_px), heads)
    b, _ = panel(r, crown_r, head_r, heads)
    gap, left, top = 20, 40, 44
    sheet = Image.new("RGB", (left + a.width + gap + b.width + 10, top + a.height + 10), (22, 22, 26))
    sheet.paste(a, (left, top))
    sheet.paste(b, (left + a.width + gap, top))
    d = ImageDraw.Draw(sheet)
    f = font(18)
    d.text((left, 12), "reference", fill=INK, font=f)
    d.text((left + a.width + gap, 12), "model, level 1", fill=INK, font=f)
    for k in range(heads + 1):
        y = top + HEAD // 2 + k * HEAD
        d.line((left - 6, y, sheet.width - 10, y), fill=LINE, width=1)
        d.text((8, y - 10), str(k), fill=LINE, font=f)
    if sole_px is not None:
        y = top + HEAD // 2 + round((float(sole_px) - float(heel_px) - float(crown_px)) * HEAD /
                                    (float(chin_px) - float(crown_px)))
        d.line((left, y, left + a.width, y), fill=MARK, width=2)
        d.text((left + 4, y + 4), "sole without the heel", fill=MARK, font=font(14))
    sheet.save(out)
    print(out, "%dx%d" % sheet.size)


def gif(out, *globs):
    runs = [sorted(glob.glob(g)) for g in globs]
    n = min(len(r) for r in runs)
    frames = []
    for i in range(n):
        pics = [Image.open(r[i]).convert("RGB") for r in runs]
        pics = [p.resize((p.width // 2, p.height // 2), Image.LANCZOS) for p in pics]
        f = Image.new("RGB", (sum(p.width for p in pics), max(p.height for p in pics)))
        x = 0
        for p in pics:
            f.paste(p, (x, 0))
            x += p.width
        frames.append(f.quantize(colors=128, method=Image.Quantize.MEDIANCUT))
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=120, loop=0, optimize=True)
    print(out, n, "frames")


if __name__ == "__main__":
    {"compare": compare, "gif": gif}[sys.argv[1]](*sys.argv[2:])
