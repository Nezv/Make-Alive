"""The cantilever steel stock rack (P373), not lootable: `steel_bar_rack`. 2.60 x 2.00 x 0.70 m.

Three columns on forward feet against the wall, braced, each with four arms ending in stop pins; on the arms round
bar, square tube, pipe, flat bar and angle iron, some with painted ends, with paper tags."""
import math

import common as c
from common import kit
import kit69 as k

W, H, D = 2.60, 2.00, 0.70
XS = (-0.90, 0.0, 0.90)
ARMS = (0.30, 0.74, 1.18, 1.62)


def frame(p):
    for x in XS:
        k.bx(p, x - 0.035, x + 0.035, 0.0, 2.00, -0.35, -0.25, "enamel", 0.005)
        k.bx(p, x - 0.040, x + 0.040, 0.0, 0.08, -0.25, 0.35, "enamel", 0.008)
        k.bolts(p, [(x, 0.08, -0.15), (x, 0.08, 0.28)], "+y", 0.016)
        for y in ARMS:
            p.add("body", kit.prism([(-0.25, y - 0.085), (-0.25, y), (0.30, y + 0.006), (0.30, y - 0.028)],
                                    x - 0.022, x + 0.022, slot="enamel", bev=0.004))
            k.cyl(p, 0.012, y, y + 0.075, (x, 0.29), "y", 8, "metal")
    for y in (0.20, 1.90):
        k.bx(p, XS[0], XS[2], y - 0.025, y + 0.025, -0.35, -0.33, "enamel", 0.003)
    for a, b in ((0, 1), (1, 2)):
        k.beam(p, (XS[a], 0.20, -0.34), (XS[b], 1.90, -0.34), 0.012, 0.035, "metal")
        k.beam(p, (XS[a], 1.90, -0.325), (XS[b], 0.20, -0.325), 0.012, 0.035, "metal")


def round_bar(p, y, z, r, x0, x1, slot="metal", end=None):
    k.cyl(p, r, x0, x1, (y + r, z), "x", 12, slot, 0.002)
    if end:
        k.cyl(p, r * 0.8, x1, x1 + 0.003, (y + r, z), "x", 12, end, 0)


def pipe(p, y, z, r, x0, x1):
    k.lathe(p, [(x0, r), (x1, r), (x1, r * 0.72), (x0, r * 0.72)], (0, y + r, z), "x", 14, "metal", True)


def square(p, y, z, s, x0, x1, hollow=True):
    if not hollow:
        k.bx(p, x0, x1, y, y + s, z - s / 2, z + s / 2, "metal", 0.003)
        return
    t = s * 0.12
    for y0, y1, z0, z1 in ((0, t, -s / 2, s / 2), (s - t, s, -s / 2, s / 2), (t, s - t, -s / 2, -s / 2 + t),
                           (t, s - t, s / 2 - t, s / 2)):
        k.bx(p, x0, x1, y + y0, y + y1, z + z0, z + z1, "metal", 0)


def stock(p):
    y = ARMS[0]
    for i, z in enumerate((-0.19, -0.07, 0.05)):
        pipe(p, y, z, 0.055, -1.27 + i * 0.03, 1.22 - i * 0.04)
    for i, z in enumerate((-0.13, -0.01)):
        pipe(p, y + 0.094, z, 0.055, -1.20, 1.26 - i * 0.07)
    y = ARMS[1]
    for i, z in enumerate((-0.20, -0.13, -0.06)):
        for j in range(3):
            square(p, y + j * 0.062, z, 0.060, -1.28 + 0.02 * ((i + j) % 3), 1.18 + 0.03 * ((i * 2 + j) % 3))
    for i in range(6):
        k.bx(p, -1.15, 1.24, y + i * 0.014, y + i * 0.014 + 0.010, 0.03, 0.15, "metal", 0.002)
    y = ARMS[2]
    for i, z in enumerate((-0.21, -0.155, -0.10, -0.045, 0.01, 0.065)):
        round_bar(p, y, z, 0.026, -1.29 + 0.015 * (i % 3), 1.25 - 0.02 * (i % 4), end="paper" if i % 2 else "enamel")
        if i < 5:
            round_bar(p, y + 0.045, z + 0.027, 0.026, -1.24, 1.20 + 0.012 * i)
    round_bar(p, y, 0.16, 0.045, -0.98, 1.05, "enamel", "plastic")
    y = ARMS[3]
    for i in range(4):
        z = -0.20 + i * 0.085
        k.bx(p, -1.26 + i * 0.04, 1.24, y, y + 0.008, z - 0.030, z + 0.030, "metal", 0)
        k.bx(p, -1.26 + i * 0.04, 1.24, y + 0.008, y + 0.064, z - 0.030, z - 0.022, "metal", 0)
    for i in range(7):
        round_bar(p, y, 0.12 + 0.024 * i, 0.010, -1.20 + 0.05 * (i % 3), 1.10 + 0.04 * (i % 2), "plastic")
    for x, y, z in ((-0.45, ARMS[0] - 0.02, 0.215), (0.45, ARMS[1] - 0.02, 0.215), (-0.45, ARMS[2] - 0.02, 0.215)):
        k.bx(p, x - 0.07, x + 0.07, y - 0.06, y + 0.015, z, z + 0.004, "paper", 0)
        k.bx(p, x - 0.05, x + 0.04, y - 0.025, y - 0.012, z + 0.003, z + 0.006, "plastic", 0)


def steel_bar_rack():
    p = k.prop("steel_bar_rack")
    frame(p)
    stock(p)
    hw, hd = W / 2, D / 2
    col = [(-0.94, 0.94, 0.0, H, -hd, -0.24), (-hw, hw, 0.0, 1.75, -hd, 0.22), (-0.94, 0.94, 0.0, 0.10, -hd, hd)]
    return k.done(p, W, H, D, col, 1.0)


BUILDERS = {"steel_bar_rack": steel_bar_rack}
