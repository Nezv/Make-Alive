"""Repairs maps baked before finish.py filled unbaked texels: where the wear map's blue is 0 (never baked), the AO becomes 1,
the normal map flat and the wear map's blue 1 (never torn).  python fix_maps.py <finished dir>"""
import glob
import os
import sys

import numpy as np
from PIL import Image

for w in glob.glob(os.path.join(sys.argv[1], "*", "*_wear.png")):
    base = w[:-9]
    W = np.array(Image.open(w).convert("RGB"))
    un = W[..., 2] == 0
    if not un.any():
        continue
    W[un] = (0, 0, 255)
    Image.fromarray(W).save(w)
    for nm, fill in (("ao", (255, 255, 255)), ("normal", (128, 128, 255))):
        p = f"{base}_{nm}.png"
        if os.path.exists(p):
            A = np.array(Image.open(p).convert("RGB"))
            A[un] = fill
            Image.fromarray(A).save(p)
    print("fixed", os.path.basename(base), int(un.sum()))
