"""The bedside vital signs monitor (S107 batch 39), not lootable: `vital_signs_monitor`. 0.48 x 0.39 x 0.21 m.

Its origin is at its own bottom: it stands on the bedside cabinet or desk. A
compact monitor with a carry handle on top, its dark screen showing a bright
ECG trace on the left and three stacked measurement blocks on the right (no
text), knobs and a power lamp in the strip below the screen."""
import math

import common as c
from common import kit

W, H, D = 0.48, 0.39, 0.21
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.072


def segment(xa, ya, xb, yb, z, t=0.007, slot="enamel"):
    """A short screen-trace bar between two points, in the screen's plane."""
    mx, my = (xa + xb) / 2, (ya + yb) / 2
    length = math.hypot(xb - xa, yb - ya)
    bar = c.box(mx - length / 2, mx + length / 2, my - t / 2, my + t / 2, z, z + 0.0025, slot=slot, bev=0, seg=1)
    return bar.rot("Z", math.atan2(yb - ya, xb - xa), (mx, my, z))


def case(p):
    # feet and a tilt bail at the back of the base
    p.add("body", c.box(-0.200, 0.200, 0.0, 0.030, -0.085, 0.055, slot="plastic", bev=0.004))
    for sx in (-1, 1):
        p.add("body", c.box(sx * 0.190 - 0.018, sx * 0.190 + 0.018, 0.0, 0.020, 0.045, 0.082, slot="plastic",
                            bev=0.003))
    p.add("body", c.box(-0.230, 0.230, 0.026, 0.325, -0.092, FACE, slot="plastic", bev=0.010, seg=2))
    # the carry handle on top: two posts and a grip along x
    for sx in (-1, 1):
        p.add("body", c.box(sx * 0.150 - 0.016, sx * 0.150 + 0.016, 0.325, 0.365, -0.036, -0.004,
                            slot="plastic", bev=0.004))
    p.add("body", kit.cyl(0.013, -0.150, 0.150, (0.372, -0.020), "x", 12, slot="plastic", bev=0.001))
    # vents low on the front strip and a module slot on the right cheek
    for i in range(4):
        x = -0.180 + i * 0.045
        p.add("body", c.box(x, x + 0.026, 0.038, 0.050, FACE - 0.001, FACE + 0.003, slot="fabric", bev=0, seg=1))
    p.add("body", c.box(0.224, 0.234, 0.100, 0.240, -0.040, 0.040, slot="fabric", bev=0.002, seg=1))


def screen(p):
    p.add("body", c.box(-0.205, 0.205, 0.082, 0.300, FACE, FACE + 0.008, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.192, 0.192, 0.094, 0.288, FACE + 0.007, FACE + 0.011, slot="plastic", bev=0.001, seg=1))
    z = FACE + 0.011
    # the ECG trace across the left two thirds
    pts = [(-0.178, 0.205), (-0.120, 0.205), (-0.102, 0.205), (-0.088, 0.250), (-0.072, 0.158),
           (-0.056, 0.220), (-0.044, 0.205), (0.010, 0.205), (0.024, 0.205), (0.038, 0.244),
           (0.052, 0.162), (0.066, 0.216), (0.080, 0.205)]
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        p.add("body", segment(xa, ya, xb, yb, z, 0.006))
    # a second, flatter trace under it
    pts2 = [(-0.178, 0.128), (-0.060, 0.128), (-0.045, 0.152), (-0.028, 0.112), (-0.010, 0.128),
            (0.080, 0.128)]
    for (xa, ya), (xb, yb) in zip(pts2, pts2[1:]):
        p.add("body", segment(xa, ya, xb, yb, z, 0.005, slot="paper"))
    # three measurement blocks down the right side, each with a dark value dash
    for i, y in enumerate((0.232, 0.164, 0.096)):
        p.add("body", c.box(0.098, 0.182, y, y + 0.056, z, z + 0.003, slot="enamel" if i else "paper", bev=0.001,
                            seg=1))
        p.add("body", c.box(0.112, 0.150, y + 0.020, y + 0.032, z + 0.003, z + 0.005, slot="plastic", bev=0, seg=1))
        p.add("body", c.box(0.112, 0.132, y + 0.040, y + 0.046, z + 0.003, z + 0.005, slot="fabric", bev=0, seg=1))


def controls_and_back(p):
    for x in (-0.150, -0.020, 0.110):
        p.add("body", kit.cyl(0.015, FACE, FACE + 0.018, (x, 0.055), "z", 14, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.006, FACE, FACE + 0.006, (0.185, 0.055), "z", 10, slot="enamel", bev=0))
    # the back: a bayonet mount plate, vents and a cable socket
    p.add("body", c.box(-0.190, 0.190, 0.060, 0.300, -0.100, -0.092, slot="enamel", bev=0.003, seg=1))
    for i in range(4):
        y = 0.090 + i * 0.035
        p.add("body", c.box(-0.130, 0.130, y, y + 0.012, -0.102, -0.100, slot="fabric", bev=0, seg=1))
    p.add("body", kit.cyl(0.032, -0.102, -0.098, (0.0, 0.255), "z", 16, slot="metal", bev=0.001))
    p.add("body", c.box(-0.160, -0.090, 0.045, 0.070, -0.102, -0.100, slot="plastic", bev=0, seg=1))


def vital_signs_monitor():
    p = c.Prop("vital_signs_monitor", "vital_signs_monitor")
    case(p)
    screen(p)
    controls_and_back(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.19, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"vital_signs_monitor": vital_signs_monitor}
