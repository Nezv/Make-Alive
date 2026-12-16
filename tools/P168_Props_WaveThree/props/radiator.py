"""The radiator (S107 batch 43), not lootable: `radiator`. 1.70 x 0.72 x 0.22 m.

Against the wall under a window in the military corridor, residential rooms and the school: a cast-iron
column radiator standing on two cast feet, thirteen vertical columns between a top and a bottom collector,
end caps, a bleed screw at the top end, an inlet pipe dropping at one end with a valve wheel, and the
outlet at the other, both turning back to the wall. The repeated columns are the silhouette."""
import math

import common as c
from common import kit

W, H, D = 1.70, 0.72, 0.22
HW, BACK, FRONT = W / 2, -D / 2, D / 2
COLS = 13
PITCH = 1.440 / (COLS - 1)


def feet(p):
    for sx in (-1, 1):
        x = sx * 0.680
        p.add("body", c.box(x - 0.070, x + 0.070, 0.0, 0.050, -0.085, 0.085, slot="metal", bev=0.004, seg=1))
        p.add("body", c.box(x - 0.055, x + 0.055, 0.050, 0.150, -0.050, 0.050, slot="metal", bev=0.004, seg=1))
        # the end columns run down into the feet
        p.add("body", c.box(x - 0.036, x + 0.036, 0.120, 0.220, -0.042, 0.042, slot="metal", bev=0.006, seg=2))


def columns(p):
    # top and bottom collectors: horizontal tubes the columns plug into
    for y in (0.615, 0.185):
        p.add("body", kit.cyl(0.048, -0.760, 0.760, (y, 0.0), "x", 18, slot="metal", bev=0.001))
    for i in range(COLS):
        x = -0.720 + i * PITCH
        # each column a rounded vertical section, its bulge facing the room
        p.add("body", c.box(x - 0.034, x + 0.034, 0.190, 0.610, -0.040, 0.048, slot="metal", bev=0.010, seg=2))
        p.add("body", kit.cyl(0.026, 0.190, 0.610, (x, 0.028), "y", 12, slot="metal", bev=0.001))
    # end caps with a ring groove
    for sx in (-1, 1):
        for y in (0.615, 0.185):
            p.add("body", kit.cyl(0.052, sx * 0.760, sx * 0.800, (y, 0.0), "x", 18, slot="metal", bev=0.001))
            p.add("body", kit.cyl(0.054, sx * 0.772, sx * 0.784, (y, 0.0), "x", 18, slot="plastic", bev=0.0008))
    # the bleed screw on the top of the right-hand end section
    p.add("body", kit.cyl(0.011, 0.640, 0.680, (0.720, 0.0), "y", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.018, 0.672, 0.690, (0.720, 0.0), "y", 6, slot="metal", bev=0.001))


def pipework(p):
    # inlet at the left end: down from the bottom collector, then back to the wall
    p.add("body", kit.cyl(0.017, 0.020, 0.190, (-0.720, -0.010), "y", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.017, BACK, -0.010, (-0.720, 0.030), "z", 12, slot="metal", bev=0.001))
    p.add("body", c.box(-0.745, -0.695, 0.150, 0.200, -0.035, 0.015, slot="metal", bev=0.003, seg=1))
    # the valve wheel on the inlet, facing the room
    wheel = c.tube([(-0.720 + 0.040 * math.cos(2 * math.pi * i / 12),
                     0.175 + 0.040 * math.sin(2 * math.pi * i / 12), 0.058)
                    for i in range(12)], 0.007, 8, closed=True, slot="plastic")
    p.add("body", wheel)
    for a in (0.0, 1.047, 2.094):
        spoke = c.box(-0.758, -0.682, 0.171, 0.179, 0.053, 0.063, slot="plastic", bev=0)
        p.add("body", spoke.rot("Z", a, (-0.720, 0.175, 0.058)))
    p.add("body", kit.cyl(0.010, 0.010, 0.060, (-0.720, 0.175), "z", 10, slot="metal", bev=0.001))
    # outlet at the right end, with a thermostatic head pointing into the room
    p.add("body", kit.cyl(0.017, 0.020, 0.190, (0.720, -0.010), "y", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.017, BACK, -0.010, (0.720, 0.030), "z", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.028, 0.010, 0.075, (0.720, 0.185), "z", 14, slot="enamel", bev=0.002))
    p.add("body", kit.lathe([(0.072, 0.030), (0.095, 0.026), (0.105, 0.014)], (0.720, 0.185, 0), "z", 14,
                            slot="enamel", bev=0))
    # wall brackets from the collectors' backs to the wall plane
    for x in (-0.480, 0.480):
        p.add("body", c.box(x - 0.025, x + 0.025, 0.330, 0.390, BACK, -0.045, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(x - 0.045, x + 0.045, 0.300, 0.420, BACK, BACK + 0.016, slot="metal", bev=0.002, seg=1))


def radiator():
    p = c.Prop("radiator", "radiator")
    feet(p)
    columns(p)
    pipework(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.45, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"radiator": radiator}
