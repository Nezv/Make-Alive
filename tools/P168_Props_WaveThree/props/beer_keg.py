"""The steel beer keg (P373), not lootable: `beer_keg`. 0.42 x 0.59 x 0.42 m.

Standing on the floor: a drum with two rolling ribs, a top and a bottom collar with two hand holes each, a recessed
valve in the lid, a paper tag."""
import math

import common as c
from common import kit

W, H, D = 0.42, 0.590, 0.42
HW = W / 2


def collar(p, y0, y1, holes_y):
    ring = kit.lathe([(y0, 0.178), (y0, 0.190), (y0 + 0.006, 0.195), (y1 - 0.006, 0.195), (y1, 0.190), (y1, 0.178)],
                     (0, 0, 0), "y", 36, closed=True, slot="metal", bev=0)
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.120, s * 0.230))
        ring.cut(c.box(x0, x1, holes_y - 0.019, holes_y + 0.019, -0.055, 0.055, slot="metal", bev=0.012, seg=2))
    p.add("body", ring)


def beer_keg():
    p = c.Prop("beer_keg", "beer_keg")
    collar(p, 0.0, 0.082, 0.040)
    prof = [(0.070, 0.175), (0.090, 0.200), (0.170, 0.202), (0.182, 0.210), (0.196, 0.210), (0.208, 0.202),
            (0.382, 0.202), (0.394, 0.210), (0.408, 0.210), (0.420, 0.202), (0.500, 0.200), (0.522, 0.175),
            (0.530, 0.140), (0.524, 0.060), (0.520, 0.0)]
    p.add("body", kit.lathe(prof, (0, 0, 0), "y", 36, slot="metal", bev=0))
    collar(p, 0.505, H, 0.550)
    p.add("body", kit.lathe([(0.520, 0.048), (0.546, 0.048), (0.546, 0.036), (0.530, 0.034)], (0, 0, 0), "y", 20,
                            closed=True, slot="metal", bev=0))
    p.add("body", kit.cyl(0.028, 0.520, 0.538, (0, 0), "y", 16, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.010, 0.536, 0.550, (0, 0), "y", 10, slot="metal", bev=0.001))
    band = [(0.2025 * math.sin(a), 0.2025 * math.cos(a)) for a in [-0.40 + 0.1 * i for i in range(9)]]
    p.add("body", kit.plan(band + [(x * 0.98, z * 0.98) for x, z in reversed(band)], 0.245, 0.340, slot="paper", bev=0))
    for y, h in ((0.315, 0.012), (0.280, 0.006), (0.262, 0.006)):
        stripe = [(0.2035 * math.sin(a), 0.2035 * math.cos(a)) for a in [-0.28 + 0.08 * i for i in range(8)]]
        p.add("body", kit.plan(stripe + [(x * 0.99, z * 0.99) for x, z in reversed(stripe)], y, y + h, slot="plastic", bev=0))
    p.anchors["front"] = (0.0, 0.0, HW + 0.5)
    p.anchors["interact"] = (0.0, 0.45, HW)
    p.col = [(-HW, HW, 0.0, H, -HW, HW)]
    return p


BUILDERS = {"beer_keg": beer_keg}
