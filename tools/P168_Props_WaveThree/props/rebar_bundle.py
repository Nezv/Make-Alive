"""A bundle of reinforcing bar (P373, batch 71), not lootable: `rebar_bundle`. 3.00 x 0.33 x 0.55 m.

Some forty ribbed rods of uneven length stacked in a hexagon on two timber sleepers, tied with twisted wire in three
places, a tag on one tie, and a few loose bent stirrups lying beside."""
import math
import random

import common as c
from common import kit

W, H, D = 3.00, 0.33, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2
R = 0.014


def rod(p, x0, x1, y, z):
    prof = [(x0, R * 0.9)]
    x = x0 + 0.03
    while x < x1 - 0.05:
        prof += [(x, R * 0.9), (x + 0.008, R * 1.14), (x + 0.018, R * 1.14), (x + 0.026, R * 0.9)]
        x += 0.28
    prof.append((x1, R * 0.9))
    p.add("body", kit.lathe(prof, (0, y, z), "x", 5, slot="metal", bev=0))


def rebar_bundle():
    p = c.Prop("rebar_bundle", "rebar_bundle")
    for x in (-1.0, 1.0):
        p.add("body", c.box(x - 0.05, x + 0.05, 0.0, 0.08, BACK + 0.02, FRONT - 0.02, bev=0.010, seg=1))
    rnd = random.Random(8)
    for row, n in enumerate((8, 9, 8, 7, 6)):
        y = 0.08 + R * 1.1 + row * R * 1.95
        for i in range(n):
            z = -0.05 + (i - (n - 1) / 2) * R * 2.3
            a = rnd.uniform(-HW, -HW + 0.14)
            rod(p, a, a + rnd.uniform(2.74, 2.85), y + rnd.uniform(-0.001, 0.001), z)
    # the wire ties round the bundle
    y0, y1 = 0.082, 0.245
    for x in (-0.72, 0.05, 0.78):
        ring = [(x, y0, -0.17), (x, y0, 0.07), (x, 0.11, 0.092), (x, y1, 0.035), (x, y1, -0.135), (x, 0.11, -0.192)]
        p.add("body", c.tube(ring, 0.005, 6, slot="enamel"))
        p.add("body", c.tube([(x, y1, -0.05), (x + 0.015, y1 + 0.035, -0.04), (x - 0.01, y1 + 0.055, -0.03)], 0.004, 5,
                             closed=False, slot="enamel"))
    p.add("body", c.box(0.02, 0.09, 0.140, 0.210, 0.097, 0.101, slot="paper", bev=0.001, seg=1).rot_x(-0.35, (0, 0.14, 0.1)))
    # loose stirrups beside it
    for i, (x, z, a) in enumerate(((-0.55, 0.17, 0.15), (-0.45, 0.17, -0.10), (0.45, 0.16, 0.35))):
        y = 0.009 + 0.016 * (i == 1)
        pts = [c.Vector((u, 0, v)) for u, v in ((-0.14, -0.08), (0.14, -0.08), (0.14, 0.08), (-0.14, 0.08), (-0.14, -0.05),
                                                  (-0.08, -0.02))]
        rot = kit.Matrix.Rotation(a, 3, "Y")
        p.add("body", c.tube([rot @ q + c.Vector((x, y, z)) for q in pts], 0.008, 6, closed=False, slot="metal"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.25, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"rebar_bundle": rebar_bundle}
