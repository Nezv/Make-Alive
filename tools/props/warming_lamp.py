"""The pass heat lamp bridge (S107 batch 59), not lootable: `warming_lamp`. 0.96 x 0.62 x 0.32 m.

Stands on a stainless pass: two foot plates with square end posts, a flat top rail between them and three bell-shaped
lamp heads hanging from it, each with a dark bulb dish and a wire guard ring; a small switch box on the right post."""
import math

import common as c
from common import kit

W, H, D = 1.00, 0.62, 0.32
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RAIL0, RAIL1 = 0.54, 0.585


def lamp(p, x):
    z = 0.0
    p.add("body", kit.lathe([(RAIL0, 0.030), (RAIL0 - 0.02, 0.040), (0.46, 0.070), (0.42, 0.092), (0.40, 0.095),
                             (0.40, 0.088), (0.42, 0.085), (0.46, 0.063), (0.52, 0.034), (RAIL0, 0.028)],
                            (x, 0.0, z), "y", 20, closed=True, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(0.402, 0.085), (0.43, 0.060), (0.46, 0.036)], (x, 0.0, z), "y", 16, slot="plastic", bev=0))
    p.add("body", kit.lathe([(0.405, 0.020), (0.395, 0.030), (0.372, 0.032), (0.352, 0.022), (0.345, 0.0)], (x, 0.0, z),
                            "y", 14, slot="enamel", bev=0))
    # the guard: a ring and four struts
    p.add("body", c.tube([(x + 0.093 * math.cos(2 * math.pi * k / 20), 0.382, 0.093 * math.sin(2 * math.pi * k / 20))
                          for k in range(20)], 0.0025, 5, closed=True, slot="metal"))
    for k in range(4):
        a = math.pi / 2 * k + math.pi / 4
        p.add("body", c.tube([(x + 0.094 * math.cos(a), 0.40, 0.094 * math.sin(a)),
                              (x + 0.094 * math.cos(a), 0.382, 0.094 * math.sin(a))], 0.0025, 5, closed=False, slot="metal"))


def warming_lamp():
    p = c.Prop("warming_lamp", "warming_lamp")
    for s in (-1, 1):
        x = s * 0.455
        p.add("body", c.box(x - 0.04, x + 0.04, 0.0, 0.008, BACK, FRONT, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(x - 0.017, x + 0.017, 0.008, 0.60, -0.017, 0.017, slot="metal", bev=0.002, seg=2))
    p.add("body", c.box(-0.472, 0.472, RAIL0, RAIL1, -0.055, 0.055, slot="metal", bev=0.004, seg=2))
    p.add("body", c.box(-0.472, 0.472, RAIL1, RAIL1 + 0.012, -0.040, 0.040, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(0.436, 0.474, 0.34, 0.40, 0.017, 0.045, slot="plastic", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.011, 0.045, 0.058, (0.455, 0.37), "z", 12, slot="metal", bev=0.0008))
    for x in (-0.28, 0.0, 0.28):
        lamp(p, x)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.45, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"warming_lamp": warming_lamp}
