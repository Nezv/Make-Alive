"""A frame scaffold tower (P373, batch 71), not lootable: `scaffold`. 2.20 x 2.70 x 1.00 m.

Two welded ladder end frames on base plates with screw jacks, X braces along both long sides, a deck of three planks
with toe boards at 1.85 m, guard rails above, coupling clamps. Open below: the player walks under and through."""
import math

import common as c
from common import kit

W, H, D = 2.20, 2.70, 1.00
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PX, PZ = 1.02, 0.42
R = 0.024
DECK = 1.85


def rod(p, a, b, r=R, n=10, slot="metal"):
    p.add("body", c.tube([a, b], r, n, closed=False, slot=slot))


def end(p, x):
    for z in (-PZ, PZ):
        p.add("body", c.box(x - 0.075, x + 0.075, 0.0, 0.012, z - 0.075, z + 0.075, slot="metal", bev=0.003, seg=1))
        rod(p, (x, 0.01, z), (x, 0.20, z), 0.017, 8)
        p.add("body", kit.cyl(0.040, 0.10, 0.130, (x, z), "y", 8, slot="metal", bev=0.004))
        for a in (0, 1):
            h = c.box(x - 0.075, x + 0.075, 0.108, 0.122, z - 0.010, z + 0.010, slot="metal", bev=0.002, seg=1)
            p.add("body", h.rot("Y", a * math.pi / 2, (x, 0.115, z)))
        rod(p, (x, 0.17, z), (x, 2.66, z))
        p.add("body", kit.cyl(0.028, 2.64, 2.70, (x, z), "y", 10, slot="plastic", bev=0.004))
        for y in (0.30, DECK - 0.09, 2.10):
            p.add("body", kit.cyl(0.036, y, y + 0.055, (x, z), "y", 10, slot="enamel", bev=0.004))
    for y in (0.32, 0.72, 1.12, 1.52, DECK - 0.065, 2.38, 2.62):
        rod(p, (x, y, -PZ), (x, y, PZ), 0.017, 8)


def scaffold():
    p = c.Prop("scaffold", "scaffold")
    for x in (-PX, PX):
        end(p, x)
    for z in (-PZ - 0.032, PZ + 0.032):
        rod(p, (-PX, 0.32, z), (PX, DECK - 0.12, z), 0.014, 8)
        rod(p, (-PX, DECK - 0.12, z), (PX, 0.32, z), 0.014, 8)
        p.add("body", kit.cyl(0.028, z - 0.016, z + 0.016, (0.0, (0.32 + DECK - 0.12) / 2), "z", 10, slot="metal", bev=0.003))
    for y in (2.10, 2.62):
        rod(p, (-PX, y, -PZ), (PX, y, -PZ), 0.018, 8)
    rod(p, (-PX, 2.62, PZ), (PX, 2.62, PZ), 0.018, 8)
    rod(p, (-PX, DECK - 0.065, -PZ), (PX, DECK - 0.065, -PZ))
    rod(p, (-PX, DECK - 0.065, PZ), (PX, DECK - 0.065, PZ))
    # the planks, their banded ends, and toe boards
    for i in range(3):
        z0 = -0.39 + 0.262 * i
        shift = (0.015, -0.02, 0.005)[i]
        p.add("body", c.box(-1.07 + shift, 1.07 + shift, DECK - 0.040, DECK + 0.005, z0, z0 + 0.250, bev=0.004, seg=2))
        for x in (-1.04 + shift, 1.00 + shift):
            p.add("body", c.box(x, x + 0.04, DECK - 0.043, DECK + 0.008, z0 - 0.002, z0 + 0.252, slot="metal",
                                bev=0.002, seg=1))
    for z in (-0.425, 0.425):
        p.add("body", c.box(-0.99, 0.99, DECK + 0.005, DECK + 0.145, z - 0.018, z + 0.018, bev=0.004, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 1.0, FRONT)
    p.col = [(x - 0.06, x + 0.06, 0.0, H, z - 0.06, z + 0.06) for x in (-PX, PX) for z in (-PZ, PZ)]
    p.col += [(-HW, HW, DECK - 0.06, DECK + 0.15, BACK, FRONT)]
    return p


BUILDERS = {"scaffold": scaffold}
