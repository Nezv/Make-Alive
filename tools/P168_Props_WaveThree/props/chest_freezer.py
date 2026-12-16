"""A chest freezer (S107), lootable: `chest_freezer_closed` and `chest_freezer_open`. 1.00 x 0.85 x 0.65 m.

A thick-walled enamel tub on a dark plinth, a rim seal, a step for the compressor, a hanging wire basket, and a lid
hinged at the back with a bar grip. The frozen packs and boxes are `clutter`: there while shut, gone once looted."""
import math
import random

import common as c
from common import kit

W, H, D = 1.00, 0.85, 0.65
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CASE_F = FRONT - 0.030             # the tub's front; grip and lamps stand before it
RIM = 0.775                        # the top of the tub
LID0 = 0.787
WALL = 0.065
IX = HW - WALL
IZ0, IZ1 = BACK + WALL, CASE_F - WALL
IY0 = 0.170
HINGE_Z = BACK + 0.060


def tub(p):
    p.add("body", c.box(-HW + 0.030, HW - 0.030, 0.0, 0.062, BACK + 0.030, CASE_F - 0.030, slot="plastic", bev=0.006))
    e = dict(slot="enamel", bev=0.016, seg=3)
    p.add("body", c.box(-HW, HW, 0.060, RIM, IZ1, CASE_F, **e))
    p.add("body", c.box(-HW, HW, 0.060, RIM, BACK, IZ0, **e))
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * (HW - 0.0025)))
        p.add("body", c.box(x0, x1, 0.0605, RIM - 0.0005, BACK + 0.001, CASE_F - 0.001, **e))
    p.add("body", c.box(-IX, IX, 0.061, IY0, IZ0, IZ1, slot="metal", bev=0))
    p.add("body", c.box(0.190, IX, IY0, 0.330, IZ0, IZ1, slot="metal", bev=0.012))
    # the seal round the mouth
    y = RIM + 0.004
    p.add("body", c.tube([(-IX - 0.025, y, IZ0 - 0.025), (IX + 0.025, y, IZ0 - 0.025),
                          (IX + 0.025, y, IZ1 + 0.025), (-IX - 0.025, y, IZ1 + 0.025)], 0.009, 6, slot="plastic"))
    # the fixed strip the lid hangs from, and its hinges
    p.add("body", c.box(-HW, HW, RIM, H - 0.004, BACK, HINGE_Z - 0.003, slot="enamel", bev=0.010))
    for x in (-0.320, 0.320):
        p.add("body", kit.cyl(0.011, x - 0.050, x + 0.050, (LID0 + 0.004, HINGE_Z), "x", 10, slot="metal", bev=0.002))
    # the basket, hung from the rim on the left
    x0, x1, y0, y1 = -IX + 0.012, -0.130, 0.575, 0.735
    for yy, r in ((y0, 0.006), (y1, 0.008)):
        p.add("body", c.tube([(x0, yy, IZ0 + 0.012), (x1, yy, IZ0 + 0.012), (x1, yy, IZ1 - 0.012),
                              (x0, yy, IZ1 - 0.012)], r, 6, slot="metal"))
    for i in range(5):
        x = x0 + (x1 - x0) * i / 4
        p.add("body", c.tube([(x, y1, IZ0 + 0.012), (x, y0, IZ0 + 0.012), (x, y0, IZ1 - 0.012),
                              (x, y1, IZ1 - 0.012)], 0.0045, 6, closed=False, slot="metal"))
    for x in (x0, x1):
        for z in (IZ0 + 0.012, IZ1 - 0.012):
            p.add("body", c.tube([(x, y1, z), (x, RIM + 0.004, z), (x, RIM + 0.004, z + (-0.03 if z < 0 else 0.03))],
                                 0.005, 6, closed=False, slot="metal"))
    # the front: lamps, a dial and a badge; a grille on the right side
    for x in (-0.400, -0.360):
        p.add("body", kit.cyl(0.011, CASE_F - 0.003, CASE_F + 0.005, (x, 0.135), "z", 12, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.030, CASE_F - 0.003, CASE_F + 0.014, (-0.290, 0.135), "z", 20, slot="metal", bev=0.003))
    p.add("body", c.box(0.270, 0.410, 0.690, 0.718, CASE_F - 0.002, CASE_F + 0.004, slot="metal", bev=0.002))
    for i in range(6):
        y = 0.110 + 0.028 * i
        p.add("body", c.box(HW - 0.004, HW, y, y + 0.012, -0.220, 0.050, slot="plastic", bev=0.001, seg=1))


def lid(p):
    p.add("lid", c.box(-HW, HW, LID0, H, HINGE_Z, CASE_F + 0.008, slot="enamel", bev=0.018, seg=3))
    # the inner liner seen once it stands open
    p.add("lid", c.box(-IX + 0.010, IX - 0.010, LID0 - 0.010, LID0 + 0.004, IZ0 + 0.015, IZ1 - 0.015,
                       slot="enamel", bev=0.006))
    for x in (-0.130, 0.130):
        p.add("lid", c.box(x - 0.014, x + 0.014, LID0 + 0.012, LID0 + 0.036, CASE_F + 0.002, CASE_F + 0.022,
                           slot="metal", bev=0.003))
    p.add("lid", kit.cyl(0.011, -0.170, 0.170, (LID0 + 0.024, FRONT - 0.011), "x", 12, slot="metal", bev=0.003))


def goods(p):
    rnd = random.Random(10)

    def pack(x0, x1, y0, y1, z0, z1, slot, bev):
        p.add("clutter", c.box(x0, x1, y0, y1, z0, z1, slot=slot, bev=bev))

    slots = ("paper", "fabric", "plastic", "enamel", "paper", "fabric")
    # stacks on the floor of the tub and on the compressor step
    for left, right, floor, n in ((-IX, 0.185, IY0, 4), (0.195, IX, 0.330, 2)):
        w = (right - left) / n
        for i in range(n):
            for z0, z1 in ((IZ0 + 0.008, -0.020), (-0.012, IZ1 - 0.008)):
                y = floor
                while True:
                    h = rnd.uniform(0.065, 0.120)
                    if y + h > 0.560:
                        break
                    j = rnd.uniform(0.0, 0.012)
                    pack(left + w * i + 0.006 + j, left + w * (i + 1) - 0.006, y, y + h, z0 + j, z1,
                         rnd.choice(slots), rnd.choice((0.006, 0.022)))
                    y += h
    # heaped to the rim on the right, and in the basket
    for x, z, s in ((-0.050, -0.100, "paper"), (0.110, 0.060, "fabric"), (0.300, -0.080, "enamel"),
                    (0.330, 0.090, "paper")):
        floor = 0.55 if x < 0.19 else 0.52
        pack(x - 0.085, x + 0.085, floor, floor + 0.130, z - 0.085, z + 0.085, s, 0.030)
    for x, z, s in ((-0.360, -0.090, "paper"), (-0.230, -0.050, "plastic"), (-0.340, 0.080, "fabric"),
                    (-0.210, 0.110, "enamel")):
        pack(x - 0.062, x + 0.062, 0.582, 0.682, z - 0.070, z + 0.070, s, 0.026)


def chest_freezer(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"chest_freezer_{state}", "chest_freezer", state, f"chest_freezer_{other}", lootable=True)
    tub(p)
    lid(p)
    p.hinge("lid", (0.0, LID0, HINGE_Z), -math.radians(80) if state == "open" else 0.0, axis="x")
    if state == "closed":
        goods(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.70)
    p.anchors["interact"] = (0.0, LID0, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"chest_freezer_closed": lambda: chest_freezer("closed"),
            "chest_freezer_open": lambda: chest_freezer("open")}
