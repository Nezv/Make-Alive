"""The fire station's hose rack (P373 batch 64): `hose_rack`. 1.40 x 1.62 x 0.56 m.

A steel tube rack of three shelves, rolled hoses standing on edge in cradles, each with its flat spiral face, its
coupling and a strap; two branch nozzles and a spanner on the top rail."""
import math

import common as c
from common import kit

W, H, D = 1.40, 1.62, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LEVELS = (0.12, 0.62, 1.12)


def roll(p, x, y, z, r, turn, slot):
    """A flat coil on edge, its axis along z: ridged faces, a hollow middle."""
    t = 0.040
    radii = [0.050 + (r - 0.050) * i / 5 for i in range(6)]
    face = []                                       # one ridge a turn
    for a, b in zip(radii, radii[1:]):
        face += [((a + b) / 2, t), (b, t - 0.009)]
    prof = [(-t + 0.009, radii[0])] + [(-d, q) for q, d in face] + [(d, q) for q, d in face[::-1]] + [(t - 0.009, radii[0])]
    p.add("body", kit.lathe(prof, (x, y + r, z), "z", 16, closed=True, slot=slot, bev=0))
    # the loose end with its coupling on the outer turn
    cx, cy = x + r * 0.93 * math.cos(turn), y + r + r * 0.93 * math.sin(turn)
    p.add("body", kit.cyl(0.036, z + 0.015, z + 0.085, (cx, cy), "z", 12, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.042, z + 0.060, z + 0.075, (cx, cy), "z", 8, slot="metal", bev=0.002))
    # the strap over it
    p.add("body", c.box(x - 0.018, x + 0.018, y + 2 * r - 0.004, y + 2 * r + 0.006, z - t - 0.004, z + t + 0.004,
                        slot="plastic", bev=0.001, seg=1))


def frame(p):
    for x in (-0.678, 0.678):
        for z in (-0.255, 0.255):
            p.add("body", c.box(x - 0.022, x + 0.022, 0.0, H - 0.02, z - 0.022, z + 0.022, slot="metal", bev=0.004))
            p.add("body", c.box(x - 0.022, x + 0.022, 0.0, 0.012, z - 0.025, z + 0.025, slot="plastic", bev=0.001, seg=1))
        for y in (0.10, 0.60, 1.10, H - 0.04):
            p.add("body", c.box(x - 0.015, x + 0.015, y - 0.018, y + 0.018, -0.255, 0.255, slot="metal", bev=0.002, seg=1))
    for y in LEVELS:
        for z in (-0.20, -0.07, 0.07, 0.20):
            p.add("body", kit.cyl(0.013, -0.678, 0.678, (y - 0.013, z), "x", 10, slot="metal", bev=0))
        for z in (-0.255, 0.255):
            p.add("body", c.box(-0.678, 0.678, y - 0.045, y - 0.010, z - 0.012, z + 0.012, slot="metal", bev=0.003))
    p.add("body", c.box(-0.678, 0.678, H - 0.06, H - 0.02, -0.267, -0.243, slot="metal", bev=0.003))


def nozzle(p, x):
    z = -0.19
    p.add("body", kit.lathe([(0.0, 0.030), (0.035, 0.030), (0.045, 0.022), (0.075, 0.020), (0.20, 0.012),
                             (0.205, 0.008)], (x, H - 0.245, z), "y", 14, slot="metal", bev=0))
    p.add("body", kit.cyl(0.024, H - 0.19, H - 0.14, (x, z), "y", 12, slot="plastic", bev=0.002))
    p.add("body", c.box(x - 0.03, x + 0.03, H - 0.10, H - 0.075, -0.245, z + 0.02, slot="metal", bev=0.003, seg=1))


def hose_rack():
    p = c.Prop("hose_rack", "hose_rack")
    frame(p)
    for li, y in enumerate(LEVELS[:2]):
        for i, x in enumerate((-0.44, 0.0, 0.44)):
            slot = "fabric" if (i + li) % 2 == 0 else "paper"
            for k, z in enumerate((0.135, -0.115)):
                roll(p, x, y + 0.004, z, 0.205, 0.7 + 1.3 * i + 2.0 * li + k, slot if k == 0 else "fabric")
                for dx in (-0.10, 0.10):
                    p.add("body", c.box(x + dx - 0.015, x + dx + 0.015, y - 0.005, y + 0.035, z - 0.05, z + 0.05,
                                        slot="wood", bev=0.006, seg=1))
    for i, x in enumerate((-0.47, -0.06)):
        roll(p, x, LEVELS[2], 0.10, 0.180, 1.2 + i * 2.2, "paper" if i else "fabric")
    nozzle(p, 0.33)
    nozzle(p, 0.48)
    # a hydrant spanner lying on the top shelf
    p.add("body", c.box(0.20, 0.56, LEVELS[2], LEVELS[2] + 0.018, 0.06, 0.09, slot="metal", bev=0.004))
    p.add("body", c.tube([(0.56 + 0.04 * math.cos(a), LEVELS[2] + 0.011, 0.075 + 0.04 * math.sin(a)) for a in
                          [-2.4 + 4.8 * i / 10 for i in range(11)]], 0.011, 8, closed=False, slot="metal"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.85, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"hose_rack": hose_rack}
