"""The station's sliding pole (P373 batch 64): `fire_pole`. 1.20 x 3.05 x 1.20 m.

Stands in the middle of a floor: a round quartered landing pad, a bolted floor flange, the polished pole, and at the
top (3.0 m, the ceiling) its collar, the hatch's trim ring and hinged guard leaves. Only the pole is solid."""
import math

import common as c
from common import kit

W, H, D = 1.20, 3.05, 1.20
HW = W / 2
R = 0.045


def wedge(r0, r1, a0, a1, n=8):
    pts = [(r1 * math.cos(a0 + (a1 - a0) * i / n), r1 * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    pts += [(r0 * math.cos(a1 - (a1 - a0) * i / n), r0 * math.sin(a1 - (a1 - a0) * i / n)) for i in range(n + 1)]
    return pts


def fire_pole():
    p = c.Prop("fire_pole", "fire_pole")
    for k in range(4):
        a0 = math.pi / 2 * k + 0.008
        a1 = a0 + math.pi / 2 - 0.016
        p.add("body", kit.plan(wedge(0.140, 0.575, a0, a1, 10), 0.0, 0.065, slot="fabric" if k % 2 else "plastic",
                               bev=0.020, seg=3))
        # a stitched welt and a pull loop on each quarter
        for r in (0.20, 0.52):
            p.add("body", c.tube([(r * math.cos(a0 + 0.08 + (a1 - a0 - 0.16) * i / 10), 0.066,
                                   r * math.sin(a0 + 0.08 + (a1 - a0 - 0.16) * i / 10)) for i in range(11)],
                                 0.004, 6, closed=False, slot="paper"))
    p.add("body", kit.lathe([(0.0, 0.135), (0.010, 0.135), (0.018, 0.125), (0.022, 0.075), (0.070, 0.062),
                             (0.080, 0.052)], (0, 0, 0), "y", 24, slot="metal", bev=0))
    for k in range(6):
        a = math.pi / 3 * k
        p.add("body", kit.cyl(0.011, 0.020, 0.034, (0.102 * math.cos(a), 0.102 * math.sin(a)), "y", 6, slot="metal", bev=0.001))
    p.add("body", kit.cyl(R, 0.02, H, (0, 0), "y", 24, slot="metal", bev=0.001))
    p.add("body", kit.cyl(R + 0.006, 1.55, 1.565, (0, 0), "y", 24, slot="metal", bev=0.002))
    # the ceiling: collar, trim ring with a hollow middle, bolts and guard leaves
    p.add("body", kit.lathe([(2.86, 0.050), (2.90, 0.075), (2.975, 0.090), (2.985, 0.050)], (0, 0, 0), "y", 24,
                            closed=True, slot="metal", bev=0))
    p.add("body", kit.lathe([(2.975, 0.430), (2.975, 0.575), (2.990, 0.590), (H, 0.590), (H, 0.430)], (0, 0, 0), "y", 40,
                            closed=True, slot="metal", bev=0))
    for k in range(12):
        a = math.pi / 6 * k + 0.2
        p.add("body", kit.cyl(0.012, 2.968, 2.976, (0.50 * math.cos(a), 0.50 * math.sin(a)), "y", 8, slot="plastic", bev=0))
    for s in (-1, 1):
        pts = [(s * 0.052, -0.425)] + [(s * 0.43 * math.cos(a), 0.43 * math.sin(a)) for a in
                                       [-1.45 + 2.9 * i / 14 for i in range(15)]] + [(s * 0.052, 0.425)]
        pts += [(s * 0.052, 0.070), (s * 0.10, 0.0), (s * 0.052, -0.070)]
        p.add("body", kit.plan(pts, 3.000, 3.020, slot="enamel", bev=0.003, seg=1))
    for k in range(4):
        a = math.pi / 2 * k
        bar = c.box(0.085, 0.435, 3.022, 3.040, -0.012, 0.012, slot="metal", bev=0.002, seg=1)
        p.add("body", bar.rot("Y", a, (0, 0, 0)))
    p.anchors["front"] = (0.0, 0.0, 0.85)
    p.anchors["interact"] = (0.0, 1.20, R)
    p.col = [(-HW, HW, 0.0, 0.065, -HW, HW), (-R - 0.01, R + 0.01, 0.065, H, -R - 0.01, R + 0.01)]
    return p


BUILDERS = {"fire_pole": fire_pole}
