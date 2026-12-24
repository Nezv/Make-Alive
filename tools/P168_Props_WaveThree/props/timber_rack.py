"""The lumber rack (P373), not lootable: `timber_rack`. 2.62 x 2.20 x 0.70 m.

Four wooden-shop uprights in steel on feet with arms, holding planks and studs of different sections with end grain,
dowels and mouldings on top, and sheet boards leaning upright in a floor bay under the lowest arms."""
import math

import common as c
from common import kit
import kit69 as k

W, H, D = 2.62, 2.20, 0.70
XS = (-1.05, -0.35, 0.35, 1.05)
ARMS = (0.95, 1.33, 1.71)


def frame(p):
    for x in XS:
        k.bx(p, x - 0.028, x + 0.028, 0.0, H, -0.35, -0.29, "metal", 0.004)
        k.bx(p, x - 0.030, x + 0.030, 0.0, 0.05, -0.29, 0.35, "metal", 0.005)
        k.rod(p, (x, 0.05, 0.32), (x, 0.17, 0.32), 0.014)
        for y in ARMS:
            k.beam(p, (x, y - 0.022, -0.30), (x, y - 0.014, 0.27), 0.040, 0.036, "metal", 0.004)
            k.beam(p, (x, y - 0.17, -0.29), (x, y - 0.05, -0.12), 0.022, 0.022, "metal")
            k.rod(p, (x, y - 0.02, 0.26), (x, y + 0.05, 0.27), 0.010)
    for y in (0.60, 2.12):
        k.bx(p, XS[0], XS[-1], y - 0.02, y + 0.02, -0.35, -0.33, "metal", 0.003)


def board(p, x0, x1, y, z, w, h, slot="wood"):
    """A plank lying along x: its ends show the growth rings."""
    k.bx(p, x0, x1, y, y + h, z - w / 2, z + w / 2, slot, 0.003)
    for x, s in ((x0, -1), (x1, 1)):
        for i, f in enumerate((0.75, 0.42)):
            pts = [(x + s * (0.0008 + 0.0002 * i), y + h * (0.05 + 0.80 * f * math.sin(a)),
                    z + w * 0.46 * f * math.cos(a)) for a in [math.pi * j / 8 for j in range(9)]]
            p.add("body", c.tube(pts, 0.0016, 3, closed=False, slot="paper" if slot == "wood" else "wood"))


def stock(p):
    # lowest arms: wide planks
    y = ARMS[0]
    for j in range(3):
        for i, z in enumerate((-0.19, 0.01, 0.17)):
            if j == 2 and i == 2:
                continue
            board(p, -1.27 + 0.035 * ((i + j) % 3), 1.22 + 0.04 * ((i * 2 + j) % 3), y + 0.002 + j * 0.052, z,
                  0.185 if i < 2 else 0.12, 0.048, "wood")
    # middle: studs
    y = ARMS[1]
    for j in range(3):
        for i in range(4):
            if j == 2 and i > 1:
                continue
            board(p, -1.25 + 0.03 * ((i + 2 * j) % 4), 1.20 + 0.03 * ((3 * i + j) % 4), y + j * 0.050, -0.22 + i * 0.105,
                  0.095, 0.048, "paper" if (i + j) % 3 == 0 else "wood")
    # top: battens, dowels and a moulding
    y = ARMS[2]
    for i in range(4):
        for j in range(2):
            board(p, -1.22 + 0.05 * ((i + j) % 3), 1.14 + 0.05 * (i % 3), y + j * 0.030, -0.23 + i * 0.062, 0.055, 0.028)
    for i in range(5):
        k.cyl(p, 0.016, -1.16 + 0.03 * (i % 2), 1.10 + 0.04 * (i % 3), (y + 0.016, 0.06 + i * 0.038), "x", 10, "wood", 0)
    for i in range(3):
        k.cyl(p, 0.016, -1.10, 1.02 + 0.04 * i, (y + 0.044, 0.079 + i * 0.038), "x", 10, "paper", 0)
    # sheets on edge in the floor bay
    z = -0.27
    for i, (t, h, x0, x1, slot) in enumerate(((0.018, 0.80, -1.20, 0.95, "wood"), (0.012, 0.76, -1.02, 1.18, "paper"),
                                              (0.018, 0.72, -1.24, 0.60, "wood"), (0.025, 0.80, -0.70, 1.22, "enamel"),
                                              (0.012, 0.64, -1.15, 0.88, "wood"), (0.018, 0.56, -0.40, 1.15, "paper"))):
        piece = c.box(x0, x1, 0.052, 0.052 + h, z, z + t, slot=slot, bev=0.002, seg=1)
        p.add("body", piece)
        z += t + 0.012
    # offcuts standing at the right
    for i, (x, h) in enumerate(((0.90, 0.55), (0.99, 0.72), (1.08, 0.40), (1.17, 0.62))):
        k.bx(p, x - 0.035, x + 0.035, 0.0, h, 0.16, 0.205, "wood" if i % 2 == 0 else "paper", 0.003)


def timber_rack():
    p = k.prop("timber_rack")
    frame(p)
    stock(p)
    hw, hd = W / 2, D / 2
    col = [(-1.10, 1.10, 0.0, H, -hd, -0.28), (-hw, hw, 0.0, 1.85, -hd, 0.27), (-1.10, 1.21, 0.0, 0.18, -hd, hd)]
    return k.done(p, W, H, D, col, 1.1)


BUILDERS = {"timber_rack": timber_rack}
