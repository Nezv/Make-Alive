"""The votive candle stand (P373 batch 62): `candle_stand`. 0.90 x 1.18 x 0.55 m.

A wrought iron church stand: splayed legs with scroll feet, a drip tray at the bottom, three stepped shelves of
glass cups with candles burnt to different heights, some with wicks standing, and an offering box with a slot on
the front."""
import math

import common as c
from common import kit

W, H, D = 0.90, 1.18, 0.55
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def bar(p, pts, r=0.011, closed=False):
    p.add("body", c.tube(pts, r, 8, closed=closed, slot="metal"))


def candle_stand():
    p = c.Prop("candle_stand", "candle_stand")
    for sx in (-1, 1):
        for z, zf in ((-0.200, -0.255), (0.170, 0.255)):
            x = sx * 0.385
            p.add("body", kit.cyl(0.018, 0.0, 0.012, (sx * 0.430, zf), "y", 10, slot="metal", bev=0.002))
            bar(p, [(sx * 0.430, 0.018, zf), (sx * 0.400, 0.070, (z + zf) / 2), (x, 0.170, z), (x, 0.740, z)], 0.014)
            bar(p, [(sx * 0.430, 0.018, zf), (sx * 0.405, 0.020, zf * 0.9), (sx * 0.415, 0.050, zf * 0.86),
                    (sx * 0.428, 0.040, zf * 0.93)], 0.008)
        bar(p, [(sx * 0.385, 0.330, -0.200), (sx * 0.385, 0.330, 0.170)], 0.009)
        bar(p, [(sx * 0.385, 0.700, -0.200), (sx * 0.385, 1.040, -0.200)], 0.012)
        p.add("body", kit.lathe([(1.040, 0.012), (1.060, 0.028), (1.085, 0.014), (1.130, 0.001)],
                                (sx * 0.385, 0.0, -0.200), "y", 12, slot="metal"))
    for z in (-0.200, 0.170):
        bar(p, [(-0.385, 0.330, z), (0.385, 0.330, z)], 0.009)
    # scrollwork between the back posts
    bar(p, [(-0.385, 1.040, -0.200), (0.385, 1.040, -0.200)], 0.010)
    for s in (-1, 1):
        spiral = [(s * (0.130 + (0.080 - i * 0.0028) * math.cos(i / 3.4)), 0.940 + (0.080 - i * 0.0028) * math.sin(i / 3.4),
                   -0.200) for i in range(24)]
        bar(p, spiral, 0.006)
    bar(p, [(0.0, 1.040, -0.200), (0.0, H - 0.010, -0.200)], 0.009)
    bar(p, [(-0.050, 1.125, -0.200), (0.050, 1.125, -0.200)], 0.009)
    # the drip tray low down
    p.add("body", c.box(-0.375, 0.375, 0.320, 0.332, -0.190, 0.160, slot="metal", bev=0.002))
    # three stepped shelves of cups
    heights = (0.050, 0.028, 0.062, 0.040, 0.018, 0.055, 0.034)
    for row, (y, z) in enumerate(((0.740, 0.135), (0.820, 0.000), (0.900, -0.135))):
        p.add("body", c.box(-0.385, 0.385, y - 0.012, y, z - 0.062, z + 0.062, slot="metal", bev=0.002, seg=1))
        for dz in (-0.064, 0.064):
            bar(p, [(-0.385, y + 0.006, z + dz), (0.385, y + 0.006, z + dz)], 0.005)
        for s in (-1, 1):
            bar(p, [(s * 0.385, y - 0.008, z), (s * 0.385, y - 0.008, -0.200)], 0.008)
        for i in range(7):
            x = -0.315 + 0.105 * i
            cup = [(y, 0.026), (y + 0.004, 0.031), (y + 0.048, 0.038), (y + 0.048, 0.034), (y + 0.008, 0.027)]
            p.add("body", kit.lathe(cup, (x, 0.0, z), "y", 12, slot="plastic"))
            h = heights[(i * 3 + row * 2) % 7]
            p.add("body", kit.cyl(0.024, y + 0.004, y + 0.008 + h, (x, z), "y", 10, slot="enamel", bev=0))
            p.add("body", kit.cyl(0.0025, y + 0.008 + h, y + 0.020 + h, (x, z), "y", 5, slot="plastic", bev=0))
    # the offering box hung on the front rail
    bar(p, [(-0.385, 0.620, 0.170), (0.385, 0.620, 0.170)], 0.009)
    p.add("body", c.box(-0.120, 0.120, 0.500, 0.640, 0.170, 0.255, slot="metal", bev=0.008))
    p.add("body", c.box(-0.055, 0.055, 0.639, 0.642, 0.205, 0.217, slot="plastic", bev=0))
    p.add("body", c.box(-0.080, 0.080, 0.530, 0.600, 0.255, 0.258, slot="paper", bev=0.001))
    p.add("body", kit.cyl(0.010, 0.254, 0.264, (0.092, 0.515), "z", 10, slot="enamel", bev=0.002))
    for x in (-0.020, 0.020):
        p.add("body", c.box(x - 0.006, x + 0.006, 0.545, 0.590, 0.258, 0.260, slot="plastic", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.80, 0.17)
    p.col = [(-HW, HW, 0.0, H, -0.275, 0.275)]
    return p


BUILDERS = {"candle_stand": candle_stand}
