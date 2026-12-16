"""The square footstool (S107), not lootable: `ottoman`. 0.60 x 0.45 x 0.60 m.

The armchair's family: turned legs on metal feet, a moulded wooden frame, an upholstered base with a row of nails, and
a piped, buttoned pad that has sagged a little."""
import math

import common as c
from common import kit

W, H, D = 0.60, 0.45, 0.60
HW = W / 2
V = c.Vector
RAIL0, RAIL1, BASE1 = 0.140, 0.186, 0.300


def square(half, y):
    return [(-half, y, -half), (half, y, -half), (half, y, half), (-half, y, half)]


def ottoman():
    p = c.Prop("ottoman", "ottoman")
    for x in (-0.232, 0.232):
        for z in (-0.232, 0.232):
            p.add("legs", kit.lathe([(0.0, 0.0155), (0.018, 0.0180), (0.020, 0.0160)], (x, 0, z), "y", 14,
                                    slot="metal", bev=0.0008))
            p.add("legs", kit.lathe([(0.020, 0.0150), (0.075, 0.0220), (0.092, 0.0300), (0.098, 0.0240),
                                     (0.106, 0.0340), (0.116, 0.0340), (0.124, 0.0280), (RAIL0, 0.0310)],
                                    (x, 0, z), "y", 14, slot="wood", bev=0))
    p.add("body", c.loft([square(h, y) for h, y in ((0.288, RAIL0), (0.296, RAIL0 + 0.008), (0.297, RAIL0 + 0.022),
                                                    (0.292, RAIL0 + 0.030), (0.286, RAIL0 + 0.038), (0.286, RAIL1))],
                         "wood", bev=0.0015))
    p.add("body", c.soft_box((0.576, BASE1 - RAIL1 + 0.008, 0.576), 0.018,
                             lambda q: q + V((0.0, (RAIL1 + BASE1) / 2 - 0.004, 0.0)), flat=(4, 1, 4), round_=2))
    # nails round all four sides
    y, face = RAIL1 + 0.020, 0.2875
    for i in range(15):
        t = -0.252 + 0.504 * i / 14
        for axis, at in (("+z", (t, y, face)), ("-z", (t, y, -face)), ("+x", (face, y, t)), ("-x", (-face, y, t))):
            s = 1 if axis[0] == "+" else -1
            p.add("body", kit.lathe([(0.0, 0.0085), (0.0032, 0.0068), (0.0052, 0.0)] if s > 0 else
                                    [(0.0, 0.0085), (-0.0032, 0.0068), (-0.0052, 0.0)], at, axis[1], 7,
                                    slot="metal", bev=0))
    # the pad
    size = (0.588, 0.150, 0.588)
    mid = V((0.0, H - 0.092, 0.0))

    def shape(q):
        u, v, w = (max(-1.0, min(1.0, 2 * q[i] / size[i])) for i in range(3))
        q = q.copy()
        if v > 0:
            puff = max(0.0, 1 - u ** 4) * max(0.0, 1 - w ** 4)
            q.y += v * (0.016 * puff - 0.030 * math.exp(-(u * u + w * w) / 0.035))
        side = max(0.0, 1 - v * v)
        q.x += 0.006 * u * side * max(0.0, 1 - w ** 4)
        q.z += 0.006 * w * side * max(0.0, 1 - u ** 4)
        return q + mid

    p.add("pad", c.soft_box(size, 0.042, shape, flat=(14, 1, 14), round_=3))
    for sign in (1, -1):
        p.add("pad", c.tube(c.top_edge_loop(size, 0.042, 0.002, sign, shape, along=10, corner=4), 0.0062, 5))
    top = shape(V((0.0, size[1] / 2, 0.0))).y
    p.add("pad", kit.lathe([(top - 0.004, 0.026), (top + 0.007, 0.022), (top + 0.012, 0.012), (top + 0.013, 0.0)],
                           (0, 0, 0), "y", 14, slot="fabric", bev=0))
    p.anchors["front"] = (0.0, 0.0, HW + 0.45)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, -HW, HW)]
    return p


BUILDERS = {"ottoman": ottoman}
