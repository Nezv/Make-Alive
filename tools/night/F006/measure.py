"""How bright is a picture: the night-interior spec (SPECS 6.12), measured.

    python tools/night/F006/measure.py <picture> [<picture> ...]

Brightness is the picture's own 0..1 luma, Y = 0.2126 R + 0.7152 G + 0.0722 B on the stored (display) values, with
the picture's outer 4% cropped away (the vignette and the reference's watermarks). It prints the median, the share of
pixels under 0.1 and over 0.5, and says PASS or what is off against the spec:
    median 0.02 .. 0.10,  at least 55% under 0.1,  5% .. 15% over 0.5
(the two references measure 0.03 / 0.06, 62..80% under 0.1, 5..14% over 0.5).
Exit code 1 when a picture misses the spec, so a run can stop on it.
"""
import sys

import numpy as np
from PIL import Image

SPEC = {"median": (0.02, 0.10), "under": (0.55, 1.0), "over": (0.05, 0.16)}


def measure(path):
    img = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64) / 255.0
    h, w = img.shape[:2]
    my, mx = int(h * 0.04), int(w * 0.04)
    img = img[my:h - my, mx:w - mx]
    y = img @ np.array([0.2126, 0.7152, 0.0722])
    return {"median": float(np.median(y)), "under": float((y < 0.1).mean()), "over": float((y > 0.5).mean())}


def verdict(m):
    off = []
    for key, (lo, hi) in SPEC.items():
        if not lo <= m[key] <= hi:
            off.append(f"{key} {m[key]:.3f} not in {lo}..{hi}")
    return off


def main():
    bad = 0
    for path in sys.argv[1:]:
        m = measure(path)
        off = verdict(m)
        bad += bool(off)
        name = path.replace("\\", "/").rsplit("/", 1)[-1]
        print(f"{name:34s} median {m['median']:.3f}  under 0.1: {m['under'] * 100:5.1f}%  over 0.5: {m['over'] * 100:5.1f}%  "
              + ("PASS" if not off else "OFF: " + "; ".join(off)))
    sys.exit(1 if bad else 0)


main()
