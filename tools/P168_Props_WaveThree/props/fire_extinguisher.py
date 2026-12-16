"""The fire extinguisher (S107), not lootable: `fire_extinguisher`. 0.19 x 0.54 x 0.17 m.

A pressure bottle on a dark base ring, a paper label round its middle, a valve block on top with the carry handle
and its lever, a gauge facing front, and the hose clipped down the side ending in its nozzle."""

import common as c
from common import kit

W, H, D = 0.19, 0.54, 0.17
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def bottle(p):
    p.add("body", kit.lathe([(0.0, 0.062), (0.008, 0.070), (0.038, 0.070), (0.048, 0.064)], (0, 0, 0), "y", 20,
                            closed=False, slot="plastic", bev=0))
    p.add("body", kit.lathe([(0.040, 0.060), (0.060, 0.068), (0.360, 0.068), (0.405, 0.060), (0.435, 0.038),
                             (0.450, 0.020)], (0, 0, 0), "y", 24, slot="fabric", bev=0))
    # the label and its dark rules, round the bottle
    p.add("body", kit.cyl(0.0695, 0.185, 0.320, (0, 0), "y", 24, slot="paper", bev=0))
    p.add("body", kit.cyl(0.0695, 0.320, 0.330, (0, 0), "y", 24, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.0695, 0.175, 0.185, (0, 0), "y", 24, slot="plastic", bev=0))
    # neck, valve block and the gauge facing front
    p.add("body", kit.cyl(0.017, 0.440, 0.468, (0, 0), "y", 12, slot="metal", bev=0.001))
    p.add("body", c.box(-0.021, 0.021, 0.460, 0.482, -0.021, 0.021, slot="metal", bev=0.003))
    p.add("body", kit.cyl(0.017, 0.018, 0.040, (0.0, 0.468), "z", 14, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.0135, 0.039, 0.042, (0.0, 0.468), "z", 14, slot="enamel", bev=0))
    p.add("body", c.box(-0.0012, 0.0012, 0.468, 0.477, 0.041, 0.043, slot="plastic", bev=0))


def handles_hose(p):
    # the carry handle and the lever under it, both along x through the valve block
    p.add("body", kit.cyl(0.0105, -0.072, 0.072, (0.500, 0.0), "x", 10, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.0085, -0.062, 0.062, (0.480, 0.012), "x", 10, slot="plastic", bev=0.002))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.020, s * 0.026))
        p.add("body", kit.cyl(0.013, x0, x1, (0.486, 0.006), "x", 12, slot="metal", bev=0.001))
    p.add("body", c.box(-0.010, 0.010, 0.482, 0.502, -0.009, 0.009, slot="metal", bev=0.002, seg=1))
    # the hose down the right side, clipped to the bottle, nozzle at its foot
    p.add("body", c.tube([(0.022, 0.462, 0.012), (0.068, 0.445, 0.022), (0.084, 0.350, 0.038),
                          (0.086, 0.265, 0.048), (0.080, 0.238, 0.052)], 0.009, 8, closed=False, slot="plastic"))
    p.add("body", kit.lathe([(0.0, 0.010), (0.010, 0.012), (0.055, 0.017), (0.085, 0.016)], (0.075, 0.155, 0.052),
                            "y", 14, closed=False, slot="plastic", bev=0))
    p.add("body", c.box(0.062, 0.092, 0.238, 0.254, 0.030, 0.060, slot="metal", bev=0.002, seg=1))


def fire_extinguisher():
    p = c.Prop("fire_extinguisher", "fire_extinguisher")
    bottle(p)
    handles_hose(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.28, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"fire_extinguisher": fire_extinguisher}
