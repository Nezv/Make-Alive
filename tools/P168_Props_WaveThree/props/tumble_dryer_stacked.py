"""The laundromat's stacked tumble dryer (P373), not lootable: `tumble_dryer_stacked`. 0.80 x 2.00 x 0.90 m.

A tall steel cabinet on a kick plate with two drums one over the other, each behind a big round door (chrome ring, a
dark perforated drum seen through it, a handle and hinges), its own control strip with coin slot, dial and lamps, a lint
drawer below, and the exhaust stubs on top."""
import math

import common as c
from common import kit

W, H, D = 0.80, 2.00, 0.90
BACK, FRONT = -D / 2, D / 2
FZ = 0.350                      # the cabinet's face


def ring(p, y, z0, z1, r0, r1, slot, bev=0.006):
    p.add("body", kit.lathe([(z0, r0), (z0, r1), (z1, r1), (z1, r0)], (0.0, y, 0.0), "z", 36, closed=True, slot=slot, bev=bev))


def drum(p, y):
    ring(p, y, FZ - 0.005, FZ + 0.030, 0.255, 0.305, "metal", 0.008)
    ring(p, y, FZ + 0.025, FZ + 0.062, 0.205, 0.262, "enamel", 0.010)
    ring(p, y, FZ + 0.040, FZ + 0.070, 0.195, 0.212, "metal", 0.004)
    p.add("body", kit.cyl(0.215, FZ, FZ + 0.006, (0.0, y), "z", 36, slot="plastic", bev=0))
    # inside: the lifters, the drum's holes and a few things left in it
    for k in range(3):
        a = math.radians(90 + 120 * k)
        bar = c.box(-0.014, 0.014, y + 0.120, y + 0.200, FZ + 0.006, FZ + 0.018, slot="metal", bev=0.004)
        p.add("body", bar.rot("Z", a - math.pi / 2, (0.0, y, FZ)))
    for r, n in ((0.055, 7), (0.105, 13), (0.155, 19)):
        for k in range(n):
            a = 2 * math.pi * k / n
            p.add("body", c.disc((r * math.cos(a), y + r * math.sin(a), FZ + 0.0075), "+z", 0.007, 6, "metal"))
    for x, dy, rr, slot in ((-0.07, -0.145, 0.060, "fabric"), (0.04, -0.155, 0.052, "paper"), (0.105, -0.120, 0.040, "fabric")):
        p.add("body", kit.lathe([(0.0, rr), (0.022, rr * 0.8), (0.032, 0.0)], (x, y + dy, FZ + 0.006), "z", 9, slot=slot, bev=0))
    # handle on the right, hinges on the left
    p.add("body", c.box(0.262, 0.318, y - 0.075, y + 0.075, FZ + 0.050, FZ + 0.082, slot="plastic", bev=0.012))
    p.add("body", c.box(0.275, 0.305, y - 0.050, y + 0.050, FZ + 0.020, FZ + 0.052, slot="metal", bev=0.003))
    for dy in (-0.11, 0.11):
        p.add("body", c.box(-0.325, -0.270, y + dy - 0.030, y + dy + 0.030, FZ, FZ + 0.045, slot="metal", bev=0.006))


def controls(p, y):
    p.add("body", c.box(-0.370, 0.370, y, y + 0.150, FZ - 0.010, FZ + 0.022, slot="metal", bev=0.006))
    # coin slide
    p.add("body", c.box(-0.330, -0.200, y + 0.025, y + 0.125, FZ + 0.020, FZ + 0.040, slot="enamel", bev=0.005))
    for x in (-0.300, -0.265, -0.230):
        p.add("body", c.box(x - 0.011, x + 0.011, y + 0.072, y + 0.079, FZ + 0.038, FZ + 0.042, slot="plastic", bev=0))
    # display, price label
    p.add("body", c.box(-0.150, 0.010, y + 0.060, y + 0.120, FZ + 0.020, FZ + 0.026, slot="plastic", bev=0.003))
    p.add("body", c.box(-0.140, 0.000, y + 0.022, y + 0.048, FZ + 0.020, FZ + 0.024, slot="paper", bev=0.001, seg=1))
    for k in range(3):
        x = 0.060 + 0.055 * k
        p.add("body", kit.cyl(0.019, FZ + 0.020, FZ + 0.034, (x, y + 0.075), "z", 14, slot="plastic", bev=0.004))
        p.add("body", kit.cyl(0.006, FZ + 0.020, FZ + 0.026, (x, y + 0.120), "z", 8, slot="paper", bev=0))
    p.add("body", kit.cyl(0.042, FZ + 0.020, FZ + 0.050, (0.280, y + 0.075), "z", 20, slot="plastic", bev=0.006))
    p.add("body", c.box(0.275, 0.285, y + 0.078, y + 0.118, FZ + 0.048, FZ + 0.056, slot="paper", bev=0.001, seg=1))


def tumble_dryer_stacked():
    p = c.Prop("tumble_dryer_stacked", "tumble_dryer_stacked")
    p.add("body", c.box(-0.375, 0.375, 0.0, 0.100, BACK + 0.02, FZ - 0.040, slot="plastic", bev=0.004))
    p.add("body", c.box(-0.400, 0.400, 0.095, 1.940, BACK, FZ, slot="enamel", bev=0.012))
    # lint drawer
    p.add("body", c.box(-0.360, 0.360, 0.120, 0.225, FZ - 0.004, FZ + 0.012, slot="metal", bev=0.004))
    p.add("body", c.box(-0.090, 0.090, 0.180, 0.200, FZ + 0.010, FZ + 0.035, slot="plastic", bev=0.006))
    drum(p, 0.575)
    controls(p, 0.910)
    drum(p, 1.425)
    controls(p, 1.760)
    # number plates and the seam between the two machines
    for y in (0.890, 1.075):
        p.add("body", c.box(-0.400, 0.400, y, y + 0.006, FZ - 0.002, FZ + 0.004, slot="plastic", bev=0))
    for y in (0.865, 1.715):
        p.add("body", c.box(0.280, 0.360, y - 0.030, y + 0.020, FZ, FZ + 0.006, slot="paper", bev=0.002, seg=1))
    for x in (-0.18, 0.18):     # exhaust ducts on top
        p.add("body", kit.lathe([(1.935, 0.075), (2.000, 0.075), (2.000, 0.064), (1.945, 0.064)], (x, 0.0, -0.22), "y", 20,
                                closed=True, slot="metal", bev=0))
    for s in (-1, 1):           # side vents
        for i in range(8):
            x0, x1 = sorted((s * 0.398, s * 0.402))
            y = 0.180 + 0.030 * i
            p.add("body", c.box(x0, x1, y, y + 0.012, -0.320, 0.050, slot="plastic", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 1.00, FRONT)
    p.col = [(-0.405, 0.405, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"tumble_dryer_stacked": tumble_dryer_stacked}
