"""The S063 pictures: wave two beside wave one and the references, into work/gated/S063/.
    python tools/P256_SurvivorBodies_WaveOne/body_head/sheet.py [proportions] [neck] [seam] [walk]
Needs the wave-two build in models/body_head/S063 (build.py), walk.fbx and idle.fbx there (export_anims.py) and wave
one's blends in the game tree.
"""
import math
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from exe_paths import blender as _blender  # noqa: E402

WORK = f"{ROOT}/models/body_head/S063"
WAVE = {"wave one": f"{ROOT}/unreal/Source_models/survivors", "wave two": WORK}
OUT = f"{ROOT}/work/gated/S063"
os.makedirs(OUT, exist_ok=True)
GOLD, CYAN, WHITE, BACK = (255, 196, 0), (60, 220, 255), (235, 235, 235), (22, 22, 24)
NAMES = {"male": "Man", "female": "Woman"}
# Landmarks read by eye on the references, in their own pixels: top of the head, under the chin, the pit between the
# collarbones, the soles.
REFERENCE = {"male": ("ref_body_male_proportions_2.jpeg", dict(crown=11, chin=181, pit=222, sole=1302), "side"),
             "female": ("ref_body_female_proportions_1.png", dict(crown=208, chin=309, pit=336, sole=929), "front")}
PIT = {"male": 1.478, "female": 1.385}  # on our bodies (unchanged below the neck), metres above the soles


def font(size):
    try:
        return ImageFont.truetype("segoeui.ttf", size)
    except OSError:
        return ImageFont.load_default()


def render(sex, wave, shots):
    """Renders the shots (pose:view:frame); returns each one's picture and marks."""
    prefix = f"{WORK}/s_{sex}_{wave.replace(' ', '')}"
    run = subprocess.run([str(_blender()), "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                          f"{ROOT}/tools/P256_SurvivorBodies_WaveOne/body_head/shots.py", "--", f"{WAVE[wave]}/{sex}.blend", WORK, prefix, *shots],
                         capture_output=True, text=True)
    marks = {}
    for line in run.stdout.splitlines():
        if line.startswith("MARKS "):
            _, name, view, frame, *v = line.split()
            marks[f"{name}:{view}:{frame}"] = dict(zip(
                ("crown", "chin", "neck_y", "neck_z", "head_y", "head_z", "cy", "cz"), map(float, v)))
    if run.returncode or len(marks) < len(set(shots)):
        raise SystemExit(run.stdout[-3000:])
    return {s: (Image.open(f"{prefix}_{s.replace(':', '_')}.png").convert("RGB"), marks[s]) for s in shots}


def label(draw, xy, text, colour=WHITE, size=22):
    draw.multiline_text(xy, text, fill=colour, font=font(size), spacing=4)


def figure(picture, points, height, title, note):
    """A whole figure scaled so crown to sole is `height` pixels, with a line every head height."""
    head = points["chin"] - points["crown"]
    total = points["sole"] - points["crown"]
    k = height / total
    big = picture.resize((round(picture.width * k), round(picture.height * k)), Image.LANCZOS)
    panel = Image.new("RGB", (560, height + 190), BACK)
    ink = (points.get("mid", picture.width / 2)) * k
    panel.paste(big, (round(280 - ink), round(40 - points["crown"] * k)))
    d = ImageDraw.Draw(panel)
    d.rectangle([0, height + 50, 560, panel.height], fill=BACK)
    for n in range(int(total / head) + 1):
        y = 40 + n * head * k
        d.line([(8, y), (70, y)], fill=GOLD, width=2)
        label(d, (10, y + 2), str(n), GOLD, 16)
    for key in ("chin", "pit"):
        y = 40 + (points[key] - points["crown"]) * k
        d.line([(430, y), (550, y)], fill=CYAN, width=2)
        label(d, (468, y - 22 if key == "chin" else y + 2), key if key == "chin" else "collar", CYAN, 16)
    heads, neck = total / head, (points["pit"] - points["chin"]) / head
    label(d, (16, height + 60), title, GOLD, 28)
    label(d, (16, height + 102), f"{heads:.2f} heads tall\nneck {neck:.2f} of a head{note}")
    return panel


def proportions():
    for sex in ("male", "female"):
        name, ref, view = REFERENCE[sex]
        picture = Image.open(f"{ROOT}/library/references/{name}").convert("RGB")
        if sex == "male":
            ref = dict(ref, mid=370)
        panels = [figure(picture, ref, 1000, "Reference", "")]
        for wave in WAVE:
            shot = f"stand:{view}:body"
            image, m = render(sex, wave, [shot])[shot]
            scale = 1000 / 1.95
            y = lambda z: 500 - (z - 0.93) * scale
            points = dict(crown=y(m["crown"]), chin=y(m["chin"]), sole=y(0.0),
                          pit=y(PIT[sex]))
            cm = f"\n{m['crown'] * 100:.0f} cm, head {(m['crown'] - m['chin']) * 100:.1f} cm"
            panels.append(figure(image, points, 1000, wave.capitalize(), cm))
        sheet = Image.new("RGB", (560 * 3 + 20, panels[0].height), (90, 90, 90))
        for i, p in enumerate(panels):
            sheet.paste(p, (i * 570, 0))
        sheet.save(f"{OUT}/proportions_{sex}.png")


def neckline(image, m, title):
    """The line from the neck's base to the head joint on a side view, with its lean."""
    scale = image.height / 0.62
    at = lambda y, z: (image.width / 2 - (y - m["cy"]) * scale, image.height / 2 - (z - m["cz"]) * scale)
    a, b = at(m["neck_y"], m["neck_z"]), at(m["head_y"], m["head_z"])
    out = image.copy()
    d = ImageDraw.Draw(out)
    d.line([a, (a[0], a[1] - 200)], fill=(120, 120, 120), width=2)
    top = (a[0] + (b[0] - a[0]) * 1.9, a[1] + (b[1] - a[1]) * 1.9)
    d.line([a, top], fill=GOLD, width=4)
    lean = math.degrees(math.atan2(m["neck_y"] - m["head_y"], m["head_z"] - m["neck_z"]))
    label(d, (14, 10), f"{title}\n{lean:.0f}° forward", GOLD, 30)
    return out


def neck():
    shots = [f"{p}:side:bust" for p in ("stand", "walk0", "walk12", "walk24", "walk36")]
    for sex in ("male", "female"):
        rows = []
        for wave in WAVE:
            got = render(sex, wave, shots)
            row = Image.new("RGB", (700 * 5, 700))
            for i, shot in enumerate(shots):
                image, m = got[shot]
                pose = shot.split(":")[0]
                pose = "standing" if pose == "stand" else f"walking, frame {pose[4:]}"
                row.paste(neckline(image, m, f"{wave}, {pose}"), (i * 700, 0))
            rows.append(row)
        sheet = Image.new("RGB", (3500, 1412), (110, 110, 110))
        sheet.paste(rows[0], (0, 0))
        sheet.paste(rows[1], (0, 712))
        sheet.resize((2100, 847), Image.LANCZOS).save(f"{OUT}/neck_{sex}.png")


def seam():
    shots = ["stand:front:neck", "stand:side:neck", "stand:back:neck", "walk12:quarter:neck", "left:front:neck",
             "down:side:neck", "up:side:neck", "tilt:quarter:neck"]
    words = ["standing, front", "standing, side", "standing, back", "walking", "head turned", "head lowered",
             "head raised", "head tipped"]
    for sex in ("male", "female"):
        got = {wave: render(sex, wave, shots) for wave in WAVE}
        sheet = Image.new("RGB", (700 * 4, 700 * 4 + 24), (110, 110, 110))
        for i, (shot, word) in enumerate(zip(shots, words)):
            for j, wave in enumerate(WAVE):
                image = got[wave][shot][0].copy()
                label(ImageDraw.Draw(image), (14, 10), f"{wave}, {word}", GOLD, 28)
                sheet.paste(image, ((i % 4) * 700, ((i // 4) * 2 + j) * 700 + (i // 4) * 24))
        sheet.resize((2100, round(sheet.height * 0.75)), Image.LANCZOS).save(f"{OUT}/seam_{sex}.png")


def walk():
    shots = [f"walk{f}:side:bust" for f in range(0, 46, 2)]
    got = {(sex, wave): render(sex, wave, shots) for sex in ("male", "female") for wave in WAVE}
    frames = []
    for shot in shots:
        sheet = Image.new("RGB", (900, 900), (110, 110, 110))
        for row, sex in enumerate(("male", "female")):
            for col, wave in enumerate(WAVE):
                image = got[sex, wave][shot][0].resize((448, 448), Image.LANCZOS)
                label(ImageDraw.Draw(image), (10, 6), f"{NAMES[sex]}, {wave}", GOLD, 20)
                sheet.paste(image, (col * 452, row * 452))
        frames.append(sheet)
    # the walk plays at 160/230 of its own speed in the game: 2 frames of a 30 fps clip last 96 ms
    frames[0].save(f"{OUT}/walk.gif", save_all=True, append_images=frames[1:], duration=96, loop=0)


for what in sys.argv[1:] or ["proportions", "neck", "seam", "walk"]:
    globals()[what]()
    print("SHEET", what)
