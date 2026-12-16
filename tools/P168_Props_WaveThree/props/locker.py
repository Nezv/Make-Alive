"""The steel locker bank (S107), lootable: `locker_closed` and `locker_open`. 0.90 x 1.80 x 0.40 m.

Three full-height compartments in a steel carcass on a recessed plinth, a sloping top, a boarded back and a shelf
and hook in each: three louvred doors with a recessed handle and a blank number plate. Shut, folded clothes and
boxes are inside (`clutter`); open, the doors stand open, the lockers bare."""

import math

import common as c
from common import kit

W, H, D = 0.90, 1.80, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2
Y0, Y1 = 0.085, 1.720
FACE = 0.165                       # the carcass front; the doors lie on it
DOOR_Z0, DOOR_Z1 = 0.172, 0.194
DOORS = ((-0.43, -0.15), (-0.14, 0.14), (0.15, 0.43))   # (left edge, right edge) of each door
OPEN = math.radians(112)


def carcass(p):
    p.add("body", c.box(-0.440, 0.440, 0.0, Y0, BACK + 0.010, 0.130, slot="plastic", bev=0.004))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.430, s * HW))
        # side boxes in bands at the door bands' heights, so their tall faces cannot paint across the
        # contents shut inside (and vice versa)
        for ya, yb in ((Y0, 0.300), (0.300, 0.550), (0.550, 0.800), (0.800, 0.935), (0.935, 1.085),
                       (1.085, 1.400), (1.400, 1.560), (1.560, Y1)):
            p.add("body", c.box(x0, x1, ya, yb, BACK, DOOR_Z0, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.430, 0.430, Y0, Y0 + 0.018, BACK + 0.010, FACE, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.430, 0.430, Y1 - 0.018, Y1, BACK + 0.010, FACE, slot="metal", bev=0.002, seg=1))
    # the sloping rain top
    prof = [(0.175, Y1), (0.175, 1.755, 0.008), (-0.190, 1.795, 0.008), (BACK, 1.795), (BACK, Y1)]
    p.add("body", kit.prism(prof, -HW, HW, slot="metal", bev=0.004, seg=2))
    p.add("body", c.box(-HW, HW, 1.735, 1.760, BACK, -0.185, slot="metal", bev=0.002, seg=1))
    # a boarded back, dividers and a shelf and hook in each compartment
    n = 6
    bw = 0.86 / n
    for i in range(n):
        x = -0.430 + i * bw
        p.add("body", c.box(x, x + bw, Y0, Y1, BACK, BACK + 0.010, slot="metal", bev=0.002, seg=1))
    for x in (-0.145, 0.145):
        for ya, yb in ((Y0, 0.300), (0.300, 0.550), (0.550, 0.800), (0.800, 0.935), (0.935, 1.085),
                       (1.085, 1.400), (1.400, 1.560), (1.560, Y1)):
            p.add("body", c.box(x - 0.008, x + 0.008, ya, yb, BACK + 0.010, FACE, slot="metal", bev=0.002,
                                seg=1))
    for cx in (-0.29, 0.0, 0.29):
        p.add("body", c.box(cx - 0.135, cx + 0.135, 1.350, 1.368, BACK + 0.012, 0.120, slot="metal", bev=0.002, seg=1))
        leg = kit.cyl(0.007, BACK + 0.012, BACK + 0.062, (cx, 1.335), "z", 8, slot="metal", bev=0.001)
        p.add("body", leg)
        p.add("body", c.box(cx - 0.006, cx + 0.006, 1.295, 1.360, BACK + 0.055, BACK + 0.062, slot="metal",
                            bev=0.001, seg=1))


def door(p, name, idx):
    x0, x1 = DOORS[idx]
    cx = (x0 + x1) / 2
    # the door in horizontal bands, one centred on each detail group (louvres, handle, plate): one tall
    # door slab paints its triangles across the louvres and across the folded clothes shut inside. The
    # louvre bands are grids on the slits' own edges, so each slit lies on a tile of its footprint
    for ya, yb in ((0.300, 0.550), (0.550, 0.800), (0.800, 0.935), (0.935, 1.085), (1.085, 1.400),
                   (1.400, 1.560)):
        p.add(name, c.box(x0, x1, ya, yb, DOOR_Z0, DOOR_Z1, slot="metal", bev=0.002, seg=1))
    for ys in ((0.110, 0.165, 0.179, 0.200, 0.214, 0.235, 0.249, 0.300),
               (1.560, 1.585, 1.599, 1.620, 1.634, 1.655, 1.669, 1.720)):
        for xa, xb in ((x0, cx - 0.085), (cx - 0.085, cx + 0.085), (cx + 0.085, x1)):
            for ya, yb in zip(ys, ys[1:]):
                p.add(name, c.box(xa, xb, ya, yb, DOOR_Z0, DOOR_Z1, slot="metal", bev=0, seg=1))
    # louvre slits top and bottom, standing just proud of the face so they show
    for y in (1.585, 1.620, 1.655):
        p.add(name, c.box(cx - 0.085, cx + 0.085, y, y + 0.014, DOOR_Z1 - 0.001, DOOR_Z1 + 0.0025,
                          slot="plastic", bev=0.0008, seg=1))
    for y in (0.165, 0.200, 0.235):
        p.add(name, c.box(cx - 0.085, cx + 0.085, y, y + 0.014, DOOR_Z1 - 0.001, DOOR_Z1 + 0.0025,
                          slot="plastic", bev=0.0008, seg=1))
    # the recessed handle at the opening edge, the latch lever in it, and the number plate
    hx = x1 - 0.028 if idx < 2 else x0 + 0.028
    p.add(name, c.box(hx - 0.022, hx + 0.022, 0.960, 1.060, DOOR_Z1 - 0.001, DOOR_Z1 + 0.003, slot="plastic",
                      bev=0.002, seg=1))
    p.add(name, c.box(hx - 0.007, hx + 0.007, 0.985, 1.035, DOOR_Z1 + 0.002, DOOR_Z1 + 0.006, slot="metal",
                      bev=0.001, seg=1))
    p.add(name, c.box(cx - 0.028, cx + 0.028, 1.470, 1.515, DOOR_Z1 - 0.001, DOOR_Z1 + 0.002, slot="enamel",
                      bev=0.001, seg=1))
    # hinge leaves let into the back of the hanging edge
    for y in (0.340, 1.500):
        if idx < 2:
            a, b = x0 + 0.002, x0 + 0.026
        else:
            a, b = x1 - 0.026, x1 - 0.002
        p.add(name, c.box(a, b, y - 0.032, y + 0.032, DOOR_Z0 - 0.002, DOOR_Z0 + 0.002, slot="metal",
                          bev=0.0005, seg=1))


def hinges(p):
    for idx, (x0, x1) in enumerate(DOORS):
        hx = x0 + 0.001 if idx < 2 else x1 - 0.001
        for y in (0.340, 1.500):
            p.add("body", kit.lathe([(-0.034, 0.0075), (0.034, 0.0075)], (hx, y, DOOR_Z0 + 0.006), "y", 10,
                                    slot="metal", bev=0))


def contents(p):
    for i, cx in enumerate((-0.29, 0.0, 0.29)):
        # folded clothes on the floor, a box on the shelf, shoes under the shelf
        for k, (slot, tw) in enumerate((("fabric", 0.032), ("enamel", 0.028), ("fabric", 0.034))):
            p.add("clutter", c.box(cx - 0.095, cx + 0.095, 0.103 + sum((0.032, 0.028, 0.034)[:k]),
                                   0.103 + sum((0.032, 0.028, 0.034)[:k]) + tw, -0.145, 0.095, slot=slot,
                                   bev=0.006, seg=1))
        p.add("clutter", c.box(cx - 0.105, cx + 0.105, 1.368, 1.368 + 0.150 + 0.018 * (i % 2), -0.150, 0.080,
                               slot="paper", bev=0.003, seg=1))
        p.add("clutter", c.box(cx - 0.105, cx + 0.105, 1.368 + 0.182 + 0.018 * (i % 2),
                               1.368 + 0.242, -0.150, 0.080, slot="wood", bev=0.003, seg=1))
        for sx in (-1, 1):
            p.add("clutter", c.box(cx + sx * 0.055 - 0.032, cx + sx * 0.055 + 0.032, 0.103, 0.200,
                                   -0.020, 0.130, slot="plastic", bev=0.008, seg=2))


def locker(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"locker_{state}", "locker", state, f"locker_{other}", lootable=True)
    carcass(p)
    hinges(p)
    for idx in range(3):
        name = f"door_{idx + 1}"
        door(p, name, idx)
        x0, x1 = DOORS[idx]
        if idx < 2:
            pivot, swing = (x0 + 0.001, 0.0, DOOR_Z0 + 0.006), -OPEN
        else:
            pivot, swing = (x1 - 0.001, 0.0, DOOR_Z0 + 0.006), OPEN
        p.hinge(name, pivot, swing if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"locker_closed": lambda: locker("closed"), "locker_open": lambda: locker("open")}
