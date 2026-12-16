"""The folding chair (S107 batch 47), not lootable: `folding_chair`. 0.46 x 0.92 x 0.54 m.

Open and standing in the school assembly hall: padded seat and backrest panels on a tubular steel frame, each
side an X of bent tubes crossing at a pivot bolt below the seat - one tube from the front foot through the
crossing to the seat's rear edge and on up as the backrest upright, the other from the rear foot through the
crossing to the seat's front edge and bent back under the tray - with stretchers, foot caps and pivot bolts."""
import math

import common as c
from common import kit

W, H, D = 0.46, 0.92, 0.54
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SX = 0.200                       # the side frames' centre planes
SEAT_Y = 0.460


def side_frames(p):
    for s in (-1, 1):
        x = s * SX
        # one bent tube a side: from the front foot diagonally up-back through the crossing to the seat's
        # rear edge, then on up as the backrest upright - the X that makes it a folding chair, not a plain one
        diag = [(0.210, 0.030), (0.020, 0.240), (-0.150, SEAT_Y), (-0.190, 0.680), (-0.220, 0.905)]
        p.add("body", kit.sweep(diag, 0.034, 0.024, x=x, slot="metal", bev=0.002, seg=1))
        # the other tube: from the rear foot up-forward through the same crossing to the seat's front edge,
        # then bent back under the seat tray
        cross = [(-0.200, 0.030), (0.020, 0.240), (0.160, SEAT_Y - 0.005), (0.050, SEAT_Y - 0.020),
                 (-0.100, SEAT_Y - 0.020)]
        p.add("body", kit.sweep(cross, 0.034, 0.024, x=x, slot="metal", bev=0.002, seg=1))
        # a short brace between the two tubes just below their crossing
        p.add("body", kit.cyl(0.011, -0.085, 0.075, (x, 0.175), "z", 12, slot="metal", bev=0.001))
        # pivot bolts: at the crossing, at both seat ends, and at the brace ends
        for (yy, zz) in ((0.240, 0.020), (SEAT_Y - 0.010, -0.150), (SEAT_Y - 0.015, 0.160),
                         (0.175, -0.085), (0.175, 0.075)):
            p.add("body", kit.cyl(0.013, s * (SX - 0.004), s * (SX + 0.026), (yy, zz), "x", 10,
                                  slot="plastic", bev=0.001))
        # plastic foot caps under both feet
        for zz in (-0.200, 0.210):
            p.add("body", c.box(x - 0.028, x + 0.028, 0.0, 0.036, zz - 0.052, zz + 0.052, slot="plastic",
                                bev=0.006, seg=1))
    # stretchers across the width: one low between the front feet's legs, one under the seat at the back
    p.add("body", kit.cyl(0.011, -SX, SX, (0.150, 0.105), "x", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.011, -SX, SX, (SEAT_Y - 0.035, -0.150), "x", 12, slot="metal", bev=0.001))


def panels(p):
    # the seat pad on its under-tray, front edge just behind the front legs' tops
    p.add("body", c.box(-0.210, 0.210, SEAT_Y - 0.018, SEAT_Y + 0.002, -0.195, 0.205, slot="metal", bev=0.003,
                        seg=1))
    seat = c.soft_box((0.420, 0.055, 0.400), 0.022, flat=(5, 1, 5), slot="fabric")
    p.add("body", seat.move(0.0, SEAT_Y + 0.028, 0.005))
    # the backrest: an upper pad and a lower slat, both leaning back with the rear uprights
    for (cy, hh, cz, tilt) in ((0.790, 0.230, -0.210, -0.14), (0.620, 0.095, -0.185, -0.10)):
        pad = c.soft_box((0.415, hh, 0.050), 0.020, flat=(5, 3, 1), slot="fabric")
        p.add("body", pad.move(0.0, cy, cz).rot("X", tilt, (0.0, cy, cz)))
        board = c.box(-0.180, 0.180, -hh / 2 + 0.012, hh / 2 - 0.012, -0.038, -0.022, slot="plastic",
                      bev=0.002, seg=1)
        p.add("body", board.move(0.0, cy, cz).rot("X", tilt, (0.0, cy, cz)))
    # seams across the backrest pad, thin proud strips tilted with the pad (built in its local frame)
    for dy in (-0.065, 0.065):
        seam = c.box(-0.170, 0.170, dy - 0.0035, dy + 0.0035, 0.022, 0.027, slot="plastic", bev=0.001, seg=1)
        p.add("body", seam.move(0.0, 0.790, -0.210).rot("X", -0.14, (0.0, 0.790, -0.210)))
    # bolts through the backrest into the uprights
    for s in (-1, 1):
        for yy, zz in ((0.790, -0.212), (0.620, -0.187)):
            p.add("body", kit.cyl(0.011, zz - 0.040, zz + 0.004, (s * 0.155, yy), "z", 10, slot="metal",
                                  bev=0.001))


def folding_chair():
    p = c.Prop("folding_chair", "folding_chair")
    side_frames(p)
    panels(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, SEAT_Y, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"folding_chair": folding_chair}
