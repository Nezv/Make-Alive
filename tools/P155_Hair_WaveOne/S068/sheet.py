"""S068's pictures, with the system Python (Pillow); Blender renders without a window:
    python tools/P155_Hair_WaveOne/S068/sheet.py
-> work/gated/S068/hair_beards.png (every variant beside the reference), refit.png (the same pieces rebuilt on
other heads) and turn.gif."""
import os
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = f"{ROOT}/work/gated/S068"
WORK = f"{ROOT}/models/wardrobe/S068/renders"
BLENDER = os.environ.get("BLENDER") or os.path.expandvars(
    r"%LOCALAPPDATA%\Programs\blender-5.3.0-windows-x64\blender.exe")
LOOKS = [("a", "swept+boxed", "Swept hair, boxed beard (the reference)"),
         ("b", "crop+full", "Short crop, full beard"),
         ("c", "side_part+goatee", "Side part, goatee with moustache")]
BACK, INK = (143, 147, 160), (20, 20, 24)


def blender(folder, *args):
    shutil.rmtree(folder, ignore_errors=True)
    shots = ",".join(f"{k}={outfit}" for k, outfit, _ in LOOKS)
    run = subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                          f"{HERE}/render.py", "--", "--shots", shots, "--out", folder, *args],
                         capture_output=True, text=True)
    if run.returncode:
        raise SystemExit(run.stdout[-3000:] + run.stderr[-3000:])


def font(size):
    return ImageFont.truetype("arial.ttf", size)


def label(draw, x, y, text, size=19):
    draw.text((x, y), text, fill=INK, font=font(size))


def main():
    os.makedirs(OUT, exist_ok=True)
    w, h = 330, 370
    blender(f"{WORK}/heads", "--size", f"{w},{h}", "--span", "0.37")
    blender(f"{WORK}/bust", "--size", f"{w},{h}", "--span", "0.56", "--drop", "0.12", "--views", "0", "--suit")
    ref = Image.open(f"{ROOT}/library/references/ref_body_male_clothed.jpeg").convert("RGB")
    ref = ref.crop((497, 40, 673, 238)).resize((w, h), Image.LANCZOS)
    sheet = Image.new("RGB", (w * 6, h * 3), BACK)
    sheet.paste(ref, (0, 0))
    draw = ImageDraw.Draw(sheet)
    label(draw, 10, h + 12, "Reference", 24)
    for row, (key, _, title) in enumerate(LOOKS):
        files = [f"{WORK}/bust/{key}_000.png"] + [f"{WORK}/heads/{key}_{a:03d}.png" for a in (0, 35, 90, 180)]
        for col, f in enumerate(files):
            sheet.paste(Image.open(f).convert("RGB"), (w * (col + 1), h * row))
        label(draw, w + 10, h * row + 8, title)
    sheet.save(f"{OUT}/hair_beards.png")

    # the same pieces, rebuilt with no edits on other heads
    heads = [("wave 2 face", ["--wave", "2"]), ("every slider +1", ["--wave", "2", "--keys", "all=1"]),
             ("every slider -1", ["--wave", "2", "--keys", "all=-1"]), ("head 15% smaller", ["--scale", "0.85"]),
             ("12% wider, 8% shorter", ["--stretch", "1.12,0.92"]), ("12% narrower, 8% taller", ["--stretch", "0.88,1.08"])]
    cw, ch = 280, 320
    refit = Image.new("RGB", (cw * len(heads), ch * 3), BACK)
    for col, (title, args) in enumerate(heads):
        blender(f"{WORK}/refit{col}", "--size", f"{cw},{ch}", "--span", "0.37", "--views", "30", *args)
        for row, (key, _, _) in enumerate(LOOKS):
            refit.paste(Image.open(f"{WORK}/refit{col}/{key}_030.png").convert("RGB"), (cw * col, ch * row))
        label(ImageDraw.Draw(refit), cw * col + 8, 6, title, 17)
    refit.save(f"{OUT}/refit.png")

    blender(f"{WORK}/turn", "--size", "320,360", "--span", "0.38", "--turn", "30")
    frames = []
    for i in range(30):
        frame = Image.new("RGB", (960, 360), BACK)
        for col, (key, _, _) in enumerate(LOOKS):
            frame.paste(Image.open(f"{WORK}/turn/{key}_{i * 12:03d}.png").convert("RGB"), (320 * col, 0))
        frames.append(frame.quantize(colors=128, method=Image.MEDIANCUT, dither=Image.NONE))
    frames[0].save(f"{OUT}/turn.gif", save_all=True, append_images=frames[1:], duration=110, loop=0, optimize=True)
    print("PICTURES", OUT)


if __name__ == "__main__":
    main()
