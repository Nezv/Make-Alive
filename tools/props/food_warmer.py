"""The countertop food warmer (S107 batch 47), not lootable: `food_warmer`. 0.74 x 0.80 x 0.56 m (lid raised).

A stainless bain-marie on the burger kitchen's back counter and the school canteen's serving hatch: a tiled
front with a control strip and two knobs, two wells in the top deck - the left one lidded, the right open with
its lid raised on its back hinges and an empty pan inside - side handles and four feet. The raised lid is what
sets it, with the wells, apart from a plain steel box."""
import math

import common as c
from common import kit

W, H, D = 0.74, 0.80, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BH = 0.330                       # the carcass half-width; the side handles stand out to HW
BODY_F = 0.250                     # the body's front face (the knobs stand proud of it, to FRONT)
TOP = 0.385                        # the top face of the deck rim
WELLS = ((-0.165, -0.300, -0.030), (0.165, 0.030, 0.300))   # (centre x, x0, x1)
WZ0, WZ1 = -0.185, 0.185


def body(p):
    # feet and the carcass: side and back panels full height, the front in matching tiles over a dark core
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.275, sz * 0.185
            p.add("body", c.box(x - 0.026, x + 0.026, 0.0, 0.032, z - 0.026, z + 0.026, slot="plastic",
                                bev=0.005, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (BH - 0.022), s * BH))
        p.add("body", c.box(x0, x1, 0.030, 0.360, BACK, BODY_F, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-BH, BH, 0.030, 0.360, BACK, BACK + 0.020, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-BH + 0.022, BH - 0.022, 0.030, 0.360, BACK + 0.020, BODY_F - 0.010, slot="plastic",
                        bev=0, seg=1))
    xs = (-BH + 0.015, -0.110, 0.110, BH - 0.015)
    ys = (0.175, 0.270, 0.352)
    for i in range(3):
        for j in range(2):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], BODY_F - 0.012, BODY_F, slot="metal",
                                bev=0, seg=1))
    # the bottom rail of the front, plain, and the control strip standing proud of it
    p.add("body", c.box(-BH + 0.015, BH - 0.015, 0.030, 0.175, BODY_F - 0.012, BODY_F, slot="metal",
                        bev=0.003, seg=1))
    p.add("body", c.box(-0.260, 0.260, 0.082, 0.162, BODY_F - 0.002, BODY_F + 0.007, slot="plastic",
                        bev=0.003, seg=1))
    for sx in (-1, 1):
        x = sx * 0.150
        p.add("body", kit.cyl(0.021, BODY_F + 0.004, BODY_F + 0.020, (x, 0.122), "z", 16, slot="fabric",
                              bev=0.001))
        p.add("body", kit.cyl(0.006, BODY_F + 0.018, BODY_F + 0.024, (x, 0.139), "z", 10, slot="enamel",
                              bev=0))
        p.add("body", kit.cyl(0.0075, BODY_F + 0.006, BODY_F + 0.009, (x, 0.152), "z", 12, slot="enamel",
                              bev=0.001))
    # a blank maker's plate on the front's right tile, and vent slots low at the left
    p.add("body", c.box(0.150, 0.260, 0.290, 0.322, BODY_F - 0.001, BODY_F + 0.004, slot="enamel", bev=0.001,
                        seg=1))
    for i in range(4):
        p.add("body", c.box(-0.275, -0.155, 0.085 + i * 0.022, 0.094 + i * 0.022, BODY_F - 0.001,
                            BODY_F + 0.002, slot="plastic", bev=0, seg=1))
    # side handles: a horizontal grip on two short arms out of each end panel
    for s in (-1, 1):
        xa, xb = sorted((s * (BH - 0.004), s * (BH + 0.030)))
        for z in (-0.120, 0.120):
            p.add("body", c.box(xa, xb, 0.205, 0.219, z - 0.010, z + 0.010, slot="metal", bev=0.002, seg=1))
        x0, x1 = sorted((s * (BH + 0.022), s * (BH + 0.036)))
        p.add("body", c.box(x0, x1, 0.205, 0.219, -0.132, 0.132, slot="metal", bev=0.002, seg=1))


def wells(p):
    # the deck: four slabs round the two wells, its top face at TOP
    y0 = TOP - 0.028
    p.add("body", c.box(-BH, BH, y0, TOP, WZ1 + 0.010, BODY_F, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-BH, BH, y0, TOP, BACK, WZ0 - 0.010, slot="metal", bev=0.004, seg=1))
    for a, b in ((-BH, -0.305), (-0.025, 0.025), (0.305, BH)):
        p.add("body", c.box(a, b, y0, TOP, WZ0 - 0.010, WZ1 + 0.010, slot="metal", bev=0.004, seg=1))
    for cx, x0, x1 in WELLS:
        # the well: inner walls and floor of the pan
        p.add("body", c.box(x0 + 0.012, x1 - 0.012, 0.240, 0.252, WZ0 + 0.012, WZ1 - 0.012, slot="metal",
                            bev=0.001, seg=1))
        for a, b, za, zb in ((x0 + 0.012, x0 + 0.024, WZ0 + 0.012, WZ1 - 0.012),
                             (x1 - 0.024, x1 - 0.012, WZ0 + 0.012, WZ1 - 0.012),
                             (x0 + 0.012, x1 - 0.012, WZ0 + 0.012, WZ0 + 0.024),
                             (x0 + 0.012, x1 - 0.012, WZ1 - 0.024, WZ1 - 0.012)):
            p.add("body", c.box(a, b, 0.240, TOP, za, zb, slot="metal", bev=0.001, seg=1))
        # the dark water line inside the pan, a frame of strips 30 mm below the rim, one per wall
        for a, b, za, zb in ((x0 + 0.020, x0 + 0.027, WZ0 + 0.020, WZ1 - 0.020),
                             (x1 - 0.027, x1 - 0.020, WZ0 + 0.020, WZ1 - 0.020),
                             (x0 + 0.012, x1 - 0.012, WZ0 + 0.020, WZ0 + 0.027),
                             (x0 + 0.012, x1 - 0.012, WZ1 - 0.027, WZ1 - 0.020)):
            p.add("body", c.box(a, b, TOP - 0.045, TOP - 0.032, za, zb, slot="plastic", bev=0, seg=1))
    # hinge barrels along the deck's back edge over each well
    for cx, x0, x1 in WELLS:
        p.add("body", kit.cyl(0.011, cx - 0.070, cx + 0.070, (TOP + 0.004, WZ0 - 0.006), "x", 12,
                              slot="metal", bev=0.001))


def lids(p):
    # the left well's lid, shut: a thin panel on the rim with a raised handle along its front edge
    cx, x0, x1 = WELLS[0]
    p.add("body", c.box(x0 - 0.006, x1 + 0.006, TOP + 0.002, TOP + 0.020, WZ0 - 0.006, WZ1 + 0.006,
                        slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(cx - 0.085, cx + 0.085, TOP + 0.020, TOP + 0.045, WZ1 - 0.055, WZ1 - 0.030,
                        slot="plastic", bev=0.004, seg=1))
    # the right well's lid, raised 80 degrees on its back hinges, handle along its free edge at the top
    cx, x0, x1 = WELLS[1]
    hinge = (cx, TOP + 0.010, WZ0 - 0.008)
    lid = c.box(cx - 0.138, cx + 0.138, hinge[1], hinge[1] + 0.018, hinge[2], hinge[2] + 0.392,
                slot="metal", bev=0.004, seg=1)
    p.add("body", lid.rot("X", -math.radians(80), hinge))
    grip = c.box(cx - 0.085, cx + 0.085, hinge[1] + 0.018, hinge[1] + 0.043, hinge[2] + 0.330,
                 hinge[2] + 0.355, slot="plastic", bev=0.004, seg=1)
    p.add("body", grip.rot("X", -math.radians(80), hinge))
    # the lid's folded front lip, hanging down its free edge
    lip = c.box(cx - 0.138, cx + 0.138, hinge[1] - 0.030, hinge[1] + 0.002, hinge[2] + 0.360,
                hinge[2] + 0.392, slot="metal", bev=0.002, seg=1)
    p.add("body", lip.rot("X", -math.radians(80), hinge))


def food_warmer():
    p = c.Prop("food_warmer", "food_warmer")
    body(p)
    wells(p)
    lids(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.165, 0.30, FRONT)
    p.col = [(-HW, HW, 0.0, TOP, BACK, FRONT), (0.020, 0.310, TOP, H, -0.210, 0.060)]
    return p


BUILDERS = {"food_warmer": food_warmer}
