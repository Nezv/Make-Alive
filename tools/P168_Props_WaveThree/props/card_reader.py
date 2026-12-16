"""The countertop card reader (S107 batch 52), not lootable: `card_reader`. 0.24 x 0.32 x 0.26 m.

The PIN-pad terminal that stands on a checkout counter beside the till: a weighted base on a short swivel post, a
tilted terminal head with its screen up top, a keypad of raised keys below it, a contactless window over the
screen and a card slot along its right cheek, and its cable looping from the back of the head down to the base. The origin is the
underside of the base; the room stands it on the counter."""
import math

import common as c
from common import kit

W, H, D = 0.24, 0.32, 0.26
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TILT = -0.62                         # the head leans back, its face up and towards the customer (+z)
HC = (0.0, 0.215, 0.010)             # the head's centre, the pivot every face piece turns about


def head(p, piece):
    p.add("body", piece.rot("X", TILT, HC))


def card_reader():
    p = c.Prop("card_reader", "card_reader")
    # weighted base and swivel post
    p.add("body", kit.lathe([(0.0, 0.0), (0.0, 0.085), (0.006, 0.095), (0.020, 0.088), (0.026, 0.055)],
                            (0.0, 0.0, -0.010), "y", 24, slot="plastic", bev=0))
    p.add("body", c.box(-0.075, 0.075, 0.004, 0.028, -0.095, 0.075, slot="plastic", bev=0.006))
    p.add("body", kit.cyl(0.030, 0.020, 0.125, (0.0, -0.020), "y", 16, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.042, 0.110, 0.140, (0.0, -0.005), "y", 16, slot="plastic", bev=0.002))
    # the terminal head: a wedge body, screen, keypad, contactless pad and card slot, all turned about HC
    cx, cy, cz = HC
    head(p, c.box(cx - 0.085, cx + 0.085, cy - 0.105, cy + 0.105, cz - 0.026, cz + 0.026, slot="plastic", bev=0.008))
    head(p, c.box(cx - 0.062, cx + 0.062, cy + 0.035, cy + 0.088, cz + 0.024, cz + 0.030, slot="enamel", bev=0.002, seg=1))
    head(p, c.box(cx - 0.050, cx + 0.050, cy + 0.048, cy + 0.078, cz + 0.029, cz + 0.031, slot="metal", bev=0.001, seg=1))
    # keypad: four rows of three raised keys under the screen
    for r in range(4):
        for k in range(3):
            x = cx - 0.042 + 0.042 * k
            y = cy - 0.082 + 0.034 * r
            key_slot = "paper" if r == 3 else "fabric"
            head(p, c.box(x - 0.015, x + 0.015, y - 0.011, y + 0.011, cz + 0.024, cz + 0.032, slot=key_slot,
                          bev=0.002, seg=1))
    # the contactless window along the face's bottom edge and the status lamp over the screen
    head(p, c.box(cx - 0.070, cx - 0.020, cy - 0.104, cy - 0.096, cz + 0.025, cz + 0.029, slot="enamel",
                  bev=0.001, seg=1))
    lamp = kit.cyl(0.011, cz + 0.024, cz + 0.034, (cx + 0.055, cy + 0.095), "z", 12, slot="paper", bev=0.001)
    head(p, lamp)
    # the magnetic card slot along the right cheek and a chip slot on the lower face edge
    head(p, c.box(cx + 0.082, cx + 0.088, cy - 0.055, cy + 0.075, cz - 0.010, cz + 0.014, slot="metal", bev=0.001, seg=1))
    head(p, c.box(cx - 0.045, cx + 0.045, cy - 0.108, cy - 0.100, cz + 0.012, cz + 0.028, slot="plastic", bev=0.001, seg=1))
    # side grip ribs and the back battery cover seam
    for s in (-1, 1):
        for y in (cy - 0.060, cy - 0.020, cy + 0.020):
            head(p, c.box(cx + s * 0.082, cx + s * 0.088, y - 0.008, y + 0.008, cz - 0.018, cz - 0.002, slot="fabric",
                          bev=0.001, seg=1))
    # the cable: from the back of the head, down the post, coiling to the base
    p.add("body", c.tube([(0.030, 0.155, -0.075), (0.055, 0.120, -0.105), (0.040, 0.070, -0.095),
                          (-0.010, 0.045, -0.085), (-0.045, 0.055, -0.060), (-0.050, 0.028, -0.035)],
                         0.007, 8, closed=False, slot="plastic"))
    p.add("body", kit.cyl(0.012, 0.135, 0.170, (0.030, -0.075), "y", 10, slot="plastic", bev=0.001))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.35)
    p.anchors["interact"] = (0.0, 0.20, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"card_reader": card_reader}
