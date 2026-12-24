"""The pharmacy's self-service blood pressure station (S107 batch 68): `blood_pressure_machine`.
0.78 x 1.34 x 1.00 m, the seat towards the front.

A floor base, a moulded seat with back rest on a pillar in front, and behind it the console column: an arm table with
the cuff ring the arm goes through, an air hose, a slanted screen with readout bars, big start and stop buttons, a
printer slot with its paper and an instruction card."""
import math

import common as c
from common import kit

W, H, D = 0.78, 1.34, 1.00
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def blood_pressure_machine():
    p = c.Prop("blood_pressure_machine", "blood_pressure_machine")
    add = lambda *q: p.add("body", *q)
    add(c.box(-HW + 0.03, HW - 0.03, 0.0, 0.055, BACK, FRONT - 0.06, "plastic", 0.020, 3))
    # the seat: pillar, cushion, frame, back rest at the right side of the sitter
    sx, sz = -0.10, 0.19
    add(kit.cyl(0.045, 0.055, 0.42, (sx, sz), "y", 18, slot="metal", bev=0))
    add(kit.cyl(0.085, 0.055, 0.080, (sx, sz), "y", 24, slot="metal", bev=0.006))
    add(c.box(sx - 0.20, sx + 0.20, 0.41, 0.44, sz - 0.19, sz + 0.19, "enamel", 0.012))
    add(c.soft_box((0.40, 0.065, 0.38), 0.028, lambda q: q + c.Vector((sx, 0.47, sz)), flat=(8, 1, 8), round_=3,
                   slot="fabric"))
    for x in (sx - 0.14, sx + 0.14):
        add(c.tube([(x, 0.43, sz + 0.16), (x, 0.44, sz + 0.24), (x, 0.72, sz + 0.27)], 0.015, 8, closed=False,
                   slot="metal"))
    add(c.soft_box((0.38, 0.22, 0.055), 0.025, lambda q: q + c.Vector((sx, 0.76, sz + 0.27)), flat=(8, 4, 1), round_=3,
                   slot="fabric"))
    # console column at the back
    add(c.box(-0.22, 0.34, 0.055, 0.70, BACK + 0.02, BACK + 0.24, "enamel", 0.035, 3))
    add(c.box(-0.17, 0.29, 0.14, 0.60, BACK + 0.24, BACK + 0.246, "plastic", 0.003))
    # arm table, reaching forward beside the seat
    add(c.box(-0.30, HW, 0.70, 0.76, BACK + 0.02, -0.08, "enamel", 0.020, 3))
    add(c.box(0.08, 0.36, 0.70, 0.76, -0.10, 0.20, "enamel", 0.020, 3))
    add(c.soft_box((0.14, 0.035, 0.12), 0.016, lambda q: q + c.Vector((0.22, 0.776, 0.13)), flat=(4, 1, 4), round_=2,
                   slot="plastic"))
    # the cuff: a shell ring with a soft lining, axis along the arm (z)
    cx, cy = 0.22, 0.855
    add(kit.lathe([(-0.12, 0.072), (-0.10, 0.108), (0.08, 0.108), (0.10, 0.072), (0.085, 0.066), (-0.105, 0.066)],
                  (cx, cy, -0.07), "z", 32, closed=True, slot="enamel", bev=0))
    add(kit.lathe([(-0.11, 0.058), (-0.11, 0.068), (0.09, 0.068), (0.09, 0.058)], (cx, cy, -0.07), "z", 32,
                  closed=True, slot="fabric", bev=0))
    add(c.box(cx - 0.055, cx + 0.055, 0.755, 0.775, -0.17, 0.0, "enamel", 0.006))
    add(c.tube([(cx + 0.09, cy, -0.10), (cx + 0.14, cy + 0.01, -0.18), (cx + 0.11, 0.80, -0.27),
                (cx + 0.05, 0.775, -0.31)], 0.012, 8, closed=False, slot="plastic"))
    # the screen head on a neck
    add(c.box(-0.19, 0.07, 0.76, 0.93, BACK + 0.04, BACK + 0.13, "enamel", 0.016))
    lean = -0.22
    pivot = (-0.08, 1.12, BACK + 0.13)
    head = [c.box(-0.30, 0.16, 0.92, H - 0.02, BACK + 0.06, BACK + 0.16, "enamel", 0.028, 3),
            c.box(-0.26, 0.04, 1.01, 1.26, BACK + 0.16, BACK + 0.164, "plastic", 0.004)]
    for i, w in enumerate((0.16, 0.11, 0.08)):
        y = 1.19 - 0.06 * i
        head.append(c.box(-0.23, -0.23 + w, y, y + 0.032, BACK + 0.164, BACK + 0.165, "paper", 0))
        head.append(c.box(-0.04, 0.01, y, y + 0.016, BACK + 0.164, BACK + 0.165, "enamel", 0))
    for y, r in ((1.19, 0.032), (1.09, 0.024)):
        head.append(kit.cyl(r + 0.007, BACK + 0.16, BACK + 0.166, (0.10, y), "z", 20, slot="metal", bev=0.001))
        head.append(kit.cyl(r, BACK + 0.166, BACK + 0.178, (0.10, y), "z", 20, slot="plastic", bev=0.004))
    head.append(c.box(-0.21, -0.05, 0.955, 0.972, BACK + 0.16, BACK + 0.163, "plastic", 0.001, 1))
    head.append(c.box(-0.19, -0.07, 0.915, 0.962, BACK + 0.163, BACK + 0.165, "paper", 0))
    for q in head:
        q.rot_x(lean, pivot)
    add(*head)
    # instruction card on the column, with a little figure
    add(c.box(-0.12, 0.10, 0.34, 0.58, BACK + 0.246, BACK + 0.250, "paper", 0.001, 1))
    add(kit.cyl(0.022, BACK + 0.250, BACK + 0.251, (-0.06, 0.52), "z", 14, slot="plastic", bev=0))
    add(c.box(-0.085, -0.035, 0.40, 0.495, BACK + 0.250, BACK + 0.251, "plastic", 0))
    for i in range(5):
        add(c.box(0.0, 0.075, 0.40 + 0.030 * i, 0.410 + 0.030 * i, BACK + 0.250, BACK + 0.251, "plastic", 0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.5)
    p.anchors["interact"] = (0.0, 0.80, 0.20)
    p.col = [(-HW, HW, 0.0, 0.76, BACK, -0.08), (-0.20, 0.16, 0.76, H, BACK, BACK + 0.24),
             (-0.30, 0.10, 0.0, 0.90, 0.0, FRONT), (-HW, HW, 0.0, 0.06, BACK, FRONT)]
    return p


BUILDERS = {"blood_pressure_machine": blood_pressure_machine}
