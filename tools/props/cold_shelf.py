"""The cold-room shelf (S107 batch 57), not lootable: `cold_shelf`. 1.20 x 1.62 x 0.52 m.

Against the wall of the burger bar's cold room: four steel posts on feet, four solid shelf decks of pale epoxied steel with a
front lip, and the stock (`clutter`): crates of lettuce heads, jugs of milk in a crate, tubs of sauce, boxed cheese
and a block of patties wrapped in paper."""
import math

import common as c
from common import kit

W, H, D = 1.20, 1.62, 0.52
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SHELVES = (0.22, 0.58, 0.94, 1.30)
PX, PZ = 0.570, 0.235


def frame(p):
    for x in (-PX, PX):
        for z in (-PZ, PZ):
            p.add("body", c.box(x - 0.022, x + 0.022, 0.0, H, z - 0.020, z + 0.020, slot="metal", bev=0.002))
    for y in SHELVES:
        p.add("body", c.box(-HW, HW, y, y + 0.020, BACK, FRONT, slot="enamel", bev=0.004))
        p.add("body", c.box(-HW, HW, y + 0.020, y + 0.050, FRONT - 0.014, FRONT, slot="enamel", bev=0.003, seg=1))
        p.add("body", c.box(-HW, HW, y + 0.020, y + 0.090, BACK, BACK + 0.014, slot="enamel", bev=0.003, seg=1))
    # the foot plates
    for x in (-PX, PX):
        for z in (-PZ, PZ):
            p.add("body", c.box(x - 0.025, x + 0.025, 0.0, 0.008, z - 0.025, z + 0.025, slot="metal", bev=0.001, seg=1))


def crate(p, x0, x1, y, z0, z1, h):
    p.add("clutter", c.box(x0, x1, y, y + 0.012, z0, z1, slot="plastic", bev=0.002, seg=1))
    for xa, xb, za, zb in ((x0, x0 + 0.012, z0, z1), (x1 - 0.012, x1, z0, z1), (x0 + 0.012, x1 - 0.012, z0, z0 + 0.012),
                           (x0 + 0.012, x1 - 0.012, z1 - 0.012, z1)):
        p.add("clutter", c.box(xa, xb, y + 0.012, y + h, za, zb, slot="plastic", bev=0.002, seg=1))


def stock(p):
    # bottom: a stock pot and a tub of sauce, with a crate of milk jugs
    y = SHELVES[0] + 0.020
    p.add("clutter", kit.cyl(0.10, y, y + 0.20, (-0.40, 0.0), "y", 14, slot="metal", bev=0.003))
    p.add("clutter", kit.cyl(0.105, y + 0.20, y + 0.214, (-0.40, 0.0), "y", 14, slot="metal", bev=0.003))
    crate(p, -0.18, 0.28, y, -0.19, 0.19, 0.20)
    for ix in range(3):
        for iz in range(2):
            x, z = -0.10 + ix * 0.13, -0.08 + iz * 0.15
            p.add("clutter", kit.lathe([(y + 0.012, 0.050), (y + 0.20, 0.050), (y + 0.26, 0.028), (y + 0.30, 0.020),
                                        (y + 0.31, 0.0)], (x, 0.0, z), "y", 10, slot="enamel", bev=0))
    # next: boxed cheese and a stack of wrapped patties
    y = SHELVES[1] + 0.020
    for k in range(3):
        p.add("clutter", c.box(-0.50, -0.14, y + k * 0.085, y + k * 0.085 + 0.080, -0.19, 0.17, slot="paper", bev=0.006,
                               seg=2))
    for k in range(5):
        p.add("clutter", kit.cyl(0.06, y + k * 0.036, y + k * 0.036 + 0.034, (0.18, -0.02), "y", 14, slot="fabric", bev=0.001))
    for k in range(4):
        p.add("clutter", kit.cyl(0.06, y + k * 0.036, y + k * 0.036 + 0.034, (0.38, 0.0), "y", 14, slot="fabric", bev=0.001))
    # next: two crates of lettuce, domes of leaves
    y = SHELVES[2] + 0.020
    for x0 in (-0.52, 0.06):
        crate(p, x0, x0 + 0.52, y, -0.20, 0.20, 0.14)
        for ix in range(2):
            for iz in range(2):
                x, z = x0 + 0.13 + ix * 0.26, -0.09 + iz * 0.18
                p.add("clutter", kit.lathe([(y + 0.012, 0.0), (y + 0.012, 0.075), (y + 0.06, 0.092), (y + 0.15, 0.07),
                                            (y + 0.19, 0.0)], (x, 0.0, z), "y", 10, slot="fabric", bev=0))
    # top: tubs of sauce
    y = SHELVES[3] + 0.020
    for i in range(5):
        x = -0.46 + i * 0.23
        p.add("clutter", kit.lathe([(y, 0.085), (y + 0.15, 0.10)], (x, 0.0, 0.0), "y", 12, slot="plastic", bev=0))
        p.add("clutter", kit.cyl(0.103, y + 0.15, y + 0.168, (x, 0.0), "y", 12, slot="enamel", bev=0))


def cold_shelf():
    p = c.Prop("cold_shelf", "cold_shelf")
    frame(p)
    stock(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.7)
    p.anchors["interact"] = (0.0, 0.9, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cold_shelf": cold_shelf}
