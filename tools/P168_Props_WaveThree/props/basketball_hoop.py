"""The basketball hoop (S107 batch 45), not lootable: `basketball_hoop`. 1.83 x 1.50 x 0.95 m.

Wall mounted in the school gym: the origin is at the net's bottom and the
room lifts it (the rim sits 0.44 m above the origin, so a 3.05 m rim puts
the origin at 2.61 m). A tiled enamel backboard in a steel border with a
shooter's square painted over the rim, two support arms reaching back to
a bolted wall plate, the steel rim ring on its bracket, and a cord net
zigzagging down from the rim to a small bottom ring."""
import math

import common as c
from common import kit

W, H, D = 1.83, 1.50, 0.95
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BOARD_Y0, BOARD_Y1 = 0.420, 1.480
BOARD_F = -0.020                  # the board's front face
RIM_Y, RIM_Z, RIM_R = 0.440, 0.200, 0.225


def board(p):
    # the board in horizontal enamel tiles over a dark core, seams at the tile edges
    p.add("body", c.box(-HW, HW, BOARD_Y0, BOARD_Y1, BOARD_F - 0.055, BOARD_F, slot="plastic", bev=0.002,
                        seg=1))
    span = BOARD_Y1 - BOARD_Y0
    rows = (BOARD_Y0, BOARD_Y0 + span / 3, BOARD_Y0 + 2 * span / 3, BOARD_Y1)
    for j in range(3):
        y0, y1 = rows[j] + 0.005, rows[j + 1] - 0.005
        for xa, xb in ((-HW, 0.0), (0.0, HW)):
            p.add("body", c.box(xa + 0.005, xb - 0.005, y0, y1, BOARD_F, BOARD_F + 0.012, slot="enamel",
                                bev=0.001, seg=1))
    # the steel border round the board's face
    for a, b, ya, yb in ((-HW, HW, BOARD_Y1 - 0.060, BOARD_Y1), (-HW, HW, BOARD_Y0, BOARD_Y0 + 0.060),
                         (-HW, -HW + 0.060, BOARD_Y0, BOARD_Y1), (HW - 0.060, HW, BOARD_Y0, BOARD_Y1)):
        p.add("body", c.box(a, b, ya, yb, BOARD_F + 0.010, BOARD_F + 0.022, slot="metal", bev=0.002, seg=1))
    # the shooter's square: an outline over the rim, its bottom edge at rim height
    sx, sy0, sy1 = 0.295, RIM_Y, RIM_Y + 0.450
    for a, b, ya, yb in ((-sx, sx, sy1 - 0.035, sy1), (-sx, -sx + 0.035, sy0, sy1), (sx - 0.035, sx, sy0, sy1),
                         (-sx, sx, sy0, sy0 + 0.035)):
        p.add("body", c.box(a, b, ya, yb, BOARD_F + 0.012, BOARD_F + 0.018, slot="plastic", bev=0.001, seg=1))


def mount(p):
    # the wall plate at the back, bolted, and the arms reaching forward to the board
    p.add("body", c.box(-0.300, 0.300, 0.820, 1.460, BACK, BACK + 0.060, slot="metal", bev=0.004, seg=1))
    for x, y in ((-0.230, 0.900), (0.230, 0.900), (-0.230, 1.380), (0.230, 1.380)):
        p.add("body", kit.cyl(0.018, BACK + 0.058, BACK + 0.075, (x, y), "z", 12, slot="plastic", bev=0.001))
    for sx in (-1, 1):
        p.add("body", c.box(sx * 0.220 - 0.030, sx * 0.220 + 0.030, 1.200, 1.260, BACK + 0.060, BOARD_F - 0.040,
                            slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(sx * 0.220 - 0.030, sx * 0.220 + 0.030, 0.560, 0.620, BACK + 0.060, BOARD_F - 0.040,
                            slot="metal", bev=0.002, seg=1))
        # diagonal braces from the plate's lower corners up to the board's back
        p.add("body", c.tube([(sx * 0.220, 0.880, BACK + 0.070), (sx * 0.300, 1.080, -0.200),
                              (sx * 0.320, 1.240, BOARD_F - 0.045)], 0.016, 8, closed=False, slot="metal"))


def rim(p):
    # the bracket from the board to the rim's back edge, and the rim ring itself
    p.add("body", c.box(-0.060, 0.060, RIM_Y - 0.035, RIM_Y + 0.045, BOARD_F, RIM_Z - RIM_R + 0.030,
                        slot="metal", bev=0.002, seg=1))
    pts = [(RIM_R * math.cos(2 * math.pi * i / 24), RIM_Y, RIM_Z + RIM_R * math.sin(2 * math.pi * i / 24))
           for i in range(24)]
    p.add("body", c.tube(pts, 0.016, 10, closed=True, slot="metal"))
    # the net: twelve cords zigzagging from the rim down to the bottom ring
    n = 12
    for i in range(n):
        a0 = 2 * math.pi * i / n
        a1 = a0 + math.pi / n
        a2 = a0 + 2 * math.pi / n
        p.add("body", c.tube([(RIM_R * math.cos(a0), RIM_Y - 0.010, RIM_Z + RIM_R * math.sin(a0)),
                              (0.170 * math.cos(a1), 0.235, RIM_Z + 0.170 * math.sin(a1)),
                              (0.128 * math.cos(a2), 0.006, RIM_Z + 0.128 * math.sin(a2))],
                             0.0055, 5, closed=False, slot="enamel"))
    ring = [(0.128 * math.cos(2 * math.pi * i / 16), 0.005, RIM_Z + 0.128 * math.sin(2 * math.pi * i / 16))
            for i in range(16)]
    p.add("body", c.tube(ring, 0.005, 6, closed=True, slot="enamel"))


def basketball_hoop():
    p = c.Prop("basketball_hoop", "basketball_hoop")
    board(p)
    mount(p)
    rim(p)
    p.anchors["front"] = (0.0, RIM_Y, FRONT + 0.35)
    p.anchors["interact"] = (0.0, RIM_Y, RIM_Z)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"basketball_hoop": basketball_hoop}
