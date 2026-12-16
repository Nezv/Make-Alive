"""The S067 pictures, no window (build.py first):
    python tools/P258_Clothes_WaveOne/S067/pictures.py
-> work/gated/S067/sheet.png (all ten variants beside the reference), pairs.png (uppers over other bottoms) and
turntable.gif. The single renders stay in models/wardrobe/S067/renders."""
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.dont_write_bytecode = True
import exe_paths                # noqa: E402

BLEND = os.path.join(ROOT, "models", "wardrobe", "S067", "wardrobe.blend")
SHOTS = os.path.join(ROOT, "models", "wardrobe", "S067", "renders")
OUT = os.path.join(ROOT, "work", "gated", "S067")
REFERENCE = os.path.join(ROOT, "library", "references", "ref_body_male_clothed.jpeg")

OUTFITS = [("suit", "suit_jacket", "suit_trousers", "suit jacket / suit trousers"),
           ("tee", "fitted_tee", "straight_jeans", "fitted tee / straight jeans"),
           ("hoodie", "hoodie", "sweatpants", "hoodie / sweatpants"),
           ("flannel", "open_flannel", "cargo_trousers", "open flannel / cargo trousers"),
           ("field", "field_jacket", "shorts", "field jacket / shorts")]
PAIRS = [("suit_jacket", "straight_jeans"), ("suit_jacket", "shorts"), ("fitted_tee", "cargo_trousers"),
         ("fitted_tee", "suit_trousers"), ("hoodie", "straight_jeans"), ("hoodie", "shorts"),
         ("open_flannel", "sweatpants"), ("open_flannel", "straight_jeans"), ("field_jacket", "suit_trousers"),
         ("field_jacket", "cargo_trousers")]
TURN = list(range(0, 360, 15))


def render(folder, shots, views, width, samples=24):
    out = os.path.join(SHOTS, folder)
    subprocess.run([str(exe_paths.blender()), "-b", BLEND, "--python-exit-code", "1", "--python",
                    os.path.join(HERE, "render.py"), "--", "--shots", ",".join(shots), "--views",
                    ",".join(map(str, views)), "--out", out, "--width", str(width), "--samples", str(samples)],
                   check=True, stdout=subprocess.DEVNULL)
    return lambda label, view: Image.open(os.path.join(out, f"{label}_{view:03d}.png")).convert("RGB")


def font(size):
    return ImageFont.truetype("arial.ttf", size)


def trim(im, share=0.74):
    """The empty sides off."""
    w = int(im.width * share)
    return im.crop(((im.width - w) // 2, 0, (im.width - w) // 2 + w, im.height))


def grid(rows, titles, head=44):
    w, h = rows[0][0].size
    sheet = Image.new("RGB", (w * len(rows[0]), (h + head) * len(rows)), (36, 37, 41))
    draw = ImageDraw.Draw(sheet)
    for r, row in enumerate(rows):
        for c, im in enumerate(row):
            sheet.paste(im, (c * w, r * (h + head) + head))
            if titles[r]:
                draw.text((c * w + w // 2, r * (h + head) + head // 2), titles[r][c], font=font(18),
                          fill=(230, 230, 232), anchor="mm")
    return sheet


def main():
    os.makedirs(OUT, exist_ok=True)
    shots = [f"{k}={u}+{b}" for k, u, b, _ in OUTFITS]
    get = render("sheet", shots, (0, 35, 180), 440, 40)
    body = grid([[trim(get(k, v)) for k, *_ in OUTFITS] for v in (0, 35, 180)],
                [[t for *_, t in OUTFITS], None, None])
    ref = Image.open(REFERENCE).convert("RGB")
    ref = ref.resize((int(ref.width * 1100 / ref.height), 1100), Image.LANCZOS)
    sheet = Image.new("RGB", (ref.width + 16 + body.width, body.height), (36, 37, 41))
    sheet.paste(ref, (0, 44))
    sheet.paste(body, (ref.width + 16, 0))
    ImageDraw.Draw(sheet).text((ref.width // 2, 22), "reference", font=font(18), fill=(230, 230, 232), anchor="mm")
    sheet.save(os.path.join(OUT, "sheet.png"))

    names = [f"p{i}={u}+{b}" for i, (u, b) in enumerate(PAIRS)]
    get = render("pairs", names, (35,), 340)
    cells = [trim(get(f"p{i}", 35)) for i in range(len(PAIRS))]
    titles = [f"{u} + {b}".replace("_", " ") for u, b in PAIRS]
    grid([cells[:5], cells[5:]], [titles[:5], titles[5:]]).save(os.path.join(OUT, "pairs.png"))

    get = render("turn", shots, TURN, 300, 16)
    frames = [grid([[trim(get(k, v), 0.80) for k, *_ in OUTFITS]], [None], 0) for v in TURN]
    palette = frames[0].quantize(128, method=Image.MEDIANCUT)
    frames = [f.quantize(palette=palette, dither=Image.NONE) for f in frames]
    frames[0].save(os.path.join(OUT, "turntable.gif"), save_all=True, append_images=frames[1:], duration=140,
                   loop=0, optimize=True)
    for name in ("sheet.png", "pairs.png", "turntable.gif"):
        path = os.path.join(OUT, name)
        print(name, Image.open(path).size, os.path.getsize(path) // 1024, "KB")


main()
