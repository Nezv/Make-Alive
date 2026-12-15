"""The bench vice (S107 batch 40), not lootable: `bench_vice`. 0.40 x 0.26 x 0.44 m (the handles set the width).

Bolted to the top of the military workshop's workbench (its base plate is the origin, as with the other on-top
props): a swivel base with a locking handle, a fixed jaw at the back with a flat anvil behind it, a sliding jaw in
front of it carrying the screw, and the T-handle bar through the screw head with ball ends. The two upright jaws
facing each other over the screw are the whole silhouette - nothing else in the catalogue has them."""
import math

import common as c
from common import kit

W, H, D = 0.36, 0.26, 0.44
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BASE_T = 0.035


def bench_vice():
    p = c.Prop("bench_vice", "bench_vice")
    # the mounting plate and swivel base, bolted at the corners, with its side locking handle
    p.add("body", c.box(-0.130, 0.130, 0.0, BASE_T, -0.170, 0.170, slot="metal", bev=0.004, seg=1))
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.013, BASE_T, BASE_T + 0.014, (sx * 0.105, sz * 0.145), "y", 6, slot="plastic",
                                  bev=0.001))
    p.add("body", kit.cyl(0.095, BASE_T, BASE_T + 0.030, (0.0, -0.020), "y", 24, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.070, BASE_T + 0.028, 0.095, (0.0, -0.020), "y", 20, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.008, 0.070, 0.150, (0.050, -0.020), "x", 8, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(0.0, 0.0), (0.012, 0.013), (0.030, 0.016), (0.042, 0.013), (0.050, 0.0)],
                            (0.150, 0.050, -0.020), "x", 12, slot="plastic", bev=0))
    # the body slide running front to back, from the fixed jaw to the screw head at the front
    p.add("body", c.box(-0.045, 0.045, 0.090, 0.140, -0.160, 0.120, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.055, 0.055, 0.120, 0.150, -0.150, 0.060, slot="plastic", bev=0.002, seg=1))
    # the fixed jaw at the back, its steel face towards the front, anvil flat behind it
    p.add("body", c.box(-0.085, 0.085, 0.095, 0.225, -0.170, -0.115, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-0.080, 0.080, 0.175, 0.225, -0.115, -0.102, slot="enamel", bev=0.001, seg=1))
    p.add("body", c.box(-0.065, 0.065, 0.225, 0.242, -0.170, -0.075, slot="metal", bev=0.002, seg=1))
    for x in (-0.045, 0.0, 0.045):
        p.add("body", c.box(x - 0.003, x + 0.003, 0.182, 0.218, -0.102, -0.098, slot="plastic", bev=0, seg=1))
    # the sliding jaw in front of it, with its own steel face, opened a working gap from the fixed face
    p.add("body", c.box(-0.085, 0.085, 0.115, 0.222, -0.045, 0.005, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-0.080, 0.080, 0.172, 0.222, -0.058, -0.045, slot="enamel", bev=0.001, seg=1))
    p.add("body", c.box(-0.065, 0.065, 0.222, 0.238, -0.045, 0.008, slot="metal", bev=0.002, seg=1))
    # guide rods either side of the slide, running from the fixed jaw through the sliding jaw
    for s in (-1, 1):
        p.add("body", kit.cyl(0.011, -0.150, 0.030, (s * 0.068, 0.125), "z", 10, slot="metal", bev=0.001))
    # the screw: a threaded-looking barrel from the sliding jaw to the front hub, ring grooves on it
    p.add("body", kit.cyl(0.024, 0.000, 0.150, (0.0, 0.115), "z", 16, slot="metal", bev=0.001))
    for i in range(4):
        z = 0.030 + i * 0.032
        p.add("body", kit.cyl(0.027, z, z + 0.008, (0.0, 0.115), "z", 16, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.038, 0.150, 0.195, (0.0, 0.115), "z", 16, slot="metal", bev=0.002))
    # the T handle through the hub, bar along x with ball ends, one end slid out further than the other
    p.add("body", kit.cyl(0.009, -0.150, 0.175, (0.115, 0.172), "x", 10, slot="metal", bev=0.001))
    for x, r in ((-0.158, 0.016), (0.135, 0.016)):
        p.add("body", kit.lathe([(0.0, 0.0), (0.010, r * 0.8), (0.024, r), (0.038, r * 0.8), (0.048, 0.0)],
                                (x, 0.115, 0.172), "x", 14, slot="plastic", bev=0.001))
    # a workpiece clamped between the jaws: a short steel bar sticking up out of the gap
    p.add("body", c.box(-0.030, 0.030, 0.150, 0.255, -0.092, -0.068, slot="fabric", bev=0.001, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 0.20, 0.05)
    p.col = [(-0.202, 0.202, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"bench_vice": bench_vice}
