"""The reception brochure rack (S107 batch 34), not lootable: `brochure_rack`. 0.92 x 1.20 x 0.12 m.

Wall hung in reception, flat backed, so the origin is at its own bottom and the room lifts it: a back board with a
header strip, three rows of three pockets. Each pocket is a slanted shelf with a low front lip, and a folded
brochure stands in it leaning back, its top proud of the lip."""

import math

import common as c
from common import kit

W, H, D = 0.92, 1.20, 0.12
HW, BACK, FRONT = W / 2, -D / 2, D / 2
ROWS = (0.145, 0.495, 0.845)          # the shelf each row stands on
TILT = -0.16                         # the brochures lean back going up (rotation about x)
SLOTS = ("paper", "fabric", "plastic", "enamel")


def board(p):
    p.add("body", c.box(-HW, HW, 0.0, H, BACK, BACK + 0.016, slot="metal", bev=0.004, seg=1))
    # the header strip across the top, and the frame round the board's face
    p.add("body", c.box(-0.390, 0.390, 1.075, 1.155, BACK + 0.016, BACK + 0.022, slot="enamel", bev=0.003, seg=1))
    for i in range(6):
        x = -0.300 + 0.120 * i
        p.add("body", c.box(x - 0.038, x + 0.038, 1.108, 1.114, BACK + 0.022, BACK + 0.024, slot="plastic", bev=0))
    p.add("body", c.frame_loft(-HW + 0.030, HW - 0.030, 0.030, H - 0.030,
                               [(0.0, BACK + 0.014), (0.004, BACK + 0.018), (0.010, BACK + 0.018),
                                (0.012, BACK + 0.014)], slot="plastic"))
    # the corner screws
    for x in (-0.415, 0.415):
        for y in (0.040, 1.160):
            p.add("body", kit.lathe([(0.0, 0.007), (0.002, 0.006), (0.0035, 0.0)], (x, y, BACK + 0.015), "z", 10,
                                    slot="metal", bev=0))


def pocket(p, y):
    # the shelf each row stands on, its low front lip and the dividers between pockets
    p.add("body", c.box(-0.420, 0.420, y, y + 0.016, BACK + 0.016, 0.045, slot="metal", bev=0.003, seg=1))
    lip = c.box(-0.420, 0.420, y + 0.010, y + 0.082, 0.030, 0.042, slot="plastic", bev=0.003, seg=1)
    p.add("body", lip.rot("X", TILT, (0.0, y + 0.010, 0.036)))
    for x in (-0.420, -0.142, 0.142, 0.420):
        p.add("body", c.box(x - 0.006, x + 0.006, y + 0.016, y + 0.150, BACK + 0.016, 0.026, slot="metal",
                            bev=0.002, seg=1))


def brochure(p, x, y, slot, h, yaw):
    # a folded leaflet stood in the pocket: cover, a printed panel low on it, foot behind the lip
    w, t = 0.235, 0.014
    cy = y + 0.016 + h / 2 + 0.028
    got = [c.box(x - w / 2, x + w / 2, cy - h / 2, cy + h / 2, 0.004, 0.004 + t, slot=slot, bev=0.0015, seg=1),
           c.box(x - w * 0.36, x + w * 0.36, cy - h * 0.05, cy + h * 0.30, 0.004 + t, 0.004 + t + 0.0018,
                 slot="enamel" if slot != "enamel" else "fabric", bev=0),
           c.box(x - w * 0.36, x + w * 0.36, cy + h * 0.34, cy + h * 0.42, 0.004 + t, 0.004 + t + 0.0018,
                 slot="plastic" if slot != "plastic" else "paper", bev=0)]
    for q in got:
        q.rot("Y", yaw, (x, cy, 0.011))
        q.rot("X", TILT, (x, y + 0.016, 0.011))
    p.add("body", *got)


def brochure_rack():
    p = c.Prop("brochure_rack", "brochure_rack")
    board(p)
    for ri, y in enumerate(ROWS):
        pocket(p, y)
        for ci, x in enumerate((-0.281, 0.0, 0.281)):
            brochure(p, x, y, SLOTS[(ri * 3 + ci) % 4], 0.285 + 0.012 * ((ri + ci) % 3),
                     (0.05, -0.04, 0.03)[ci])
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.60, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"brochure_rack": brochure_rack}
