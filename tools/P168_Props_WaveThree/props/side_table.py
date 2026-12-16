"""The three-legged side table (S107 batch 23), not lootable: `side_table`. 0.60 x 0.50 x 0.60 m.

A round wooden top with a rounded edge and a thin apron ring under it, three tapered legs splayed out (one at the front,
two at the back, so it backs flat into a corner), a small three-lobed shelf lashed between the legs and a metal cap
on each foot."""
import math

import common as c
from common import kit

W, H, D = 0.60, 0.50, 0.60
HW = W / 2
TOP0, TOP1 = 0.462, 0.4965
SPLAY = (0.158, 0.215)          # leg centre radius at the top and at the floor
ANGLES = [90, 210, 330]         # degrees: 90 is +z, the front


def leg_ring(r_c, a, half, y, n=8):
    cx, cz = r_c * math.cos(a), r_c * math.sin(a)
    return [(cx + half * math.cos(2 * math.pi * k / n + a), y, cz + half * math.sin(2 * math.pi * k / n + a))
            for k in range(n)]


def side_table():
    p = c.Prop("side_table", "side_table")
    # the top: a turned slab with a rounded edge
    p.add("body", kit.lathe([(TOP0, 0.0), (TOP0, 0.272), (TOP0 + 0.004, 0.290), (TOP0 + 0.020, 0.300), (TOP1 - 0.004, 0.298),
                             (TOP1, 0.285), (TOP1, 0.0)], (0, 0, 0), "y", 48, slot="wood", bev=0))
    # an inlaid ring on the top
    p.add("body", c.tube([(0.230 * math.cos(2 * math.pi * i / 48), TOP1 + 0.0005, 0.230 * math.sin(2 * math.pi * i / 48))
                          for i in range(48)], 0.0025, 5, slot="plastic"))
    # the apron, a ring under the top
    p.add("body", kit.lathe([(0.400, 0.250), (TOP0, 0.250), (TOP0, 0.236), (0.400, 0.236)], (0, 0, 0), "y", 48,
                            closed=True, slot="wood", bev=0))
    for ang in ANGLES:
        a = math.radians(ang)
        # the leg: a tapered eight-sided post, wide under the top, thin at the foot
        rings = [leg_ring(SPLAY[1], a, 0.0105, 0.018), leg_ring(SPLAY[1] - 0.012, a, 0.0125, 0.040),
                 leg_ring(0.190, a, 0.0165, 0.250), leg_ring(SPLAY[0], a, 0.0225, TOP0)]
        p.add("body", c.loft(rings, "wood", 0.0006, 1))
        # the metal foot cap
        fx, fz = SPLAY[1] * math.cos(a), SPLAY[1] * math.sin(a)
        p.add("body", kit.lathe([(0.0, 0.0105), (0.004, 0.0120), (0.018, 0.0120), (0.026, 0.0105)], (fx, 0, fz), "y", 10,
                                slot="metal", bev=0))
    # the shelf: three lobes tied to the legs
    pts = []
    for ang in ANGLES:
        a = math.radians(ang)
        for da in (-34, -17, 0, 17, 34):
            r = 0.178 + 0.036 * math.cos(math.radians(da) * 3.0)
            pts.append((r * math.cos(a + math.radians(da)), r * math.sin(a + math.radians(da))))
    pts.sort(key=lambda q: math.atan2(q[1], q[0]))
    p.add("body", kit.plan(pts, 0.180, 0.196, slot="wood", bev=0.002, seg=1))
    p.anchors["front"] = (0.0, 0.0, HW + 0.45)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, TOP0, H, -HW, HW), (-0.24, 0.24, 0.0, TOP0, -0.24, 0.24)]
    return p


BUILDERS = {"side_table": side_table}
