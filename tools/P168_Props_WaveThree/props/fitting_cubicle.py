"""The fitting cubicle (S107 batch 68): `fitting_cubicle`. 1.10 x 2.10 x 1.10 m, walk-in.

Three panelled walls on steel posts with little feet, a head rail with a number plate, a pleated curtain drawn most of
the way to one side on rings, inside a mirror on the back wall, a small corner seat and two clothes hooks."""
import math

import common as c
from common import kit

W, H, D = 1.10, 2.10, 1.10
HW, BACK, FRONT = W / 2, -D / 2, D / 2
T = 0.030


def fitting_cubicle():
    p = c.Prop("fitting_cubicle", "fitting_cubicle")
    add = lambda *q: p.add("body", *q)
    # posts and feet
    for x in (-HW + 0.025, HW - 0.025):
        for z in (BACK + 0.025, FRONT - 0.025):
            add(c.box(x - 0.022, x + 0.022, 0.0, H, z - 0.022, z + 0.022, "metal", 0.005))
            add(c.box(x - 0.025, x + 0.025, 0.0, 0.012, z - 0.025, z + 0.025, "plastic", 0.003))
    # walls: a panel board with rails
    add(c.box(-HW + 0.047, HW - 0.047, 0.12, 1.95, BACK + 0.008, BACK + 0.026, "wood", 0.003))
    for y in (0.12, 0.90, 1.92):
        add(c.box(-HW + 0.047, HW - 0.047, y, y + 0.045, BACK + 0.004, BACK + T, "metal", 0.003, 1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.040), s * (HW - 0.012)))
        add(c.box(x0, x1, 0.12, 1.95, BACK + 0.047, FRONT - 0.047, "wood", 0.003))
        x0, x1 = sorted((s * (HW - 0.046), s * (HW - 0.004)))
        for y in (0.12, 0.90, 1.92):
            add(c.box(x0, x1, y, y + 0.045, BACK + 0.047, FRONT - 0.047, "metal", 0.003, 1))
    # head rail over the door, number plate
    add(c.box(-HW + 0.047, HW - 0.047, 2.04, H, FRONT - 0.040, FRONT - 0.012, "metal", 0.005))
    add(c.box(-0.09, 0.09, 2.010, 2.085, FRONT - 0.012, FRONT, "enamel", 0.004))
    add(c.box(-0.008, 0.008, 2.028, 2.068, FRONT - 0.001, FRONT, "plastic", 0))
    add(c.box(-0.018, -0.006, 2.056, 2.068, FRONT - 0.001, FRONT, "plastic", 0))
    add(kit.cyl(0.012, -HW + 0.045, HW - 0.045, (1.985, FRONT - 0.065), "x", 12, slot="metal", bev=0))
    # the curtain, bunched to the left, pleated
    x0, x1, n = -HW + 0.060, 0.10, 72
    ys = [0.16, 0.5, 0.9, 1.3, 1.7, 1.945]
    rings = []
    for y in ys:
        amp = 0.030 * (0.55 + 0.45 * (1.945 - y) / 1.8)
        front = [(x0 + (x1 - x0) * i / n, y, FRONT - 0.065 + amp * math.sin(i / n * 2 * math.pi * 9)) for i in range(n + 1)]
        rings.append(front + [(x, y, z - 0.006) for x, _, z in reversed(front)])
    add(c.loft(rings, "fabric"))
    for i in range(9):
        x = x0 + (x1 - x0) * (i + 0.25) / 9
        add(kit.lathe([(-0.004, 0.015), (-0.004, 0.022), (0.004, 0.022), (0.004, 0.015)], (x, 1.980, FRONT - 0.065),
                      "x", 12, closed=True, slot="metal", bev=0))
    # mirror on the back wall
    add(c.frame_loft(-0.24, 0.24, 0.32, 1.80, [(0.0, BACK + 0.026), (0.0, BACK + 0.048), (0.022, BACK + 0.048),
                                               (0.028, BACK + 0.034), (0.028, BACK + 0.026)], "plastic"))
    add(c.box(-0.213, 0.213, 0.347, 1.773, BACK + 0.026, BACK + 0.033, "enamel", 0))
    for y0 in (1.25, 1.35):
        add(c.box(-0.17 + (y0 - 1.25), -0.15 + (y0 - 1.25), y0, y0 + 0.28, BACK + 0.033, BACK + 0.0336, "metal", 0)
            .rot("Z", -0.5, (-0.16, y0 + 0.14, BACK)))
    # corner seat on the right wall
    add(c.box(HW - 0.34, HW - 0.040, 0.44, 0.475, BACK + 0.047, BACK + 0.40, "wood", 0.008))
    add(c.box(HW - 0.33, HW - 0.050, 0.475, 0.505, BACK + 0.055, BACK + 0.39, "fabric", 0.014, 3))
    for z in (BACK + 0.09, BACK + 0.36):
        add(c.tube([(HW - 0.30, 0.44, z), (HW - 0.045, 0.22, z)], 0.011, 8, closed=False, slot="metal"))
    # hooks on the left wall
    for z in (-0.20, 0.05):
        add(c.box(-HW + 0.040, -HW + 0.048, 1.62, 1.70, z - 0.022, z + 0.022, "metal", 0.003, 1))
        add(c.tube([(-HW + 0.046, 1.665, z), (-HW + 0.10, 1.655, z), (-HW + 0.115, 1.70, z)], 0.008, 8,
                   closed=False, slot="metal"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, BACK + 0.05), (-HW, -HW + 0.05, 0.0, H, BACK, FRONT),
             (HW - 0.05, HW, 0.0, H, BACK, FRONT), (-HW, -0.30, 0.0, H, FRONT - 0.10, FRONT),
             (-HW, HW, 1.96, H, FRONT - 0.10, FRONT)]
    return p


BUILDERS = {"fitting_cubicle": fitting_cubicle}
