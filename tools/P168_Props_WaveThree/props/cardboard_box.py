"""The cardboard box (S107), lootable: `cardboard_box_closed` and `cardboard_box_open`. 0.50 x 0.40 x 0.40 m.

A slotted carton: four 8 mm walls, the bottom flaps showing inside, two side flaps under a front and a back flap,
each hinged on its crease; tape along the seam (slit when open) with its ends down the walls, a label and two
this-way-up arrows. Full it holds books, tins and a small carton."""
import math

import common as c
from common import kit

W, H, D = 0.50, 0.40, 0.40
HW, BACK, FRONT = W / 2, -D / 2 + 0.002, D / 2 - 0.002     # the walls: tape and print stand proud of them
T = 0.008
SIDE_TOP = H - 2 * T                 # the side walls, under the side flaps
LONG_TOP = H - T                     # the front and back walls


def board(x0, x1, y0, y1, z0, z1, slot="paper"):
    return c.box(x0, x1, y0, y1, z0, z1, slot=slot, bev=0.0022, seg=1)


def walls(p):
    p.add("body", board(-HW, HW, 0.0, T, BACK, FRONT))
    for x0, x1 in ((-HW + T, -0.005), (0.005, HW - T)):          # the bottom's inner flaps
        p.add("body", board(x0, x1, T, T + 0.003, BACK + T, FRONT - T))
    p.add("body", board(-HW, HW, T, LONG_TOP, FRONT - T, FRONT))
    p.add("body", board(-HW, HW, T, LONG_TOP, BACK, BACK + T))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - T), s * HW))
        p.add("body", board(x0, x1, T, SIDE_TOP, BACK + T, FRONT - T))
    # the tape's ends, down the front and back walls
    for z0, z1 in ((FRONT, FRONT + 0.0012), (BACK - 0.0012, BACK)):
        p.add("body", c.box(-0.030, 0.030, H - 0.085, LONG_TOP, z0, z1, slot="fabric", bev=0))
    # the label and the arrows
    p.add("body", c.box(0.055, 0.195, 0.150, 0.250, FRONT, FRONT + 0.0012, slot="enamel", bev=0))
    for i, wide in enumerate((0.110, 0.085, 0.100)):
        y = 0.220 - 0.026 * i
        p.add("body", c.box(0.070, 0.070 + wide, y, y + 0.009, FRONT + 0.0008, FRONT + 0.0020, slot="plastic", bev=0))
    for x in (-0.180, -0.120):
        head = [(x - 0.022, 0.120), (x + 0.022, 0.120), (x, 0.155)]
        p.add("body", kit.section(head, FRONT, FRONT + 0.0015, slot="plastic", bev=0))
        p.add("body", c.box(x - 0.008, x + 0.008, 0.078, 0.121, FRONT, FRONT + 0.0015, slot="plastic", bev=0))
    p.add("body", c.box(-0.205, -0.095, 0.062, 0.072, FRONT, FRONT + 0.0015, slot="plastic", bev=0))


def flaps(p, opened):
    long = FRONT - 0.001
    # (part, board, pivot, axis, how far it stands open in degrees)
    for name, s, z, turn in (("flap_front", 1, FRONT, 222), ("flap_back", -1, BACK, -84)):
        z0, z1 = sorted((z, z - s * long))
        p.add(name, board(-HW, HW, LONG_TOP, H, z0, z1))
        z0, z1 = sorted((z - s * (long - 0.030), z - s * long))          # half the tape, along the seam
        p.add(name, c.box(-HW + 0.002, HW - 0.002, H - 0.0002, H + 0.0010, z0, z1, slot="fabric", bev=0))
        p.hinge(name, (0.0, LONG_TOP, z), math.radians(turn) if opened else 0.0, axis="x")
    for name, s, turn in (("flap_l", -1, 232), ("flap_r", 1, -158)):
        x0, x1 = sorted((s * HW, s * (HW - 0.198)))
        p.add(name, board(x0, x1, SIDE_TOP, LONG_TOP - 0.0003, BACK + T + 0.001, FRONT - T - 0.001))
        p.hinge(name, (s * HW, SIDE_TOP, 0.0), math.radians(turn) if opened else 0.0, axis="z")


def contents(p):
    base = T + 0.003
    x = -0.225
    for wide, tall, deep in ((0.038, 0.245, 0.175), (0.030, 0.225, 0.160), (0.048, 0.262, 0.185), (0.034, 0.215, 0.165)):
        p.add("books", c.box(x, x + wide, base, base + tall, -0.165, -0.165 + deep, slot="fabric", bev=0.004, seg=1))
        p.add("books", c.box(x + 0.005, x + wide - 0.005, base + tall - 0.002, base + tall + 0.002, -0.160,
                             -0.170 + deep, slot="paper", bev=0))
        x += wide + 0.003
    for cx, cz, tall in ((0.030, 0.100, 0.115), (0.115, 0.110, 0.115), (0.185, 0.045, 0.150), (-0.060, 0.115, 0.095)):
        p.add("clutter", kit.lathe([(base, 0.036), (base + 0.006, 0.040), (base + tall - 0.006, 0.040),
                                    (base + tall, 0.036)], (cx, 0, cz), "y", 16, slot="metal", bev=0.001))
    p.add("boxes", c.box(0.015, 0.215, base, base + 0.150, -0.170, -0.040, slot="wood", bev=0.005, seg=1))
    p.add("boxes", c.box(0.040, 0.180, base + 0.150, base + 0.215, -0.160, -0.060, slot="enamel", bev=0.004, seg=1))


def cardboard_box(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"cardboard_box_{state}", "cardboard_box", state, f"cardboard_box_{other}", lootable=True)
    walls(p)
    flaps(p, state == "open")
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, -D / 2, D / 2)]
    return p


BUILDERS = {"cardboard_box_closed": lambda: cardboard_box("closed"), "cardboard_box_open": lambda: cardboard_box("open")}
