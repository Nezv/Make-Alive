"""The range hood (S107 batch 32), not lootable: `range_hood`. 0.90 x 0.75 x 0.57 m.

It mounts on the wall over a hob, flat backed, so the origin is the underside of the canopy. A canopy sloping in
from a wide lower rim to a chimney duct, a grease-filter panel and two lights underneath, and a control strip on
the sloped front."""
import math

import common as c
from common import kit

W, H, D = 0.90, 0.75, 0.57
HW, BACK, FRONT = W / 2, -0.285, D / 2
# canopy rings (half width, y, front z): the back stays on the wall plane, the front and sides slope in


def canopy(p):
    rings = []
    for hw, y, fz in ((0.450, 0.000, 0.275), (0.435, 0.090, 0.245), (0.380, 0.210, 0.185),
                      (0.300, 0.320, 0.100), (0.255, 0.380, 0.045)):
        rings.append([(-hw, y, BACK + 0.012), (hw, y, BACK + 0.012), (hw, y, fz), (-hw, y, fz)])
    p.add("body", c.loft(rings, "enamel", bev=0.004, seg=2))
    # the lower rim band where the slope meets the underside
    p.add("body", c.box(-0.450, 0.450, 0.000, 0.026, BACK + 0.012, 0.278, slot="enamel", bev=0.004, seg=1))
    # a collar where the canopy narrows into the chimney
    p.add("body", c.box(-0.255, 0.255, 0.380, 0.430, BACK + 0.012, 0.045, slot="enamel", bev=0.005, seg=1))


def chimney(p):
    p.add("body", c.box(-0.200, 0.200, 0.420, H - 0.028, BACK, -0.055, slot="enamel", bev=0.006))
    p.add("body", c.box(-0.215, 0.215, H - 0.028, H, BACK, -0.035, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.200, 0.200, 0.500, 0.530, -0.057, -0.052, slot="metal", bev=0.001, seg=1))


def underside(p):
    # the grease-filter panel set into the underside, its mesh bars running front to back
    p.add("body", c.box(-0.360, 0.360, 0.002, 0.020, -0.190, 0.205, slot="metal", bev=0.002, seg=1))
    for x in (-0.240, -0.120, 0.0, 0.120, 0.240):
        p.add("body", c.box(x - 0.006, x + 0.006, 0.000, 0.004, -0.180, 0.195, slot="plastic", bev=0, seg=1))
    for x in (-0.255, 0.255):                # the two working lights
        p.add("body", kit.cyl(0.034, 0.000, 0.012, (x, 0.150), "y", 18, slot="enamel", bev=0.001))
        p.add("body", kit.cyl(0.026, 0.000, 0.003, (x, 0.150), "y", 18, slot="paper", bev=0))


def controls(p):
    # a strip on the sloped front, tilted with the slope, and its buttons
    tilt = -math.atan2(0.275 - 0.245, 0.090)
    cx, cy, cz = 0.0, 0.045, 0.262
    strip = c.box(-0.300, 0.300, cy - 0.028, cy + 0.028, cz - 0.006, cz + 0.006, slot="plastic", bev=0.002, seg=1)
    p.add("body", strip.rot("X", tilt, (cx, cy, cz)))
    for x in (-0.210, -0.120, -0.030, 0.060, 0.150, 0.240):
        b = c.box(x - 0.022, x + 0.022, cy - 0.009, cy + 0.009, cz + 0.006, cz + 0.011, slot="enamel", bev=0.002,
                  seg=1)
        p.add("body", b.rot("X", tilt, (cx, cy, cz)))


def range_hood():
    p = c.Prop("range_hood", "range_hood")
    canopy(p)
    chimney(p)
    underside(p)
    controls(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"range_hood": range_hood}
