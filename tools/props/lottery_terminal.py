"""The lottery agent terminal (S107 batch 53), not lootable: `lottery_terminal`. 0.48 x 0.56 x 0.46 m.

The countertop terminal behind a convenience or supermarket checkout, origin at its own bottom: an enamel
console on a dark plinth, its key slope (three rows of raised keys as prism pieces, as on `cash_register`)
running up to the ticket printer mouth, a printed ticket curling out of the slot, a raised screen housing at
the back with a tilted pale display and status lamps on top, side vents, and a play-slip pocket with slips
sticking out of the right cheek. The ticket mouth and the slip pocket set it apart from the till it stands by."""
import math

import common as c
from common import kit

W, H, D = 0.48, 0.56, 0.46
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TILT = math.atan2(0.070, 0.240)      # the key slope's pitch


def slope_y(z):
    return 0.265 + (0.210 - z) * (0.070 / 0.240)


def lottery_terminal():
    p = c.Prop("lottery_terminal", "lottery_terminal")
    # plinth and lower console, with a blank plaque and a vent row on the front face
    p.add("body", c.box(-0.220, 0.220, 0.0, 0.025, -0.210, 0.210, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-0.220, 0.220, 0.025, 0.230, -0.210, 0.210, slot="enamel", bev=0.004, seg=1))
    p.add("body", c.box(-0.085, 0.085, 0.115, 0.160, 0.210, 0.214, slot="paper", bev=0.001, seg=1))
    for i in range(6):
        x = -0.150 + i * 0.060
        p.add("body", c.box(x - 0.018, x + 0.018, 0.045, 0.075, 0.210, 0.213, slot="plastic", bev=0.0008,
                            seg=1))
    # the key slope: a prism slab, then keys prism-built and turned to lie on its face in bands
    p.add("body", kit.prism([(0.210, 0.200), (-0.030, 0.200), (-0.030, 0.335), (0.210, 0.265)],
                            -0.200, 0.200, slot="enamel", bev=0.002, seg=1))
    for r, z in enumerate((0.145, 0.085, 0.025)):
        y = slope_y(z)
        for col in range(5):
            x = -0.150 + col * 0.075
            slot = "paper" if col == 2 else ("enamel" if (r, col) == (0, 4) else "plastic")
            key = kit.prism([(z - 0.021, y + 0.002), (z + 0.021, y + 0.002), (z + 0.021, y + 0.017),
                             (z - 0.021, y + 0.017)], x - 0.029, x + 0.029, slot=slot, bev=0.002, seg=1)
            p.add("body", key.rot("X", TILT, (x, y + 0.0095, z)))
    # the printer mouth at the head of the slope, and the ticket curling out of it
    y = slope_y(-0.005)
    mouth = kit.prism([(-0.021, y + 0.001), (0.011, y + 0.001), (0.011, y + 0.011), (-0.021, y + 0.011)],
                      -0.165, 0.165, slot="plastic", bev=0.001, seg=1)
    p.add("body", mouth.rot("X", TILT, (0.0, y + 0.006, -0.005)))
    pivot = (0.0, 0.330, 0.0)
    ticket = c.box(-0.085, 0.085, 0.322, 0.442, -0.003, 0.001, slot="paper", bev=0.001, seg=1)
    p.add("body", ticket.rot("X", 0.28, pivot))
    for yy in (0.365, 0.392, 0.418):
        bar = c.box(-0.055, 0.055, yy, yy + 0.009, 0.001, 0.004, slot="plastic", bev=0, seg=1)
        p.add("body", bar.rot("X", 0.28, pivot))
    tip = c.box(-0.085, 0.085, 0.424, 0.492, 0.030, 0.034, slot="paper", bev=0.001, seg=1)
    p.add("body", tip.rot("X", 0.75, (0.0, 0.436, 0.032)))
    # the raised screen housing at the back, its display tilted up towards the operator
    p.add("body", c.box(-0.210, 0.210, 0.200, 0.520, BACK + 0.010, -0.035, slot="enamel", bev=0.005, seg=1))
    spivot = (0.0, 0.447, -0.020)
    panel = c.box(-0.155, 0.155, 0.390, 0.505, -0.035, -0.005, slot="plastic", bev=0.004, seg=1)
    p.add("body", panel.rot("X", -0.18, spivot))
    disp = c.box(-0.130, 0.130, 0.405, 0.490, -0.005, -0.001, slot="enamel", bev=0.001, seg=1)
    p.add("body", disp.rot("X", -0.18, spivot))
    for yy, w in ((0.462, 0.170), (0.435, 0.120), (0.448, 0.200)):
        bar = c.box(-w / 2, w / 2, yy, yy + 0.009, -0.001, 0.002, slot="plastic", bev=0, seg=1)
        p.add("body", bar.rot("X", -0.18, spivot))
    for x in (-0.120, 0.0, 0.120):
        p.add("body", kit.cyl(0.009, 0.520, 0.535, (x, -0.050), "y", 10, slot="plastic", bev=0.001))
    # side vents on the housing's right cheek
    for i in range(4):
        y = 0.360 + i * 0.030
        p.add("body", c.box(0.208, 0.213, y, y + 0.014, -0.160, -0.070, slot="plastic", bev=0.0008, seg=1))
    # the play-slip pocket on the right cheek of the console, slips sticking out of it
    p.add("body", c.box(0.220, 0.228, 0.080, 0.200, -0.020, 0.140, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(0.226, 0.234, 0.080, 0.115, -0.020, 0.140, slot="plastic", bev=0.001, seg=1))
    for z in (0.0, 0.055, 0.105):
        p.add("body", c.box(0.224, 0.231, 0.110, 0.205, z - 0.017, z + 0.017, slot="paper", bev=0.0008, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.28, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"lottery_terminal": lottery_terminal}
