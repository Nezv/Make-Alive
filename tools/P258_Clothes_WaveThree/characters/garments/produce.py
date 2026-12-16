"""Every cut pattern on every build, refined to the master resolution (S100). Plain Python; one garment at a time.

  python tools/P258_Clothes_WaveThree/characters/garments/produce.py [out root] [build ...]

Builds: woman (the standard woman), man (the standard man), broad (the woman widened 15%: a test mannequin of a
fuller build). Out: <root>/<build>/<garment>_in.npz and _res.npz (the draped master, welded later by finish.py).
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
BUILDS = {"woman": ("female", "regular"), "man": ("male", "regular"), "broad": ("female", "broad")}
PATTERNS = ["tee", "shirt", "jeans", "skirt", "hoodie", "jacket_leather", "jacket_work"]


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "models", "garments")
    builds = sys.argv[2:] or list(BUILDS)
    for b in builds:
        sex, k = BUILDS[b]
        for pat in PATTERNS:
            res = os.path.join(out, b, f"{sex}_{pat}_res.npz")
            if os.path.exists(res):
                continue
            t = time.time()
            env = dict(os.environ, GARMENT_BUILD=k, NOSHOW="1")
            subprocess.run([sys.executable, os.path.join(HERE, "garment.py"), sex, pat, os.path.join(out, b),
                            "0.016", "300", "700", "2"], env=env, check=False)
            print(b, pat, f"{time.time() - t:.0f}s", flush=True)


main()
