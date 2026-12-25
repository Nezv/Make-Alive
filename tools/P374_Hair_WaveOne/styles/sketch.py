"""python sketch.py <name ...> [--views front,left3,side,back]: grooms drawn on the processor in seconds, for their shape
(no light through hair; the card stays free for others). Writes styles/sketch.jpg, a row for each."""
import argparse
import pathlib

import numpy as np
from PIL import Image, ImageDraw

from headspace import sample, unit

W, H, S = 420, 520, 11.5                                          # pixels, and pixels a centimetre
AZ = {"front": 0, "quarter": -38, "left3": 38, "side": 90, "right": -90, "back": 180}
WORK = pathlib.Path(__file__).resolve().parents[3] / "work/gated/P374"


def draw(p, n, hair, az, mid):
    a = np.radians(az)
    right, fwd = np.array([np.cos(a), np.sin(a), 0]), np.array([np.sin(a), -np.cos(a), 0])
    q = p - mid
    u, v, z = (q @ right * S + W / 2).astype(int), (H * .42 - q[:, 2] * S).astype(int), q @ fwd
    ok = (u >= 0) & (u < W) & (v >= 0) & (v < H)
    light = unit(fwd + right * .5 + np.array([0, 0, .8]))
    d = n @ light
    tone = np.where(hair, .16 + .5 * np.sqrt(np.clip(1 - d * d, 0, 1)) ** 6, .35 + .6 * np.clip(d, 0, 1))
    col = np.where(hair[:, None], [.75, .5, .33], [.93, .78, .7]) * tone[:, None]
    o = np.flatnonzero(ok)[np.argsort(z[ok])]
    im = np.full((H, W, 3), .55)
    im[v[o], u[o]] = col[o]
    return (np.clip(im, 0, 1) ** .8 * 255).astype(np.uint8)


ap = argparse.ArgumentParser()
ap.add_argument("names", nargs="+")
ap.add_argument("--views", default="front,left3,side,back")
a = ap.parse_args()
views = a.views.split(",")
sheet = Image.new("RGB", (W * len(views), H * len(a.names)))
for i, name in enumerate(a.names):
    h = np.load(WORK / f"heads/head_{name[0]}.npz")
    main = h["mat"] == np.bincount(h["mat"]).argmax()
    v = np.vstack([h["v"], h["body_v"]]) * 100
    t = np.vstack([h["t"][main], h["body_t"] + len(h["v"])])
    t = t[v[t].mean(1)[:, 2] > v[:, 2].max() - 55]
    skin, sn, _, _ = sample(v, t, 1500000, np.random.default_rng(0))
    g = np.load(WORK / f"styles/{name}.npz")
    k = g["counts"][g["guide"] == 0]
    p = g["points"][:k.sum()].astype(np.float32) * 100
    last = np.zeros(len(p), bool)
    last[np.cumsum(k) - 1] = True
    s = np.flatnonzero(~last)
    m = 10
    f = (np.arange(m) / m)[None, :, None]
    hp = (p[s][:, None] * (1 - f) + p[s + 1][:, None] * f).reshape(-1, 3)
    ht = np.repeat(unit(p[s + 1] - p[s]), m, 0)
    skull = v[v[:, 2] > v[:, 2].max() - 9][:, 1]
    mid = np.array([0, (skull.min() + skull.max()) / 2, v[:, 2].max() - 13])
    P, N, B = np.vstack([skin, hp]), np.vstack([sn, ht]), np.r_[np.zeros(len(skin), bool), np.ones(len(hp), bool)]
    for j, w in enumerate(views):
        sheet.paste(Image.fromarray(draw(P, N, B, AZ[w], mid)), (j * W, i * H))
    ImageDraw.Draw(sheet).text((6, i * H + 6), name)
sheet.save(WORK / "styles/sketch.jpg", quality=90)
print("PICTURE", WORK / "styles/sketch.jpg")
