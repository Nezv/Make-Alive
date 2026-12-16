"""The framed wall menu (S107 batch 57), not lootable: `wall_menu`. 0.74 x 1.00 x 0.045 m.

A portrait chalk-style menu on the pizzeria's wall: the origin is at its own bottom, flat backed, the room lifts it. A
wooden frame, a dark slate panel, a round pizza drawn as a disc with its slice lines at the top, then a title bar
and rows of item and price strokes (no lettering) in three groups."""
import math

import common as c
from common import kit

W, H, D = 0.74, 1.00, 0.045
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.004                     # the slate's face


def frame(p):
    p.add("body", c.box(-HW + 0.03, HW - 0.03, 0.03, H - 0.03, BACK, FACE, slot="plastic", bev=0.002))
    p.add("body", c.frame_loft(-HW, HW, 0.0, H, [(0.0, BACK), (0.0, FRONT - 0.006), (0.006, FRONT), (0.034, FRONT),
                                                  (0.040, FACE + 0.006), (0.040, FACE)], slot="wood", bev=0.001))


def art(p):
    z0, z1 = FACE, FACE + 0.003
    # a pizza at the top: a disc, its crust ring and eight slice lines
    cx, cy, r = 0.0, H - 0.20, 0.11
    p.add("body", kit.lathe([(z0, 0.0), (z0, r), (z1 + 0.001, r), (z1 + 0.001, r - 0.012), (z1, r - 0.012), (z1, 0.0)],
                            (cx, cy, 0.0), "z", 28, slot="paper", bev=0))
    for k in range(4):
        a = k * math.pi / 4
        p.add("body", c.box(-0.0015, 0.0015, -r + 0.012, r - 0.012, z1, z1 + 0.002, slot="plastic", bev=0, seg=1)
              .rot("Z", a).move(cx, cy, 0.0))
    for k in range(7):                                       # toppings: little round blobs
        a = k * 2.399
        rr = 0.02 + 0.07 * ((k * 0.43) % 1.0)
        p.add("body", kit.cyl(0.011, z1, z1 + 0.003, (cx + rr * math.cos(a), cy + rr * math.sin(a)), "z", 8,
                              slot="enamel", bev=0))
    # the title bar
    p.add("body", c.box(-0.27, 0.27, H - 0.405, H - 0.360, z0, z0 + 0.003, slot="paper", bev=0, seg=1))
    # three groups of item and price strokes
    y = H - 0.46
    for g, n in enumerate((3, 3, 3)):
        p.add("body", c.box(-0.30, -0.12, y, y + 0.020, z0, z0 + 0.003, slot="enamel", bev=0, seg=1))
        y -= 0.036
        for i in range(n):
            wid = 0.30 + 0.07 * ((i * 3 + g) % 3)
            p.add("body", c.box(-0.30, -0.30 + wid - 0.04, y, y + 0.014, z0, z0 + 0.0025, slot="paper", bev=0, seg=1))
            p.add("body", c.box(0.22, 0.30, y, y + 0.014, z0, z0 + 0.0025, slot="metal", bev=0, seg=1))
            y -= 0.036
        y -= 0.020


def wall_menu():
    p = c.Prop("wall_menu", "wall_menu")
    frame(p)
    art(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 1.5)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"wall_menu": wall_menu}
