"""The frozen drink machine (S107 batch 60), not lootable: `slushie_machine`. 0.78 x 0.80 x 0.50 m.

A countertop slush dispenser: a dark base with a slatted drip tray and a front panel, three tall clear bowls under domed
lids (frosted fill inside as pale grey slush), each with a dispensing nozzle and a lever handle on the front, a lit header
board above, and steel side cheeks."""
import math

import common as c
from common import kit

W, H, D = 0.78, 0.80, 0.50
HW, BACK, FRONT = W / 2, -D / 2, D / 2
XS = (-0.250, 0.0, 0.250)
BZ = -0.02


def bowl(p, x, k):
    r = 0.105
    p.add("body", kit.cyl(r, 0.350, 0.650, (x, BZ), "y", 22, slot="fabric", bev=0.0006))
    p.add("body", kit.cyl(r - 0.006, 0.352, 0.600 + 0.012 * (k % 2), (x, BZ), "y", 22, slot="paper", bev=0.0006))
    p.add("body", kit.lathe([(0.640, 0.112), (0.658, 0.112), (0.690, 0.095), (0.715, 0.045), (0.722, 0.0)], (x, 0.0, BZ), "y", 22,
                            slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.020, 0.715, 0.735, (x, BZ), "y", 12, slot="metal", bev=0.0008))
    # the nozzle and its lever
    p.add("body", c.box(x - 0.030, x + 0.030, 0.255, 0.335, BZ + 0.100, BZ + 0.170, slot="metal", bev=0.004, seg=2))
    p.add("body", kit.cyl(0.013, 0.205, 0.260, (x, BZ + 0.150), "y", 10, slot="plastic", bev=0.001))
    p.add("body", c.box(x - 0.010, x + 0.010, 0.330, 0.420, BZ + 0.120, BZ + 0.135, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(x - 0.020, x + 0.020, 0.410, 0.425, BZ + 0.110, BZ + 0.215, slot="plastic", bev=0.004, seg=1))
    # the bowl's collar
    p.add("body", kit.lathe([(0.330, 0.118), (0.350, 0.118), (0.360, 0.108)], (x, 0.0, BZ), "y", 22, slot="metal", bev=0.001))


def slushie_machine():
    p = c.Prop("slushie_machine", "slushie_machine")
    p.add("body", c.box(-HW, HW, 0.0, 0.050, BACK + 0.02, FRONT - 0.05, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(-HW + 0.01, HW - 0.01, 0.050, 0.330, BACK, FRONT - 0.07, slot="metal", bev=0.006, seg=2))
    # the front panel and the drip tray
    p.add("body", c.box(-HW + 0.03, HW - 0.03, 0.080, 0.230, FRONT - 0.070, FRONT - 0.060, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-HW + 0.025, HW - 0.025, 0.190, 0.215, FRONT - 0.070, FRONT, slot="metal", bev=0.003, seg=1))
    for i in range(14):
        x = -0.345 + 0.0495 * i
        p.add("body", c.box(x, x + 0.030, 0.215, 0.220, FRONT - 0.070, FRONT - 0.010, slot="plastic", bev=0, seg=1))
    # back column and header
    p.add("body", c.box(-HW + 0.01, HW - 0.01, 0.330, 0.800 - 0.080, BACK, BACK + 0.060, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-HW, HW, 0.725, 0.800, BACK, 0.020, slot="enamel", bev=0.008, seg=2))
    p.add("body", c.box(-HW + 0.040, HW - 0.040, 0.738, 0.787, 0.020, 0.0235, slot="plastic", bev=0.002, seg=1))
    for k, x in enumerate(XS):
        bowl(p, x, k)
        p.add("body", c.box(x - 0.040, x + 0.040, 0.750, 0.775, 0.0235, 0.0265, slot="paper", bev=0, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.01), s * (HW - 0.004)))
        p.add("body", c.box(x0, x1, 0.050, 0.330, BACK + 0.02, FRONT - 0.07, slot="metal", bev=0.001, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.40, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"slushie_machine": slushie_machine}
