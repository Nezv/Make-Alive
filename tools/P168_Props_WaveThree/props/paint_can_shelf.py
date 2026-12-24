"""The paint shelving (P373), not lootable: `paint_can_shelf`. 1.20 x 1.90 x 0.45 m.

Steel uprights with five shelves and price strips: big buckets with wire handles at the bottom, gallon cans with
lids, label bands and drips above, small tins and spray cans on top, a tray with a roller and brushes."""
import math

import common as c
from common import kit
import kit69 as k

W, H, D = 1.20, 1.90, 0.45
LEVELS = (0.10, 0.56, 0.90, 1.24, 1.58)


def frame(p):
    for x in (-0.58, 0.58):
        for z in (-0.205, 0.195):
            k.bx(p, x - 0.020, x + 0.020, 0.0, H, z - 0.020, z + 0.020, "metal", 0.003)
    for y in LEVELS:
        k.bx(p, -0.56, 0.56, y - 0.025, y, -0.215, 0.205, "enamel", 0.003)
        k.bx(p, -0.56, 0.56, y - 0.040, y + 0.006, 0.205, 0.222, "metal", 0.002)
        for i in range(4):
            x = -0.42 + i * 0.28
            k.bx(p, x - 0.035, x + 0.035, y - 0.033, y - 0.006, 0.221, 0.225, "paper", 0)
    k.bx(p, -0.58, 0.58, 1.84, 1.87, -0.225, -0.215, "metal", 0.002)


def can(p, x, y, z, r, h, label="paper", handle=False, drip=False, n=14):
    k.lathe(p, [(0.0, r - 0.004), (0.004, r), (0.012, r), (0.014, r - 0.002), (h - 0.014, r - 0.002), (h - 0.012, r),
                (h, r), (h + 0.002, r - 0.008), (h - 0.006, r - 0.012), (h - 0.006, r * 0.55), (h - 0.002, r * 0.52),
                (h - 0.002, 0.0)], (x, y, z), "y", n, "metal")
    k.lathe(p, [(h * 0.16, r - 0.001), (h * 0.80, r - 0.001)], (x, y, z), "y", n, label)
    # a colour swatch on the label, facing front
    k.bx(p, x - r * 0.45, x + r * 0.45, y + h * 0.28, y + h * 0.52, z + r - 0.012, z + r + 0.0005,
         "enamel" if label != "enamel" else "plastic", 0)
    if handle:
        pts = [(x + (r + 0.004) * math.cos(a), y + h - 0.035 + 0.020 * 0 - (r * 0.55) * math.sin(a),
                z + 0.55 * r * math.sin(a) + 0.0) for a in [math.pi * i / 12 for i in range(13)]]
        pts = [(x + (r + 0.004) * math.cos(math.pi * i / 12), y + h - 0.03 - 0.07 * math.sin(math.pi * i / 12),
                z + (r + 0.004) * math.sin(math.pi * i / 12)) for i in range(13)]
        p.add("body", c.tube(pts, 0.003, 4, closed=False, slot="metal"))
    if drip:
        for a, l in ((1.2, 0.07), (1.55, 0.045), (1.95, 0.095)):
            px, pz = x + (r + 0.0005) * math.cos(a), z + (r + 0.0005) * math.sin(a)
            k.rod(p, (px, y + h - l, pz), (px, y + h - 0.002, pz), 0.0042, "enamel", 6)


def spray(p, x, y, z, slot):
    k.lathe(p, [(0.0, 0.030), (0.008, 0.033), (0.190, 0.033), (0.205, 0.022), (0.212, 0.012)], (x, y, z), "y", 10,
            "metal")
    k.lathe(p, [(0.040, 0.0338), (0.150, 0.0338)], (x, y, z), "y", 10, slot)
    k.cyl(p, 0.020, y + 0.212, y + 0.245, (x, z), "y", 12, slot, 0.003)


def stock(p):
    y = LEVELS[0]
    for i, x in enumerate((-0.40, -0.09, 0.22)):
        can(p, x, y, 0.02, 0.148, 0.36, ("paper", "enamel", "fabric")[i], True, i == 1, 18)
    can(p, 0.45, y, -0.06, 0.082, 0.19, "paper", True)
    y = LEVELS[1]
    for i in range(5):
        x = -0.43 + i * 0.213
        can(p, x, y, 0.08, 0.085, 0.19, ("paper", "enamel", "paper", "fabric", "plastic")[i], True, i == 2)
        can(p, x + 0.015, y, -0.10, 0.085, 0.19, "paper", False, False, 10)
    y = LEVELS[2]
    for i in range(4):
        x = -0.44 + i * 0.205
        can(p, x, y, 0.07, 0.083, 0.19, ("enamel", "paper", "fabric", "paper")[i], True, i == 0)
    # tray with a roller and brushes
    x = 0.36
    k.bx(p, x - 0.14, x + 0.14, y, y + 0.012, -0.12, 0.19, "plastic", 0.003)
    for x0, x1, z0, z1 in ((x - 0.14, x - 0.128, -0.12, 0.19), (x + 0.128, x + 0.14, -0.12, 0.19),
                           (x - 0.128, x + 0.128, -0.12, -0.108)):
        k.bx(p, x0, x1, y + 0.012, y + 0.055, z0, z1, "plastic", 0.003)
    k.cyl(p, 0.035, x - 0.11, x + 0.07, (y + 0.047, -0.055), "x", 16, "fabric", 0.010)
    k.hose(p, [(x + 0.07, y + 0.047, -0.055), (x + 0.10, y + 0.045, -0.05), (x + 0.02, y + 0.03, 0.05),
               (x + 0.0, y + 0.03, 0.09)], 0.005, "metal")
    k.rod(p, (x, y + 0.03, 0.09), (x - 0.01, y + 0.028, 0.18), 0.015, "plastic")
    y = LEVELS[3]
    for i in range(6):
        x = -0.46 + i * 0.125
        for j in range(2 if i < 4 else 1):
            can(p, x, y + j * 0.107, 0.09, 0.055, 0.105, ("paper", "plastic", "enamel")[(i + j) % 3], False, False, 10)
    for i in range(3):
        x = 0.33 + i * 0.09
        k.rod(p, (x, y + 0.008, 0.18), (x, y + 0.008, 0.06), 0.008, "wood", 8)
        k.bx(p, x - 0.028, x + 0.028, y, y + 0.018, 0.025, 0.065, "metal", 0.002)
        k.bx(p, x - 0.027, x + 0.027, y + 0.002, y + 0.015, -0.045, 0.026, "fabric", 0.006)
    y = LEVELS[4]
    for i in range(9):
        spray(p, -0.47 + i * 0.075, y, 0.09, ("paper", "plastic", "enamel")[(i // 3) % 3])
    for x in (0.28, 0.45):
        can(p, x, y, 0.02, 0.078, 0.17, "paper", True)


def paint_can_shelf():
    p = k.prop("paint_can_shelf")
    frame(p)
    stock(p)
    return k.done(p, W, H, D, [(-W / 2, W / 2, 0.0, H, -D / 2, D / 2)], 1.0)


BUILDERS = {"paint_can_shelf": paint_can_shelf}
