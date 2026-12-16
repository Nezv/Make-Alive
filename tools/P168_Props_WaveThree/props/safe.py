"""The office floor safe (S107 batch 33), lootable: `safe_closed` and `safe_open`. 0.60 x 0.95 x 0.60 m.

Against a wall, flat backed: a steel carcass on a recessed kick with two shelves inside, and a thick door on heavy
hinges at the right, its face carrying a combination dial above a lock plate and a three-spoke handle wheel, with
the locking bolts standing out of its back edge. Shut, bundles and a cash box are inside (`clutter`); open, the
door is back and the safe bare."""
import math

import common as c
from common import kit

W, H, D = 0.60, 0.95, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.20                        # the carcass front; the door lies on it
HINGE_X, HINGE_Z = 0.286, 0.242
OPEN = math.radians(108)


def carcass(p):
    p.add("body", c.box(-0.270, 0.270, 0.0, 0.060, BACK + 0.020, 0.165, slot="plastic", bev=0.004))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.270, s * HW))
        p.add("body", c.box(x0, x1, 0.060, H, BACK, FACE, slot="metal", bev=0.004))
        # the face frame round the opening
        x0, x1 = sorted((s * 0.240, s * HW))
        p.add("body", c.box(x0, x1, 0.060, H, FACE, FACE + 0.030, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.270, 0.270, H - 0.030, H, BACK, FACE, slot="metal", bev=0.003))
    p.add("body", c.box(-0.270, 0.270, 0.060, 0.090, BACK, FACE, slot="metal", bev=0.002, seg=1))
    # the back, and a top plate standing a touch proud of the sides
    p.add("body", c.box(-0.270, 0.270, 0.060, H - 0.030, BACK, BACK + 0.020, slot="metal", bev=0.002, seg=1))
    # two shelves inside
    for y0, y1 in ((0.380, 0.400), (0.650, 0.670)):
        p.add("body", c.box(-0.265, 0.265, y0, y1, BACK + 0.030, 0.155, slot="metal", bev=0.002, seg=1))
    # the face frame's top and bottom rails
    p.add("body", c.box(-0.240, 0.240, 0.890, H, FACE, FACE + 0.030, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.240, 0.240, 0.060, 0.120, FACE, FACE + 0.030, slot="metal", bev=0.002, seg=1))
    # hinge knuckles on the right edge, on the door's own axis
    for y in (0.280, 0.720):
        p.add("body", kit.lathe([(-0.055, 0.018), (0.055, 0.018)], (HINGE_X - 0.004, y, HINGE_Z - 0.017), "y", 12,
                                 slot="metal", bev=0))


def door(p):
    d = "door"
    p.add(d, c.box(-0.280, 0.280, 0.090, 0.920, FACE, 0.250, slot="metal", bev=0.008, seg=2))
    # a seam frame near the door's edge
    p.add(d, c.frame_loft(-0.225, 0.225, 0.145, 0.865,
                          [(0.0, 0.248), (0.005, 0.253), (0.014, 0.253), (0.016, 0.248)], slot="plastic"))
    # the combination dial, with three tick marks on its face
    p.add(d, kit.cyl(0.048, 0.250, 0.285, (0.0, 0.730), "z", 20, slot="plastic", bev=0.002))
    p.add(d, kit.cyl(0.038, 0.285, 0.292, (0.0, 0.730), "z", 20, slot="metal", bev=0.001))
    p.add(d, kit.cyl(0.013, 0.292, 0.298, (0.0, 0.730), "z", 12, slot="plastic", bev=0))
    for a in (0.0, math.radians(120), math.radians(240)):
        tick = c.box(-0.004, 0.004, 0.762, 0.778, 0.292, 0.295, slot="enamel", bev=0)
        p.add(d, tick.rot("Z", a, (0.0, 0.730, 0.292)))
    # the lock plate under the dial
    p.add(d, c.box(-0.045, 0.045, 0.600, 0.645, 0.250, 0.262, slot="enamel", bev=0.003))
    p.add(d, c.disc((0.0, 0.622, 0.2625), "+z", 0.009, 12, slot="plastic"))
    p.add(d, c.box(-0.0025, 0.0025, 0.608, 0.620, 0.262, 0.263, slot="plastic", bev=0))
    # the three-spoke handle wheel below the lock
    cy, cz = 0.450, 0.283
    rim = [(0.105 * math.cos(2 * math.pi * i / 12), cy + 0.105 * math.sin(2 * math.pi * i / 12), cz)
           for i in range(12)]
    p.add(d, c.tube(rim, 0.011, 8, closed=True, slot="metal"))
    p.add(d, kit.cyl(0.026, 0.248, 0.290, (0.0, cy), "z", 14, slot="metal", bev=0.001))
    for a in (0.0, math.radians(120), math.radians(240)):
        spoke = kit.cyl(0.010, cy, cy + 0.105, (0.0, cz), "y", 8, slot="metal", bev=0)
        p.add(d, spoke.rot("Z", a, (0.0, cy, cz)))
    # hinge leaves on the back of the hanging edge, and the locking bolts on the opening edge
    for y in (0.280, 0.720):
        p.add(d, c.box(0.258, 0.288, y - 0.040, y + 0.040, FACE - 0.004, FACE + 0.004, slot="metal",
                       bev=0.001, seg=1))
    for y in (0.250, 0.500, 0.750):
        p.add(d, kit.cyl(0.014, 0.165, FACE, (-0.255, y), "z", 10, slot="metal", bev=0.001))


def contents(p):
    # paper bundles on the middle shelf, a cash box and a tin on the floor, envelopes up top
    for x in (-0.150, 0.050):
        p.add("clutter", c.box(x - 0.085, x + 0.085, 0.400, 0.470, -0.180, 0.050, slot="paper", bev=0.002, seg=1))
        p.add("clutter", c.box(x - 0.085, x + 0.085, 0.425, 0.445, 0.050, 0.053, slot="plastic", bev=0))
    p.add("clutter", c.box(-0.190, 0.060, 0.090, 0.240, -0.200, 0.020, slot="metal", bev=0.006, seg=2))
    p.add("clutter", c.box(-0.190, 0.060, 0.240, 0.258, -0.200, 0.020, slot="plastic", bev=0.002, seg=1))
    p.add("clutter", kit.cyl(0.055, 0.090, 0.190, (0.180, -0.090), "y", 14, slot="enamel", bev=0.002))
    p.add("clutter", kit.cyl(0.057, 0.190, 0.205, (0.180, -0.090), "y", 14, slot="plastic", bev=0.001))
    for i in range(4):
        p.add("clutter", c.box(-0.160, 0.120, 0.670 + i * 0.016, 0.670 + i * 0.016 + 0.014, -0.170, 0.060,
                               slot="paper", bev=0.001, seg=1).rot("Y", 0.03 * (i % 2) - 0.015, (-0.02, 0, -0.05)))


def safe(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"safe_{state}", "safe", state, f"safe_{other}", lootable=True)
    carcass(p)
    door(p)
    p.hinge("door", (HINGE_X, 0.0, HINGE_Z), OPEN if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.55, FRONT - 0.050)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"safe_closed": lambda: safe("closed"), "safe_open": lambda: safe("open")}
