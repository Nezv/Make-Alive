"""The hotel corridor's ice machine (P373), not lootable: `ice_machine`. 0.78 x 1.80 x 0.82 m.

A stainless cabinet on levelling feet: below, the storage bin with its slanted lift door and handle and a scoop on a
hook; above, the ice maker head with its louvred panel, lamps, switch and a blank ICE plate (a snowflake of bars); the
water line, drain hose and power cord at the back."""
import math

import common as c
from common import kit

W, H, D = 0.78, 1.80, 0.82
BACK, FRONT = -D / 2, D / 2
FZ = 0.340


def ice_machine():
    p = c.Prop("ice_machine", "ice_machine")
    for x in (-0.33, 0.33):
        for z in (BACK + 0.08, FZ - 0.07):
            p.add("body", kit.lathe([(0.0, 0.030), (0.020, 0.030), (0.025, 0.014), (0.125, 0.018)], (x, 0.0, z), "y", 12, slot="metal", bev=0))
    # the bin: its shell, and the face under the door
    p.add("body", c.box(-0.380, 0.380, 0.115, 0.640, BACK + 0.02, FZ, slot="metal", bev=0.012))
    side = [(BACK + 0.02, 0.640), (FZ, 0.640), (FZ, 0.690), (0.150, 1.000), (BACK + 0.02, 1.000)]
    p.add("body", kit.prism(side, -0.380, 0.380, slot="metal", bev=0.010, seg=2))
    # the lift door on the slope
    lean = -math.atan2(0.190, 0.310)
    mid = (0.0, 0.845, 0.245)

    def on_slope(piece):
        return piece.rot_x(lean, mid)

    p.add("body", on_slope(c.box(-0.345, 0.345, 0.680, 1.010, 0.235, 0.262, slot="enamel", bev=0.012)))
    p.add("body", on_slope(c.box(-0.320, 0.320, 0.715, 0.975, 0.258, 0.266, slot="metal", bev=0.004)))
    for x in (-0.180, 0.180):
        p.add("body", on_slope(c.box(x - 0.018, x + 0.018, 0.715, 0.750, 0.262, 0.305, slot="plastic", bev=0.006)))
    p.add("body", on_slope(kit.cyl(0.017, -0.215, 0.215, (0.732, 0.305), "x", 14, slot="plastic", bev=0.004)))
    # the bin's face: a seam, an ICE plate (a snowflake of bars) and a drip grille
    p.add("body", c.box(-0.350, 0.350, 0.630, 0.642, FZ - 0.002, FZ + 0.006, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.130, 0.130, 0.330, 0.520, FZ - 0.002, FZ + 0.008, slot="paper", bev=0.006))
    for k in range(3):
        a = math.pi * k / 3
        p.add("body", c.box(-0.006, 0.006, 0.425 - 0.072, 0.425 + 0.072, FZ + 0.006, FZ + 0.012, slot="plastic", bev=0).rot("Z", a, (0, 0.425, FZ)))
        for s in (-1, 1):
            for t in (-1, 1):
                tw = c.box(-0.004, 0.004, 0.425 + 0.040, 0.425 + 0.068, FZ + 0.006, FZ + 0.011, slot="plastic", bev=0)
                tw.rot("Z", t * 0.8, (0, 0.425 + 0.040, FZ))
                p.add("body", tw.rot("Z", a + (0 if s > 0 else math.pi), (0, 0.425, FZ)))
    for i in range(7):
        y = 0.150 + 0.020 * i
        p.add("body", c.box(-0.300, 0.300, y, y + 0.008, FZ - 0.002, FZ + 0.004, slot="plastic", bev=0))
    # the maker head
    p.add("body", c.box(-0.380, 0.380, 1.000, 1.012, BACK + 0.03, 0.140, slot="plastic", bev=0))
    p.add("body", c.box(-0.380, 0.380, 1.012, 1.780, BACK + 0.02, 0.290, slot="metal", bev=0.014))
    p.add("body", c.box(-0.390, 0.390, 1.770, H, BACK + 0.01, 0.300, slot="enamel", bev=0.010))
    p.add("body", c.box(-0.340, 0.340, 1.080, 1.420, 0.286, 0.294, slot="plastic", bev=0.003))
    for i in range(11):
        y = 1.095 + 0.029 * i
        p.add("body", c.box(-0.325, 0.325, y, y + 0.016, 0.292, 0.306, slot="metal", bev=0.002, seg=1).rot_x(0.30, (0, y + 0.008, 0.299)))
    p.add("body", c.box(-0.340, 0.340, 1.500, 1.690, 0.286, 0.296, slot="enamel", bev=0.006))
    p.add("body", c.box(-0.300, -0.060, 1.545, 1.645, 0.294, 0.300, slot="paper", bev=0.003))
    for i, w in enumerate((0.19, 0.14, 0.17)):
        y = 1.620 - 0.028 * i
        p.add("body", c.box(-0.280, -0.280 + w, y, y + 0.010, 0.299, 0.302, slot="plastic", bev=0))
    for x in (0.060, 0.115, 0.170):
        p.add("body", kit.cyl(0.015, 0.294, 0.308, (x, 1.595), "z", 12, slot="plastic", bev=0.004))
    p.add("body", c.box(0.235, 0.300, 1.560, 1.630, 0.294, 0.306, slot="plastic", bev=0.004))
    p.add("body", c.box(0.250, 0.285, 1.575, 1.615, 0.303, 0.316, slot="fabric", bev=0.004).rot_x(0.2, (0, 1.595, 0.31)))
    # the scoop on its hook at the right side
    p.add("body", c.box(0.378, 0.388, 0.840, 0.900, 0.000, 0.060, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.tube([(0.386, 0.870, 0.030), (0.388, 0.780, 0.030)], 0.011, 8, closed=False, slot="plastic"))
    p.add("body", kit.lathe([(0.640, 0.0), (0.641, 0.004), (0.660, 0.006), (0.780, 0.010), (0.780, 0.0)], (0.384, 0, 0.030), "y", 12, slot="enamel", bev=0))
    for sz in (-1, 1):
        p.add("body", c.box(0.380, 0.390, 0.640, 0.770, 0.030 + sz * 0.038 - 0.003, 0.030 + sz * 0.038 + 0.003, slot="enamel", bev=0.001, seg=1))
    p.add("body", c.box(0.380, 0.384, 0.640, 0.770, -0.008, 0.068, slot="enamel", bev=0.001, seg=1))
    # services at the back
    p.add("body", c.tube([(-0.25, 1.150, BACK + 0.025), (-0.25, 1.100, BACK + 0.008), (-0.25, 0.200, BACK + 0.006)], 0.006, 6, closed=False, slot="metal"))
    p.add("body", c.tube([(0.20, 0.180, BACK + 0.025), (0.24, 0.100, BACK + 0.017), (0.30, 0.020, BACK + 0.018)], 0.014, 8, closed=False, slot="plastic"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.85, FRONT)
    p.col = [(-0.40, 0.40, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"ice_machine": ice_machine}
