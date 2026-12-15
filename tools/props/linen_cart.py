"""The linen cart (S107 batch 36), not lootable: `linen_cart`. 1.05 x 1.06 x 0.65 m.

Free standing in the linen room: an open slatted trolley on castors, corner posts with three rails down each
long side and a hinged gate at the front, a shelf low down and folded linen stacked on the shelf and heaped
in the top basket, with a push handle across the right-hand end."""
import math

import common as c
from common import kit

W, H, D = 1.05, 1.06, 0.65
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SHELF_Y = 0.300


def castor(p, x, z, swing):
    r, trail = 0.060, 0.019
    wz = z - trail
    parts = [kit.cyl(r, x - 0.019, x + 0.019, (r, wz), "x", 16, slot="plastic", bev=0.002),
             kit.cyl(0.010, x - 0.031, x + 0.031, (r, wz), "x", 10, slot="metal", bev=0),
             c.box(x - 0.030, x + 0.030, 0.072, 0.125, wz - 0.015, wz - 0.011, slot="metal", bev=0.001, seg=1),
             c.box(x - 0.030, x + 0.030, 0.072, 0.125, wz + 0.011, wz + 0.015, slot="metal", bev=0.001, seg=1)]
    for q in parts:
        q.rot("Y", swing, (x, 0.0, z))
        p.add("body", q)
    p.add("body", kit.cyl(0.017, 0.122, 0.148, (x, z), "y", 12, slot="metal", bev=0.001))


def frame(p):
    # corner posts from the castor plates to the top rim, with collars at shelf height
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.470, sz * 0.270
            p.add("body", kit.cyl(0.018, 0.140, 0.985, (x, z), "y", 12, slot="metal", bev=0.001))
            p.add("body", kit.cyl(0.024, SHELF_Y - 0.030, SHELF_Y + 0.050, (x, z), "y", 12, slot="plastic", bev=0.001))
    # the low shelf: a plate on rails between the posts, just above the castors
    p.add("body", c.box(-0.470, 0.470, SHELF_Y - 0.035, SHELF_Y - 0.018, -0.270, 0.270, slot="metal", bev=0.003, seg=1))
    for z in (-0.245, 0.245):
        p.add("body", kit.cyl(0.012, -0.470, 0.470, (SHELF_Y - 0.045, z), "x", 10, slot="metal", bev=0.001))
    # rails down the back and the two ends, and the gate across the front: three horizontal bars each
    for y in (0.500, 0.740, 0.965):
        p.add("body", kit.cyl(0.013, -0.470, 0.470, (y, -0.270), "x", 12, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.013, -0.470, 0.470, (y, 0.270), "x", 12, slot="metal", bev=0.001))
        for x in (-0.470, 0.470):
            p.add("body", kit.cyl(0.013, -0.270, 0.270, (x, y), "z", 12, slot="metal", bev=0.001))
    # verticals between the rails on the back and the ends, so the basket reads as a cage
    for x in (-0.300, -0.150, 0.0, 0.150, 0.300):
        p.add("body", kit.cyl(0.009, 0.500, 0.965, (x, -0.270), "y", 8, slot="metal", bev=0))
    for x in (-0.470, 0.470):
        for z in (-0.135, 0.0, 0.135):
            p.add("body", kit.cyl(0.009, 0.500, 0.965, (x, z), "y", 8, slot="metal", bev=0))
    # the gate's hinges on the left front post and its latch handle on the right
    for y in (0.560, 0.880):
        p.add("body", kit.lathe([(-0.040, 0.014), (0.040, 0.014)], (-0.470, y, 0.270), "y", 10, slot="metal", bev=0))
    p.add("body", kit.cyl(0.011, 0.800, 0.940, (0.420, 0.288), "y", 10, slot="plastic", bev=0.001))
    # push handle across the right end, above the rim, on two arms out of the end posts
    for z in (-0.270, 0.270):
        p.add("body", kit.cyl(0.013, 0.470, 0.500, (1.000, z), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.015, -0.270, 0.270, (0.500, 1.000), "z", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.018, -0.100, 0.100, (0.500, 1.000), "z", 12, slot="fabric", bev=0.001))
    # a lower push bar across the left end for pulling
    for z in (-0.270, 0.270):
        p.add("body", kit.cyl(0.012, -0.505, -0.470, (0.720, z), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.014, -0.270, 0.270, (-0.505, 0.720), "z", 12, slot="metal", bev=0.001))


def stack(p, cx, cz, base_y, layers, slot="enamel"):
    # a stack of folded sheets: rounded slabs, each turned a little from the one below
    y = base_y
    for i in range(layers):
        turn = (-0.08, 0.06, -0.03, 0.09, -0.05)[i % 5]
        slab = c.box(-0.170, 0.170, 0.0, 0.045, -0.125, 0.125, slot=slot if i % 2 else "paper", bev=0.014, seg=2)
        p.add("body", slab.rot("Y", turn, (0.0, 0.0, 0.0)).move(cx, y, cz))
        y += 0.047


def linen(p):
    # folded stacks on the low shelf, and a heaped load in the top basket standing proud of the rails
    stack(p, -0.250, 0.0, SHELF_Y - 0.018, 4)
    stack(p, 0.240, -0.010, SHELF_Y - 0.018, 3, slot="paper")
    stack(p, -0.230, 0.010, 0.520, 4)
    stack(p, 0.250, -0.020, 0.520, 3)
    for x, z, turn in ((-0.100, 0.060, 0.30), (0.200, 0.080, -0.20)):
        lump = c.box(-0.160, 0.160, -0.050, 0.050, -0.120, 0.120, slot="enamel", bev=0.035, seg=2)
        p.add("body", lump.rot("Y", turn, (0.0, 0.0, 0.0)).move(x, 0.800, z))
    # rolled towels standing in a row along the back of the basket
    for i in range(4):
        x = -0.330 + i * 0.150
        p.add("body", kit.cyl(0.055, 0.740, 0.980, (x, -0.180), "y", 16, slot="paper", bev=0.002))
        p.add("body", kit.cyl(0.028, 0.975, 0.985, (x, -0.180), "y", 12, slot="fabric", bev=0))


def linen_cart():
    p = c.Prop("linen_cart", "linen_cart")
    for x, z, a in ((-0.470, -0.235, 0.35), (0.470, -0.235, -0.20), (-0.470, 0.235, -0.45), (0.470, 0.235, 0.28)):
        castor(p, x, z, a)
    frame(p)
    linen(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.75, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"linen_cart": linen_cart}
