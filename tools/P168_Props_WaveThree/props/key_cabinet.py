"""The wall key cabinet (S107 batch 35), lootable: `key_cabinet_closed` and `key_cabinet_open`. 0.62 x 0.62 x 0.15 m.

Flat backed against a wall, origin at its own bottom: a steel cabinet with a framed face, a hook board inside
carrying four rows of six numbered hooks, and a door on left-edge hinges carrying a lock plate and pull.
Shut, most hooks hold a tagged key (`clutter`); open, the door stands back and the hooks are bare."""
import math

import common as c
from common import kit

W, H, D = 0.62, 0.62, 0.15
HW, BACK, FRONT = W / 2, -D / 2, D / 2
HINGE_X, HINGE_Z = -0.300, 0.048
OPEN = math.radians(108)
HOOK_COLS = tuple(-0.215 + i * 0.086 for i in range(6))       # -0.215 .. 0.215
HOOK_ROWS = (0.500, 0.385, 0.270, 0.155)


def carcass(p):
    # back plate guarding the wall, side and top/bottom walls, and the pale inside of the back
    p.add("body", c.box(-0.300, 0.300, 0.0, 0.620, BACK, BACK + 0.012, slot="metal", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.282, s * 0.300))
        p.add("body", c.box(x0, x1, 0.0, 0.620, BACK + 0.010, 0.042, slot="metal", bev=0.002, seg=1))
    for y0, y1 in ((0.0, 0.023), (0.597, 0.620)):
        p.add("body", c.box(-0.282, 0.282, y0, y1, BACK + 0.010, 0.042, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.282, 0.282, 0.023, 0.597, BACK + 0.012, BACK + 0.022, slot="enamel", bev=0.001, seg=1))
    # the face frame round the opening, standing proud of the walls
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.258, s * 0.300))
        p.add("body", c.box(x0, x1, 0.0, 0.620, 0.042, 0.055, slot="metal", bev=0.002, seg=1))
    for y0, y1 in ((0.005, 0.045), (0.575, 0.615)):
        p.add("body", c.box(-0.258, 0.258, y0, y1, 0.042, 0.055, slot="metal", bev=0.002, seg=1))
    # hinge knuckles on the door's axis at the left edge, and their leaves on the frame
    for y in (0.170, 0.450):
        p.add("body", kit.lathe([(y - 0.032, 0.009), (y + 0.032, 0.009)], (HINGE_X, 0, HINGE_Z), "y", 12,
                                slot="metal", bev=0))
        p.add("body", c.box(-0.300, -0.268, y - 0.030, y + 0.030, 0.040, 0.052, slot="metal", bev=0.001, seg=1))


def hook_board(p):
    # the board the hooks stand on, its own screws, and a number plate over every hook
    p.add("body", c.box(-0.252, 0.252, 0.075, 0.545, BACK + 0.022, BACK + 0.032, slot="metal", bev=0.001, seg=1))
    for x in (-0.238, 0.238):
        for y in (0.090, 0.530):
            p.add("body", kit.cyl(0.006, BACK + 0.031, BACK + 0.034, (x, y), "z", 10, slot="plastic", bev=0))
    for row in HOOK_ROWS:
        for x in HOOK_COLS:
            # the hook: out from the board, then kicked up at its tip
            p.add("body", kit.cyl(0.0038, BACK + 0.030, 0.012, (x, row), "z", 8, slot="metal", bev=0))
            p.add("body", kit.cyl(0.0038, row - 0.004, row + 0.014, (x, 0.012), "y", 8, slot="metal", bev=0))
            p.add("body", c.box(x - 0.014, x + 0.014, row + 0.024, row + 0.038, BACK + 0.032, BACK + 0.036,
                                slot="paper", bev=0.0005, seg=1))


def door(p):
    d = "door"
    p.add(d, c.box(-0.298, 0.298, 0.020, 0.600, 0.042, 0.062, slot="enamel", bev=0.006, seg=2))
    # a seam frame near the door's edge, and hinge leaves on its back at the hanging edge
    p.add(d, c.frame_loft(-0.255, 0.255, 0.065, 0.555,
                          [(0.0, 0.061), (0.005, 0.064), (0.012, 0.064), (0.015, 0.061)], slot="plastic"))
    for y in (0.170, 0.450):
        p.add(d, c.box(-0.298, -0.268, y - 0.030, y + 0.030, 0.040, 0.044, slot="metal", bev=0.001, seg=1))
    # the lock plate at the right edge: escutcheon, keyhole, knob and pull recess
    p.add(d, c.box(0.225, 0.275, 0.275, 0.345, 0.062, 0.068, slot="metal", bev=0.003))
    p.add(d, kit.cyl(0.016, 0.068, 0.073, (0.250, 0.310), "z", 14, slot="plastic", bev=0.001))
    p.add(d, c.disc((0.250, 0.312, 0.0735), "+z", 0.0055, 10, slot="plastic"))
    p.add(d, c.box(0.2482, 0.2518, 0.300, 0.310, 0.073, 0.074, slot="plastic", bev=0))
    p.add(d, kit.cyl(0.010, 0.062, 0.075, (0.272, 0.310), "z", 12, slot="metal", bev=0.001))
    # a plain maker's plate low on the door (no text)
    p.add(d, c.box(-0.060, 0.060, 0.085, 0.115, 0.062, 0.0645, slot="paper", bev=0.001, seg=1))


def keys(p):
    # sixteen tagged keys still on their hooks when shut: ring, tag and blade below each hook
    taken = [(r, ci) for r in range(4) for ci in range(6) if (r * 6 + ci) % 4 != 3]
    for r, ci in taken:
        x, y = HOOK_COLS[ci], HOOK_ROWS[r]
        ring_pts = [(x + 0.009 * math.cos(2 * math.pi * i / 8), y - 0.006,
                     0.014 + 0.009 * math.sin(2 * math.pi * i / 8)) for i in range(8)]
        # the ring is drawn in the x-z plane about the hook's tip; the tag hangs below it
        p.add("clutter", c.tube(ring_pts, 0.0022, 6, closed=True, slot="metal"))
        p.add("clutter", c.box(x - 0.013, x + 0.013, y - 0.058, y - 0.018, 0.010, 0.014, slot="paper",
                               bev=0.001, seg=1))
        blade = c.box(x - 0.004, x + 0.004, y - 0.082, y - 0.058, 0.011, 0.0135, slot="metal", bev=0.0005, seg=1)
        p.add("clutter", blade.rot("Z", 0.12 if ci % 2 else -0.08, (x, y - 0.058, 0.012)))


def key_cabinet(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"key_cabinet_{state}", "key_cabinet", state, f"key_cabinet_{other}", lootable=True)
    carcass(p)
    hook_board(p)
    door(p)
    p.hinge("door", (HINGE_X, 0.0, HINGE_Z), -OPEN if state == "open" else 0.0)
    if state == "closed":
        keys(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.250, 0.310, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"key_cabinet_closed": lambda: key_cabinet("closed"),
            "key_cabinet_open": lambda: key_cabinet("open")}
