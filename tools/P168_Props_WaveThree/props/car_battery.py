"""A 12 volt car battery (P373 batch 65), not lootable: `car_battery`. 0.28 x 0.21 x 0.18 m, hand sized.

Ribbed case with its hold-down lip, a raised lid with six cell caps, the two lead posts (one with its red-side boot
and clamp), a folding carry handle and a label."""
import math

import common as c
from common import kit

HW, HD = 0.140, 0.0875


def case(p):
    p.add("body", c.box(-0.134, 0.134, 0.012, 0.165, -0.082, 0.082, slot="plastic", bev=0.006, seg=2))
    p.add("body", c.box(-HW, HW, 0.0, 0.014, -HD, HD, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.137, 0.137, 0.160, 0.182, -0.085, 0.085, slot="plastic", bev=0.004, seg=1))
    for x in (-0.110, -0.066, -0.022, 0.022, 0.066, 0.110):
        p.add("body", c.box(x - 0.004, x + 0.004, 0.016, 0.045, 0.080, 0.086, slot="plastic", bev=0.001, seg=1))
    for i in range(6):
        x = -0.078 + 0.031 * i
        p.add("body", kit.cyl(0.012, 0.182, 0.188, (x, 0.006), "y", 10, slot="enamel", bev=0))
        p.add("body", c.box(x - 0.009, x + 0.009, 0.188, 0.190, 0.004, 0.008, slot="plastic", bev=0))
    # label
    p.add("body", c.box(-0.105, 0.105, 0.055, 0.145, 0.0815, 0.0832, slot="paper", bev=0))
    p.add("body", c.box(-0.092, 0.030, 0.110, 0.130, 0.083, 0.0842, slot="plastic", bev=0))
    p.add("body", c.box(-0.092, -0.010, 0.088, 0.097, 0.083, 0.0842, slot="plastic", bev=0))
    p.add("body", c.box(-0.092, 0.092, 0.063, 0.078, 0.083, 0.0842, slot="wood", bev=0))
    p.add("body", c.box(0.050, 0.090, 0.092, 0.130, 0.083, 0.0842, slot="fabric", bev=0))


def terminals(p):
    for x, r in ((-0.102, 0.0095), (0.102, 0.0085)):
        p.add("body", kit.cyl(0.016, 0.182, 0.187, (x, -0.048), "y", 12, slot="plastic", bev=0))
        p.add("body", kit.lathe([(0.187, r), (0.210, r * 0.85)], (x, 0, -0.048), "y", 12, slot="metal", bev=0.001))
    # the clamp left on the positive post, with its bolt
    p.add("body", kit.lathe([(0.189, 0.010), (0.189, 0.015), (0.201, 0.015), (0.201, 0.010)], (0.102, 0, -0.048), "y",
                            12, closed=True, slot="metal", bev=0))
    p.add("body", c.box(0.064, 0.090, 0.189, 0.201, -0.056, -0.040, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.005, -0.066, -0.032, (0.072, 0.195), "z", 8, slot="metal", bev=0))
    p.add("body", c.box(-0.122, -0.090, 0.182, 0.1835, -0.030, -0.014, slot="paper", bev=0))
    # the strap handle lying over the lid
    p.add("body", c.tube([(-0.130, 0.170, 0.020), (-0.112, 0.200, 0.040), (-0.060, 0.202, 0.050),
                          (0.060, 0.202, 0.050), (0.112, 0.200, 0.040), (0.130, 0.170, 0.020)], 0.006, 8,
                         closed=False, slot="fabric"))


def car_battery():
    p = c.Prop("car_battery", "car_battery")
    case(p)
    terminals(p)
    p.anchors["front"] = (0.0, 0.0, HD + 0.50)
    p.anchors["interact"] = (0.0, 0.12, HD)
    p.col = [(-HW, HW, 0.0, 0.211, -HD - 0.001, HD + 0.001)]
    return p


BUILDERS = {"car_battery": car_battery}
