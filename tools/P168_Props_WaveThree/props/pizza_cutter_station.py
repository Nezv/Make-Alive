"""The pizza cutting station (S107 batch 56), not lootable: `pizza_cutter_station`. 1.20 x 1.08 x 0.70 m.

A stainless table with a backsplash and an undershelf: a round wooden board with a cut pizza, a rocker blade standing
beside it and a stack of flat pizza boxes at one end."""
import math

import common as c
from common import kit

W, H, D = 1.20, 1.08, 0.70
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.90


def table(p):
    p.add("body", c.box(-HW, HW, TOP - 0.04, TOP, BACK, FRONT, slot="metal", bev=0.008))
    # the rolled front edge and the backsplash
    p.add("body", kit.cyl(0.014, -HW + 0.01, HW - 0.01, (TOP - 0.014, FRONT - 0.016), "x", 12, slot="metal", bev=0))
    p.add("body", c.box(-HW, HW, TOP, 1.06, BACK, BACK + 0.020, slot="metal", bev=0.004))
    for x in (-0.54, 0.54):
        for z in (BACK + 0.05, FRONT - 0.05):
            p.add("body", c.box(x - 0.025, x + 0.025, 0.0, TOP - 0.04, z - 0.025, z + 0.025, slot="metal", bev=0.002))
            p.add("body", kit.cyl(0.032, 0.0, 0.014, (x, z), "y", 10, slot="plastic", bev=0.001))
    p.add("body", c.box(-HW + 0.03, HW - 0.03, 0.22, 0.245, BACK + 0.03, FRONT - 0.03, slot="metal", bev=0.004))
    for z in (BACK + 0.05, FRONT - 0.05):                     # side rails
        p.add("body", c.box(-0.54, 0.54, TOP - 0.10, TOP - 0.04, z - 0.01, z + 0.01, slot="metal", bev=0.001, seg=1))
    # things on the shelf below
    p.add("body", c.box(-0.40, -0.05, 0.245, 0.42, -0.22, 0.20, slot="paper", bev=0.006, seg=1))
    p.add("body", c.box(0.05, 0.40, 0.245, 0.34, -0.20, 0.22, slot="plastic", bev=0.006, seg=1))


def pizza(p, cx, cz, y):
    r = 0.165
    p.add("board", kit.lathe([(y, 0.0), (y, 0.215), (y + 0.022, 0.222), (y + 0.030, 0.0)], (cx, 0.0, cz), "y", 28,
                             slot="wood", bev=0))
    p.add("pie", kit.lathe([(y + 0.030, 0.0), (y + 0.030, r), (y + 0.040, r + 0.012), (y + 0.052, r + 0.006),
                            (y + 0.044, r - 0.012), (y + 0.034, r - 0.014), (y + 0.034, 0.0)], (cx, 0.0, cz), "y", 28,
                           slot="paper", bev=0))
    for k in range(8):                              # the cuts, thin dark lines
        a = math.radians(k * 45 + 22.5)
        p.add("pie", c.box(-0.0016, 0.0016, y + 0.034, y + 0.0365, 0.0, r + 0.006, slot="plastic", bev=0, seg=1)
              .rot("Y", -a, (0, 0, 0)).move(cx, 0, cz))
    for k in range(9):                              # toppings
        a = k * 2.399
        rr = 0.03 + 0.12 * ((k * 0.37) % 1.0)
        p.add("pie", kit.cyl(0.014, y + 0.034, y + 0.040, (cx + rr * math.cos(a), cz + rr * math.sin(a)), "y", 8,
                             slot="enamel" if k % 2 else "plastic", bev=0))


def blade(p):
    """A rocker cutter standing on its curved edge by the board: a crescent blade, two posts and a bar between."""
    y, z = TOP, 0.24
    arc = [(-0.17 + 0.34 * i / 8, 0.06 * (2 * i / 8 - 1) ** 2) for i in range(9)]
    pts = [(x, y + h) for x, h in arc] + [(0.17, y + 0.075), (-0.17, y + 0.075)]
    p.add("tool", kit.section(pts, z - 0.0015, z + 0.0015, slot="metal", bev=0))
    for x in (-0.16, 0.16):
        p.add("tool", kit.cyl(0.009, y + 0.07, y + 0.125, (x, z), "y", 8, slot="plastic", bev=0))
    p.add("tool", kit.cyl(0.011, -0.17, 0.17, (y + 0.130, z), "x", 10, slot="plastic", bev=0.001))


def boxes(p):
    for i in range(4):
        y0 = TOP + i * 0.044
        p.add("boxes", c.box(0.26, 0.58, y0, y0 + 0.042, -0.19, 0.13, slot="paper", bev=0.004, seg=1))
        p.add("boxes", c.box(0.262, 0.578, y0 + 0.020, y0 + 0.024, -0.1905, 0.1305, slot="plastic", bev=0, seg=1))


def pizza_cutter_station():
    p = c.Prop("pizza_cutter_station", "pizza_cutter_station")
    table(p)
    pizza(p, -0.28, 0.02, TOP)
    boxes(p)
    blade(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pizza_cutter_station": pizza_cutter_station}
