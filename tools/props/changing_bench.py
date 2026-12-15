"""The changing bench (S107 batch 41), not lootable: `changing_bench`. 0.95 x 0.98 x 0.60 m.

A freestanding baby-changing bench: a tray top with a raised rim all round and a dished vinyl pad, four square
legs with stretchers, a low shelf underneath holding folded towels and an open storage basket. Against a wall."""
import math

import common as c
from common import kit

W, H, D = 0.95, 0.98, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.780


def legs(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.425, sz * 0.240
            p.add("body", c.box(x - 0.026, x + 0.026, 0.030, TOP, z - 0.026, z + 0.026, slot="wood", bev=0.004,
                                seg=1))
            p.add("body", c.box(x - 0.032, x + 0.032, 0.0, 0.032, z - 0.032, z + 0.032, slot="plastic", bev=0.003,
                                seg=1))
        p.add("body", c.box(sx * 0.425 - 0.018, sx * 0.425 + 0.018, 0.120, 0.165, -0.240, 0.240, slot="wood",
                            bev=0.003, seg=1))
    for sz in (-1, 1):
        p.add("body", c.box(-0.425, 0.425, 0.120, 0.165, sz * 0.240 - 0.018, sz * 0.240 + 0.018, slot="wood",
                            bev=0.003, seg=1))


def tray(p):
    p.add("body", c.box(-HW, HW, TOP, TOP + 0.035, BACK, FRONT, slot="wood", bev=0.006))
    rim_t = H - 0.025
    for sz in (-1, 1):                  # the raised rim, front and back
        z0, z1 = sorted((sz * 0.262, sz * FRONT))
        p.add("body", c.box(-HW, HW, TOP + 0.035, rim_t, z0, z1, slot="wood", bev=0.004, seg=1))
    for sx in (-1, 1):                  # and along the ends
        x0, x1 = sorted((sx * (HW - 0.038), sx * HW))
        p.add("body", c.box(x0, x1, TOP + 0.035, rim_t, -0.262, 0.262, slot="wood", bev=0.004, seg=1))
    for x in (-0.320, 0.320):           # rim screws
        for z in (-0.281, 0.281):
            p.add("body", kit.cyl(0.007, TOP + 0.035, rim_t + 0.002, (x, z), "y", 10, slot="metal", bev=0))

    def dish(q):
        u, w = 2 * q.x / 0.80, 2 * q.z / 0.44
        q = q.copy()
        if q.y > 0:
            q.y -= 0.018 * math.exp(-((u / 0.75) ** 2 + (w / 0.75) ** 2))
        return q

    pad = c.soft_box((0.800, 0.065, 0.440), 0.028, dish, flat=(8, 1, 5), round_=2, slot="enamel")
    p.add("body", pad.move(0.0, TOP + 0.035 + 0.0325, 0.0))
    p.add("body", c.box(0.230, 0.370, 0.855, 0.900, 0.110, 0.210, slot="fabric", bev=0.010))
    p.add("body", c.box(0.245, 0.355, 0.900, 0.932, 0.122, 0.198, slot="fabric", bev=0.008))


def shelf(p):
    y0 = 0.250
    p.add("body", c.box(-0.425, 0.425, y0, y0 + 0.028, -0.255, 0.255, slot="wood", bev=0.004, seg=1))
    top = y0 + 0.028
    for i in range(3):                  # folded towels on the left of the shelf
        p.add("body", c.box(-0.370, -0.040, top + i * 0.052, top + i * 0.052 + 0.048, -0.110, 0.130,
                            slot="fabric", bev=0.010, seg=1))
    # an open storage basket on the right: walls, a dark hollow inside and a rolled rim
    bx0, bx1, bz0, bz1 = 0.070, 0.380, -0.130, 0.145
    p.add("body", c.box(bx0, bx1, top, top + 0.020, bz0, bz1, slot="plastic", bev=0.003, seg=1))
    for a, b in ((bx0, bx0 + 0.018), (bx1 - 0.018, bx1)):
        p.add("body", c.box(a, b, top, top + 0.180, bz0, bz1, slot="plastic", bev=0.003, seg=1))
    for a, b in ((bz0, bz0 + 0.018), (bz1 - 0.018, bz1)):
        p.add("body", c.box(bx0, bx1, top, top + 0.180, a, b, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(bx0 + 0.018, bx1 - 0.018, top + 0.130, top + 0.145, bz0 + 0.018, bz1 - 0.018,
                        slot="plastic", bev=0))
    p.add("body", c.box(bx0 - 0.004, bx1 + 0.004, top + 0.168, top + 0.188, bz1 - 0.022, bz1 + 0.004,
                        slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(bx0 - 0.004, bx1 + 0.004, top + 0.168, top + 0.188, bz0 - 0.004, bz0 + 0.022,
                        slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(0.140, 0.310, top + 0.145, top + 0.168, -0.060, 0.080, slot="fabric", bev=0.006, seg=1))


def changing_bench():
    p = c.Prop("changing_bench", "changing_bench")
    legs(p)
    tray(p)
    shelf(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, TOP + 0.08, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"changing_bench": changing_bench}
