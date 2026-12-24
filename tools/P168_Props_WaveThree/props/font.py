"""The baptismal font (P373 batch 62): `font`. 0.92 x 1.16 x 0.92 m.

An eight-sided stone font: stepped plinth, a moulded stem with eight little columns, a flaring bowl with a carved
panel on every face and a thick rim, a basin with water inside, and its oak lid with a brass knop leaning beside
the stem."""
import math

import common as c
from common import kit

W, H, D = 0.92, 1.16, 0.92
PHASE = math.pi / 8


def turned(prof, slot="enamel", n=8, bev=0.006, closed=False):
    # axis "y" runs cos along x, sin along z: half a step turns a flat face to the front
    return kit.lathe(prof, (0.0, 0.0, 0.0), "y", n, closed=closed, phase=PHASE, slot=slot, bev=bev)


def font():
    p = c.Prop("font", "font")
    k = 1 / math.cos(PHASE)
    p.add("body", turned([(0.0, 0.425 * k), (0.085, 0.425 * k)]))
    p.add("body", turned([(0.085, 0.320 * k), (0.160, 0.320 * k)]))
    p.add("body", turned([(0.160, 0.225 * k), (0.195, 0.225 * k), (0.240, 0.140 * k), (0.690, 0.130 * k),
                          (0.730, 0.175 * k), (0.750, 0.175 * k)], bev=0.004))
    for i in range(8):
        a = math.pi * 2 * i / 8 + PHASE
        at = (0.185 * math.cos(a), 0.0, 0.185 * math.sin(a))
        prof = [(0.190, 0.038), (0.225, 0.038), (0.245, 0.022), (0.690, 0.020), (0.710, 0.036), (0.745, 0.036)]
        p.add("body", kit.lathe(prof, at, "y", 10, slot="enamel"))
    # the bowl: outside, rim, and back down the inside
    p.add("body", turned([(0.745, 0.200 * k), (0.800, 0.310 * k), (0.825, 0.315 * k), (0.985, 0.355 * k),
                          (1.005, 0.385 * k), (1.050, 0.385 * k), (1.050, 0.295 * k), (0.900, 0.250 * k),
                          (0.870, 0.150 * k)]))
    p.add("body", turned([(0.970, 0.268 * k), (0.976, 0.262 * k)], "metal", bev=0))
    for i in range(8):
        a = math.pi * 2 * i / 8
        # a framed quatrefoil on every face of the bowl, leaning with it
        parts = [c.box(-0.095, 0.095, y - 0.008, y + 0.008, 0.0, 0.012, slot="enamel", bev=0) for y in (0.842, 0.966)]
        parts += [c.box(x - 0.008, x + 0.008, 0.850, 0.958, 0.0, 0.012, slot="enamel", bev=0) for x in (-0.087, 0.087)]
        for dx, dy in ((0.026, 0), (-0.026, 0), (0, 0.026), (0, -0.026)):
            parts.append(kit.cyl(0.022, 0.0, 0.012, (dx, 0.904 + dy), "z", 10, slot="enamel", bev=0))
        parts.append(kit.cyl(0.012, 0.0, 0.020, (0.0, 0.904), "z", 8, slot="enamel", bev=0.002))
        lean = math.atan2(0.040, 0.160)
        for q in parts:
            q.move(0.0, 0.0, 0.318).rot("X", lean, (0.0, 0.825, 0.318))
            p.add("body", q.rot("Y", a, (0.0, 0.0, 0.0)))
    # the lid, on its edge against the stem at the front right
    lid = [kit.cyl(0.215, -0.016, 0.016, (0.0, 0.0), "z", 8, slot="wood", bev=0.006, phase=PHASE),
           kit.cyl(0.140, 0.016, 0.030, (0.0, 0.0), "z", 8, slot="wood", bev=0.005, phase=PHASE),
           kit.lathe([(0.030, 0.030), (0.045, 0.016), (0.062, 0.032), (0.078, 0.024), (0.088, 0.006)], (0, 0, 0), "z", 14,
                     slot="metal"),
           c.box(-0.205, 0.205, -0.012, 0.012, 0.016, 0.022, slot="metal", bev=0.002),
           c.box(-0.012, 0.012, -0.205, 0.205, 0.016, 0.0215, slot="metal", bev=0.002)]
    for q in lid:
        q.move(0.0, 0.200, 0.0).rot("X", -0.30, (0.0, 0.0, 0.0)).move(0.0, 0.085, 0.340)
        p.add("body", q.rot("Y", 0.70, (0.0, 0.0, 0.0)))
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.45)
    p.anchors["interact"] = (0.0, 1.03, D / 2 - 0.08)
    p.col = [(-0.425, 0.425, 0.0, 0.160, -0.425, 0.425), (-0.225, 0.225, 0.160, 0.800, -0.225, 0.225),
             (-0.400, 0.400, 0.800, 1.050, -0.400, 0.400)]
    return p


BUILDERS = {"font": font}
