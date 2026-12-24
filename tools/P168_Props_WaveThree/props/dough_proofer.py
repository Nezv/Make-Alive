"""The dough proofing cabinet (P373 batch 64): `dough_proofer`. 0.72 x 1.95 x 0.82 m.

A steel cabinet on casters with a framed door without its pane: trays of risen dough balls on runners inside, a
control panel with dials and a readout above, a louvred humidifier drawer below and a long bar handle."""
import math

import common as c
from common import kit

W, H, D = 0.72, 1.95, 0.82
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FZ = 0.345                      # the carcass's front


def carcass(p):
    for sx in (-1, 1):
        for z in (-0.33, 0.27):
            x = sx * 0.285
            p.add("body", kit.cyl(0.045, x - 0.018, x + 0.018, (0.045, z), "x", 14, slot="plastic", bev=0.006))
            p.add("body", c.box(x - 0.026, x + 0.026, 0.062, 0.110, z - 0.026, z + 0.026, slot="metal", bev=0.006))
    p.add("body", c.box(-0.35, 0.35, 0.105, 0.340, BACK, FZ, slot="metal", bev=0.008))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.305, s * 0.350))
        p.add("body", c.box(x0, x1, 0.340, 1.720, BACK, FZ, slot="metal", bev=0.004))
    p.add("body", c.box(-0.305, 0.305, 0.340, 1.720, BACK, BACK + 0.040, slot="metal", bev=0))
    p.add("body", c.box(-0.35, 0.35, 1.720, H, BACK, FZ + 0.020, slot="metal", bev=0.010))
    # the controls
    p.add("body", c.box(-0.30, 0.30, 1.750, 1.920, FZ + 0.020, FZ + 0.028, slot="enamel", bev=0.003))
    p.add("body", c.box(-0.075, 0.075, 1.815, 1.880, FZ + 0.028, FZ + 0.033, slot="plastic", bev=0.001, seg=1))
    for i, x in enumerate((-0.045, -0.015, 0.025)):
        p.add("body", c.box(x, x + 0.018, 1.830, 1.865, FZ + 0.033, FZ + 0.0345, slot="paper", bev=0))
    for x in (-0.19, 0.19):
        p.add("body", kit.cyl(0.042, FZ + 0.028, FZ + 0.034, (x, 1.840), "z", 20, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.030, FZ + 0.034, FZ + 0.058, (x, 1.840), "z", 16, slot="plastic", bev=0.006))
        p.add("body", c.box(x - 0.003, x + 0.003, 1.840, 1.868, FZ + 0.058, FZ + 0.060, slot="paper", bev=0))
    for x, slot in ((-0.05, "fabric"), (0.0, "paper"), (0.05, "plastic")):
        p.add("body", kit.cyl(0.012, FZ + 0.028, FZ + 0.042, (x, 1.775), "z", 10, slot=slot, bev=0.003))
    # the humidifier drawer
    p.add("body", c.box(-0.29, 0.29, 0.135, 0.310, FZ, FZ + 0.012, slot="metal", bev=0.004))
    for i in range(5):
        y = 0.160 + 0.022 * i
        p.add("body", c.box(-0.22, 0.22, y, y + 0.009, FZ + 0.012, FZ + 0.015, slot="plastic", bev=0))
    p.add("body", c.box(-0.09, 0.09, 0.280, 0.297, FZ + 0.012, FZ + 0.035, slot="plastic", bev=0.005))


def trays(p):
    for i in range(7):
        y = 0.420 + 0.180 * i
        for s in (-1, 1):
            x0, x1 = sorted((s * 0.280, s * 0.305))
            p.add("body", c.box(x0, x1, y - 0.014, y, BACK + 0.04, FZ - 0.02, slot="metal", bev=0.001, seg=1))
        if i == 4:
            continue                                    # one runner stands empty
        p.add("body", c.box(-0.292, 0.292, y, y + 0.008, -0.345, FZ - 0.030, slot="metal", bev=0))
        for z in (-0.345, FZ - 0.040):
            p.add("body", c.box(-0.292, 0.292, y + 0.008, y + 0.030, z, z + 0.010, slot="metal", bev=0.002, seg=1))
        for row, z in enumerate((0.205, 0.040, -0.130)):
            for k in range(3):
                x = -0.180 + 0.180 * k + 0.008 * math.sin(i * 3 + row + k)
                r = 0.066 + 0.005 * math.sin(i + 2 * k + row)
                p.add("clutter", kit.lathe([(0.0, r * 0.86), (r * 0.30, r), (r * 0.62, r * 0.82), (r * 0.86, r * 0.45),
                                            (r * 0.92, 0.0)], (x, y + 0.008, z), "y", 12, slot="paper", bev=0))


def door(p):
    z = FZ
    prof = [(0.0, z), (0.0, z + 0.035), (0.008, z + 0.043), (0.052, z + 0.043), (0.062, z + 0.028), (0.062, z)]
    p.add("body", c.frame_loft(-0.348, 0.348, 0.345, 1.715, prof, slot="metal"))
    p.add("body", c.frame_loft(-0.287, 0.287, 0.406, 1.654, [(0.0, z + 0.020), (0.0, z + 0.032), (0.012, z + 0.032),
                                                           (0.012, z + 0.020)], slot="plastic"))
    for y in (0.55, 1.42):
        p.add("body", kit.cyl(0.012, y, y + 0.10, (-0.348, z + 0.020), "y", 10, slot="plastic", bev=0.002))
    for y in (0.86, 1.28):
        p.add("body", c.box(0.308, 0.328, y, y + 0.028, z + 0.043, z + 0.064, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.011, 0.84, 1.33, (0.318, z + 0.054), "y", 12, slot="plastic", bev=0.004))


def dough_proofer():
    p = c.Prop("dough_proofer", "dough_proofer")
    carcass(p)
    trays(p)
    door(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 1.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"dough_proofer": dough_proofer}
