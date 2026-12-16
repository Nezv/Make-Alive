"""The gated pictures of the female hair (S066), with the system Python (needs Pillow); Blender runs without a window:
    python tools/P155_Hair_WaveOne/S066/sheet.py [--no-render]
-> work/gated/S066/hair_sheet.png (the three beside the reference), refit.png (the same hair on other heads and
bodies, no edits) and hair_turn.gif."""
import glob
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = os.path.join(ROOT, "work", "gated", "S066")
FRAMES = os.path.join(ROOT, "models", "wardrobe", "S066", "frames")
REF = os.path.join(ROOT, "library", "references", "ref_body_female_clothed.jpeg")
NAMES = [("long", "1. long, middle parted"), ("ponytail", "2. ponytail"), ("bob", "3. short bob")]
VIEWS = "front,quarter,side,back"
REFIT = [("std", "the standard head", ""), ("w2", "wave-two face", "wave=2"),
         ("up", "every slider +1", "wave=2;sliders=1"), ("down", "every slider -1", "wave=2;sliders=-1"),
         ("small", "head 15% smaller", "scale=0.85"), ("wide", "body 12% wider, 8% shorter", "stretch=1.12x0.92"),
         ("tall", "body 12% narrower, 8% taller", "stretch=0.88x1.08")]


def blender():
    run = subprocess.run(["powershell", "-NoProfile", "-Command", "& tools\\blender.ps1"], cwd=ROOT,
                         capture_output=True, text=True, check=True)
    return run.stdout.strip()


def render(jobs):
    subprocess.run([blender(), "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                    os.path.join(ROOT, "tools", "P155_Hair_WaveOne", "S066", "render.py"), "--", FRAMES, *jobs],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)


def font(size):
    try:
        return ImageFont.truetype("segoeui.ttf", size)
    except OSError:
        return ImageFont.load_default()


def row(files, label):
    ims = [Image.open(f).convert("RGB") for f in files]
    out = Image.new("RGB", (sum(i.width for i in ims), ims[0].height), (30, 30, 33))
    x = 0
    for i in ims:
        out.paste(i, (x, 0))
        x += i.width
    ImageDraw.Draw(out).text((8, 5), label, font=font(17), fill=(255, 255, 255))
    return out


def stack(rows):
    out = Image.new("RGB", (max(r.width for r in rows), sum(r.height + 4 for r in rows) - 4), (30, 30, 33))
    y = 0
    for r in rows:
        out.paste(r, (0, y))
        y += r.height + 4
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(FRAMES, exist_ok=True)
    jacket = os.path.exists(os.path.join(ROOT, "models", "wardrobe", "S065", "upper_jacket.glb"))
    wear = ",jacket" if jacket else ""
    if "--no-render" not in sys.argv:
        jobs = [f"{n}={n}:{VIEWS}:300:bust" for n, _ in NAMES]
        jobs += [f"ref={'long' + wear}:front,quarter,side:360:bust"]
        jobs += [f"turn_{n}={n}:turn24:300:bust" for n, _ in NAMES]
        for key, _, how in REFIT:
            jobs += [f"fit_{key}_{n}={n}:quarter:230:bust" + (":" + how if how else "") for n, _ in NAMES]
        render(jobs)
    f = lambda name: os.path.join(FRAMES, name + ".png")
    rows = [row([f(f"{n}_{v}") for v in VIEWS.split(",")], label) for n, label in NAMES]
    worn = row([f(f"ref_{v}") for v in ("front", "quarter", "side")],
               "1. over S065's jacket" if jacket else "1. (S065's jacket not built)")
    ref = Image.open(REF).convert("RGB")
    # the reference's upper half, as tall as the dressed row
    ref = ref.crop((0, 0, ref.width, int(ref.height * 0.56)))
    ref = ref.resize((int(ref.width * worn.height / ref.height), worn.height), Image.LANCZOS)
    top = Image.new("RGB", (ref.width + 8 + worn.width, worn.height), (30, 30, 33))
    top.paste(ref, (0, 0))
    top.paste(worn, (ref.width + 8, 0))
    body = stack(rows)
    if top.width > body.width:
        top = top.resize((body.width, int(top.height * body.width / top.width)), Image.LANCZOS)
    sheet = stack([top, body])
    sheet.save(os.path.join(OUT, "hair_sheet.png"), optimize=True)
    fits = [row([f(f"fit_{key}_{n}_quarter") for key, _, _ in REFIT], label) for n, label in NAMES]
    cell = fits[0].width // len(REFIT)
    head = Image.new("RGB", (fits[0].width, 28), (30, 30, 33))
    for i, (_, label, _) in enumerate(REFIT):
        ImageDraw.Draw(head).text((i * cell + 8, 4), label, font=font(14), fill=(255, 255, 255))
    stack([head, *fits]).save(os.path.join(OUT, "refit.png"), optimize=True)
    frames = [row([f(f"turn_{n}_{k:02d}") for n, _ in NAMES], "long / ponytail / bob") for k in range(24)]
    frames = [i.convert("P", palette=Image.ADAPTIVE, colors=128) for i in frames]
    frames[0].save(os.path.join(OUT, "hair_turn.gif"), save_all=True, append_images=frames[1:], duration=110,
                   loop=0, optimize=True)
    for p in sorted(glob.glob(os.path.join(OUT, "*"))):
        print(os.path.relpath(p, ROOT), os.path.getsize(p) // 1024, "KB")


if __name__ == "__main__":
    main()
