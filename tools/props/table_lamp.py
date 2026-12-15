"""The table lamp (S107 batch 24), not lootable: `table_lamp`. 0.30 x 0.45 x 0.30 m.

A ceramic vase base on a felted foot with a metal neck cap, a socket with a turn switch, a bulb, a harp, a fabric
drum shade (a hollow cone) with bound hems and a finial, and the flex running out of the back of the base.
The anchor `light` is the middle of the bulb."""
import math

import common as c
from common import kit

W, H, D = 0.30, 0.45, 0.30
HW = W / 2
S0, S1 = 0.250, 0.425            # shade bottom and top
R0, R1, T = 0.145, 0.105, 0.005
BULB_Y = 0.298


def around(r, y, n=36):
    return [(r * math.cos(2 * math.pi * i / n), y, r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def shade_r(y):
    return R0 + (R1 - R0) * (y - S0) / (S1 - S0)


def table_lamp():
    p = c.Prop("table_lamp", "table_lamp")
    # the vase base
    p.add("body", kit.lathe([(0.0, 0.0), (0.0, 0.050), (0.004, 0.056), (0.020, 0.065), (0.050, 0.092), (0.085, 0.100),
                             (0.120, 0.088), (0.150, 0.062), (0.175, 0.042), (0.195, 0.034), (0.205, 0.040),
                             (0.212, 0.032), (0.222, 0.026)], (0, 0, 0), "y", 32, slot="enamel", bev=0))
    # felt foot
    p.add("body", kit.lathe([(0.0, 0.052), (0.003, 0.054)], (0, 0, 0), "y", 32, slot="fabric", bev=0))
    # a metal cap, the socket and the neck
    p.add("body", kit.lathe([(0.216, 0.034), (0.226, 0.034), (0.232, 0.024), (0.245, 0.0180), (0.262, 0.0180),
                             (0.270, 0.0160), (0.280, 0.0160)], (0, 0, 0), "y", 20, slot="metal", bev=0.0008))
    p.add("body", kit.cyl(0.0050, 0.0165, 0.034, (0.255, 0.0), "x", 8, slot="metal", bev=0.001))   # the switch
    # the bulb
    p.add("body", kit.lathe([(0.276, 0.012), (0.282, 0.014), (BULB_Y, 0.030), (0.322, 0.030), (0.338, 0.022),
                             (0.346, 0.0)], (0, 0, 0), "y", 16, slot="enamel", bev=0))
    # the harp
    harp = [(0.012, 0.268, 0), (0.050, 0.290, 0), (0.060, 0.340, 0), (0.048, 0.390, 0), (0.0, 0.418, 0),
            (-0.048, 0.390, 0), (-0.060, 0.340, 0), (-0.050, 0.290, 0), (-0.012, 0.268, 0)]
    p.add("body", c.tube(harp, 0.0030, 6, closed=False, slot="metal"))
    # the shade: hollow cone, hems, seams, spokes and a finial
    p.add("body", kit.lathe([(S0, R0), (S1, R1), (S1, R1 - T), (S0, R0 - T)], (0, 0, 0), "y", 36, closed=True,
                            slot="fabric", bev=0))
    for y in (S0 + 0.004, S1 - 0.004):
        p.add("body", c.tube(around(shade_r(y) - 0.002, y), 0.0045, 6))
    for i in range(6):
        a = math.radians(60 * i + 30)
        pts = [((shade_r(y) - 0.0010) * math.cos(a), y, (shade_r(y) - 0.0010) * math.sin(a))
               for y in (S0 + 0.005, (S0 + S1) / 2, S1 - 0.005)]
        p.add("body", c.tube(pts, 0.0030, 5, closed=False))
    p.add("body", kit.lathe([(0.416, 0.010), (0.426, 0.010), (0.432, 0.0055), (0.440, 0.009), (0.446, 0.006), (H, 0.0)],
                            (0, 0, 0), "y", 12, slot="metal", bev=0))
    # the flex from the back of the base to the wall
    p.add("body", c.tube([(0.0, 0.016, -0.060), (0.0, 0.006, -0.095), (0.012, 0.006, -0.125), (0.018, 0.006, -HW + 0.003)],
                         0.0030, 6, closed=False, slot="plastic"))
    p.anchors["light"] = (0.0, BULB_Y, 0.0)
    p.anchors["front"] = (0.0, 0.0, HW + 0.40)
    p.anchors["interact"] = (0.034, 0.255, 0.0)
    p.col = [(-0.105, 0.105, 0.0, S0, -0.105, 0.105), (-HW, HW, S0, H, -HW, HW)]
    return p


BUILDERS = {"table_lamp": table_lamp}
