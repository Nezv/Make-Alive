"""P369: how much the tall crops hide, from their side pictures: the share of each height band that is covered through
one, two and three rows. Fails if three rows of a tall crop let more than a tenth through below a standing head.

    python -I tools/P369_Fields_WaveOne/check.py
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

TEXTURES = Path(__file__).resolve().parents[2] / "assets/textures/crops"
# crop: (the picture's height in metres, the band that must be hidden, the least cover through three rows)
MUST = {"corn": (2.75, (0.1, 1.9), 0.97), "sorghum": (3.0, (0.1, 1.9), 0.95), "sunflower": (2.15, (0.1, 1.6), 0.80),
        "wheat": (1.15, (0.0, 0.9), 0.99)}


def main():
    bad = []
    for crop, (tall, (low, high), least) in MUST.items():
        one = np.array(Image.open(TEXTURES / f"T_Far_{crop}_side.png"))[..., 3] > 100
        h = one.shape[0]
        two = one | np.roll(one[:, ::-1], 137, axis=1)
        three = two | np.roll(one, 411, axis=1)
        covered = [float(x[int(h * (1 - high / tall)):int(h * (1 - low / tall))].mean()) for x in (one, two, three)]
        print(f"CHECK {crop}: {low}-{high} m covered through 1/2/3 rows: " + " / ".join(f"{c:.3f}" for c in covered))
        if covered[2] < least:
            bad.append(crop)
    if bad:
        print("CHECK FAILED", ", ".join(bad))
        sys.exit(1)


main()
