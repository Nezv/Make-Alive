"""The queue number sign (S107 batch 38), not lootable: `queue_sign`. 0.56 x 1.56 x 0.40 m.

Free standing in hospital reception: a weighted foot and a central post carrying a
double-sided "now serving" display panel. Both faces have a dark number window,
two pale digit blocks, a header strip and a row of indicator lamps, all without
lettering. A ticket dispenser is fixed to the post under the panel, with one
paper ticket hanging from its slot."""
import math

import common as c
from common import kit

W, H, D = 0.56, 1.56, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PANEL0, PANEL1 = 1.04, 1.54


def foot_and_post(p):
    # a low weighted foot, its top stepped in from its base
    p.add("body", c.box(-0.240, 0.240, 0.0, 0.055, -0.180, 0.180, slot="plastic", bev=0.010, seg=2))
    p.add("body", c.box(-0.200, 0.200, 0.055, 0.085, -0.140, 0.140, slot="plastic", bev=0.006, seg=2))
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.022, 0.0, 0.012, (sx * 0.195, sz * 0.135), "y", 12, slot="metal", bev=0.001))
    # the central post, with a cable cover strip down its back face
    p.add("body", c.box(-0.038, 0.038, 0.085, PANEL0 + 0.020, -0.032, 0.032, slot="metal", bev=0.004, seg=2))
    p.add("body", c.box(-0.018, 0.018, 0.10, 0.98, -0.040, -0.032, slot="plastic", bev=0.001, seg=1))


def panel(p):
    # the display slab itself, built as a tile grid so no wide face spans the windows
    xs = (-HW, -0.185, 0.0, 0.185, HW)
    ys = (PANEL0, 1.16, 1.38, PANEL1)
    for i in range(4):
        for j in range(3):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], -0.034, 0.034, slot="plastic", bev=0.001,
                                seg=1))
    for s in (-1, 1):
        face = s * 0.034
        # the dark number window, two pale digit blocks on it, a header strip above
        for i in range(3):
            p.add("body", c.box(-0.220 + i * 0.145, -0.088 + i * 0.145, 1.185, 1.355, min(face, s * 0.040),
                                max(face, s * 0.040), slot="fabric", bev=0.001, seg=1))
        for cx in (-0.115, 0.115):
            p.add("body", c.box(cx - 0.045, cx + 0.045, 1.215, 1.325, min(face, s * 0.0435), max(face, s * 0.0435),
                                slot="enamel", bev=0.001, seg=1))
            p.add("body", c.box(cx - 0.045, cx + 0.045, 1.255, 1.285, min(face, s * 0.0455), max(face, s * 0.0455),
                                slot="fabric", bev=0, seg=1))
        p.add("body", c.box(-0.220, 0.220, 1.400, 1.465, min(face, s * 0.041), max(face, s * 0.041), slot="enamel",
                            bev=0.001, seg=1))
        for i in range(5):
            x = -0.160 + 0.080 * i
            p.add("body", kit.cyl(0.010, min(face, s * 0.042), max(face, s * 0.042), (x, 1.095), "z", 10,
                                  slot="enamel" if i == 2 else "metal", bev=0))
    # corner caps and the screws holding the slab tiles together
    for sx in (-1, 1):
        for yy in (PANEL0 + 0.025, PANEL1 - 0.025):
            p.add("body", kit.cyl(0.008, 0.034, 0.040, (sx * 0.250, yy), "z", 10, slot="metal", bev=0))
            p.add("body", kit.cyl(0.008, -0.040, -0.034, (sx * 0.250, yy), "z", 10, slot="metal", bev=0))


def ticket_box(p):
    # the ticket dispenser on the post, a slot in its front and a ticket hanging out
    p.add("body", c.box(-0.085, 0.085, 0.760, 0.960, 0.032, 0.105, slot="enamel", bev=0.006, seg=2))
    p.add("body", c.box(-0.095, 0.095, 0.945, 0.975, 0.025, 0.112, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-0.045, 0.045, 0.905, 0.925, 0.104, 0.108, slot="fabric", bev=0.001, seg=1))
    ticket = c.box(-0.032, 0.032, 0.760, 0.920, 0.106, 0.109, slot="paper", bev=0.0005, seg=1)
    p.add("body", ticket.rot("X", -0.06, (0.0, 0.920, 0.108)))
    for i in range(3):
        p.add("body", c.box(-0.020, 0.020, 0.845 - i * 0.028, 0.851 - i * 0.028, 0.1095, 0.111, slot="plastic",
                            bev=0, seg=1).rot("X", -0.06, (0.0, 0.920, 0.108)))
    # a blank enamel label plate on the dispenser's front
    p.add("body", c.box(-0.055, 0.055, 0.795, 0.835, 0.105, 0.109, slot="plastic", bev=0.001, seg=1))


def queue_sign():
    p = c.Prop("queue_sign", "queue_sign")
    foot_and_post(p)
    panel(p)
    ticket_box(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.29, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"queue_sign": queue_sign}
