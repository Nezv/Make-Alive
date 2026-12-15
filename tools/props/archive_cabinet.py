"""The archive cabinet (S107 batch 49), lootable: `archive_cabinet_closed` and `archive_cabinet_open`.
1.00 x 1.90 x 0.45 m.

A tall steel cabinet for the police records room, flat backed: a plinth, a boarded back, three shelves
and a pair of steel doors with stiffened panels, vertical pull handles and hinge knuckles at the outer
edges, under a plain top slab. Full, archive boxes and files stand on the shelves (`boxes`); searched,
the doors are back and the shelves are bare. Steel double doors, not the open `archive_shelving`, the
timber `cabinet` or the `filing_cabinet` drawers."""
import math

import common as c
from common import kit

W, H, D = 1.00, 1.90, 0.45
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE0, FACE1 = 0.150, 0.175          # the carcass front and the face frame's front
Y0, Y1 = 0.090, 1.840                # between plinth and top slab
OX = 0.425                           # half the door opening
HINGE_X, HINGE_Z = 0.445, 0.190
HINGE_YS = (0.350, 0.950, 1.550)
SHELVES = (0.520, 0.990, 1.460)      # their undersides
OPEN = math.radians(105)


def carcass(p):
    for i in range(3):
        x = -0.460 + i * 0.920 / 3
        p.add("body", c.box(x, x + 0.920 / 3 - 0.003, 0.0, Y0, BACK + 0.015, FACE0 - 0.020, slot="metal",
                            bev=0.003, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.455, s * HW))
        p.add("body", c.box(x0, x1, Y0, Y1, BACK, FACE0, slot="metal", bev=0.004, seg=2))
        fx0, fx1 = sorted((s * OX, s * HW))
        p.add("body", c.box(fx0, fx1, Y0, Y1, FACE0, FACE1, slot="metal", bev=0.002, seg=1))
        for y in HINGE_YS:
            p.add("body", kit.lathe([(-0.040, 0.012), (0.040, 0.012)], (s * HINGE_X, y, HINGE_Z), "y", 10,
                                    slot="metal", bev=0))
    for i in range(5):               # the boarded back, its outer face on the wall plane
        x = -0.455 + i * 0.910 / 5
        p.add("body", c.box(x, x + 0.910 / 5 - 0.003, Y0, Y1, BACK, BACK + 0.014, slot="metal", bev=0.0015,
                            seg=1))
    p.add("body", c.box(-0.455, 0.455, Y0, Y0 + 0.022, BACK + 0.014, FACE0, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.455, 0.455, Y1 - 0.022, Y1, BACK + 0.014, FACE0, slot="metal", bev=0.002, seg=1))
    for y0, y1 in ((Y0, 0.150), (1.790, Y1)):
        p.add("body", c.box(-OX, OX, y0, y1, FACE0, FACE1, slot="metal", bev=0.002, seg=1))
    for i in range(3):               # the plain top slab over the carcass
        x = -HW + i * W / 3
        p.add("body", c.box(x, x + W / 3 - 0.003, Y1, H, BACK, 0.200, slot="metal", bev=0.004, seg=1))
    # the lock escutcheon in the right face stile at handle height
    p.add("body", kit.lathe([(FACE1 - 0.002, 0.016), (FACE1 + 0.004, 0.012)], (0.465, 1.050, 0), "z", 14,
                            slot="plastic", bev=0))


def shelves(p):
    for i, y in enumerate(SHELVES):
        name = f"shelf_{i + 1}"
        for j in range(2):
            x = -0.452 + j * 0.904 / 2
            p.add(name, c.box(x, x + 0.904 / 2 - 0.003, y, y + 0.024, BACK + 0.016, FACE0 - 0.006,
                              slot="metal", bev=0.002, seg=1))
        for s in (-1, 1):
            x0, x1 = sorted((s * 0.440, s * 0.455))
            p.add(name, c.box(x0, x1, y - 0.020, y, BACK + 0.016, FACE0 - 0.006, slot="metal", bev=0.0015,
                              seg=1))


def door(p, name, s):
    gx0, gx1 = 0.004, 0.420
    x0, x1 = sorted((s * gx0, s * gx1))
    y0, y1 = 0.158, 1.782
    zb, zf = FACE1, 0.198
    # the door slab in tiles two across and three up, with a stiffener bar down each tile edge
    for ya, yb in ((y0, 0.700), (0.705, 1.245), (1.250, y1)):
        for xa, xb in ((x0, (x0 + x1) / 2), ((x0 + x1) / 2 + 0.003, x1)):
            p.add(name, c.box(xa, xb, ya, yb, zb, zf, slot="metal", bev=0.0025, seg=1))
    for xa, xb in ((x0, x0 + 0.030), (x1 - 0.030, x1)):
        p.add(name, c.box(xa, xb, y0, y1, zf, zf + 0.006, slot="metal", bev=0.0015, seg=1))
    # hinge leaves on the back of the hanging edge
    for y in HINGE_YS:
        a, b = sorted((s * (gx1 - 0.028), s * (gx1 - 0.002)))
        p.add(name, c.box(a, b, y - 0.036, y + 0.036, zb - 0.002, zb + 0.002, slot="plastic", bev=0.0005,
                          seg=1))
    # the vertical pull handle by the meeting edge, on two bosses
    hx = s * 0.052
    for y in (0.960, 1.120):
        p.add(name, kit.cyl(0.009, zf - 0.002, zf + 0.016, (hx, y), "z", 10, slot="metal", bev=0.001))
    p.add(name, kit.cyl(0.011, 0.955, 1.125, (hx, zf + 0.016), "y", 12, slot="metal", bev=0.001))


def archive_box(p, x, y, z, w, h, d, slot="paper"):
    p.add("boxes", c.box(x - w / 2, x + w / 2, y, y + h, z - d / 2, z + d / 2, slot=slot, bev=0.003, seg=1))
    p.add("boxes", c.box(x - w / 2 - 0.003, x + w / 2 + 0.003, y + h - 0.040, y + h, z + d / 2 - 0.045,
                         z + d / 2 + 0.003, slot="wood", bev=0.001, seg=1))
    p.add("boxes", c.box(x - 0.060, x + 0.060, y + h * 0.30, y + h * 0.48, z + d / 2 - 0.001, z + d / 2 + 0.003,
                         slot="enamel", bev=0, seg=1))


def contents(p):
    # on the floor of the carcass and on each shelf: archive boxes, two to a level
    levels = [Y0 + 0.022] + [y + 0.024 for y in SHELVES]
    for li, y in enumerate(levels):
        hh = 0.330 if li < 2 else 0.290
        archive_box(p, -0.225, y, -0.030, 0.420, hh, 0.310, "paper" if li % 2 else "wood")
        archive_box(p, 0.225, y, -0.030, 0.420, hh, 0.310, "paper")
    # a stack of files standing on the top shelf between the boxes
    for i in range(5):
        x = -0.060 + i * 0.030
        p.add("boxes", c.box(x - 0.012, x + 0.012, SHELVES[2] + 0.024, SHELVES[2] + 0.290, -0.150, 0.050,
                             slot="paper" if i % 2 else "fabric", bev=0.001, seg=1))


def archive_cabinet(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"archive_cabinet_{state}", "archive_cabinet", state, f"archive_cabinet_{other}",
               lootable=True)
    carcass(p)
    shelves(p)
    for name, s, swing in (("door_l", -1, -OPEN), ("door_r", 1, OPEN)):
        door(p, name, s)
        p.hinge(name, (s * HINGE_X, 0.0, HINGE_Z), swing if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 1.04, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"archive_cabinet_closed": lambda: archive_cabinet("closed"),
            "archive_cabinet_open": lambda: archive_cabinet("open")}
