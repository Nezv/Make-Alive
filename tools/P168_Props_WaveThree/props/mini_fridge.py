"""A small one-door fridge (S107), lootable: `mini_fridge_closed` and `mini_fridge_open`. 0.50 x 0.85 x 0.55 m.

An enamel case on levelling feet, a lined inside with two wire shelves, a door hinged on the right with a bar handle,
a rubber seal and two door bins. Bottles, cans, jars and boxes are `clutter`: there while shut, gone once looted."""
import math

import common as c
from common import kit

W, H, D = 0.50, 0.85, 0.55
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FOOT = 0.030
TOP = H - 0.030                    # the case, under its lid board
FACE = FRONT - 0.085               # the case ends here
IX = 0.205                         # the lining
IY0, IY1 = 0.085, 0.770
IZ0 = BACK + 0.050
DOOR_Z0, DOOR_Z1 = FACE + 0.010, FRONT - 0.030
SHELVES = (0.305, 0.535)


def case(p):
    for x in (-0.200, 0.200):
        for z in (-0.220, 0.140):
            p.add("body", kit.cyl(0.022, 0.0, FOOT + 0.003, (x, z), "y", 12, slot="plastic", bev=0.002))
    e = dict(slot="enamel", bev=0.010, seg=2)
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * HW))
        p.add("body", c.box(x0, x1, FOOT, TOP, BACK, FACE, **e))
    p.add("body", c.box(-IX - 0.012, IX + 0.012, IY1, TOP - 0.0005, BACK + 0.001, FACE - 0.0005, **e))
    p.add("body", c.box(-IX - 0.012, IX + 0.012, FOOT + 0.0005, IY0, BACK + 0.001, FACE - 0.0005, **e))
    p.add("body", c.box(-IX, IX, IY0, IY1, BACK + 0.001, IZ0, slot="enamel", bev=0))
    p.add("body", c.box(-HW, HW, TOP, H, BACK, FRONT - 0.032, slot="wood", bev=0.006))
    # the icebox at the top, its flap an open mouth
    p.add("body", c.box(-IX, IX, 0.660, 0.672, IZ0, FACE - 0.050, slot="metal", bev=0.002))
    p.add("body", c.box(-IX, IX, 0.672, 0.700, FACE - 0.062, FACE - 0.050, slot="plastic", bev=0.002))
    # wire shelves: a rim and bars
    for y in SHELVES:
        for z in (IZ0 + 0.012, FACE - 0.030):
            p.add("body", kit.cyl(0.007, -IX, IX, (y, z), "x", 8, slot="metal", bev=0))
        for i in range(11):
            x = -0.185 + 0.037 * i
            p.add("body", kit.cyl(0.0045, IZ0, FACE - 0.030, (x, y + 0.004), "z", 6, slot="metal", bev=0))
    for y in (0.115, 0.765):
        p.add("body", c.box(HW - 0.045, HW - 0.005, y - 0.006, y + 0.006, FACE - 0.004, DOOR_Z0 + 0.012,
                            slot="metal", bev=0.001))


def door(p):
    p.add("door", c.box(-HW, HW, FOOT + 0.012, TOP - 0.006, DOOR_Z0, DOOR_Z1, slot="enamel", bev=0.016, seg=3))
    p.add("door", c.frame_loft(-0.232, 0.232, 0.062, 0.795,
                               [(0.0, DOOR_Z0 + 0.001), (0.0, DOOR_Z0 - 0.009), (0.016, DOOR_Z0 - 0.009),
                                (0.016, DOOR_Z0 + 0.001)], slot="plastic"))
    for y in (0.130, 0.420):          # the door bins
        p.add("door", c.box(-0.175, 0.175, y, y + 0.012, DOOR_Z0 - 0.058, DOOR_Z0 + 0.002, slot="enamel"))
        p.add("door", c.box(-0.175, 0.175, y + 0.040, y + 0.060, DOOR_Z0 - 0.064, DOOR_Z0 - 0.052, slot="enamel",
                            bev=0.003))
        for x in (-0.175, 0.163):
            p.add("door", c.box(x, x + 0.012, y, y + 0.060, DOOR_Z0 - 0.058, DOOR_Z0 + 0.002, slot="enamel"))
    for y in (0.475, 0.715):          # the handle
        p.add("door", c.box(-0.210, -0.186, y - 0.012, y + 0.012, DOOR_Z1 - 0.004, DOOR_Z1 + 0.018,
                            slot="metal", bev=0.003))
    p.add("door", kit.cyl(0.011, 0.455, 0.735, (-0.198, DOOR_Z1 + 0.019), "y", 12, slot="metal", bev=0.003))
    p.add("door", c.box(0.090, 0.170, 0.735, 0.757, DOOR_Z1 - 0.002, DOOR_Z1 + 0.004, slot="metal", bev=0.002))


def bottle(p, part, x, y, z, h=0.215, r=0.032, slot="plastic"):
    p.add(part, kit.lathe([(y, r * 0.92), (y + 0.008, r), (y + h * 0.62, r), (y + h * 0.80, r * 0.42),
                           (y + h * 0.93, r * 0.40), (y + h * 0.94, r * 0.52), (y + h, r * 0.50)],
                          (x, 0, z), "y", 14, slot=slot, bev=0))


def can(p, x, y, z, slot="metal"):
    p.add("clutter", kit.lathe([(y, 0.028), (y + 0.006, 0.032), (y + 0.104, 0.032), (y + 0.112, 0.027)],
                               (x, 0, z), "y", 14, slot=slot, bev=0))


def jar(p, x, y, z, h=0.115, r=0.043):
    p.add("clutter", kit.lathe([(y, r), (y + h * 0.78, r), (y + h * 0.84, r * 0.8)], (x, 0, z), "y", 16,
                               slot="paper", bev=0.004))
    p.add("clutter", kit.cyl(r * 0.86, y + h * 0.83, y + h, (x, z), "y", 16, slot="metal", bev=0.002))


def food(p):
    low, mid, up = IY0, SHELVES[0] + 0.009, SHELVES[1] + 0.009
    p.add("clutter", c.box(-0.185, 0.010, low, low + 0.130, -0.170, 0.080, slot="plastic", bev=0.012))
    p.add("clutter", c.box(-0.190, 0.015, low + 0.128, low + 0.150, -0.175, 0.085, slot="fabric", bev=0.006))
    bottle(p, "clutter", 0.070, low, 0.045, slot="fabric")
    bottle(p, "clutter", 0.145, low, 0.020)
    bottle(p, "clutter", 0.110, low, -0.100, slot="enamel")
    for x, z in ((-0.150, 0.070), (-0.080, 0.080), (-0.115, 0.000)):
        can(p, x, mid, z)
    jar(p, 0.010, mid, 0.040)
    p.add("clutter", c.box(0.080, 0.185, mid, mid + 0.170, 0.000, 0.085, slot="paper", bev=0.004))
    jar(p, 0.130, mid, -0.100, h=0.150)
    p.add("clutter", c.box(-0.180, -0.020, up, up + 0.055, -0.060, 0.090, slot="paper", bev=0.010))
    jar(p, 0.040, up, 0.050, h=0.095)
    can(p, 0.120, up, 0.060, slot="fabric")
    can(p, 0.160, up, -0.020)
    # in the door bins (the door is shut when they are there)
    for x in (-0.130, -0.060, 0.010):
        bottle(p, "clutter", x, 0.142, DOOR_Z0 - 0.028, h=0.230, r=0.024)
    for x in (-0.110, 0.000, 0.110):
        jar(p, x, 0.432, DOOR_Z0 - 0.028, h=0.095, r=0.024)


def mini_fridge(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"mini_fridge_{state}", "mini_fridge", state, f"mini_fridge_{other}", lootable=True)
    case(p)
    door(p)
    p.hinge("door", (HW, 0.0, DOOR_Z0), math.radians(108) if state == "open" else 0.0)
    if state == "closed":
        food(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (-0.060, 0.560, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"mini_fridge_closed": lambda: mini_fridge("closed"), "mini_fridge_open": lambda: mini_fridge("open")}
