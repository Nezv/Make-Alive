"""The floor lamp (S107), not lootable: `floor_lamp`. 0.45 x 1.65 x 0.45 m.

A weighted foot on three buttons, a turned wooden stem in two lengths with metal collars, a little round table-less
neck, the holder with its pull switch, a bulb, a harp, and a fabric drum shade (a hollow cone) with bound hems, panel
seams and a three-spoke ring under the finial. The anchor `light` is the middle of the bulb."""
import math

import common as c
from common import kit

W, H, D = 0.45, 1.65, 0.45
HW = W / 2

S0, S1 = 1.285, 1.625               # the shade's bottom and top
R0, R1, T = 0.219, 0.135, 0.008     # its radii and thickness
BULB_Y = 1.445


def shade_r(y):
    return R0 + (R1 - R0) * (y - S0) / (S1 - S0)


def around(r, y, n=40):
    return [(r * math.cos(2 * math.pi * i / n), y, r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def stand(p):
    for i in range(3):
        a = math.radians(90 + 120 * i)
        at = (0.125 * math.cos(a), 0, 0.125 * math.sin(a))
        p.add("body", kit.lathe([(0.0, 0.016), (0.010, 0.019)], at, "y", 12, slot="plastic", bev=0.001))
    p.add("body", kit.lathe([(0.009, 0.150), (0.016, 0.165), (0.028, 0.163), (0.034, 0.150), (0.040, 0.105),
                             (0.054, 0.062), (0.068, 0.036), (0.082, 0.028)], (0, 0, 0), "y", 32, slot="wood", bev=0.0012))
    # the stem: turned, lower length
    p.add("body", kit.lathe([(0.080, 0.022), (0.100, 0.030), (0.118, 0.019), (0.150, 0.024), (0.215, 0.033),
                             (0.290, 0.020), (0.315, 0.017), (0.330, 0.026), (0.345, 0.017), (0.640, 0.0145)],
                            (0, 0, 0), "y", 16, slot="wood", bev=0))
    p.add("body", kit.lathe([(0.636, 0.017), (0.644, 0.024), (0.668, 0.024), (0.676, 0.017)], (0, 0, 0), "y", 16,
                            slot="metal", bev=0.001))
    p.add("body", kit.lathe([(0.672, 0.0155), (0.700, 0.025), (0.725, 0.0145), (1.180, 0.0115), (1.215, 0.021),
                             (1.240, 0.012), (1.262, 0.012)], (0, 0, 0), "y", 16, slot="wood", bev=0))
    # the neck, the holder, its switch and pull
    p.add("body", kit.lathe([(1.258, 0.016), (1.275, 0.016), (1.285, 0.009), (1.340, 0.009), (1.347, 0.022),
                             (1.395, 0.022), (1.400, 0.018)], (0, 0, 0), "y", 16, slot="metal", bev=0.0008))
    p.add("body", kit.cyl(0.0065, 0.018, 0.040, (1.362, 0.0), "x", 8, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.0042, 1.215, 1.364, (0.040, 0.0), "y", 6, slot="metal", bev=0))
    p.add("body", kit.lathe([(1.188, 0.0), (1.192, 0.009), (1.206, 0.011), (1.218, 0.005)], (0.040, 0, 0), "y", 10,
                            slot="wood", bev=0))
    # the harp, in the plane across the room, so it reads from the front
    harp = [(0.012, 1.345, 0), (0.060, 1.380, 0), (0.074, 1.450, 0), (0.064, 1.545, 0), (0.030, 1.600, 0),
            (0.0, 1.612, 0), (-0.030, 1.600, 0), (-0.064, 1.545, 0), (-0.074, 1.450, 0), (-0.060, 1.380, 0),
            (-0.012, 1.345, 0)]
    p.add("body", c.tube(harp, 0.0045, 6, closed=False, slot="metal"))
    # the flex: out of the foot to the wall
    flex = [(0.0, 0.020, -0.140), (0.012, 0.007, -0.172), (0.030, 0.007, -0.200), (0.034, 0.007, -HW + 0.001)]
    p.add("body", c.tube(flex, 0.0062, 6, closed=False, slot="plastic"))


def bulb(p):
    p.add("bulb", kit.lathe([(1.398, 0.015), (1.412, 0.017), (BULB_Y, 0.033), (1.462, 0.030), (1.476, 0.018),
                             (1.482, 0.0)], (0, 0, 0), "y", 16, slot="enamel", bev=0))


def shade(p):
    # a hollow cone: up the outside, back down the inside
    p.add("shade", kit.lathe([(S0, R0), (S1, R1), (S1, R1 - T), (S0, R0 - T)], (0, 0, 0), "y", 40, closed=True,
                             slot="fabric", bev=0))
    for y in (S0 + 0.006, S1 - 0.006):
        p.add("shade", c.tube(around(shade_r(y) - 0.002, y), 0.0065, 6))
    for i in range(6):
        a = math.radians(60 * i + 30)
        pts = [((shade_r(y) - 0.0015) * math.cos(a), y, (shade_r(y) - 0.0015) * math.sin(a))
               for y in (S0 + 0.008, (S0 + S1) / 2, S1 - 0.008)]
        p.add("shade", c.tube(pts, 0.0042, 5, closed=False))
    # the ring's spokes onto the harp, and the finial
    for i in range(3):
        a = math.radians(120 * i)
        r = shade_r(1.615) - T
        p.add("shade", c.tube([(0, 1.617, 0), (r * math.cos(a), 1.617, r * math.sin(a))], 0.0042, 6, closed=False,
                              slot="metal"))
    p.add("shade", kit.lathe([(1.610, 0.012), (1.624, 0.012), (1.630, 0.006), (1.638, 0.011), (1.646, 0.008),
                              (H, 0.0)], (0, 0, 0), "y", 12, slot="metal", bev=0))


def floor_lamp():
    p = c.Prop("floor_lamp", "floor_lamp")
    stand(p)
    bulb(p)
    shade(p)
    p.anchors["light"] = (0.0, BULB_Y, 0.0)
    p.anchors["front"] = (0.0, 0.0, HW + 0.50)
    p.anchors["interact"] = (0.040, 1.20, 0.0)
    p.col = [(-0.165, 0.165, 0.0, 0.08, -0.165, 0.165), (-0.033, 0.033, 0.08, S0, -0.033, 0.033),
             (-HW, HW, S0, H, -HW, HW)]
    return p


BUILDERS = {"floor_lamp": floor_lamp}
