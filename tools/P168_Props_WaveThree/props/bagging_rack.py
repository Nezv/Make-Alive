"""The checkout bagging carousel (S107 batch 52), not lootable: `bagging_rack`. 1.05 x 1.21 x 1.05 m.

The round bagging station at the end of a checkout lane: a pedestal on a round foot with castors, a rotating disc
with a raised rim divided into six bagging bays by radial dividers, a wire bag-holder frame standing at each bay's
edge, and the centre pole with its cap. Two bays hold open paper sacks so it reads at a glance."""
import math

import common as c
from common import kit

W, H, D = 1.05, 1.21, 1.05
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.86                           # the disc's top face
R = 0.50                             # the disc's radius


def bagging_rack():
    p = c.Prop("bagging_rack", "bagging_rack")
    # foot: a low round base on four small castors, and the pedestal column
    p.add("body", kit.lathe([(0.045, 0.0), (0.045, 0.34), (0.070, 0.38), (0.085, 0.16), (0.100, 0.13)],
                            (0.0, 0.0, 0.0), "y", 28, slot="metal", bev=0))
    p.add("body", kit.cyl(0.150, 0.085, 0.115, (0.0, 0.0), "y", 24, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.085, 0.080, TOP - 0.050, (0.0, 0.0), "y", 20, slot="metal", bev=0.002))
    for k in range(4):
        a = math.radians(45 + 90 * k)
        x, z = 0.30 * math.cos(a), 0.30 * math.sin(a)
        wheel = kit.cyl(0.042, -0.016, 0.016, (0.042, 0.0), "x", 14, slot="plastic", bev=0.001)
        p.add("body", wheel.rot("Y", -a, (0.0, 0.042, 0.0)).move(x, 0.0, z))
        p.add("body", c.box(x - 0.020, x + 0.020, 0.055, 0.115, z - 0.020, z + 0.020, slot="metal", bev=0.001, seg=1))
    # the rotating disc with its rim, and a lower skirt ring under it
    p.add("body", kit.lathe([(TOP - 0.035, R), (TOP - 0.010, R), (TOP, R - 0.015)], (0.0, 0.0, 0.0), "y", 36,
                            slot="metal", bev=0))
    p.add("body", kit.cyl(R - 0.005, TOP - 0.065, TOP - 0.035, (0.0, 0.0), "y", 36, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.20, TOP - 0.20, TOP - 0.06, (0.0, 0.0), "y", 20, slot="metal", bev=0.002))
    # six radial dividers making the bays, each ending in an upright bag-holder frame
    for k in range(6):
        a = 2 * math.pi * k / 6
        d = c.box(-0.006, 0.006, TOP, TOP + 0.16, 0.14, R - 0.030, slot="metal", bev=0.002, seg=1)
        p.add("body", d.rot("Y", -a, (0.0, TOP, 0.0)))
        x, z = (R - 0.035) * math.cos(a + math.pi / 6), (R - 0.035) * math.sin(a + math.pi / 6)
        for s in (-1, 1):
            px, pz = x + s * 0.055 * math.cos(a + math.pi / 6 + math.pi / 2), z + s * 0.055 * math.sin(a + math.pi / 6 + math.pi / 2)
            p.add("body", kit.cyl(0.009, TOP, TOP + 0.24, (px, pz), "y", 10, slot="metal", bev=0.001))
        bar = kit.cyl(0.009, -0.055, 0.055, (TOP + 0.24, 0.0), "x", 10, slot="metal", bev=0.001)
        p.add("body", bar.rot("Y", -(a + math.pi / 6), (0.0, TOP + 0.24, 0.0)).move(x, 0.0, z))
    # two open paper sacks standing in adjacent front bays, held by the frames
    for k, turn in ((4, 0.3), (5, -0.2)):
        a = 2 * math.pi * k / 6 + math.pi / 6
        x, z = 0.32 * math.cos(a), 0.32 * math.sin(a)
        sack = c.soft_box((0.24, 0.34, 0.16), 0.035, flat=(4, 3, 3), round_=3, slot="paper")
        p.add("body", sack.rot("Y", turn).move(x, TOP + 0.17, z))
        rim = c.box(-0.115, 0.115, TOP + 0.315, TOP + 0.345, -0.075, 0.075, slot="paper", bev=0.002, seg=1)
        p.add("body", rim.rot("Y", turn).move(x, 0.0, z))
    # the centre pole, its cap and the small shelf under the disc
    p.add("body", kit.cyl(0.035, TOP, H - 0.030, (0.0, 0.0), "y", 16, slot="metal", bev=0.002))
    p.add("body", kit.lathe([(H - 0.030, 0.075), (H - 0.008, 0.060), (H, 0.0)], (0.0, 0.0, 0.0), "y", 20,
                            slot="plastic", bev=0))
    p.add("body", kit.cyl(0.34, 0.42, 0.445, (0.0, 0.0), "y", 28, slot="metal", bev=0.002))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"bagging_rack": bagging_rack}
