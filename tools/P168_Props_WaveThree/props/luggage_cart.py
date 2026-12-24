"""The hotel bellman's cart (P373), not lootable: `luggage_cart`. 1.12 x 1.86 x 0.66 m.

A birdcage cart: a carpeted deck in a metal rim with a rubber bumper, four tube uprights, two arched end hoops joined by
the hanging rail, corner finials and four castors (the front pair on swivel forks). Stands free, open above the deck."""
import math

import common as c
from common import kit

W, H, D = 1.12, 1.86, 0.66
PX, PZ = 0.485, 0.265          # the uprights
TOP = 1.50                     # where the hoops spring


def wheel(p, x, z):
    p.add("body", kit.cyl(0.011, 0.155, 0.215, (x, z), "y", 10, slot="metal", bev=0))       # swivel stem
    p.add("body", c.box(x - 0.038, x + 0.038, 0.145, 0.158, z - 0.035, z + 0.035, slot="metal", bev=0.002, seg=1))
    for s in (-1, 1):
        p.add("body", c.box(x + s * 0.028 - 0.004, x + s * 0.028 + 0.004, 0.070, 0.150, z - 0.022, z + 0.022,
                            slot="metal", bev=0.0015, seg=1))
    p.add("body", kit.lathe([(-0.022, 0.050), (-0.016, 0.070), (0.016, 0.070), (0.022, 0.050)], (x, 0.070, z), "x", 20,
                            slot="plastic", bev=0))
    p.add("body", kit.cyl(0.014, x - 0.036, x + 0.036, (0.070, z), "x", 10, slot="metal", bev=0.001))


def luggage_cart():
    p = c.Prop("luggage_cart", "luggage_cart")
    for sx in (-1, 1):
        for sz in (-1, 1):
            wheel(p, sx * 0.43, sz * 0.22)
    # the deck: tray, carpet, bumper
    p.add("body", kit.plan(kit.rrect(1.08, 0.62, 0.09), 0.212, 0.262, slot="metal", bev=0.006))
    p.add("body", kit.plan(kit.rrect(1.02, 0.56, 0.07), 0.262, 0.274, slot="fabric", bev=0.004))
    ring = [(x, 0.236, z) for x, z in kit.fillet(kit.rrect(1.095, 0.635, 0.098), 0)]
    p.add("body", c.tube(ring, 0.0125, 8, slot="plastic"))
    # uprights with collars, and the end hoops
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * PX, sz * PZ
            for y, r, h in ((0.274, 0.035, 0.018), (0.292, 0.026, 0.020), (0.86, 0.023, 0.025), (TOP - 0.02, 0.025, 0.030)):
                p.add("body", kit.cyl(r, y, y + h, (x, z), "y", 14, slot="metal", bev=0.003))
        arch = [(sx * PX, 0.27, -PZ), (sx * PX, 0.9, -PZ), (sx * PX, TOP, -PZ)]
        arch += [(sx * PX, TOP + 0.30 * math.sin(a), -PZ * math.cos(a)) for a in [math.pi * i / 16 for i in range(1, 16)]]
        arch += [(sx * PX, TOP, PZ), (sx * PX, 0.9, PZ), (sx * PX, 0.27, PZ)]
        p.add("body", c.tube(arch, 0.018, 10, closed=False, slot="metal"))
        p.add("body", c.tube([(sx * PX, TOP, -PZ), (sx * PX, TOP, PZ)], 0.012, 8, closed=False, slot="metal"))
        # crown finial
        p.add("body", kit.lathe([(1.795, 0.0), (1.797, 0.030), (1.815, 0.018), (1.830, 0.032), (1.850, 0.028),
                                 (1.860, 0.0)], (sx * PX, 0.0, 0.0), "y", 14, slot="metal", bev=0))
    # the hanging rail along the top, with two hangers left on it
    p.add("body", c.tube([(-PX, 1.795, 0.0), (PX, 1.795, 0.0)], 0.016, 10, closed=False, slot="metal"))
    for hx in (-0.14, 0.22):
        hook = [(hx, 1.772 + 0.026 * math.sin(a), 0.026 * math.cos(a)) for a in [math.radians(a) for a in range(-20, 211, 23)]]
        hook += [(hx, 1.720, 0.0)]
        p.add("body", c.tube(hook[::1], 0.0028, 5, closed=False, slot="metal"))
        p.add("body", c.tube([(hx, 1.720, 0.0), (hx, 1.650, 0.205), (hx, 1.632, 0.200), (hx, 1.632, -0.200),
                              (hx, 1.650, -0.205)], 0.007, 6, closed=True, slot="wood"))
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.55)
    p.anchors["interact"] = (0.0, 0.90, D / 2)
    p.col = [(-0.56, 0.56, 0.0, 0.275, -0.33, 0.33), (-PX - 0.033, PX + 0.033, 1.775, H, -0.033, 0.033)]
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.col.append((sx * PX - 0.02, sx * PX + 0.02, 0.275, TOP, sz * PZ - 0.02, sz * PZ + 0.02))
    return p


BUILDERS = {"luggage_cart": luggage_cart}
