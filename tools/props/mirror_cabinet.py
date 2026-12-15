"""The mirrored bathroom cabinet (S107), lootable: `mirror_cabinet_closed` and `mirror_cabinet_open`.
0.60 x 0.70 x 0.16 m. It hangs on a wall: the origin is at its own bottom, flat backed, and the room lifts it.

A shallow enamel carcass with one shelf, a metal-framed door whose mirror is the bright panel in it, hinged on the
left with a knob at the right. Shut, bottles and jars stand inside (`clutter`); open, the door is back and the
shelf bare."""

import math

import common as c
from common import kit

W, H, D = 0.60, 0.70, 0.16
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.045                       # the carcass front; the door lies on it
DOOR_Z0, DOOR_Z1 = 0.050, 0.066
SHELF_Y = 0.345
OPEN = math.radians(105)


def carcass(p):
    p.add("body", c.box(-0.285, 0.285, 0.0, H, BACK, BACK + 0.014, slot="enamel", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.270, s * 0.292))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, FACE, slot="enamel", bev=0.003))
    p.add("body", c.box(-0.270, 0.270, 0.0, 0.022, BACK, FACE, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-0.270, 0.270, H - 0.022, H, BACK, FACE, slot="enamel", bev=0.002, seg=1))
    for x0, x1 in ((-0.270, -0.081), (-0.081, 0.081), (0.081, 0.270)):
        p.add("body", c.box(x0, x1, SHELF_Y, SHELF_Y + 0.016, BACK + 0.014, 0.030, slot="enamel", bev=0.002,
                            seg=1))
    # the face frame round the opening and the hinge knuckles on its left edge
    for a, b, ya, yb in ((-0.292, -0.270, 0.0, H), (0.270, 0.292, 0.0, H),
                         (-0.270, 0.270, 0.0, 0.022), (-0.270, 0.270, H - 0.022, H)):
        p.add("body", c.box(a, b, ya, yb, FACE, FACE + 0.006, slot="enamel", bev=0.001, seg=1))
    for y in (0.160, 0.540):
        p.add("body", kit.lathe([(-0.032, 0.0065), (0.032, 0.0065)], (-0.291, y, DOOR_Z0 + 0.004), "y", 10,
                                slot="metal", bev=0))


def door(p):
    x0, x1, y0, y1 = -0.288, 0.288, 0.014, 0.686
    for a, b, ya, yb in ((x0, x0 + 0.046, y0, y1), (x1 - 0.046, x1, y0, y1),
                         (x0 + 0.046, x1 - 0.046, y0, y0 + 0.046), (x0 + 0.046, x1 - 0.046, y1 - 0.046, y1)):
        p.add("door", c.box(a, b, ya, yb, DOOR_Z0, DOOR_Z1, slot="metal", bev=0.003, seg=1))
    # the mirror as a grid of tiles on a backing board of the same tiles, just behind it: one mirror panel
    # is one pair of big triangles, and the bottles shut inside paint through a triangle of it
    for x0, x1 in ((-0.242, -0.081), (-0.081, 0.081), (0.081, 0.242)):
        for y0, y1 in ((0.060, 0.250), (0.250, 0.440), (0.440, 0.640)):
            p.add("door", c.box(x0, x1, y0, y1, 0.036, DOOR_Z0 + 0.002, slot="plastic", bev=0, seg=1))
            p.add("door", c.box(x0, x1, y0, y1, DOOR_Z0 + 0.002, DOOR_Z1 - 0.001, slot="enamel", bev=0, seg=1))
    # the knob at the opening edge, standing to the front of the size
    p.add("door", kit.lathe([(DOOR_Z1 - 0.001, 0.011), (DOOR_Z1 + 0.004, 0.009), (FRONT - 0.002, 0.0135)],
                            (0.245, 0.350, 0.0), "z", 14, slot="metal", bev=0))
    for y in (0.160, 0.540):
        p.add("door", c.box(-0.268, -0.244, y - 0.028, y + 0.028, DOOR_Z0 - 0.003, DOOR_Z0 + 0.001, slot="metal",
                            bev=0.0005, seg=1))


def bottle(p, x, y, z, r, h, slot):
    p.add("clutter", kit.lathe([(0.0, r * 0.9), (0.006, r), (h * 0.70, r), (h * 0.82, r * 0.45), (h * 0.90, r * 0.42)],
                               (x, y, z), "y", 12, slot=slot, bev=0))
    p.add("clutter", kit.cyl(r * 0.50, y + h * 0.89, y + h, (x, z), "y", 10, slot="enamel", bev=0))


def contents(p):
    y0 = 0.022
    bottle(p, -0.190, y0, -0.030, 0.032, 0.180, "fabric")
    bottle(p, -0.105, y0, -0.015, 0.026, 0.145, "plastic")
    bottle(p, -0.030, y0, -0.040, 0.030, 0.165, "enamel")
    p.add("clutter", kit.lathe([(0.0, 0.036), (0.005, 0.038), (0.110, 0.038), (0.118, 0.034)], (0.085, y0, -0.025),
                               "y", 14, slot="enamel", bev=0))
    p.add("clutter", kit.cyl(0.024, y0, y0 + 0.100, (0.175, -0.020), "y", 12, slot="paper", bev=0.002))
    p.add("clutter", kit.cyl(0.025, y0 + 0.098, y0 + 0.108, (0.175, -0.020), "y", 12, slot="metal", bev=0.001))
    p.add("clutter", c.box(0.130, 0.225, y0, y0 + 0.055, -0.065, 0.005, slot="paper", bev=0.004, seg=1))
    y1 = SHELF_Y + 0.016
    bottle(p, -0.165, y1, -0.025, 0.024, 0.135, "plastic")
    bottle(p, -0.090, y1, -0.015, 0.028, 0.160, "fabric")
    p.add("clutter", kit.lathe([(0.0, 0.030), (0.004, 0.032), (0.075, 0.032), (0.082, 0.028)], (-0.005, y1, -0.030),
                               "y", 12, slot="enamel", bev=0))
    p.add("clutter", c.box(0.070, 0.150, y1, y1 + 0.045, -0.060, 0.000, slot="fabric", bev=0.006, seg=1))
    p.add("clutter", kit.cyl(0.020, y1, y1 + 0.085, (0.200, -0.025), "y", 10, slot="paper", bev=0.001))


def mirror_cabinet(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"mirror_cabinet_{state}", "mirror_cabinet", state, f"mirror_cabinet_{other}", lootable=True)
    carcass(p)
    door(p)
    p.hinge("door", (-0.290, 0.0, DOOR_Z0 + 0.004), -OPEN if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.35, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"mirror_cabinet_closed": lambda: mirror_cabinet("closed"),
            "mirror_cabinet_open": lambda: mirror_cabinet("open")}
