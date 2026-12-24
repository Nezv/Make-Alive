"""The 200 litre steel oil drum (P373 batch 65), not lootable: `oil_drum`. 0.60 x 0.88 x 0.60 m.

Rolled chimes top and bottom, two pressed rolling hoops, a sunk lid with its two threaded bungs, the welded seam and
a paper label with its hazard diamond and lines of print as shapes."""
import math

import common as c
from common import kit

R, H = 0.286, 0.880


def drum(p):
    prof = [(0.000, 0.280), (0.004, 0.296), (0.018, 0.298), (0.030, R), (0.275, R), (0.288, 0.297), (0.300, 0.298),
            (0.312, 0.297), (0.325, R), (0.560, R), (0.573, 0.297), (0.585, 0.298), (0.597, 0.297), (0.610, R),
            (H - 0.030, R), (H - 0.018, 0.298), (H - 0.002, 0.298), (H, 0.290), (H - 0.004, 0.282),
            (H - 0.024, 0.278), (H - 0.024, 0.262), (H - 0.020, 0.250), (H - 0.020, 0.0)]
    p.add("body", kit.lathe(prof, (0, 0, 0), "y", 36, slot="metal", bev=0))
    for x, z, r in ((0.165, 0.040, 0.040), (-0.180, -0.030, 0.024)):
        p.add("body", kit.lathe([(H - 0.021, r), (H - 0.010, r), (H - 0.009, r * 0.72), (H - 0.016, r * 0.66),
                                 (H - 0.016, 0.0)], (x, 0, z), "y", 14, slot="metal", bev=0))
        bar = c.box(x - r * 0.62, x + r * 0.62, H - 0.016, H - 0.010, z - 0.006, z + 0.006, slot="plastic", bev=0)
        p.add("body", bar.rot("Y", 0.6, (x, 0, z)))
    # seam down the back
    p.add("body", c.box(-0.004, 0.004, 0.030, H - 0.030, -R - 0.003, -R + 0.004, slot="metal", bev=0.001, seg=1))


def curved(a0, a1, y0, y1, r, slot, n=12):
    """A strip lying on the drum's front from angle a0 to a1 (radians, 0 = +z)."""
    rings = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        s, co = math.sin(a), math.cos(a)
        rings.append([(s * (r - 0.004), y0, co * (r - 0.004)), (s * r, y0, co * r), (s * r, y1, co * r),
                      (s * (r - 0.004), y1, co * (r - 0.004))])
    return c.loft(rings, slot)


def label(p):
    p.add("body", curved(-0.62, 0.62, 0.345, 0.540, R + 0.0015, "paper"))
    for y, a0, a1 in ((0.498, -0.50, 0.30), (0.470, -0.50, 0.10), (0.385, -0.52, -0.05), (0.362, -0.52, -0.15)):
        p.add("body", curved(a0, a1, y, y + 0.012, R + 0.003, "plastic", 8))
    p.add("body", curved(-0.55, 0.55, 0.420, 0.450, R + 0.003, "fabric"))
    # the hazard diamond, right of the print
    a, y, h = 0.36, 0.385, 0.036
    for k in range(14):
        t = (k + 0.5) / 14
        w = 0.125 * (1 - abs(2 * t - 1))
        p.add("body", curved(a - w, a + w, y - h + 2 * h * k / 14, y - h + 2 * h * (k + 1) / 14, R + 0.0045,
                             "wood", 4))


def oil_drum():
    p = c.Prop("oil_drum", "oil_drum")
    drum(p)
    label(p)
    p.anchors["front"] = (0.0, 0.0, 0.300 + 0.55)
    p.anchors["interact"] = (0.0, 0.70, 0.300)
    p.col = [(-0.300, 0.300, 0.0, H, -0.300, 0.300)]
    return p


BUILDERS = {"oil_drum": oil_drum}
