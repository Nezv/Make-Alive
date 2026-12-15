"""The single waiting-room chair (S107 batch 39), not lootable: `waiting_chair`. 0.56 x 0.88 x 0.60 m.

One fabric seat pad on a plastic shell over a square-tube steel frame with side
and front stretchers, and a separate back pad leaning back on two rear posts: the
single chair beside the beam `waiting_bench` in hospital and police waiting areas."""
import math

import common as c
from common import kit

W, H, D = 0.56, 0.88, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SEAT_Y = 0.535


def frame(p):
    for s in (-1, 1):
        x = s * 0.235
        for z in (-0.190, 0.190):
            p.add("body", c.box(x - 0.020, x + 0.020, 0.016, 0.450, z - 0.020, z + 0.020, slot="metal", bev=0.004))
            p.add("body", c.box(x - 0.026, x + 0.026, 0.0, 0.018, z - 0.026, z + 0.026, slot="plastic", bev=0.004))
        # side stretcher and the rails that carry the seat shell
        p.add("body", c.box(x - 0.015, x + 0.015, 0.140, 0.172, -0.190, 0.190, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(x - 0.018, x + 0.018, 0.425, 0.455, -0.230, 0.240, slot="metal", bev=0.003, seg=1))
        # rear posts rising to the back pad, leaning back with it
        post = c.box(x - 0.018, x + 0.018, 0.440, 0.800, -0.232, -0.196, slot="metal", bev=0.004)
        p.add("body", post.rot("X", -0.10, (x, 0.455, -0.214)))
    # front stretcher between the front legs
    p.add("body", c.box(-0.235, 0.235, 0.140, 0.172, 0.172, 0.208, slot="metal", bev=0.003, seg=1))
    # brackets under the seat shell
    for x in (-0.180, 0.180):
        p.add("body", c.box(x - 0.016, x + 0.016, 0.400, 0.455, -0.150, -0.110, slot="metal", bev=0.002, seg=1))


def seat_and_back(p):
    p.add("body", c.box(-0.260, 0.260, 0.435, 0.468, -0.240, 0.260, slot="plastic", bev=0.006, seg=2))
    pad = c.soft_box((0.500, 0.070, 0.480), 0.030, flat=(6, 1, 6), round_=2, slot="fabric")
    p.add("body", pad.move(0.0, SEAT_Y - 0.035, 0.010))
    # back shell and its pad, both leaning back from the posts' line
    shell = c.box(-0.260, 0.260, 0.500, 0.860, -0.258, -0.238, slot="plastic", bev=0.006, seg=1)
    p.add("body", shell.rot("X", -0.10, (0.0, 0.500, -0.214)))
    back = c.soft_box((0.480, 0.340, 0.060), 0.028, flat=(6, 6, 1), round_=2, slot="fabric")
    back.move(0.0, 0.685, -0.205)
    p.add("body", back.rot("X", -0.10, (0.0, 0.500, -0.214)))


def waiting_chair():
    p = c.Prop("waiting_chair", "waiting_chair")
    frame(p)
    seat_and_back(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, SEAT_Y, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"waiting_chair": waiting_chair}
