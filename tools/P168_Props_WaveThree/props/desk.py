"""The pedestal desk (S107), lootable: `desk_closed` and `desk_open`. 1.40 x 0.76 x 0.70 m.

Two pedestals on moulded plinths, a frieze with three drawers, two drawers in each pedestal (the lower one deep, for
files), a panel across the back of the knee hole, a moulded top with a leather writing surface. Closed, a few things
lie on top (`clutter`); open, the drawers are out and empty and the top is bare."""
import math

import common as c
import drawerkit as k
from common import kit

W, H, D = 1.40, 0.76, 0.70
HW, BACK, FRONT = W / 2, -D / 2, D / 2

FACE0, FACE1 = 0.295, 0.315
OUT, KNEE = 0.665, 0.325              # a pedestal's two outer faces
OX0, OX1 = 0.352, 0.638               # its drawer openings
BASE, MID, TOP = 0.085, 0.600, 0.718  # plinth top, frieze, underside of the top
LEAF = 0.7595                         # the writing surface
# part -> (opening x0, x1, y0, y1, pulled out, handles, keyhole)
DRAWERS = {
    "drawer_c": (-0.300, 0.300, 0.612, 0.706, 0.270, 2, True),
    "drawer_l1": (-OX1, -OX0, 0.612, 0.706, 0.190, 1, False),
    "drawer_l2": (-OX1, -OX0, 0.388, 0.590, 0.340, 1, True),
    "drawer_l3": (-OX1, -OX0, 0.112, 0.370, 0.170, 1, True),
    "drawer_r1": (OX0, OX1, 0.612, 0.706, 0.110, 1, False),
    "drawer_r2": (OX0, OX1, 0.388, 0.590, 0.120, 1, True),
    "drawer_r3": (OX0, OX1, 0.112, 0.370, 0.380, 1, True),
}


def span(s, a, b):
    return sorted((s * a, s * b))


def carcass(p):
    for s in (-1, 1):
        plinth = c.plan_loft(0.180, BACK, FACE1 + 0.014, [(0.002, 0.0), (0.002, 0.052), (0.005, 0.060),
                                                          (0.010, 0.074), (0.010, BASE)], bev=0.0012)
        p.add("body", plinth.move(s * (OUT + KNEE) / 2, 0, 0))
        for a, b in ((OUT - 0.020, OUT), (KNEE, KNEE + 0.020)):
            x0, x1 = span(s, a, b)
            p.add("body", c.box(x0, x1, BASE, MID, BACK, FACE0))
        x0, x1 = span(s, OUT - 0.020, OUT)
        p.add("body", c.box(x0, x1, MID, TOP, BACK, FACE0))
        k.flank(p, s * OUT, s, BACK + 0.045, FACE0 - 0.030, BASE + 0.045, MID - 0.035)
        x0, x1 = span(s, KNEE, OUT)
        p.add("body", c.box(x0, x1, BASE, TOP, BACK, BACK + 0.008))
        # face frame: stiles, then the pedestal's rails
        for a, b in ((KNEE, OX0), (OX1, OUT)):
            x0, x1 = span(s, a, b)
            p.add("body", c.box(x0, x1, BASE, MID, FACE0, FACE1))
        x0, x1 = span(s, OX0, OX1)
        for ya, yb in ((BASE, 0.112), (0.370, 0.388), (0.590, MID)):
            p.add("body", c.box(x0, x1, ya, yb, FACE0, FACE1))
        x0, x1 = span(s, KNEE + 0.020, OUT - 0.020)
        for y in (0.112, 0.388, 0.612):
            k.dust_board(p, x0, x1, y, BACK + 0.008, FACE0)
        # frieze stiles and the partitions behind them
        for a, b in ((0.300, OX0), (OX1, OUT)):
            x0, x1 = span(s, a, b)
            p.add("body", c.box(x0, x1, MID, TOP, FACE0, FACE1))
        x0, x1 = span(s, 0.316, 0.336)
        p.add("body", c.box(x0, x1, MID + 0.004, TOP, BACK + 0.008, FACE0, bev=0.001, seg=1))
    # the frieze rails run the whole width
    for ya, yb in ((MID, 0.612), (0.706, TOP)):
        p.add("body", c.box(-OX1, OX1, ya, yb, FACE0 + 0.0003, FACE1 - 0.0003))
    k.dust_board(p, -0.316, 0.316, 0.612, BACK + 0.008, FACE0)
    p.add("body", c.box(-KNEE, KNEE, MID, TOP, BACK, BACK + 0.008))
    # the panel across the knee hole
    p.add("body", c.box(-KNEE, KNEE, 0.200, MID, BACK, BACK + 0.016))
    z = BACK + 0.016
    p.add("body", c.frame_loft(-KNEE + 0.030, KNEE - 0.030, 0.232, MID - 0.032,
                               [(0.0, z - 0.001), (0.005, z + 0.007), (0.016, z + 0.006), (0.024, z - 0.001)]))
    p.add("body", c.plan_loft(HW, BACK, FRONT, [(0.022, TOP), (0.022, 0.723), (0.012, 0.727), (0.004, 0.734),
                                                (0.0, 0.739), (0.0, 0.752), (0.006, LEAF - 0.002)], bev=0.0009))
    p.add("body", c.box(-0.575, 0.575, LEAF - 0.003, LEAF, -0.275, 0.280, slot="fabric", bev=0.0008, seg=1))
    # a tooled line round the leather
    y, x, z0, z1 = LEAF - 0.0004, 0.552, -0.252, 0.257
    p.add("body", c.tube([(-x, y, z0), (x, y, z0), (x, y, z1), (-x, y, z1)], 0.0009, 4, slot="plastic"))


def clutter(p):
    y = LEAF
    add = lambda *q: p.add("clutter", *q)
    # a blotter with leather corners and a letter on it
    add(c.box(-0.270, 0.270, y, y + 0.004, -0.060, 0.272, slot="plastic", bev=0.001, seg=1))
    for sx in (-1, 1):
        for z, sz in ((-0.060, 1), (0.272, -1)):
            x = sx * 0.270
            add(kit.plan([(x, z), (x - sx * 0.055, z), (x, z + sz * 0.055)], y + 0.003, y + 0.0058, slot="fabric",
                         bev=0.0006, seg=1))
    add(c.box(-0.150, 0.060, y + 0.004, y + 0.0048, -0.025, 0.250, slot="paper", bev=0).rot("Y", 0.07, (-0.05, 0, 0.11)))
    for i in range(9):
        add(c.box(-0.155 + 0.004 * i, -0.02 - 0.006 * (i % 3), y + 0.0050, y + 0.0054, 0.020 + 0.022 * i,
                  0.023 + 0.022 * i, slot="plastic", bev=0).rot("Y", 0.07, (-0.05, 0, 0.11)))
    # a loose pile of papers
    for i, turn in enumerate((0.20, 0.13, 0.27, 0.16, 0.05, 0.22, 0.12, -0.06)):
        add(c.box(-0.590, -0.380, y + 0.0022 * i, y + 0.0022 * i + 0.0021, -0.140, 0.157, slot="paper", bev=0.0003,
                  seg=1).rot("Y", turn, (-0.485, 0, 0.008)))
    # two books, one on the other
    h = y
    for w, d, t, turn, slot in ((0.175, 0.235, 0.042, -0.18, "fabric"), (0.150, 0.215, 0.030, 0.12, "plastic")):
        cx, cz = 0.485, -0.155
        got = [c.box(cx - w / 2, cx + w / 2, h, h + 0.004, cz - d / 2, cz + d / 2, slot=slot, bev=0.001, seg=1),
               c.box(cx - w / 2, cx + w / 2, h + t - 0.004, h + t, cz - d / 2, cz + d / 2, slot=slot, bev=0.001, seg=1),
               c.box(cx - w / 2, cx - w / 2 + 0.008, h, h + t, cz - d / 2, cz + d / 2, slot=slot, bev=0.003),
               c.box(cx - w / 2 + 0.007, cx + w / 2 - 0.006, h + 0.004, h + t - 0.004, cz - d / 2 + 0.006,
                     cz + d / 2 - 0.006, slot="paper", bev=0.001, seg=1)]
        add(*[q.rot("Y", turn, (cx, 0, cz)) for q in got])
        h += t
    # a mug
    mx, mz = 0.385, 0.075
    add(kit.lathe([(y, 0.0), (y, 0.034), (y + 0.005, 0.038), (y + 0.094, 0.040), (y + 0.097, 0.0375),
                   (y + 0.093, 0.035), (y + 0.012, 0.033), (y + 0.012, 0.0)], (mx, 0, mz), "y", 20, slot="paper", bev=0))
    add(c.tube([(mx + 0.037 + 0.028 * math.sin(math.pi * i / 8), y + 0.050 + 0.028 * math.cos(math.pi * i / 8), mz)
                for i in range(9)], 0.0062, 8, closed=False, slot="paper"))
    # a pot of pencils
    px, pz = -0.355, -0.200
    add(kit.lathe([(y, 0.0), (y, 0.036), (y + 0.006, 0.040), (y + 0.010, 0.036), (y + 0.095, 0.037),
                   (y + 0.100, 0.040), (y + 0.103, 0.036), (y + 0.014, 0.033), (y + 0.014, 0.0)], (px, 0, pz), "y", 18,
                  slot="metal", bev=0))
    for dx, dz, lx, lz in ((-0.012, 0.004, -0.14, 0.05), (0.010, 0.010, 0.12, 0.10), (0.006, -0.012, 0.07, -0.16),
                           (-0.006, -0.008, -0.05, -0.09)):
        got = [kit.cyl(0.0038, y + 0.016, y + 0.165, (px + dx, pz + dz), "y", 6, slot="wood", bev=0),
               kit.lathe([(y + 0.165, 0.0038), (y + 0.180, 0.0)], (px + dx, 0, pz + dz), "y", 6, slot="plastic", bev=0)]
        add(*[q.rot("X", lz, (px + dx, y + 0.05, pz + dz)).rot("Z", -lx, (px + dx, y + 0.05, pz + dz)) for q in got])
    # an ink bottle and a pen
    add(c.box(0.160, 0.215, y, y + 0.040, -0.215, -0.160, slot="plastic", bev=0.008))
    add(kit.lathe([(y + 0.040, 0.014), (y + 0.045, 0.019), (y + 0.062, 0.019), (y + 0.065, 0.015)],
                  (0.1875, 0, -0.1875), "y", 16, slot="metal", bev=0))
    pen = [kit.lathe([(0.105, 0.0), (0.112, 0.005), (0.150, 0.0068), (0.225, 0.0068), (0.233, 0.003), (0.234, 0.0)],
                     (0, y + 0.0110, 0.080), "x", 10, slot="plastic", bev=0),
           kit.cyl(0.0072, 0.178, 0.184, (y + 0.0110, 0.080), "x", 10, slot="metal", bev=0)]
    add(*[q.rot("Y", 0.55, (0.17, 0, 0.080)) for q in pen])


def desk(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"desk_{state}", "desk", state, f"desk_{other}", lootable=True)
    carcass(p)
    for name, (x0, x1, y0, y1, pull, handles, key) in DRAWERS.items():
        k.drawer(p, name, x0, x1, y0, y1, FACE1, 0.520, pull if state == "open" else 0.0, handles, key)
    if state == "closed":
        clutter(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.66, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"desk_closed": lambda: desk("closed"), "desk_open": lambda: desk("open")}
