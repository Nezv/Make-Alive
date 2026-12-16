"""The evidence locker (S107 batch 50), lootable: `evidence_locker_closed` and
`evidence_locker_open`. 0.90 x 1.80 x 0.42 m.

A property locker cabinet against the custody wall, flat backed: a steel
carcass divided into six small compartments, two doors wide by three tall,
each door with its own latch, pull and blank number plate. Shut, a tagged
parcel sits in the top-right compartment (`clutter`); open, that one door
stands wide on its hinges and its compartment is bare, the other five shut.
The bank of six small doors sets it apart from the tall single-door
`locker` and `gun_locker`."""
import math

import common as c
from common import kit

W, H, D = 0.90, 1.80, 0.42
HW, BACK, FRONT = W / 2, -D / 2, D / 2
Y0, Y1 = 0.080, 1.720               # the compartment bank between plinth and top
FACE = 0.150                        # carcass front, behind the doors
DOOR_Z0, DOOR_Z1 = 0.158, 0.185
COLS = ((-0.425, -0.008), (0.008, 0.425))
ROWS = ((0.110, 0.630), (0.660, 1.180), (1.210, 1.690))
OPEN = math.radians(102)


def carcass(p):
    p.add("body", c.box(-0.430, 0.430, 0.0, Y0, BACK + 0.015, 0.120, slot="plastic", bev=0.004, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.425, s * HW))
        for ya, yb in ((Y0, 0.650), (0.650, 1.200), (1.200, Y1)):
            p.add("body", c.box(x0, x1, ya, yb, BACK, FACE, slot="metal", bev=0.002, seg=1))
    for ya, yb in ((Y0, Y0 + 0.025), (Y1 - 0.025, Y1)):
        p.add("body", c.box(-0.425, 0.425, ya, yb, BACK, FACE, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, Y1, H, BACK, FACE + 0.010, slot="metal", bev=0.004, seg=1))
    # the boarded back, tiled by compartment row
    for ya, yb in ROWS:
        for a, b in COLS:
            p.add("body", c.box(a, b, ya, yb, BACK, BACK + 0.014, slot="metal", bev=0.001, seg=1))
            p.add("body", c.box(a + 0.004, b - 0.004, ya + 0.004, yb - 0.004, BACK + 0.014, BACK + 0.024,
                                slot="enamel", bev=0.001, seg=1))
    # compartment dividers: the centre post and the two shelf boards
    p.add("body", c.box(-0.008, 0.008, Y0 + 0.025, Y1 - 0.025, BACK + 0.014, FACE,
                        slot="metal", bev=0.001, seg=1))
    for y in (0.630, 1.180):
        p.add("body", c.box(-0.425, 0.425, y, y + 0.030, BACK + 0.014, FACE, slot="metal",
                            bev=0.001, seg=1))
    # hinge knuckles on each door's outer edge line at the front
    for ci, (cx0, cx1) in enumerate(COLS):
        hx = cx0 - 0.002 if ci == 0 else cx1 + 0.002
        for ra, rb in ROWS:
            for yy in ((ra + rb) / 2 - 0.160, (ra + rb) / 2 + 0.160):
                p.add("body", kit.cyl(0.013, yy - 0.040, yy + 0.040, (hx, DOOR_Z0 + 0.008), "y", 10,
                                      slot="metal", bev=0.001))


def door(p, ci, ri, swinging):
    """One small compartment door. `swinging` is the top-right door that opens."""
    name = "door_tr" if swinging else f"door_{ci}_{ri}"
    cx0, cx1 = COLS[ci]
    y0, y1 = ROWS[ri]
    x0, x1 = cx0 + 0.003, cx1 - 0.003
    ya, yb = y0 + 0.003, y1 - 0.003
    # the slab in two tiles split at the latch height, with a pressed border frame
    my = (ya + yb) / 2
    for a, b in ((ya, my), (my, yb)):
        p.add(name, c.box(x0, x1, a, b, DOOR_Z0, DOOR_Z1, slot="metal", bev=0.002, seg=1))
    for a, b, zz0, zz1 in ((x0 + 0.025, x0 + 0.043, ya + 0.025, yb - 0.025),
                           (x1 - 0.043, x1 - 0.025, ya + 0.025, yb - 0.025),
                           (x0 + 0.025, x1 - 0.025, ya + 0.025, ya + 0.043),
                           (x0 + 0.025, x1 - 0.025, yb - 0.043, yb - 0.025)):
        if zz1 - zz0 < 0.01:
            continue
        if b - a < 0.01:
            continue
        # verticals use (x range, y range) as given; horizontals the same box call rotated by range swap below
        p.add(name, c.box(a, b, zz0, zz1, DOOR_Z1 - 0.001, DOOR_Z1 + 0.006, slot="plastic",
                          bev=0.001, seg=1))
    # latch, pull handle and blank number plate at the opening edge
    lx = x1 - 0.045 if ci == 0 else x0 + 0.045
    p.add(name, c.box(lx - 0.028, lx + 0.028, my - 0.075, my + 0.075, DOOR_Z1 - 0.001, DOOR_Z1 + 0.008,
                      slot="plastic", bev=0.002, seg=1))
    p.add(name, kit.cyl(0.010, DOOR_Z1 + 0.006, DOOR_Z1 + 0.018, (lx, my + 0.040), "z", 10,
                        slot="metal", bev=0.001))
    hx = lx + (0.030 if ci == 0 else -0.030)
    p.add(name, kit.cyl(0.008, DOOR_Z1 + 0.006, DOOR_Z1 + 0.018, (hx, my - 0.010), "z", 10,
                        slot="metal", bev=0.001))
    p.add(name, c.box(hx - 0.008, hx + 0.008, my - 0.085, my + 0.010, DOOR_Z1 + 0.016, DOOR_Z1 + 0.024,
                      slot="metal", bev=0.002, seg=1))
    p.add(name, c.box((cx0 + cx1) / 2 - 0.050, (cx0 + cx1) / 2 + 0.050, yb - 0.100, yb - 0.045,
                      DOOR_Z1 - 0.001, DOOR_Z1 + 0.004, slot="enamel", bev=0.001, seg=1))
    # the inner liner of the swinging door, and hinge leaves on its hanging edge
    if swinging:
        p.add(name, c.box(x0 + 0.030, x1 - 0.030, ya + 0.030, yb - 0.030, DOOR_Z0 - 0.012, DOOR_Z0 - 0.002,
                          slot="enamel", bev=0.001, seg=1))
        for yy in ((ya + yb) / 2 - 0.160, (ya + yb) / 2 + 0.160):
            p.add(name, c.box(x1 - 0.005, x1 + 0.006, yy - 0.035, yy + 0.035, DOOR_Z0 - 0.002, DOOR_Z0 + 0.008,
                              slot="metal", bev=0.001, seg=1))
    return name


def parcel(p):
    # a tagged paper parcel in the top-right compartment, shut
    cx0, cx1 = COLS[1]
    y0, y1 = ROWS[2]
    cx = (cx0 + cx1) / 2
    p.add("clutter", c.box(cx - 0.150, cx + 0.150, y0 + 0.035, y0 + 0.275, -0.110, 0.075,
                           slot="paper", bev=0.005, seg=1))
    p.add("clutter", c.box(cx - 0.008, cx + 0.008, y0 + 0.035, y0 + 0.275, 0.073, 0.079,
                           slot="plastic", bev=0.001, seg=1))
    p.add("clutter", c.box(cx - 0.150, cx + 0.150, y0 + 0.150, y0 + 0.162, 0.073, 0.079,
                           slot="plastic", bev=0.001, seg=1))
    p.add("clutter", c.box(cx + 0.020, cx + 0.080, y0 + 0.100, y0 + 0.145, 0.074, 0.079,
                           slot="enamel", bev=0.001, seg=1))


def evidence_locker(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"evidence_locker_{state}", "evidence_locker", state, f"evidence_locker_{other}",
               lootable=True)
    carcass(p)
    for ri in range(3):
        for ci in range(2):
            swinging = (ci == 1 and ri == 2)
            name = door(p, ci, ri, swinging)
            if swinging:
                hx = COLS[1][1] + 0.002
                p.hinge(name, (hx, 0.0, DOOR_Z0 + 0.008), OPEN if state == "open" else 0.0, axis="y")
    if state == "closed":
        parcel(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.380, 1.450, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"evidence_locker_closed": lambda: evidence_locker("closed"),
            "evidence_locker_open": lambda: evidence_locker("open")}
