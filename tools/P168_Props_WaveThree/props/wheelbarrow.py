"""A builder's wheelbarrow (P373, batch 71), not lootable: `wheelbarrow`. 0.70 x 0.68 x 1.45 m, the wheel to the back.

A deep steel tray with a rolled rim, a pneumatic wheel in a fork, two tube handles with rubber grips, braced legs, and
a short heap of dry mortar in the tray."""
import math
import random

import common as c
from common import kit

W, H, D = 0.70, 0.68, 1.45
HW, BACK, FRONT = W / 2, -D / 2, D / 2
WZ, WR = -0.53, 0.19


def rect(hw, y, z0, z1, r=0.07, n=4):
    pts = []
    for cx, cz, a0 in ((hw - r, z1 - r, 0), (-hw + r, z1 - r, 90), (-hw + r, z0 + r, 180), (hw - r, z0 + r, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), y, cz + r * math.sin(a)))
    return pts


def tray(p):
    rings = [rect(0.20, 0.335, -0.36, 0.20), rect(0.315, 0.62, -0.66, 0.34, 0.10),
             rect(0.300, 0.62, -0.645, 0.325, 0.09), rect(0.19, 0.348, -0.345, 0.188)]
    p.add("body", c.loft(rings, "enamel", 0.0, cap0=True, cap1=True))
    p.add("body", c.tube(rect(0.318, 0.622, -0.664, 0.343, 0.10), 0.014, 8, slot="metal"))
    rnd = random.Random(6)

    # dry mortar: a rough heap, crumbs round it
    rings = []
    for k, (sc, y) in enumerate(((1.0, 0.405), (0.86, 0.450), (0.68, 0.470), (0.48, 0.505), (0.28, 0.512), (0.10, 0.535))):
        ring = []
        for i in range(18):
            a = 2 * math.pi * i / 18
            rr = sc * (1.0 + rnd.uniform(-0.16, 0.10))
            ring.append((0.205 * rr * math.cos(a), y + rnd.uniform(-0.016, 0.016), -0.07 - 0.04 * (1 - sc) + 0.24 * rr * math.sin(a)))
        rings.append(ring)
    p.add("body", c.loft(rings, "paper", 0.0, cap0=True, cap1=True))
    for _ in range(22):
        x, z, r = rnd.uniform(-0.13, 0.13), rnd.uniform(-0.24, 0.10), rnd.uniform(0.012, 0.028)
        y = 0.50 - 1.3 * (x * x + 0.6 * (z + 0.07) ** 2)
        p.add("body", kit.lathe([(-r, 0.0), (0.0, r), (r * 0.7, r * 0.5), (r, 0.0)], (x, y, z), "y", 5, slot="paper", bev=0))

def frame(p):
    def rod(pts, r=0.017, slot="metal", n=8):
        p.add("body", c.tube(pts, r, n, closed=False, slot=slot))

    for s in (-1, 1):
        # one tube from the axle back to the grip
        rod([(s * 0.075, WR, WZ), (s * 0.165, 0.29, -0.28), (s * 0.215, 0.305, 0.10), (s * 0.27, 0.56, 0.52),
             (s * 0.28, 0.60, 0.60)])
        rod([(s * 0.28, 0.60, 0.59), (s * 0.29, 0.645, 0.71)], 0.023, "plastic", 10)
        # leg, its foot and brace
        rod([(s * 0.215, 0.305, 0.16), (s * 0.25, 0.015, 0.24), (s * 0.25, 0.015, 0.10), (s * 0.215, 0.305, 0.02)])
        rod([(s * 0.245, 0.14, 0.215), (s * 0.18, 0.30, -0.22)], 0.011)
        rod([(s * 0.165, 0.29, -0.27), (s * 0.19, 0.435, -0.50)], 0.012)
    rod([(-0.245, 0.14, 0.215), (0.245, 0.14, 0.215)], 0.013)
    rod([(-0.19, 0.435, -0.50), (0.19, 0.435, -0.50)], 0.012)
    rod([(-0.215, 0.305, 0.10), (0.215, 0.305, 0.10)], 0.012)


def wheel(p):
    at = (0.0, WR, WZ)
    p.add("body", kit.lathe([(-0.040, 0.095), (-0.050, 0.135), (-0.042, 0.172), (-0.018, WR), (0.018, WR),
                             (0.042, 0.172), (0.050, 0.135), (0.040, 0.095)], at, "x", 28, closed=True,
                            slot="plastic", bev=0))
    p.add("body", kit.lathe([(-0.030, 0.0), (-0.030, 0.04), (-0.015, 0.05), (-0.022, 0.100), (0.022, 0.100),
                             (0.015, 0.05), (0.030, 0.04), (0.030, 0.0)], at, "x", 20, slot="enamel", bev=0))
    p.add("body", kit.cyl(0.012, -0.095, 0.095, (WR, WZ), "x", 10, slot="metal", bev=0.002))


def wheelbarrow():
    p = c.Prop("wheelbarrow", "wheelbarrow")
    tray(p)
    frame(p)
    wheel(p)
    p.anchors["front"] = (HW + 0.55, 0.0, 0.0)
    p.anchors["interact"] = (0.0, 0.55, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"wheelbarrow": wheelbarrow}
