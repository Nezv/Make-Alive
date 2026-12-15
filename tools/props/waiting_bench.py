"""The waiting-room beam bench (S107 batch 32), not lootable: `waiting_bench`. 1.80 x 0.88 x 0.58 m.

Three separate seat and back pads over a steel beam on two end frames, with armrests at both ends: the bench of a
hospital, police or school waiting area. The back pads lean back a little."""
import math

import common as c
from common import kit

W, H, D = 1.80, 0.88, 0.58
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SEAT_Y = 0.465                               # top of the seat pads
CENTRES = (-0.580, 0.0, 0.580)


def frame(p):
    # end frames: a foot along the floor, two uprights, and the beam they carry
    for s in (-1, 1):
        x = s * 0.720
        p.add("body", c.box(x - 0.035, x + 0.035, 0.0, 0.050, -0.270, 0.270, slot="metal", bev=0.006))
        for z in (-0.240, 0.240):
            p.add("body", c.box(x - 0.040, x + 0.040, 0.0, 0.022, z - 0.045, z + 0.045, slot="plastic", bev=0.005))
        p.add("body", c.box(x - 0.030, x + 0.030, 0.045, 0.388, -0.075, -0.005, slot="metal", bev=0.005))
        p.add("body", c.box(x - 0.030, x + 0.030, 0.045, 0.388, 0.145, 0.215, slot="metal", bev=0.005))
        p.add("body", c.box(x - 0.030, x + 0.030, 0.338, 0.388, -0.075, 0.215, slot="metal", bev=0.005))
    # the beam under the pads, its top just under the pads' undersides, in one tile per seat and gap
    for x0, x1 in ((-0.790, -0.315), (-0.315, -0.265), (-0.265, 0.265), (0.265, 0.315), (0.315, 0.790)):
        p.add("body", c.box(x0, x1, 0.338, 0.388, -0.065, 0.015, slot="metal", bev=0.002, seg=1))
    # end armrests: an upright at the front of each end frame, a pad running back from it
    for s in (-1, 1):
        x = s * 0.845
        p.add("body", c.box(x - 0.025, x + 0.025, 0.410, 0.640, 0.115, 0.165, slot="metal", bev=0.005))
        p.add("body", c.box(x - 0.040, x + 0.040, 0.630, 0.665, -0.205, 0.180, slot="plastic", bev=0.008))
        xa, xb = sorted((s * 0.790, x))
        p.add("body", c.box(xa, xb, 0.388, 0.620, -0.065, -0.015, slot="metal", bev=0.004, seg=1))


def seats(p):
    for cx in CENTRES:
        # seat pad over the beam, with a gap to the next seat either side (no shell under it: a shell
        # top face there paints across the pad)
        pad = c.soft_box((0.530, 0.075, 0.440), 0.028, flat=(6, 1, 5), round_=2, slot="fabric")
        p.add("body", pad.move(cx, SEAT_Y - 0.038, 0.045))
        # the back pad, leaning back from just behind the seat, on its bracket
        p.add("body", c.box(cx - 0.030, cx + 0.030, 0.430, 0.620, -0.205, -0.165, slot="metal", bev=0.003, seg=1))
        back = c.soft_box((0.530, 0.360, 0.070), 0.030, flat=(6, 6, 1), round_=2, slot="fabric")
        back.move(cx, 0.680, -0.218)
        p.add("body", back.rot("X", -0.13, (cx, 0.545, -0.200)))


def waiting_bench():
    p = c.Prop("waiting_bench", "waiting_bench")
    frame(p)
    seats(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, SEAT_Y, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"waiting_bench": waiting_bench}
