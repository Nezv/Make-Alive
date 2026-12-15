"""The pedestal grinder (S107 batch 42), not lootable: `grinder`. 0.74 x 1.28 x 0.46 m.

Free standing in the military workshop: a wide cast base and a tapered pedestal column with a front access
panel, a finned motor housing across the top, and at each end a guard plate and arc hood over an exposed
grinding wheel, with a tool rest, spark guard and eye shield at the front of each wheel and a switch box on
the column. The two wheels on their rests are the whole silhouette."""
import math

import common as c
from common import kit

W, H, D = 0.74, 1.28, 0.46
HW, BACK, FRONT = W / 2, -D / 2, D / 2
WY = 1.000                        # the wheel and motor axle height
WR = 0.135                        # the grinding wheel radius


def base(p):
    # the wide flat base with bolt bosses, and rubber pads under its corners
    p.add("body", c.box(-0.300, 0.300, 0.025, 0.075, -0.210, 0.210, slot="metal", bev=0.006, seg=2))
    p.add("body", c.box(-0.270, 0.270, 0.075, 0.105, -0.180, 0.180, slot="plastic", bev=0.004, seg=1))
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", c.box(sx * 0.260 - 0.030, sx * 0.260 + 0.030, 0.0, 0.028, sz * 0.175 - 0.030,
                                sz * 0.175 + 0.030, slot="plastic", bev=0.004, seg=1))
            p.add("body", kit.cyl(0.014, 0.075, 0.095, (sx * 0.260, sz * 0.175), "y", 6, slot="plastic", bev=0.001))
    # the tapered column in two stages, with a front access panel and side vents
    p.add("body", c.box(-0.135, 0.135, 0.105, 0.560, -0.110, 0.110, slot="metal", bev=0.005))
    p.add("body", c.box(-0.165, 0.165, 0.560, 0.860, -0.130, 0.130, slot="metal", bev=0.005))
    for ya, yb in ((0.170, 0.300), (0.300, 0.420), (0.420, 0.520)):
        p.add("body", c.box(-0.100, 0.100, ya, yb, 0.110, 0.120, slot="metal", bev=0.001, seg=1))
    for sx in (-1, 1):
        for dz in (-0.060, -0.020, 0.020, 0.060):
            x0, x1 = sorted((sx * 0.160, sx * 0.172))
            p.add("body", c.box(x0, x1, 0.680, 0.770, dz - 0.008, dz + 0.008, slot="fabric", bev=0.0005, seg=1))
    # the switch box on the column front, under the motor, with its lever
    p.add("body", c.box(-0.070, 0.070, 0.800, 0.905, 0.130, 0.175, slot="plastic", bev=0.004, seg=1))
    lever = c.box(-0.012, 0.012, 0.815, 0.895, 0.175, 0.210, slot="enamel", bev=0.003, seg=1)
    p.add("body", lever.rot("X", 0.35, (0.0, 0.855, 0.190)))
    p.add("body", kit.cyl(0.016, 0.175, 0.195, (0.0, 0.855), "z", 12, slot="metal", bev=0.001))


def motor(p):
    # the finned motor housing across the top of the column, its axle along x
    p.add("body", kit.cyl(0.145, -0.200, 0.200, (WY, 0.0), "x", 24, slot="metal", bev=0.002))
    for x in (-0.130, -0.065, 0.0, 0.065, 0.130):
        p.add("body", kit.cyl(0.156, x - 0.009, x + 0.009, (WY, 0.0), "x", 24, slot="plastic", bev=0.001))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.200, s * 0.240))
        p.add("body", kit.cyl(0.100, x0, x1, (WY, 0.0), "x", 20, slot="plastic", bev=0.003))
    p.add("body", c.box(-0.120, 0.120, WY + 0.125, WY + 0.165, -0.060, 0.060, slot="plastic", bev=0.003, seg=1))
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.010, WY + 0.140, WY + 0.175, (sx * 0.090, 0.0), "y", 8, slot="metal", bev=0.001))


def wheel(p, s):
    # one end: inboard guard plate, the stone, its outer flange, and the hood arc over the top and back
    xc = s * 0.285
    plate0, plate1 = sorted((s * 0.235, s * 0.253))
    p.add("body", kit.cyl(0.162, plate0, plate1, (WY, 0.0), "x", 28, slot="metal", bev=0.002))
    w0, w1 = sorted((xc - s * 0.016, xc + s * 0.016))
    p.add("body", kit.cyl(WR, w0, w1, (WY, 0.0), "x", 28, slot="fabric", bev=0.001))
    f0, f1 = sorted((xc + s * 0.016, xc + s * 0.030))
    p.add("body", kit.cyl(0.088, f0, f1, (WY, 0.0), "x", 20, slot="metal", bev=0.001))
    arc = [(xc, WY + 0.158 * math.sin(math.radians(a)), 0.158 * math.cos(math.radians(a)))
           for a in range(-25, 216, 20)]
    p.add("body", c.tube(arc, 0.021, 10, closed=False, slot="metal"))
    # the tool rest in front of the wheel's front face, on its arm, with the eye shield above it
    p.add("body", c.box(xc - 0.050, xc + 0.050, WY - 0.105, WY - 0.088, 0.120, 0.225, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(xc - 0.018, xc + 0.018, WY - 0.180, WY - 0.100, 0.150, 0.185, slot="plastic", bev=0.002,
                        seg=1))
    shield = c.box(xc - 0.055, xc + 0.055, WY - 0.010, WY + 0.100, 0.150, 0.158, slot="enamel", bev=0.001, seg=1)
    p.add("body", shield.rot("X", -0.28, (xc, WY + 0.045, 0.155)))
    p.add("body", c.box(xc - 0.012, xc + 0.012, WY + 0.075, WY + 0.150, 0.055, 0.095, slot="metal", bev=0.001,
                        seg=1))
    # the spark guard tongue at the top front of the rim
    guard = c.box(xc - 0.045, xc + 0.045, WY + 0.095, WY + 0.135, 0.095, 0.140, slot="plastic", bev=0.001, seg=1)
    p.add("body", guard.rot("X", -0.45, (xc, WY + 0.115, 0.118)))


def grinder():
    p = c.Prop("grinder", "grinder")
    base(p)
    motor(p)
    for s in (-1, 1):
        wheel(p, s)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, WY, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"grinder": grinder}
