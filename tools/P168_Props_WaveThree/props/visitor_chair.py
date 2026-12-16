"""The visitor's chair (S107 batch 49), not lootable: `visitor_chair`. 0.56 x 0.86 x 0.58 m.

The chair set for a visitor facing the chief's desk or the school reception desk: fabric seat and back
pads on a plastic shell over a square-tube steel frame, with padded armrests on posts at both sides.
With arms and pads it is not the armless `waiting_chair`, the shell `school_chair` or the castor
`office_chair`."""
import math

import common as c
from common import kit

W, H, D = 0.56, 0.86, 0.58
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SEAT_TOP = 0.540


def frame(p):
    for s in (-1, 1):
        x = s * 0.230
        for z in (-0.195, 0.195):
            p.add("body", c.box(x - 0.020, x + 0.020, 0.016, 0.450, z - 0.020, z + 0.020, slot="metal",
                                bev=0.004))
            p.add("body", c.box(x - 0.026, x + 0.026, 0.0, 0.018, z - 0.026, z + 0.026, slot="plastic",
                                bev=0.004))
        p.add("body", c.box(x - 0.015, x + 0.015, 0.140, 0.172, -0.195, 0.195, slot="metal", bev=0.003,
                            seg=1))
        p.add("body", c.box(x - 0.018, x + 0.018, 0.420, 0.452, -0.225, 0.245, slot="metal", bev=0.003,
                            seg=1))
        # rear posts rising behind the seat to carry the back pads, leaning back with them
        post = c.box(x - 0.018, x + 0.018, 0.440, 0.790, -0.230, -0.196, slot="metal", bev=0.004)
        p.add("body", post.rot("X", -0.11, (x, 0.455, -0.213)))
        # armrest posts: one from the front of the seat rail, one off the back post
        p.add("body", c.box(x - 0.016, x + 0.016, 0.450, 0.655, 0.175, 0.207, slot="metal", bev=0.003,
                            seg=1))
        back_post = c.box(x - 0.016, x + 0.016, 0.560, 0.660, -0.205, -0.173, slot="metal", bev=0.003,
                          seg=1)
        p.add("body", back_post.rot("X", -0.11, (x, 0.560, -0.189)))
    p.add("body", c.box(-0.230, 0.230, 0.140, 0.172, 0.176, 0.209, slot="metal", bev=0.003, seg=1))


def seat_and_back(p):
    # the seat shell in three tiles, the fabric pad on it
    for i in range(3):
        x = -0.255 + i * 0.510 / 3
        p.add("body", c.box(x, x + 0.510 / 3 - 0.002, 0.440, 0.470, -0.235, 0.255, slot="plastic",
                            bev=0.004, seg=1))
    pad = c.soft_box((0.490, 0.070, 0.470), 0.030, flat=(6, 1, 6), round_=2, slot="fabric")
    p.add("body", pad.move(0.0, SEAT_TOP - 0.035, 0.008))
    # the back shell in two rows of tiles and its pad, both leaning back from the posts' line
    pivot = (0.0, 0.510, -0.213)
    for y0, y1 in ((0.545, 0.690), (0.695, 0.835)):
        for i in range(3):
            x = -0.255 + i * 0.510 / 3
            tile = c.box(x, x + 0.510 / 3 - 0.002, y0, y1, -0.252, -0.232, slot="plastic", bev=0.004,
                         seg=1)
            p.add("body", tile.rot("X", -0.11, pivot))
    back = c.soft_box((0.470, 0.270, 0.060), 0.028, flat=(6, 6, 1), round_=2, slot="fabric")
    back.move(0.0, 0.690, -0.198)
    p.add("body", back.rot("X", -0.11, pivot))
    # the arm pads, each in two tiles front to back
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.232, s * 0.276))
        for z0, z1 in ((-0.200, 0.018), (0.020, 0.238)):
            p.add("body", c.box(x0, x1, 0.655, 0.692, z0, z1, slot="plastic", bev=0.006, seg=1))
        p.add("body", c.box(x0 + 0.006, x1 - 0.006, 0.692, 0.706, -0.180, 0.220, slot="fabric", bev=0.005,
                            seg=1))


def visitor_chair():
    p = c.Prop("visitor_chair", "visitor_chair")
    frame(p)
    seat_and_back(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, SEAT_TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"visitor_chair": visitor_chair}
