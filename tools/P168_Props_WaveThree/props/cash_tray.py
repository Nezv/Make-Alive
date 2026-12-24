"""The teller's cash tray (S107 batch 68): `cash_tray`. 0.42 x 0.085 x 0.34 m, on a counter or desk.

A moulded drawer insert: four note bays with sprung steel clips and stacks of notes of different heights, five coin
cups in front holding coins, a raised rim with hand grips at the ends."""
import math

import common as c
from common import kit

W, H, D = 0.42, 0.085, 0.34
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def cash_tray():
    p = c.Prop("cash_tray", "cash_tray")
    add = lambda *q: p.add("body", *q)
    add(c.box(-HW + 0.008, HW - 0.008, 0.0, 0.008, BACK + 0.008, FRONT - 0.008, "plastic", 0.003))
    for x0, x1, z0, z1 in ((-HW, HW, BACK, BACK + 0.012), (-HW, HW, FRONT - 0.012, FRONT),
                           (-HW, -HW + 0.012, BACK + 0.012, FRONT - 0.012),
                           (HW - 0.012, HW, BACK + 0.012, FRONT - 0.012)):
        add(c.box(x0, x1, 0.0, 0.055, z0, z1, "plastic", 0.004))
    mid = 0.055                       # the wall between notes and coins
    add(c.box(-HW + 0.012, HW - 0.012, 0.008, 0.048, mid - 0.004, mid + 0.004, "plastic", 0.002))
    bw = (W - 0.024) / 4
    for i in range(4):
        x0 = -HW + 0.012 + bw * i
        if i:
            add(c.box(x0 - 0.003, x0 + 0.003, 0.008, 0.045, BACK + 0.012, mid - 0.004, "plastic", 0.0015, 1))
        cx = x0 + bw / 2
        h = (0.028, 0.018, 0.033, 0.010)[i]
        n = int(h / 0.005)
        for k in range(n):
            dx, dz = 0.0018 * math.sin(k * 2.7 + i), 0.0022 * math.sin(k * 1.9)
            add(c.box(cx - 0.038 + dx, cx + 0.038 + dx, 0.008 + k * 0.005, 0.0125 + k * 0.005,
                      BACK + 0.020 + dz, BACK + 0.200 + dz, "paper", 0.0006, 1))
        top = 0.008 + n * 0.005
        add(c.box(cx - 0.028, cx + 0.028, top - 0.0004, top + 0.0004, BACK + 0.040, BACK + 0.180, "enamel", 0))
        add(kit.cyl(0.018, top + 0.0004, top + 0.001, (cx, BACK + 0.110), "y", 14, slot="fabric", bev=0))
        # the clip: hinge bar at the back, arm lying on the notes
        add(kit.cyl(0.005, cx - 0.025, cx + 0.025, (0.052, BACK + 0.017), "x", 8, slot="metal", bev=0))
        add(c.tube([(cx, 0.052, BACK + 0.017), (cx, top + 0.022, BACK + 0.06), (cx, top + 0.005, BACK + 0.12)],
                   0.0035, 6, closed=False, slot="metal"))
        add(c.box(cx - 0.016, cx + 0.016, top + 0.001, top + 0.007, BACK + 0.115, BACK + 0.135, "metal", 0.002, 1))
    cw = (W - 0.024) / 5
    for i in range(5):
        x0 = -HW + 0.012 + cw * i
        if i:
            add(c.box(x0 - 0.003, x0 + 0.003, 0.008, 0.040, mid + 0.004, FRONT - 0.012, "plastic", 0.0015, 1))
        r = (0.0095, 0.012, 0.0105, 0.0135, 0.0125)[i]
        cx, cz = x0 + cw / 2, (mid + FRONT - 0.008) / 2
        for k, (dx, dz, n) in enumerate(((-0.017, -0.022, 5), (0.012, 0.004, 3), (-0.012, 0.028, 2),
                                         (0.018, -0.030, 1), (0.015, 0.033, 4))):
            for j in range((n + i) % 5 + 1):
                add(kit.cyl(r, 0.008 + 0.0026 * j, 0.0102 + 0.0026 * j,
                            (cx + dx + 0.0012 * math.sin(3 * j + k), cz + dz), "y", 10, slot="metal", bev=0))
    for s in (-1, 1):
        add(c.box(min(s * HW, s * (HW - 0.012)), max(s * HW, s * (HW - 0.012)), 0.055, 0.062, -0.055, 0.055, "plastic", 0.003))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.4)
    p.anchors["interact"] = (0.0, 0.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cash_tray": cash_tray}
