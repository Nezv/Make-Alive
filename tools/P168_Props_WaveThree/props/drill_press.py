"""The floor pillar drill (P373), not lootable: `drill_press`. 0.60 x 1.75 x 0.80 m.

A ribbed cast base bolted down, a steel column with its rack, a slotted round table on a cranked collar with a block
in a vice on it, the head with its belt cover, motor behind, quill with a keyed chuck and a bit, the three-spoke feed
handle with ball ends, a depth scale, buttons and a chip guard."""
import math

import common as c
from common import kit
import kit69 as k

W, H, D = 0.60, 1.75, 0.80
CZ = -0.14                      # the column
SZ = 0.17                       # the spindle


def base(p):
    p.add("body", kit.plan([(-0.20, -0.33, 0.05), (0.20, -0.33, 0.05), (0.23, 0.36, 0.09), (-0.23, 0.36, 0.09)],
                           0.0, 0.065, slot="enamel", bev=0.012, seg=2))
    k.bx(p, -0.14, 0.14, 0.065, 0.085, 0.02, 0.30, "metal", 0.006)
    for x in (-0.075, 0.0, 0.075):
        k.bx(p, x - 0.009, x + 0.009, 0.085, 0.087, 0.05, 0.29, "plastic", 0)
    k.bolts(p, [(x, 0.065, z) for x in (-0.17, 0.17) for z in (-0.27, 0.30)], "+y", 0.018, 0.014)
    k.cyl(p, 0.085, 0.065, 0.16, (0.0, CZ), "y", 24, "enamel", 0.012)
    k.cyl(p, 0.045, 0.14, 1.40, (0.0, CZ), "y", 24, "metal")
    for i in range(44):
        y = 0.55 + i * 0.012
        k.bx(p, -0.011, 0.011, y, y + 0.006, CZ + 0.044, CZ + 0.052, "metal", 0)


def table(p):
    y = 0.90
    k.cyl(p, 0.075, y - 0.11, y - 0.01, (0.0, CZ), "y", 24, "enamel", 0.008)
    p.add("body", kit.prism([(CZ, y - 0.10), (CZ + 0.20, y - 0.035), (CZ + 0.20, y - 0.01), (CZ, y - 0.01)],
                            -0.035, 0.035, slot="enamel", bev=0.006))
    k.cyl(p, 0.205, y - 0.01, y + 0.03, (0.0, SZ - 0.02), "y", 36, "metal", 0.008)
    for x in (-0.11, 0.11):
        k.bx(p, x - 0.010, x + 0.010, y + 0.0295, y + 0.031, 0.04, 0.26, "plastic", 0)
    k.handwheel(p, (0.16, y - 0.06, CZ), 0.05, "x", tube_r=0.007)
    k.rod(p, (0.06, y - 0.06, CZ), (0.16, y - 0.06, CZ), 0.012)
    k.rod(p, (-0.07, y - 0.06, CZ), (-0.15, y - 0.06, CZ + 0.04), 0.009)
    # vice and work
    k.bx(p, -0.085, 0.085, y + 0.03, y + 0.055, 0.08, 0.26, "enamel", 0.005)
    for z0, z1 in ((0.085, 0.12), (0.22, 0.255)):
        k.bx(p, -0.085, 0.085, y + 0.055, y + 0.10, z0, z1, "enamel", 0.005)
    k.bx(p, -0.060, 0.060, y + 0.055, y + 0.115, 0.12, 0.22, "metal", 0.003)
    k.rod(p, (0.0, y + 0.075, 0.255), (0.0, y + 0.075, 0.33), 0.012)
    k.rod(p, (-0.055, y + 0.075, 0.33), (0.055, y + 0.075, 0.33), 0.007)


def head(p):
    k.bx(p, -0.12, 0.12, 1.31, 1.55, -0.21, 0.25, "enamel", 0.045, 3)
    p.add("body", kit.plan([(-0.14, -0.30, 0.07), (0.14, -0.30, 0.07), (0.13, 0.28, 0.10), (-0.13, 0.28, 0.10)],
                           1.55, 1.70, slot="enamel", bev=0.03, seg=3))
    k.cyl(p, 0.035, 1.70, 1.715, (0.0, 0.08), "y", 16, "plastic")
    # motor at the back
    k.cyl(p, 0.095, 1.33, 1.56, (0.0, -0.295), "y", 24, "metal", 0.012)
    for i in range(7):
        k.cyl(p, 0.105, 1.36 + i * 0.025, 1.368 + i * 0.025, (0.0, -0.295), "y", 24, "metal", 0.001)
    k.bx(p, -0.05, 0.05, 1.38, 1.50, -0.40, -0.36, "plastic", 0.008)
    k.hose(p, [(0.0, 1.40, -0.39), (0.06, 1.20, -0.35), (0.02, 0.60, -0.24), (0.09, 0.10, -0.29), (0.14, 0.012, -0.38)],
           0.009)
    # quill, chuck and bit
    k.cyl(p, 0.042, 1.24, 1.31, (0.0, SZ), "y", 20, "metal", 0.005)
    k.cyl(p, 0.024, 1.17, 1.24, (0.0, SZ), "y", 16)
    k.lathe(p, [(1.085, 0.016), (1.10, 0.030), (1.165, 0.036), (1.17, 0.022)], (0.0, 0, SZ), "y", 20, "metal")
    k.cyl(p, 0.037, 1.135, 1.150, (0.0, SZ), "y", 20, "plastic", 0.002)
    k.cyl(p, 0.007, 1.015, 1.085, (0.0, SZ), "y", 8)
    for i in range(2):
        pts = [(0.008 * math.cos(t * 0.8 + i * math.pi), 1.02 + t * 0.006,
                SZ + 0.008 * math.sin(t * 0.8 + i * math.pi)) for t in range(12)]
        p.add("body", c.tube(pts, 0.002, 4, closed=False, slot="metal"))
    # feed handle
    hub = (0.165, 1.40, 0.05)
    k.cyl(p, 0.045, 0.12, 0.175, (hub[1], hub[2]), "x", 20, "metal", 0.006)
    for i in range(3):
        a = 2 * math.pi * i / 3 + 0.6
        tip = (0.235, hub[1] + 0.20 * math.sin(a), hub[2] + 0.20 * math.cos(a))
        k.rod(p, hub, tip, 0.009)
        ball = [(0.026 * math.cos(t), 0.026 * math.sin(t)) for t in [math.pi * (j / 8 - 0.5) for j in range(9)]]
        k.lathe(p, [(s, max(r, 0.0)) for r, s in ball], tip, "x", 12, "plastic")
    # front: start and stop, depth scale, chip guard
    k.bx(p, -0.09, 0.02, 1.37, 1.50, 0.25, 0.265, "plastic", 0.006)
    k.cyl(p, 0.018, 0.265, 0.280, (-0.035, 1.465), "z", 14, "enamel", 0.003)
    k.cyl(p, 0.022, 0.265, 0.284, (-0.035, 1.405), "z", 14, "paper", 0.005)
    k.bx(p, 0.05, 0.085, 1.33, 1.53, 0.25, 0.256, "paper", 0.001)
    for i in range(12):
        k.bx(p, 0.052, 0.068 + 0.010 * (i % 3 == 0), 1.345 + i * 0.015, 1.348 + i * 0.015, 0.255, 0.258, "plastic", 0)
    ring = [(0.075 * math.sin(a), 1.19, SZ + 0.075 * math.cos(a)) for a in [math.radians(-80 + i * 16) for i in range(11)]]
    p.add("body", c.tube(ring, 0.005, 6, closed=False, slot="metal"))
    for q in (ring[0], ring[-1]):
        k.rod(p, q, (q[0] * 0.6, 1.32, SZ), 0.005)


def drill_press():
    p = k.prop("drill_press")
    base(p)
    table(p)
    head(p)
    hw, hd = W / 2, D / 2
    col = [(-0.23, 0.23, 0.0, 0.09, -hd, 0.36), (-0.21, 0.21, 0.09, 1.05, -0.24, hd), (-hw, hw, 1.05, H, -hd, 0.29)]
    return k.done(p, W, H, D, col, 1.2)


BUILDERS = {"drill_press": drill_press}
