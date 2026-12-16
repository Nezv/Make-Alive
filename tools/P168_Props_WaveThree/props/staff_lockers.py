"""The staff locker pair (S107 batch 60), lootable: `staff_lockers_closed` and `staff_lockers_open`. 0.60 x 1.80 x 0.45 m.

A two-door steel locker for a shop's back room: a plinth, a carcass with a boarded back, a divider, a shelf and a coat
rail with hooks in each half; two louvred doors with a recessed pull, a blank plate and a hasp. Shut, a coat, a bag and
a pair of boots are inside (`clutter`); open, the doors stand wide and the lockers are bare."""
import math

import common as c
from common import kit

W, H, D = 0.60, 1.80, 0.45
HW, BACK, FRONT = W / 2, -D / 2, D / 2
Y0, Y1 = 0.090, 1.740
FACE = 0.200
DZ0, DZ1 = 0.206, 0.226
OPEN = math.radians(115)
BANDS = ((Y0, 0.300), (0.300, 0.560), (0.560, 0.880), (0.880, 1.020), (1.020, 1.330), (1.330, 1.560), (1.560, Y1))


def carcass(p):
    p.add("body", c.box(-0.285, 0.285, 0.0, Y0, BACK + 0.020, 0.170, slot="plastic", bev=0.004, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.286, s * HW))
        for ya, yb in BANDS:
            p.add("body", c.box(x0, x1, ya, yb, BACK, DZ0, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.286, 0.286, Y0, Y0 + 0.016, BACK + 0.010, FACE, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.286, 0.286, Y1 - 0.016, Y1, BACK + 0.010, FACE, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.prism([(FACE, Y1), (FACE, 1.775, 0.008), (-0.20, 1.800, 0.008), (BACK, 1.800), (BACK, Y1)], -HW, HW,
                            slot="metal", bev=0.003, seg=2))
    for i in range(4):
        x = -0.286 + i * 0.143
        p.add("body", c.box(x, x + 0.143, Y0, Y1, BACK, BACK + 0.010, slot="metal", bev=0.002, seg=1))
    for ya, yb in BANDS:
        p.add("body", c.box(-0.008, 0.008, ya, yb, BACK + 0.010, FACE, slot="metal", bev=0.002, seg=1))
    for cx in (-0.147, 0.147):
        p.add("body", c.box(cx - 0.135, cx + 0.135, 1.480, 1.496, BACK + 0.012, 0.150, slot="metal", bev=0.002, seg=1))
        p.add("body", kit.cyl(0.006, BACK + 0.012, 0.100, (cx, 1.380), "z", 8, slot="metal", bev=0.0008))
        for hx in (-0.07, 0.0, 0.07):
            p.add("body", kit.sweep([(BACK + 0.040, 1.375), (BACK + 0.110, 1.375), (BACK + 0.140, 1.345)], 0.010, 0.010, x=cx + hx,
                                    round_=True, n=6, slot="metal", bev=0))


def door(p, name, idx):
    x0, x1 = ((-0.299, -0.001), (0.001, 0.299))[idx]
    cx = (x0 + x1) / 2
    for ya, yb in BANDS[1:6]:
        p.add(name, c.box(x0, x1, ya, yb, DZ0, DZ1, slot="metal", bev=0.002, seg=1))
    for ys in ((Y0, 0.130, 0.144, 0.165, 0.179, 0.200, 0.214, 0.235, 0.249, 0.300),
               (1.560, 1.585, 1.599, 1.620, 1.634, 1.655, 1.669, 1.690, 1.704, Y1)):
        for xa, xb in ((x0, cx - 0.075), (cx - 0.075, cx + 0.075), (cx + 0.075, x1)):
            for ya, yb in zip(ys, ys[1:]):
                p.add(name, c.box(xa, xb, ya, yb, DZ0, DZ1, slot="metal", bev=0, seg=1))
    for ys in ((0.130, 0.165, 0.200, 0.235), (1.585, 1.620, 1.655, 1.690)):
        for y in ys:
            p.add(name, c.box(cx - 0.075, cx + 0.075, y, y + 0.014, DZ1 - 0.001, DZ1 + 0.0025, slot="plastic", bev=0.0008, seg=1))
    hx = x1 - 0.036 if idx == 0 else x0 + 0.036
    p.add(name, c.box(hx - 0.020, hx + 0.020, 0.900, 1.000, DZ1 - 0.001, DZ1 + 0.003, slot="plastic", bev=0.002, seg=1))
    p.add(name, c.box(hx - 0.007, hx + 0.007, 0.925, 0.975, DZ1 + 0.002, DZ1 + 0.006, slot="metal", bev=0.001, seg=1))
    p.add(name, c.box(cx - 0.030, cx + 0.030, 1.440, 1.490, DZ1 - 0.001, DZ1 + 0.002, slot="enamel", bev=0.001, seg=1))
    for y in (0.360, 1.500):
        a, b = (x0 + 0.002, x0 + 0.022) if idx == 0 else (x1 - 0.022, x1 - 0.002)
        p.add(name, c.box(a, b, y - 0.030, y + 0.030, DZ0 - 0.002, DZ0 + 0.002, slot="metal", bev=0.0005, seg=1))


def hinges(p):
    for idx, hx in ((0, -0.2985), (1, 0.2985)):
        for y in (0.360, 1.500):
            p.add("body", kit.lathe([(-0.032, 0.0075), (0.032, 0.0075)], (hx, y, DZ0 + 0.004), "y", 10, slot="metal", bev=0))


def contents(p):
    for i, cx in enumerate((-0.147, 0.147)):
        # a coat hanging on the rail, boots on the floor, a bag on the shelf
        p.add("clutter", c.box(cx - 0.100, cx + 0.100, 0.600, 1.360, -0.130, -0.040, slot="fabric", bev=0.012, seg=2))
        p.add("clutter", c.box(cx - 0.106, cx + 0.106, 1.180, 1.380, -0.134, -0.030, slot="fabric", bev=0.020, seg=2))
        p.add("clutter", c.box(cx - 0.100, cx + 0.100, 1.500, 1.640, -0.150, 0.060, slot="plastic", bev=0.012, seg=2))
        for sx in (-1, 1):
            p.add("clutter", c.box(cx + sx * 0.050 - 0.030, cx + sx * 0.050 + 0.030, Y0 + 0.016, 0.230, -0.050, 0.150,
                                   slot="plastic" if i else "fabric", bev=0.010, seg=2))


def staff_lockers(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"staff_lockers_{state}", "staff_lockers", state, f"staff_lockers_{other}", lootable=True)
    carcass(p)
    hinges(p)
    for idx in range(2):
        name = f"door_{idx + 1}"
        door(p, name, idx)
        pivot = ((-0.2985, 0.0, DZ0 + 0.004), (0.2985, 0.0, DZ0 + 0.004))[idx]
        swing = (-OPEN, OPEN)[idx]
        p.hinge(name, pivot, swing if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"staff_lockers_closed": lambda: staff_lockers("closed"), "staff_lockers_open": lambda: staff_lockers("open")}
