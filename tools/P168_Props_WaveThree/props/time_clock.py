"""The staff time clock with its card rack (P373 batch 64): `time_clock`. 0.56 x 0.46 x 0.14 m.

Hung on the wall, origin at its own bottom, flat backed: on the left the punch clock (dial, readout, card slot with a
card standing in it, buttons, key lock), on the right a rack of angled pockets full of time cards."""
import math

import common as c
from common import kit

W, H, D = 0.56, 0.46, 0.14
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def clock(p):
    x0, x1 = -HW, -0.020
    cx = (x0 + x1) / 2
    p.add("body", kit.prism([(BACK, 0.040), (0.040, 0.040, 0.015), (0.058, 0.170, 0.02), (0.030, H, 0.035), (BACK, H)],
                            x0, x1, slot="plastic", bev=0.008, seg=2))
    # the dial on the sloping upper face
    lean = -math.atan2(0.028, 0.290)
    y = 0.340
    z = 0.058 - 0.028 * (y - 0.170) / 0.290
    face = [kit.cyl(0.082, z - 0.006, z + 0.008, (cx, y), "z", 32, slot="metal", bev=0.004),
            kit.cyl(0.070, z + 0.008, z + 0.010, (cx, y), "z", 32, slot="enamel", bev=0)]
    for i in range(12):
        tick = c.box(cx - 0.0025, cx + 0.0025, y + 0.052, y + 0.064, z + 0.010, z + 0.011, slot="plastic", bev=0)
        face.append(tick.rot("Z", math.pi * i / 6, (cx, y, z)))
    for half, length, turn in ((0.004, 0.038, 1.05), (0.0028, 0.056, -1.15)):
        hand = c.box(cx - half, cx + half, y - 0.008, y + length, z + 0.011, z + 0.0125, slot="plastic", bev=0)
        face.append(hand.rot("Z", turn, (cx, y, z)))
    face.append(kit.cyl(0.006, z + 0.011, z + 0.015, (cx, y), "z", 10, slot="metal", bev=0))
    for q in face:
        q.rot_x(lean, (cx, y, z))
    p.add("body", *face)
    # the readout
    p.add("body", c.box(cx - 0.075, cx + 0.075, 0.190, 0.240, 0.048, 0.059, slot="metal", bev=0.003))
    p.add("body", c.box(cx - 0.065, cx + 0.065, 0.197, 0.233, 0.059, 0.061, slot="plastic", bev=0))
    for i, dx in enumerate((-0.048, -0.024, 0.008, 0.032)):
        p.add("body", c.box(cx + dx, cx + dx + 0.015, 0.203, 0.227, 0.061, 0.062, slot="paper", bev=0))
    for dy in (0.208, 0.220):
        p.add("body", c.box(cx - 0.003, cx + 0.002, dy, dy + 0.005, 0.061, 0.062, slot="paper", bev=0))
    # the buttons, the key lock, and the slot with a card in it
    for i in range(4):
        x = cx - 0.066 + 0.038 * i
        p.add("body", c.box(x, x + 0.022, 0.150, 0.170, 0.048, 0.064, slot="enamel" if i else "fabric", bev=0.004))
    p.add("body", kit.cyl(0.012, 0.040, 0.056, (cx + 0.092, 0.100), "z", 12, slot="metal", bev=0.002))
    p.add("body", c.box(cx + 0.0905, cx + 0.0935, 0.093, 0.107, 0.056, 0.058, slot="plastic", bev=0))
    p.add("body", c.box(cx - 0.062, cx + 0.062, 0.080, 0.118, 0.035, 0.056, slot="metal", bev=0.006))
    p.add("body", c.box(cx - 0.050, cx + 0.050, 0.1175, 0.120, 0.040, 0.050, slot="plastic", bev=0))
    p.add("body", c.box(cx - 0.042, cx + 0.042, 0.118, 0.146, 0.0435, 0.0455, slot="paper", bev=0))
    p.add("body", c.box(x0 + 0.04, x1 - 0.04, 0.000, 0.045, BACK, BACK + 0.020, slot="metal", bev=0.003))
    p.add("body", c.tube([(x0 + 0.075, 0.042, -0.020), (x0 + 0.070, 0.008, -0.040), (x0 + 0.060, 0.012, BACK + 0.008)],
                         0.006, 6, closed=False, slot="plastic"))


def rack(p):
    x0, x1 = 0.030, HW
    p.add("body", c.box(x0, x1, 0.010, H - 0.010, BACK, BACK + 0.008, slot="metal", bev=0.002, seg=1))
    for s in (x0, x1 - 0.008):
        p.add("body", c.box(s, s + 0.008, 0.010, H - 0.010, BACK + 0.008, BACK + 0.040, slot="metal", bev=0.002, seg=1))
    for row in range(5):
        y = 0.022 + 0.084 * row
        for col in range(2):
            a = x0 + 0.014 + 0.122 * col
            b = a + 0.108
            if (row * 2 + col) % 7 != 3:
                h = 0.076 + 0.010 * ((row + 2 * col) % 3)
                p.add("body", c.box(a + 0.014, b - 0.014, y + 0.008, y + h, BACK + 0.016, BACK + 0.019, slot="paper", bev=0))
                for k in range(3):
                    p.add("body", c.box(a + 0.024, b - 0.024 - 0.012 * k, y + h - 0.014 - 0.010 * k,
                                        y + h - 0.010 - 0.010 * k, BACK + 0.019, BACK + 0.0198, slot="fabric", bev=0))
            p.add("body", c.box(a, b, y, y + 0.052, BACK + 0.030, BACK + 0.036, slot="metal", bev=0.002, seg=1))
            p.add("body", c.box(a, b, y, y + 0.006, BACK + 0.008, BACK + 0.030, slot="metal", bev=0.001, seg=1))
            p.add("body", c.box(a + 0.038, b - 0.038, y + 0.016, y + 0.032, BACK + 0.036, BACK + 0.0372, slot="enamel", bev=0))


def time_clock():
    p = c.Prop("time_clock", "time_clock")
    clock(p)
    rack(p)
    p.anchors["front"] = (0.0, 0.23, FRONT + 0.45)
    p.anchors["interact"] = (-0.15, 0.13, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"time_clock": time_clock}
