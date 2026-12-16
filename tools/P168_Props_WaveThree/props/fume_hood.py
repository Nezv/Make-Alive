"""The laboratory fume hood (S107 batch 47), not lootable: `fume_hood`. 1.50 x 2.56 x 0.90 m.

Floor-standing in the school science lab, flat backed to the wall: a base cabinet with two doors under a thick
worktop, and above it the hood itself - enamel side cheeks, a raised sash window in a metal frame across the
upper front, the open working aperture below the sash showing the back baffle, the interior work surface and a
gooseneck tap at its back corner, an airfoil sill along the front, and a duct collar rising from the roof."""
import math

import common as c
from common import kit

W, H, D = 1.50, 2.56, 0.90
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.930                        # the worktop's top face
HOOD_F = 0.400                     # the sash plane, inside the front face
IX = 0.690                         # half the hood's inside width


def base(p):
    # recessed kick, side and back panels, carcass front behind the doors
    p.add("body", c.box(-0.660, 0.660, 0.0, 0.095, BACK + 0.040, FRONT - 0.130, slot="plastic", bev=0.004))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.660, s * HW))
        p.add("body", c.box(x0, x1, 0.095, 0.890, BACK, FRONT - 0.055, slot="enamel", bev=0.004, seg=2))
    p.add("body", c.box(-0.660, 0.660, 0.095, 0.890, BACK, BACK + 0.018, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-0.660, 0.660, 0.095, 0.890, FRONT - 0.075, FRONT - 0.055, slot="fabric", bev=0.001,
                        seg=1))
    # two cupboard doors standing proud of the carcass front, with a drawer strip above them
    for cx in (-0.345, 0.345):
        p.add("body", c.box(cx - 0.320, cx + 0.320, 0.125, 0.760, FRONT - 0.055, FRONT - 0.030, slot="enamel",
                            bev=0.004, seg=2))
        p.add("body", c.box(cx - 0.275, cx + 0.275, 0.180, 0.705, FRONT - 0.031, FRONT - 0.024, slot="fabric",
                            bev=0.001, seg=1))
    p.add("body", c.box(-0.665, 0.665, 0.775, 0.890, FRONT - 0.055, FRONT - 0.032, slot="enamel", bev=0.003,
                        seg=1))
    for cx in (-0.345, 0.345):     # drawer pulls on the strip, door pulls near the meeting edges
        p.add("body", kit.cyl(0.009, FRONT - 0.058, FRONT - 0.034, (cx, 0.832), "z", 10, slot="metal",
                              bev=0.001))
        p.add("body", kit.cyl(0.010, cx - 0.120, cx + 0.120, (0.832, FRONT - 0.048), "x", 10, slot="metal",
                              bev=0.001))
    for s in (-1, 1):
        x = s * 0.060
        p.add("body", kit.cyl(0.010, FRONT - 0.062, FRONT - 0.032, (x, 0.680), "z", 10, slot="metal",
                              bev=0.001))
        p.add("body", kit.cyl(0.012, 0.580, 0.720, (x, FRONT - 0.050), "y", 12, slot="metal", bev=0.001))
    # hinge knuckles down the doors' outer edges, on the carcass front
    for s in (-1, 1):
        for y in (0.240, 0.450, 0.660):
            p.add("body", kit.lathe([(-0.032, 0.011), (0.032, 0.011)], (s * 0.668, y, FRONT - 0.042), "y", 10,
                                    slot="metal", bev=0))


def hood(p):
    # worktop slab overhanging the base, and the airfoil sill bar along its front edge under the aperture
    p.add("body", c.box(-HW, HW, 0.890, TOP, BACK, FRONT, slot="plastic", bev=0.005, seg=2))
    p.add("body", kit.cyl(0.018, -IX, IX, (TOP + 0.006, FRONT - 0.045), "x", 12, slot="metal", bev=0.001))
    # side cheeks from the worktop to the roof, and the roof slab between them
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * HW))
        p.add("body", c.box(x0, x1, TOP, 2.320, BACK, HOOD_F + 0.030, slot="enamel", bev=0.004, seg=2))
        # exterior vent slots low on each cheek's outer face
        for i in range(3):
            y = 1.020 + i * 0.055
            xa, xb = sorted((s * (HW - 0.006), s * (HW + 0.0005)))
            p.add("body", c.box(xa, xb, y, y + 0.020, -0.120, 0.120, slot="plastic", bev=0, seg=1))
    p.add("body", c.box(-IX, IX, 2.230, 2.320, BACK, HOOD_F + 0.030, slot="enamel", bev=0.004, seg=2))
    # the front header above the sash, in three tiles with vent slots and fixing screws
    xs = (-IX, -0.230, 0.230, IX)
    for i in range(3):
        p.add("body", c.box(xs[i], xs[i + 1], 2.080, 2.320, HOOD_F + 0.010, FRONT - 0.020, slot="enamel",
                            bev=0, seg=1))
    for x in (-0.500, 0.0, 0.500):
        p.add("body", c.box(x - 0.110, x + 0.110, 2.165, 2.185, FRONT - 0.021, FRONT - 0.014, slot="plastic",
                            bev=0, seg=1))
        p.add("body", kit.cyl(0.009, FRONT - 0.021, FRONT - 0.013, (x, 2.260), "z", 12, slot="metal",
                              bev=0.001))
    # the back baffle and the interior ceiling, seen through the aperture
    p.add("body", c.box(-IX, IX, TOP, 2.230, BACK + 0.020, BACK + 0.065, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-IX, IX, 2.130, 2.175, BACK + 0.065, 0.100, slot="enamel", bev=0.002, seg=1))
    for s in (-1, 1):              # interior liners just inside the cheeks
        x0, x1 = sorted((s * (IX - 0.014), s * IX))
        p.add("body", c.box(x0, x1, TOP, 2.130, BACK + 0.065, HOOD_F, slot="fabric", bev=0.001, seg=1))
    # the dark interior work surface inset on the slab, and the baffle's slot along its foot
    p.add("body", c.box(-IX + 0.010, IX - 0.010, TOP, TOP + 0.012, BACK + 0.065, HOOD_F - 0.030,
                        slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-IX + 0.010, IX - 0.010, TOP + 0.001, TOP + 0.032, BACK + 0.065, BACK + 0.090,
                        slot="fabric", bev=0, seg=1))


def sash(p):
    # the raised sash: glass tiles in a metal frame, its bottom rail and pull handle at 1.50 m
    y0, y1 = 1.560, 2.050
    xs = (-IX + 0.045, -0.230, 0.230, IX - 0.045)
    ys = (y0, 1.805, y1)
    for i in range(3):
        for j in range(2):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], HOOD_F - 0.006, HOOD_F + 0.004,
                                slot="plastic", bev=0, seg=1))
    # frame: stiles, a mid rail between the glass lights, top rail tucked under the header
    for s in (-1, 1):
        x0, x1 = sorted((s * (IX - 0.045), s * (IX + 0.005)))
        p.add("body", c.box(x0, x1, 1.480, 2.080, HOOD_F - 0.012, HOOD_F + 0.016, slot="metal", bev=0.002,
                            seg=1))
    for ya, yb in ((2.030, 2.080), (1.530, 1.585)):
        p.add("body", c.box(-IX - 0.005, IX + 0.005, ya, yb, HOOD_F - 0.012, HOOD_F + 0.016, slot="metal",
                            bev=0.002, seg=1))
    p.add("body", c.box(-IX + 0.045, IX - 0.045, 1.790, 1.820, HOOD_F - 0.010, HOOD_F + 0.014, slot="metal",
                        bev=0.002, seg=1))
    # the bottom rail, deeper, with its pull handle standing proud below the glass
    p.add("body", c.box(-IX - 0.005, IX + 0.005, 1.430, 1.540, HOOD_F - 0.014, HOOD_F + 0.020, slot="enamel",
                        bev=0.004, seg=1))
    p.add("body", kit.cyl(0.012, -0.300, 0.300, (1.455, HOOD_F + 0.038), "x", 12, slot="metal", bev=0.001))
    for x in (-0.300, 0.300):
        p.add("body", kit.cyl(0.009, HOOD_F + 0.018, HOOD_F + 0.040, (x, 1.455), "z", 10, slot="metal",
                              bev=0.001))
    # sash counterweight cables running down beside the glass to the cheeks, and the airfoil monitor dial
    for s in (-1, 1):
        x = s * (IX - 0.020)
        p.add("body", kit.cyl(0.005, TOP + 0.050, 1.480, (x, HOOD_F + 0.027), "y", 8, slot="plastic",
                              bev=0.001))
    dial_x = IX - 0.120
    p.add("body", c.box(dial_x - 0.055, dial_x + 0.055, 1.650, 1.770, HOOD_F + 0.022, HOOD_F + 0.042,
                        slot="plastic", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.030, HOOD_F + 0.040, HOOD_F + 0.046, (dial_x, 1.715), "z", 16, slot="enamel",
                          bev=0.001))
    p.add("body", kit.cyl(0.006, HOOD_F + 0.045, HOOD_F + 0.049, (dial_x, 1.715), "z", 8, slot="plastic",
                          bev=0))


def fittings(p):
    # a gooseneck tap deck-mounted at the back right of the interior, with two cross handles beside it
    tx, tz = 0.480, BACK + 0.160
    p.add("body", kit.cyl(0.026, TOP + 0.010, TOP + 0.045, (tx, tz), "y", 14, slot="metal", bev=0.002))
    pts = [(tx, TOP + 0.040, tz), (tx, TOP + 0.205, tz), (tx, TOP + 0.255, tz + 0.070),
           (tx, TOP + 0.235, tz + 0.170), (tx, TOP + 0.170, tz + 0.200)]
    p.add("body", c.tube(pts, 0.013, 10, closed=False, slot="metal"))
    p.add("body", kit.lathe([(TOP + 0.150, 0.019), (TOP + 0.172, 0.016)], (tx, 0, tz + 0.200), "y", 14,
                            slot="plastic", bev=0))
    for sx in (-0.110, 0.110):
        x = tx + sx
        p.add("body", kit.cyl(0.013, TOP + 0.010, TOP + 0.055, (x, tz), "y", 12, slot="metal", bev=0.001))
        p.add("body", c.box(x - 0.040, x + 0.040, TOP + 0.052, TOP + 0.064, tz - 0.006, tz + 0.006,
                            slot="metal", bev=0.001, seg=1))
        p.add("body", c.box(x - 0.006, x + 0.006, TOP + 0.018, TOP + 0.098, tz - 0.006, tz + 0.006,
                            slot="metal", bev=0.001, seg=1))
    # small service outlets on the back baffle's foot rail, left of the tap
    for x in (-0.450, -0.300, -0.150):
        p.add("body", kit.cyl(0.016, BACK + 0.088, BACK + 0.118, (x, TOP + 0.070), "z", 12, slot="metal",
                              bev=0.001))
        p.add("body", kit.cyl(0.007, BACK + 0.114, BACK + 0.128, (x, TOP + 0.070), "z", 10, slot="plastic",
                              bev=0.001))
    # the duct collar on the roof, with its flange and a band clamp ring
    dz = -0.180
    p.add("body", kit.lathe([(2.300, 0.230), (2.320, 0.230), (2.335, 0.190)], (0.0, 0, dz), "y", 20,
                            slot="enamel", bev=0))
    p.add("body", kit.cyl(0.175, 2.330, H - 0.035, (0.0, dz), "y", 20, slot="metal", bev=0.002))
    p.add("body", kit.lathe([(H - 0.085, 0.182), (H - 0.065, 0.189), (H - 0.045, 0.182)], (0.0, 0, dz), "y",
                            20, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.175, H - 0.040, H, (0.0, dz), "y", 20, slot="metal", bev=0.002))


def fume_hood():
    p = c.Prop("fume_hood", "fume_hood")
    base(p)
    hood(p)
    sash(p)
    fittings(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.20, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"fume_hood": fume_hood}
