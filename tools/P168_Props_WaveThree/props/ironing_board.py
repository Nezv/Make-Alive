"""The ironing board (S107 batch 42), not lootable: `ironing_board`. 1.48 x 0.89 x 0.52 m.

Free standing in the military laundry, its long side to the front: a padded board tapering to a rounded nose
at the right, a wire iron rest at the square left end, and two tubular U-frames crossed in an X under it with
pivot bolts at the crossing, foot bars with end caps on the floor and the height lever under the nose. The
tapered nose and the crossed legs are the whole silhouette."""
import math

import common as c
from common import kit

W, H, D = 1.48, 0.89, 0.52
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.845                       # the top of the board's metal deck
COVER = 0.872                     # the top of the padded cover


def board(p):
    # the deck in plan: square at the left, tapering to the rounded nose at the right
    pts = [(-0.600, -0.190), (-0.600, 0.190), (0.300, 0.190), (0.520, 0.130), (0.620, 0.0),
           (0.520, -0.130), (0.300, -0.190)]
    p.add("body", kit.plan(pts, TOP - 0.025, TOP, r=0.018, slot="metal", bev=0.002, seg=1))
    # the padded cover, a touch smaller, with piping round its edge
    inner = [(x * 0.965, z * 0.94) for x, z in pts]
    p.add("body", kit.plan(inner, TOP, COVER, r=0.018, slot="fabric", bev=0.003, seg=1))
    pipe = [(x, TOP + 0.016, z) for x, z in inner]
    p.add("body", c.tube(pipe, 0.0055, 6, closed=True, slot="plastic"))
    # rails under the deck along its length, and the nose's underside
    for sz in (-1, 1):
        p.add("body", c.box(-0.560, 0.340, TOP - 0.055, TOP - 0.025, sz * 0.120 - 0.016, sz * 0.120 + 0.016,
                            slot="metal", bev=0.002, seg=1))
    # the wire iron rest at the square end: side bars and cross wires standing off the end
    for sz in (-1, 1):
        p.add("body", kit.cyl(0.011, -0.720, -0.590, (TOP - 0.018, sz * 0.205), "x", 10, slot="metal", bev=0.001))
    for x in (-0.710, -0.670, -0.630):
        p.add("body", kit.cyl(0.008, -0.205, 0.205, (x, TOP - 0.018), "z", 8, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.011, -0.205, 0.205, (-0.720, TOP - 0.018), "z", 10, slot="metal", bev=0.001))
    for sz in (-1, 1):
        p.add("body", c.box(-0.610, -0.590, 0.760, TOP - 0.020, sz * 0.205 - 0.014, sz * 0.205 + 0.014,
                            slot="metal", bev=0.001, seg=1))
    # the height-adjust lever under the nose, its knob sticking out at the front side
    p.add("body", c.box(0.300, 0.440, TOP - 0.075, TOP - 0.055, 0.150, 0.190, slot="metal", bev=0.001, seg=1))
    p.add("body", kit.cyl(0.013, 0.190, 0.245, (0.430, TOP - 0.065), "z", 10, slot="plastic", bev=0.001))


def legs(p):
    # two U-frames crossed in an X: each an inverted U of square tube, feet bars across the floor
    def frame(top_x, foot_x):
        dy = TOP - 0.075 - 0.017
        dx = top_x - foot_x
        ang = -math.atan2(dx, dy)
        length = math.hypot(dy, dx)
        for sz in (-1, 1):
            z = sz * 0.170
            leg = c.box(-0.017, 0.017, 0.0, length, z - 0.017, z + 0.017, slot="metal", bev=0.002, seg=1)
            leg.rot("Z", ang, (0.0, 0.0, z))
            leg.move(foot_x, 0.017, 0.0)
            p.add("body", leg)
        # the top bar between the legs under the deck, and the foot bar resting on the floor
        p.add("body", kit.cyl(0.016, -0.170, 0.170, (top_x, TOP - 0.075), "z", 12, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.017, -0.240, 0.240, (foot_x, 0.017), "z", 12, slot="metal", bev=0.001))
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.020, sz * 0.240 - 0.018 if sz > 0 else sz * 0.240,
                                  sz * 0.240 + 0.018 if sz > 0 else sz * 0.240 + 0.018, (foot_x, 0.020), "z", 10,
                                 slot="plastic", bev=0.001))
        return

    frame(0.260, -0.380)
    frame(-0.340, 0.400)
    # pivot bolts where the frames cross, one disc on each side face
    for sz in (-1, 1):
        z0, z1 = sorted((sz * 0.185, sz * 0.205))
        p.add("body", kit.cyl(0.027, z0, z1, (-0.020, 0.435), "z", 14, slot="plastic", bev=0.001))
    # a locking cross bar low between the frames' legs on the back side
    p.add("body", kit.cyl(0.010, -0.170, 0.170, (-0.120, 0.240), "z", 8, slot="metal", bev=0.001))


def ironing_board():
    p = c.Prop("ironing_board", "ironing_board")
    board(p)
    legs(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, COVER, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"ironing_board": ironing_board}
