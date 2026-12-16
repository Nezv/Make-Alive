"""The self-order screen (S107 batch 58), not lootable: `order_screen`. 0.56 x 1.66 x 0.46 m.

A freestanding ordering kiosk for the burger bar's counter, flat backed: a floor plate, a slim column, a head with a
big portrait touch screen (a lit-dark glass in a steel bezel, tilted back a little), a header bar over it, and below
the screen a card reader with its pad and a receipt slot with a paper tongue."""
import math

import common as c
from common import kit

W, H, D = 0.56, 1.66, 0.46
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TILT = math.radians(8)


def body(p):
    p.add("body", c.box(-HW + 0.02, HW - 0.02, 0.0, 0.025, BACK, FRONT, slot="metal", bev=0.004))
    # the column, wider at the back, with a flat front; and the head above it
    p.add("body", kit.prism([(BACK, 0.025), (0.06, 0.025), (0.06, 0.95), (BACK, 0.95)], -0.19, 0.19, slot="metal", bev=0.004))
    p.add("body", kit.prism([(BACK, 0.90), (0.17, 0.98), (0.12, 1.52), (0.12, 1.64), (BACK, 1.66)], -HW, HW, slot="metal",
                            bev=0.005))
    # the header bar over the screen
    p.add("body", c.box(-HW + 0.02, HW - 0.02, 1.575, 1.635, 0.12, 0.15, slot="enamel", bev=0.004, seg=1))
    p.add("body", kit.cyl(0.018, 0.15, 0.155, (-0.19, 1.605), "z", 14, slot="plastic", bev=0))
    p.add("body", c.box(-0.12, 0.17, 1.598, 1.612, 0.15, 0.155, slot="plastic", bev=0, seg=1))


def screen(p):
    # the screen sits on the head's slanted face (from z 0.12 at y 0.98 to 0.17 at y 1.52), as a thin box turned with it
    ang = math.atan2(0.05, 0.54)
    cy, cz = 1.245, 0.150
    bez = c.box(-0.225, 0.225, -0.285, 0.285, 0.0, 0.012, slot="metal", bev=0.003).rot_x(-ang).move(0.0, cy, cz)
    p.add("body", bez)
    glass = c.box(-0.205, 0.205, -0.265, 0.265, 0.012, 0.016, slot="plastic", bev=0.001, seg=1).rot_x(-ang).move(0.0, cy, cz)
    p.add("body", glass)
    # the lit tiles: a row of four panels on the glass, drawn as paper-light blocks
    for k in range(4):
        x = -0.14 + k * 0.093
        p.add("body", c.box(x - 0.038, x + 0.038, 0.10, 0.20, 0.016, 0.018, slot="paper", bev=0, seg=1)
              .rot_x(-ang).move(0.0, cy, cz))
    p.add("body", c.box(-0.185, 0.185, -0.20, 0.06, 0.016, 0.018, slot="enamel", bev=0, seg=1).rot_x(-ang).move(0.0, cy, cz))


def payment(p):
    # a card reader pad on a small shelf and the receipt slot, on the column's front
    p.add("body", c.box(-0.19, 0.19, 0.84, 0.88, 0.06, 0.20, slot="metal", bev=0.004))
    p.add("body", c.box(-0.12, 0.00, 0.88, 0.905, 0.10, 0.19, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(-0.045, -0.015, 0.905, 0.909, 0.12, 0.16, slot="enamel", bev=0, seg=1))
    p.add("body", c.box(0.04, 0.16, 0.86, 0.875, 0.10, 0.19, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(0.07, 0.13, 0.87, 0.874, 0.19, 0.22, slot="paper", bev=0, seg=1))
    # a small speaker grille on the column face
    for i in range(5):
        y = 0.62 + i * 0.016
        p.add("body", c.box(-0.05, 0.05, y, y + 0.005, 0.060, 0.063, slot="plastic", bev=0, seg=1))


def order_screen():
    p = c.Prop("order_screen", "order_screen")
    body(p)
    screen(p)
    payment(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.8)
    p.anchors["interact"] = (0.0, 1.2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"order_screen": order_screen}
