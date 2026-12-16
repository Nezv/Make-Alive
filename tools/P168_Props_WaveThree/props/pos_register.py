"""The counter point-of-sale register (S107 batch 57), not lootable: `pos_register`. 0.46 x 0.42 x 0.44 m.

A pizzeria's till: a cash drawer case with its front and lock, a touch screen leaning back on a stalk, a receipt
printer with its paper roll on the right and a card reader on the left, the origin on the counter under it."""
import math

import common as c
from common import kit

W, H, D = 0.46, 0.42, 0.44
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CASE = 0.095                       # the drawer case's top


def case(p):
    p.add("body", c.box(-HW, HW, 0.0, CASE, BACK, FRONT - 0.020, slot="enamel", bev=0.006))
    # the drawer front stands proud, with a lock and a notch for the fingers
    p.add("body", c.box(-HW + 0.010, HW - 0.010, 0.012, CASE - 0.010, FRONT - 0.020, FRONT - 0.004, slot="metal",
                        bev=0.004))
    p.add("body", c.box(-0.060, 0.060, CASE - 0.036, CASE - 0.020, FRONT - 0.004, FRONT, slot="plastic", bev=0.002,
                        seg=1))
    p.add("body", kit.cyl(0.008, FRONT - 0.004, FRONT - 0.001, (0.17, CASE - 0.030), "z", 10, slot="plastic", bev=0))


def lean(x0, x1, bot, top, thick, slot, out=0.0, t0=0.0, t1=1.0, bev=0.004):
    """A flat slab leaning back: bot and top are the (z, y) of its front face's lower and upper edges."""
    (bz, by), (tz, ty) = bot, top
    dz, dy = tz - bz, ty - by
    ln = math.hypot(dz, dy)
    nz, ny = dy / ln, -dz / ln                      # the way the front face looks (+z, up)
    f = lambda t, o: (bz + dz * t + nz * o, by + dy * t + ny * o)
    pts = [f(t0, out), f(t1, out), f(t1, out - thick), f(t0, out - thick)]
    return kit.prism(pts, x0, x1, slot=slot, bev=bev, seg=1)


def screen(p):
    cx, z = 0.0, -0.075
    p.add("body", c.box(cx - 0.085, cx + 0.085, CASE, CASE + 0.014, z - 0.095, z + 0.105, slot="plastic", bev=0.005))
    p.add("body", kit.cyl(0.020, CASE + 0.014, 0.225, (cx, z), "y", 14, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.016, -0.12, 0.12, (0.222, z), "x", 12, slot="metal", bev=0.001))
    bot, top = (z + 0.05, 0.215), (z - 0.045, 0.415)
    p.add("body", lean(cx - 0.150, cx + 0.150, bot, top, 0.026, "plastic", bev=0.006))
    p.add("body", lean(cx - 0.138, cx + 0.138, bot, top, 0.002, "enamel", out=0.002, t0=0.07, t1=0.95, bev=0))


def printer(p):
    x0, x1 = 0.105, 0.215
    p.add("body", c.box(x0, x1, CASE, CASE + 0.092, -0.115, 0.075, slot="plastic", bev=0.006))
    # the paper roll under its lid and the exit slot
    p.add("body", kit.cyl(0.040, x0 + 0.005, x1 - 0.005, (CASE + 0.092, -0.040), "x", 18, slot="paper", bev=0.0005))
    p.add("body", c.box(x0 + 0.015, x1 - 0.015, CASE + 0.058, CASE + 0.068, 0.070, 0.078, slot="metal", bev=0.001,
                        seg=1))
    p.add("body", c.box(x0 + 0.040, x1 - 0.040, CASE + 0.082, CASE + 0.086, 0.040, 0.060, slot="enamel", bev=0.001,
                        seg=1))


def reader(p):
    p.add("body", c.box(-0.215, -0.115, CASE, CASE + 0.016, 0.060, 0.180, slot="plastic", bev=0.004))
    p.add("body", c.box(-0.205, -0.125, CASE + 0.016, CASE + 0.026, 0.080, 0.160, slot="plastic", bev=0.004))
    p.add("body", c.box(-0.198, -0.132, CASE + 0.026, CASE + 0.028, 0.092, 0.150, slot="enamel", bev=0.001, seg=1))


def pos_register():
    p = c.Prop("pos_register", "pos_register")
    case(p)
    screen(p)
    printer(p)
    reader(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.5)
    p.anchors["interact"] = (0.0, 0.15, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pos_register": pos_register}
