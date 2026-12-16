"""Boots, finishing and the side-by-side pictures for every garment on every build (S100). Plain Python, one at a time.

  python tools/P258_Clothes_WaveThree/characters/garments/finish_all.py

In: models/garments/<build>/ (produce.py). Out: models/garments/finished/<build>/ (master .blend, game .glb, maps) and
work/gated/S100/pairs/<build>_<garment>.png (master left, game right, triangle counts), plus counts.json.
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
BLENDER = os.environ.get("BLENDER") or r"C:\Users\Nez\AppData\Local\Programs\blender-5.3.0-windows-x64\blender.exe"
BUILDS = {"woman": ("female", "regular"), "man": ("male", "regular"), "broad": ("female", "broad")}
PATTERNS = ["tee", "shirt", "jeans", "skirt", "hoodie", "jacket_leather", "jacket_work", "boots"]
SRC = os.path.join(ROOT, "models", "garments")
FIN = os.path.join(SRC, "finished")
PIC = os.path.join(ROOT, "work", "gated", "S100", "clothes", "pairs")


def bl(script, *args, env=None):
    r = subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "--python", os.path.join(HERE, script), "--", *args],
                       capture_output=True, text=True, env=env)
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-800:])
    return r.stdout


def main():
    os.makedirs(PIC, exist_ok=True)
    cj = os.path.join(FIN, "counts.json")
    counts = json.load(open(cj)) if os.path.exists(cj) else {}
    for b, (sex, k) in BUILDS.items():
        for pat in PATTERNS:
            name = f"{b}_{pat}"
            if name in counts:
                continue
            env = dict(os.environ, GARMENT_BUILD=k)
            if pat == "boots":
                os.makedirs(os.path.join(SRC, b), exist_ok=True)
                bl("boots.py", sex, os.path.join(SRC, b, f"{sex}_boots_master.npz"), "2", env=env)
            out = bl("finish.py", SRC, b, sex, pat, FIN, env=env)
            line = [l for l in out.splitlines() if l.startswith("RESULT ")]
            if not line:
                print("finish failed", name)
                continue
            c = json.loads(line[0][7:])
            bl("pair.py", sex, b, FIN, name, os.path.join(FIN, b, "p"), env=env)
            ims = [Image.open(os.path.join(FIN, b, f"p_{kind}_{v}.png")) for kind in ("master", "game") for v in ("front", "three")]
            w, h = ims[0].size
            S = Image.new("RGB", (w * 4, int(h * 0.85) + 30), (40, 40, 44))
            for i, im in enumerate(ims):
                S.paste(im.crop((0, 20, w, int(h * 0.85) + 20)), (i * w, 30))
            d = ImageDraw.Draw(S)
            d.text((8, 8), f"{name}: master {c['master_tris']:,} triangles (surface {c['surface_tris']:,}, solid)", fill=(255, 255, 255))
            d.text((w * 2 + 8, 8), f"game mesh {c['game_tris']:,} triangles + baked normal map", fill=(255, 255, 255))
            S.save(os.path.join(PIC, f"{name}.png"))
            counts[name] = c
            json.dump(counts, open(cj, "w"), indent=1)
            print(name, c, flush=True)


main()
