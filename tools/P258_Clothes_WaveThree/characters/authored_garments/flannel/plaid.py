"""Fine neutral flannel plaid, tileable (plain Python: numpy + Pillow). One tile = 5 cm of cloth (UV0 unit = TILE), 128 threads
a side, 8 px a thread (1024 px). 2/2 twill, balanced sett (warp = weft), a brushed nap. Writes into assets/garments/wave3/flannel:
  T_flannel_plaid_<A|B|C>_BC.png  (albedo, sRGB)      T_flannel_weave_N.png  (the twill's tangent-space normal, tiles with the plaid)
Colours stay neutral (SPECS 5.23): blacks, greys, off-whites, brown/tan/khaki. Run: python plaid.py"""
import os

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
OUTA = os.path.join(ROOT, "assets", "garments", "wave3", "flannel")
PX_THREAD = 8
THREADS = 128

PAL = {  # sRGB 0..255
    "ch": (46, 46, 48), "ash": (112, 112, 111), "oat": (184, 172, 150), "tp": (100, 88, 76), "br": (78, 66, 56),
    "blk": (28, 28, 29), "wht": (205, 201, 192), "ash2": (150, 148, 142), "kh": (140, 126, 98),
}
# name -> sequence of (colour, threads); 128 in all, one repeat per tile
SETTS = {
    # charcoal field, ash and oatmeal hairlines, a taupe band
    "A": [("ch", 40), ("ash", 4), ("ch", 4), ("oat", 2), ("ch", 4), ("ash", 4), ("ch", 40), ("tp", 14), ("ch", 2), ("oat", 2), ("ch", 2), ("tp", 10)],
    # brown-taupe field, oatmeal bars, ash bands
    "B": [("br", 36), ("oat", 6), ("br", 2), ("ch", 2), ("br", 2), ("oat", 6), ("br", 36), ("ash", 10), ("br", 2), ("ch", 4), ("br", 2), ("ash", 10), ("br", 10)],
    # light ash field, black bars, off-white hairline
    "C": [("ash2", 44), ("blk", 12), ("ash2", 4), ("wht", 2), ("ash2", 4), ("blk", 12), ("ash2", 44), ("ch", 6)],
}


def sett_index(seq):
    idx = []
    for name, n in seq:
        idx += [name] * n
    assert len(idx) == THREADS, (len(idx), seq)
    return idx


def build(name):
    seq = sett_index(SETTS[name])
    cols = np.array([PAL[c] for c in seq], np.float32) / 255.0      # (128,3)
    lin = cols ** 2.2
    S = THREADS * PX_THREAD
    ii, jj = np.meshgrid(np.arange(THREADS), np.arange(THREADS))    # ii: warp thread (column), jj: weft thread (row)
    warp_top = ((ii - jj) % 4) < 2
    cw = lin[ii]                                                     # colour of the warp thread at each crossing
    cf = lin[jj]
    c = np.where(warp_top[..., None], 0.78 * cw + 0.22 * cf, 0.78 * cf + 0.22 * cw)
    c = np.repeat(np.repeat(c, PX_THREAD, 0), PX_THREAD, 1)           # (S,S,3)
    wt = np.repeat(np.repeat(warp_top, PX_THREAD, 0), PX_THREAD, 1)
    # a thread's round profile: bright along its middle, dark in the gaps; warp threads run in y, weft in x
    u = (np.arange(S) % PX_THREAD + 0.5) / PX_THREAD
    prof = np.sin(np.pi * u)
    px = np.broadcast_to(prof[None, :], (S, S))                      # across a warp thread (varies in x)
    py = np.broadcast_to(prof[:, None], (S, S))
    h = np.where(wt, 0.55 + 0.45 * px, 0.55 + 0.45 * py)
    shade = 0.80 + 0.20 * h
    rng = np.random.default_rng(3)
    nap = rng.normal(0, 1, (S, S)).astype(np.float32)
    nap = np.asarray(Image.fromarray(((nap * 0.25 + 0.5).clip(0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.4)), np.float32) / 255.0
    nap = (nap - 0.5) * 2.2 + 0.0
    jit = np.repeat(np.repeat(rng.normal(0, 0.035, (THREADS, THREADS)), PX_THREAD, 0), PX_THREAD, 1)
    img = c * (shade * (1 + jit + 0.07 * nap))[..., None]
    img = np.clip(img, 0, 1) ** (1 / 2.2)
    # normal of the twill from its height (periodic gradients)
    hh = h * 0.0 + np.where(wt, 0.5 + 0.5 * px, 0.5 + 0.5 * py)
    gx = (np.roll(hh, -1, 1) - np.roll(hh, 1, 1)) * 0.5
    gy = (np.roll(hh, -1, 0) - np.roll(hh, 1, 0)) * 0.5
    n = np.stack([-gx * 2.4, gy * 2.4, np.ones_like(hh)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return img, n * 0.5 + 0.5


def main():
    os.makedirs(OUTA, exist_ok=True)
    nrm = None
    for k in SETTS:
        img, n = build(k)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUTA, f"T_flannel_plaid_{k}_BC.png"))
        nrm = n
    Image.fromarray((nrm * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUTA, "T_flannel_weave_N.png"))
    print("wrote plaid tiles to", OUTA)


if __name__ == "__main__":
    main()
