"""The bentwood coat stand (S107 batch 33), not lootable: `coat_rack`. 0.48 x 1.82 x 0.48 m.

Free standing in a hall: a turned wooden pole on four splayed tube feet with pad tips, a collar of hooks bent
upwards near the top for coats and a shorter, offset ring of pegs below it for hats."""
import math

import common as c
from common import kit

W, H, D = 0.48, 1.82, 0.48
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def pole(p):
    prof = [(0.030, 0.021), (0.250, 0.019), (0.600, 0.017), (1.100, 0.019), (1.450, 0.023),
            (1.550, 0.026), (1.700, 0.020), (1.780, 0.016), (1.820, 0.0)]
    p.add("body", kit.lathe(prof, (0.0, 0.0, 0.0), "y", 16, slot="wood", bev=0))
    # steel collars where the two hook rings leave the pole
    p.add("body", kit.cyl(0.027, 1.555, 1.585, (0.0, 0.0), "y", 16, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.025, 1.395, 1.420, (0.0, 0.0), "y", 16, slot="metal", bev=0.001))


def feet(p):
    for k in range(4):
        a = math.radians(45 + 90 * k)
        dx, dz = math.cos(a), math.sin(a)
        pts = [(0.030 * dx, 0.200, 0.030 * dz), (0.130 * dx, 0.090, 0.130 * dz),
               (0.210 * dx, 0.028, 0.210 * dz), (0.226 * dx, 0.020, 0.226 * dz)]
        p.add("body", c.tube(pts, 0.014, 8, closed=False, slot="wood"))
        p.add("body", kit.cyl(0.021, 0.0, 0.018, (0.226 * dx, 0.226 * dz), "y", 12, slot="plastic", bev=0.001))


def hooks(p, count, y0, reach, rise, r, phase):
    for k in range(count):
        a = phase + 2 * math.pi * k / count
        dx, dz = math.cos(a), math.sin(a)
        pts = [(0.018 * dx, y0, 0.018 * dz),
               (reach * 0.55 * dx, y0 + rise * 0.25, reach * 0.55 * dz),
               (reach * 0.85 * dx, y0 + rise * 0.62, reach * 0.85 * dz),
               (reach * dx, y0 + rise, reach * dz)]
        p.add("body", c.tube(pts, r, 8, closed=False, slot="wood"))


def coat_rack():
    p = c.Prop("coat_rack", "coat_rack")
    pole(p)
    feet(p)
    hooks(p, 6, 1.590, 0.205, 0.170, 0.010, 0.0)                        # the coat hooks
    hooks(p, 6, 1.425, 0.150, 0.085, 0.009, math.radians(30))          # the hat pegs, offset
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 1.00, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"coat_rack": coat_rack}
