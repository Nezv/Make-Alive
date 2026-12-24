"""An old steel milk churn (P373, batch 71), not lootable: `milk_churn`. 0.38 x 0.72 x 0.36 m.

A rolled foot ring, a tall belly with two raised bands, a sloped shoulder into the neck, a flared rim, a domed lid
with a knob and a chain, two strap handles and a blank plate."""
import math

import common as c
from common import kit

W, H, D = 0.38, 0.73, 0.36
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def milk_churn():
    p = c.Prop("milk_churn", "milk_churn")
    prof = [(0.0, 0.150), (0.008, 0.166), (0.040, 0.166), (0.048, 0.152), (0.060, 0.160), (0.130, 0.162),
            (0.140, 0.171), (0.160, 0.171), (0.170, 0.162), (0.420, 0.160), (0.430, 0.170), (0.450, 0.170),
            (0.460, 0.160), (0.485, 0.155), (0.535, 0.120), (0.565, 0.092), (0.590, 0.090), (0.630, 0.112),
            (0.645, 0.114), (0.650, 0.100)]
    p.add("body", kit.lathe(prof, (0, 0, 0), "y", 32, slot="metal", bev=0))
    p.add("body", kit.lathe([(0.645, 0.104), (0.668, 0.102), (0.690, 0.075), (0.698, 0.030), (0.700, 0.0)], (0, 0, 0),
                            "y", 32, slot="metal", bev=0))
    p.add("body", kit.lathe([(0.697, 0.022), (0.706, 0.012), (0.712, 0.024), (0.720, 0.018), (0.720, 0.0)], (0, 0, 0),
                            "y", 16, slot="metal", bev=0))
    for s in (-1, 1):
        pts = [(s * 0.140, 0.505, 0), (s * 0.176, 0.515, 0), (s * 0.176, 0.585, 0), (s * 0.155, 0.610, 0),
               (s * 0.098, 0.600, 0)]
        for z in (-0.028, 0.028):
            p.add("body", c.tube([(x, y, z) for x, y, _ in pts], 0.009, 8, closed=False, slot="metal"))
        p.add("body", c.tube([(s * 0.176, 0.55, -0.028), (s * 0.176, 0.55, 0.028)], 0.011, 8, closed=False, slot="metal"))
    # the lid's chain to the neck
    for i in range(9):
        t = i / 8
        x = 0.01 + 0.085 * t
        y = 0.712 - 0.135 * t
        z = 0.035 + 0.085 * math.sin(t * math.pi * 0.62)
        u, v = ((1, 0, 0), (0, 1, 0)) if i % 2 else ((0, 0, 1), (0.5, -0.8, 0))
        ring = [c.Vector((x, y, z)) + (c.Vector(u).normalized() * math.cos(a * math.pi / 4)
                                       + c.Vector(v).normalized() * math.sin(a * math.pi / 4)) * 0.011 for a in range(8)]
        p.add("body", c.tube(ring, 0.0022, 4, slot="metal"))
    # a blank plate on the belly
    plate = []
    for i in range(7):
        a = -0.45 + 0.15 * i
        plate.append((math.sin(a) * 0.1625, math.cos(a) * 0.1625))
    pts = plate + [(x * 0.98, z * 0.98) for x, z in reversed(plate)]
    p.add("body", kit.plan(pts, 0.27, 0.34, slot="enamel", bev=0.001, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.60, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"milk_churn": milk_churn}
