"""The pizza topping bar (S107 batch 57), not lootable: `topping_bar`. 1.80 x 1.12 x 0.80 m.

A refrigerated pizza prep table against the wall: a stainless base on feet with four doors and a pull-out of
handles, a plastic cutting board along the front edge, and at the back a raised rail of seven inset pans (cheese,
sausage, peppers, olives ...) under a slim sneeze-guard frame."""
import common as c
from common import kit

W, H, D = 1.80, 1.12, 0.80
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.90
RAIL = 1.00


def base(p):
    for x in (-0.82, 0.82):
        for z in (-0.33, 0.33):
            p.add("body", kit.cyl(0.028, 0.0, 0.10, (x, z), "y", 10, slot="plastic", bev=0))
    p.add("body", c.box(-HW, HW, 0.10, TOP, BACK, FRONT - 0.040, slot="metal", bev=0.004))
    # four doors on the front, each a panel with a bar handle on stand-offs
    n = 4
    pitch = (W - 0.08) / n
    for i in range(n):
        x0 = -HW + 0.04 + i * pitch + 0.006
        x1 = x0 + pitch - 0.012
        p.add("body", c.box(x0, x1, 0.14, TOP - 0.05, FRONT - 0.040, FRONT - 0.016, slot="metal", bev=0.004))
        hx = x1 - 0.06 if i % 2 == 0 else x0 + 0.06
        p.add("body", kit.cyl(0.008, 0.50, 0.78, (hx, FRONT - 0.009), "y", 8, slot="metal", bev=0))
        for y in (0.52, 0.76):
            p.add("body", c.box(hx - 0.005, hx + 0.005, y - 0.004, y + 0.004, FRONT - 0.016, FRONT - 0.009,
                                slot="metal", bev=0, seg=1))
    # the gasket gap lines between the doors
    for i in range(1, n):
        x = -HW + 0.04 + i * pitch
        p.add("body", c.box(x - 0.004, x + 0.004, 0.14, TOP - 0.05, FRONT - 0.041, FRONT - 0.015, slot="plastic",
                            bev=0, seg=1))


def top(p):
    p.add("body", c.box(-HW, HW, TOP, TOP + 0.030, BACK, FRONT, slot="metal", bev=0.004))
    # the cutting board along the front, with a slightly lower lip at both ends
    p.add("body", c.box(-HW + 0.03, HW - 0.03, TOP + 0.030, TOP + 0.052, 0.12, FRONT - 0.03, slot="enamel", bev=0.004))
    # the rail housing, with its pans
    p.add("body", c.box(-HW, HW, TOP + 0.030, RAIL, BACK, 0.10, slot="metal", bev=0.004))
    n = 7
    pitch = (W - 0.10) / n
    toppings = ("paper", "fabric", "enamel", "plastic", "fabric", "paper", "enamel")
    for i in range(n):
        cx = -HW + 0.05 + (i + 0.5) * pitch
        a, b = cx - pitch / 2 + 0.012, cx + pitch / 2 - 0.012
        # the pan: a rim and four dark walls
        p.add("body", c.box(a, b, RAIL, RAIL + 0.008, BACK + 0.06, 0.07, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(a + 0.012, b - 0.012, RAIL + 0.008, RAIL + 0.012, BACK + 0.072, 0.058, slot="plastic",
                            bev=0, seg=1))
        # the food: a mound in the pan
        w = (b - a) / 2 - 0.02
        p.add("body", kit.lathe([(RAIL + 0.012, w), (RAIL + 0.030, w * 0.9), (RAIL + 0.050, w * 0.55),
                                 (RAIL + 0.058, 0.0)], (cx, 0.0, (BACK + 0.06 + 0.07) / 2), "y", 10,
                                slot=toppings[i], bev=0))


def guard(p):
    # the sneeze guard drawn as its frame: two end posts and a rail along the top and along the front
    for x in (-HW + 0.03, HW - 0.03):
        p.add("body", c.box(x - 0.010, x + 0.010, RAIL + 0.008, H, 0.06, 0.09, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW + 0.02, HW - 0.02, H - 0.022, H, 0.06, 0.09, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW + 0.02, HW - 0.02, RAIL + 0.008, RAIL + 0.028, 0.08, 0.10, slot="metal", bev=0.002, seg=1))
    for x in (-0.3, 0.6):
        p.add("body", c.box(x - 0.008, x + 0.008, RAIL + 0.028, H - 0.022, 0.065, 0.085, slot="metal", bev=0.001,
                            seg=1))


def topping_bar():
    p = c.Prop("topping_bar", "topping_bar")
    base(p)
    top(p)
    guard(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.9, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"topping_bar": topping_bar}
