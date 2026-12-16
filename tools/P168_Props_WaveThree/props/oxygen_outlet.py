"""The oxygen outlet panel (S107 batch 37), not lootable: `oxygen_outlet`. 0.74 x 0.22 x 0.12 m.

It hangs on the ward or ICU wall above the bed head, flat backed, so the origin
is at its own bottom and the room lifts it. A long enamel panel under a mounting
rail carries three gas outlets of different shapes (an open oxygen socket, a
smaller air socket and a capped vacuum point) with plain label plates above
them, and a flowmeter tube with its float band and hose barb at the right end."""
import math

import common as c
from common import kit

W, H, D = 0.74, 0.22, 0.12
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.005                         # the panel body's front face


def panel(p):
    p.add("body", c.box(-0.340, 0.340, 0.0, 0.170, BACK, BACK + 0.015, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.330, 0.330, 0.020, 0.160, BACK + 0.015, FACE, slot="enamel", bev=0.005))
    p.add("body", c.box(-0.330, 0.330, 0.020, 0.036, FACE - 0.001, FACE + 0.004, slot="metal", bev=0.002, seg=1))
    # the mounting rail above the panel on two brackets
    for x in (-0.250, 0.250):
        p.add("body", c.box(x - 0.018, x + 0.018, 0.160, 0.205, BACK + 0.015, -0.020, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.014, -0.360, 0.360, (0.205, -0.020), "x", 14, slot="metal", bev=0.001))
    for sx in (-1, 1):
        p.add("body", kit.lathe([(0.355, 0.009), (0.365, 0.014), (0.370, 0.008)], (0, 0.205, -0.020), "x", 12,
                                slot="plastic", bev=0) if sx > 0 else
                kit.lathe([(-0.355, 0.009), (-0.365, 0.014), (-0.370, 0.008)], (0, 0.205, -0.020), "x", 12,
                          slot="plastic", bev=0))
    for x in (-0.305, 0.305):
        for y in (0.045, 0.145):
            p.add("body", kit.cyl(0.006, FACE - 0.001, FACE + 0.003, (x, y), "z", 10, slot="metal", bev=0))


def label(p, x):
    p.add("body", c.box(x - 0.045, x + 0.045, 0.128, 0.148, FACE, FACE + 0.003, slot="plastic", bev=0.001, seg=1))


def outlets(p):
    # oxygen: a hex nut, a round socket and its dark bore
    x, y = -0.220, 0.082
    label(p, x)
    p.add("body", kit.cyl(0.029, FACE, FACE + 0.014, (x, y), "z", 6, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.019, FACE + 0.012, FACE + 0.038, (x, y), "z", 16, slot="enamel", bev=0.001))
    p.add("body", kit.cyl(0.011, FACE + 0.036, FACE + 0.041, (x, y), "z", 14, slot="plastic", bev=0))
    # air: a smaller socket with a side pin in its face
    x = -0.070
    label(p, x)
    p.add("body", kit.cyl(0.024, FACE, FACE + 0.012, (x, y), "z", 6, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.014, FACE + 0.010, FACE + 0.032, (x, y), "z", 14, slot="enamel", bev=0.001))
    p.add("body", kit.cyl(0.005, FACE + 0.030, FACE + 0.040, (x - 0.006, y), "z", 10, slot="metal", bev=0))
    p.add("body", kit.cyl(0.007, FACE + 0.030, FACE + 0.038, (x, y), "z", 12, slot="plastic", bev=0))
    # vacuum: a wide capped point
    x = 0.080
    label(p, x)
    p.add("body", kit.cyl(0.027, FACE, FACE + 0.013, (x, y), "z", 6, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.023, FACE + 0.011, FACE + 0.042, (x, y), "z", 16, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.014, FACE + 0.040, FACE + 0.046, (x, y), "z", 14, slot="enamel", bev=0.001))


def flowmeter(p):
    x, z = 0.240, 0.018
    label(p, x)
    p.add("body", c.box(x - 0.028, x + 0.028, 0.045, 0.170, FACE, z + 0.004, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.015, 0.055, 0.165, (x, z), "y", 16, slot="enamel", bev=0.001))
    p.add("body", kit.cyl(0.019, 0.092, 0.106, (x, z), "y", 16, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.020, 0.165, 0.185, (x, z), "y", 14, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.009, FACE, FACE + 0.040, (x, 0.045), "z", 12, slot="metal", bev=0.001))
    for dx, dz in ((0.0, 0.010),):
        p.add("body", kit.cyl(0.004, 0.040, 0.050, (x + dx, z + dz), "y", 8, slot="plastic", bev=0))


def oxygen_outlet():
    p = c.Prop("oxygen_outlet", "oxygen_outlet")
    panel(p)
    outlets(p)
    flowmeter(p)
    p.anchors["front"] = (0.0, 0.08, FRONT + 0.35)
    p.anchors["interact"] = (-0.220, 0.082, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"oxygen_outlet": oxygen_outlet}
