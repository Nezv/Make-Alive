"""The hand truck (S107), not lootable: `hand_truck`. 0.48 x 1.20 x 0.44 m.

A sack truck standing on its wheels: two tube rails with cross bars and a loop handle with grips on top, the axle
between them, a tyre and hub each side, and the toe plate reaching forward from the foot of the frame."""
import math

import common as c
from common import kit

W, H, D = 0.48, 1.20, 0.44
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FRAME_Z = -0.100
WHEEL_Y, WHEEL_R = 0.110, 0.110


def frame(p):
    for s in (-1, 1):
        p.add("body", kit.cyl(0.016, 0.120, 1.085, (s * 0.160, FRAME_Z), "y", 12, slot="metal", bev=0.001))
        # the triangular gussets that carry the toe plate
        prof = [(FRAME_Z, 0.045), (0.150, 0.045), (FRAME_Z, 0.210)]
        x0, x1 = sorted((s * 0.138, s * 0.160))
        p.add("body", kit.prism(prof, x0, x1, slot="metal", bev=0.002, seg=1))
    for y in (0.330, 0.620, 0.910):
        p.add("body", kit.cyl(0.012, -0.160, 0.160, (y, FRAME_Z), "x", 10, slot="metal", bev=0.001))
    # the loop handle across the top, gripped in the middle
    p.add("body", c.tube([(-0.160, 1.075, FRAME_Z), (-0.160, 1.165, FRAME_Z), (0.160, 1.165, FRAME_Z),
                          (0.160, 1.075, FRAME_Z)], 0.015, 10, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.019, -0.085, 0.085, (1.165, FRAME_Z), "x", 12, slot="plastic", bev=0.003))
    # the toe plate and its turned-down lip
    p.add("body", c.box(-0.170, 0.170, 0.020, 0.045, FRAME_Z - 0.005, 0.195, slot="metal", bev=0.004))
    p.add("body", c.box(-0.170, 0.170, 0.030, 0.072, 0.195, 0.208, slot="metal", bev=0.004))
    for x in (-0.110, 0.0, 0.110):
        p.add("body", c.box(x - 0.012, x + 0.012, 0.043, 0.047, -0.060, 0.180, slot="plastic", bev=0.001, seg=1))


def wheels(p):
    p.add("body", kit.cyl(0.014, -0.170, 0.170, (WHEEL_Y, FRAME_Z), "x", 10, slot="metal", bev=0))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.165, s * 0.240))
        p.add("body", kit.cyl(WHEEL_R, x0, x1, (WHEEL_Y, FRAME_Z), "x", 24, slot="plastic", bev=0.004))
        xo0, xo1 = sorted((s * 0.228, s * 0.240))
        p.add("body", kit.cyl(0.058, xo0, xo1, (WHEEL_Y, FRAME_Z), "x", 18, slot="metal", bev=0.002))
        p.add("body", kit.cyl(0.024, xo0 - (0.008 if s > 0 else -0.008), xo1, (WHEEL_Y, FRAME_Z), "x", 12,
                              slot="metal", bev=0.001))
        for i in range(5):
            a = math.radians(72 * i + 15)
            dy, dz = 0.040 * math.sin(a), 0.040 * math.cos(a)
            p.add("body", kit.cyl(0.009, xo0, xo1, (WHEEL_Y + dy, FRAME_Z + dz), "x", 8, slot="plastic", bev=0))


def hand_truck():
    p = c.Prop("hand_truck", "hand_truck")
    frame(p)
    wheels(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.55, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"hand_truck": hand_truck}
