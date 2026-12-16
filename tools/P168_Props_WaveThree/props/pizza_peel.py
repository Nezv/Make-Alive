"""The pizza peels on their rail (S107 batch 56), not lootable: `pizza_peel`. 0.62 x 1.60 x 0.09 m.

Hangs on the kitchen wall: the origin is at the bottom of the blades, flat backed. A wooden rail high up on two
brackets carries a square aluminium peel and a round turning peel, hung over the rail from the tips of their long
handles, the blades down by the floor-line."""
import common as c
from common import kit

W, H, D = 0.62, 1.60, 0.09
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RAIL_Y = 1.48
Z = BACK + 0.058                 # the peels' plane, in front of the rail


def rail(p):
    p.add("body", c.box(-HW, HW, RAIL_Y, RAIL_Y + 0.070, BACK, BACK + 0.030, slot="wood", bev=0.004))
    for x in (-0.25, 0.25):
        p.add("body", c.box(x - 0.025, x + 0.025, RAIL_Y - 0.03, RAIL_Y + 0.10, BACK, BACK + 0.012, slot="metal",
                            bev=0.002, seg=1))


def hook(p, cx):
    p.add("body", c.box(cx - 0.012, cx + 0.012, RAIL_Y + 0.070, RAIL_Y + 0.096, BACK + 0.004, Z + 0.012,
                        slot="wood", bev=0.003, seg=1))


def square_peel(p, cx):
    p.add("body", c.box(cx - 0.150, cx + 0.150, 0.0, 0.350, Z - 0.0025, Z + 0.0025, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(cx - 0.150, cx + 0.150, 0.340, 0.390, Z - 0.0035, Z + 0.0035, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.0125, 0.37, RAIL_Y + 0.096, (cx, Z), "y", 10, slot="wood", bev=0.001))
    hook(p, cx)


def round_peel(p, cx):
    p.add("body", kit.cyl(0.105, Z - 0.0025, Z + 0.0025, (cx, 0.105), "z", 24, slot="metal", bev=0))
    p.add("body", kit.cyl(0.010, 0.20, RAIL_Y + 0.096, (cx, Z), "y", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.015, 1.10, RAIL_Y + 0.096, (cx, Z), "y", 10, slot="wood", bev=0.001))
    hook(p, cx)


def pizza_peel():
    p = c.Prop("pizza_peel", "pizza_peel")
    rail(p)
    square_peel(p, -0.14)
    round_peel(p, 0.16)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.9, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pizza_peel": pizza_peel}
