r"""The pictures for Nez (S065), system Python (PIL), Blender run without a window:
    python tools\P258_Clothes_WaveOne\S065\sheet.py [--keep]
-> work/gated/S065/variants.png (every variant beside the reference), pairs.png (uppers over other bottoms),
turntable.gif (the reference's outfit). --keep reuses the renders in .ws/cache/S065."""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.dont_write_bytecode = True
from exe_paths import blender  # noqa: E402

CACHE = ROOT / ".ws" / "cache" / "S065"
OUT = ROOT / "work" / "gated" / "S065"
UPPERS = [("jacket", "open hooded jacket, long tee"), ("fitted", "fitted tee"), ("tank", "tank top"),
          ("hoodie", "hoodie"), ("shirt", "shirt, rolled sleeves")]
BOTTOMS = [("leggings", "leggings"), ("jeans", "straight jeans"), ("cargo", "cargo trousers"), ("shorts", "shorts"),
           ("skirt", "knee skirt")]
PAIRS = [("jacket", "jeans"), ("jacket", "skirt"), ("fitted", "cargo"), ("fitted", "shorts"), ("tank", "jeans"),
         ("tank", "skirt"), ("hoodie", "leggings"), ("hoodie", "shorts"), ("shirt", "cargo"), ("shirt", "jeans")]
BACK, INK = (24, 24, 28), (225, 225, 225)


def run(*args):
    done = subprocess.run([blender(), "-b", "--factory-startup", "--python-exit-code", "1", "--python", *map(str, args)],
                          capture_output=True, text=True, errors="replace")
    if done.returncode:
        raise SystemExit(done.stdout[-3000:] + done.stderr[-3000:])


def render():
    run(HERE / "build.py")
    jobs = ["u_%s=upper_%s+bottom_leggings:front,back:380" % (u, u) for u, _ in UPPERS]
    jobs += ["b_%s=bottom_%s:front,back:380:-0.03,1.14" % (b, b) for b, _ in BOTTOMS]
    jobs += ["p_%s_%s=upper_%s+bottom_%s:quarter:380" % (u, b, u, b) for u, b in PAIRS]
    jobs += ["turn=upper_jacket+bottom_leggings:turn36:420"]
    run(HERE / "render.py", "--", ROOT / "models" / "wardrobe" / "S065" / "wardrobe.blend", CACHE, *jobs)


def label(image, text):
    out = Image.new("RGB", (image.width, image.height + 30), BACK)
    out.paste(image, (0, 30))
    ImageDraw.Draw(out).text((8, 5), text, INK, ImageFont.load_default(size=18))
    return out


def grid(rows, gap=8):
    width = max(sum(c.width + gap for c in r) for r in rows) + gap
    height = sum(max(c.height for c in r) + gap for r in rows) + gap
    out, y = Image.new("RGB", (width, height), BACK), gap
    for r in rows:
        x = gap
        for c in r:
            out.paste(c, (x, y))
            x += c.width + gap
        y += max(c.height for c in r) + gap
    return out


def picture(name, view):
    return Image.open(CACHE / ("%s_%s.png" % (name, view))).convert("RGB")


def main():
    if "--keep" not in sys.argv:
        render()
    OUT.mkdir(parents=True, exist_ok=True)
    rows = [[label(picture("u_" + u, v), text + ("" if v == "front" else ", back")) for u, text in UPPERS]
            for v in ("front", "back")]
    rows += [[label(picture("b_" + b, v), text + ("" if v == "front" else ", back")) for b, text in BOTTOMS]
             for v in ("front", "back")]
    variants = grid(rows)
    ref = Image.open(ROOT / "library" / "references" / "ref_body_female_clothed.jpeg").convert("RGB")
    ref = label(ref.resize((760, int(ref.height * 760 / ref.width))), "reference")
    whole = Image.new("RGB", (ref.width + 16 + variants.width, variants.height), BACK)
    whole.paste(ref, (8, 8))
    whole.paste(variants, (ref.width + 16, 0))
    whole.save(OUT / "variants.png")
    cells = [label(picture("p_%s_%s" % p, "quarter"), "%s + %s" % p) for p in PAIRS]
    grid([cells[:5], cells[5:]]).save(OUT / "pairs.png")
    frames = [Image.open(CACHE / ("turn_%02d.png" % k)).convert("RGB") for k in range(36)]
    palette = frames[4].quantize(128)
    frames = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    frames[0].save(OUT / "turntable.gif", save_all=True, append_images=frames[1:], duration=110, loop=0)
    for f in ("variants.png", "pairs.png", "turntable.gif"):
        print(f, Image.open(OUT / f).size, (OUT / f).stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
