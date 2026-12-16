"""The bakery deck-oven hood (S107 batch 52), not lootable: `bakery_oven_hood`. 1.80 x 1.15 x 0.85 m.

A wall-mounted stainless grease hood over the bakery's deck oven, flat backed: a wide shallow canopy sloping in
from a deep front valance to a centre duct that rises to its flange, side skirts, and underneath a bank of angled
baffle filters with two long work lights. The origin is the underside of the canopy; the room mounts it."""
import math

import common as c
from common import kit

W, H, D = 1.80, 1.15, 0.85
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def canopy(p):
    rings = []
    for hw, y, fz in ((0.900, 0.000, 0.415), (0.880, 0.110, 0.385), (0.790, 0.270, 0.300),
                      (0.600, 0.420, 0.170), (0.470, 0.500, 0.100)):
        rings.append([(-hw, y, BACK + 0.015), (hw, y, BACK + 0.015), (hw, y, fz), (-hw, y, fz)])
    p.add("body", c.loft(rings, "metal", bev=0.004, seg=2))
    # the deep front valance where the slope meets the underside, and its rolled lower edge
    p.add("body", c.box(-HW, HW, 0.000, 0.085, BACK + 0.015, FRONT, slot="metal", bev=0, seg=1))
    p.add("body", c.box(-HW + 0.02, HW - 0.02, 0.052, 0.068, FRONT - 0.004, FRONT, slot="enamel", bev=0.001, seg=1))
    p.add("body", kit.cyl(0.016, -HW, HW, (0.040, FRONT - 0.020), "x", 12, slot="metal", bev=0))
    # side skirts closing the canopy ends down to the valance line
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.018), s * HW))
        p.add("body", c.box(x0, x1, 0.000, 0.270, BACK + 0.015, 0.300, slot="metal", bev=0, seg=1))
    # a collar where the canopy narrows into the duct
    p.add("body", c.box(-0.470, 0.470, 0.500, 0.560, BACK + 0.015, 0.100, slot="metal", bev=0.005, seg=1))


def duct(p):
    p.add("body", c.box(-0.335, 0.335, 0.545, H - 0.035, BACK, -0.040, slot="metal", bev=0.006))
    # the duct's front access panel with its quarter-turn fasteners, in the duct's own metal so it does not read as a screen
    p.add("body", c.box(-0.240, 0.240, 0.640, 1.000, -0.046, -0.038, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.255, 0.255, 0.625, 0.640, -0.047, -0.037, slot="enamel", bev=0.001, seg=1))
    p.add("body", c.box(-0.255, 0.255, 1.000, 1.015, -0.047, -0.037, slot="enamel", bev=0.001, seg=1))
    for x in (-0.200, 0.200):
        for y in (0.680, 0.960):
            p.add("body", kit.cyl(0.014, -0.052, -0.044, (x, y), "z", 10, slot="plastic", bev=0.001))
    # the ceiling flange at the top of the duct
    p.add("body", c.box(-0.375, 0.375, H - 0.035, H, BACK, 0.000, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.20, 0.20, H - 0.020, H - 0.006, -0.150, -0.050, slot="plastic", bev=0.001, seg=1))


def underside(p):
    # angled baffle filters across the underside, front to back, in two banks
    tilt = math.radians(38)
    for bank in (-0.42, 0.42):
        for i in range(6):
            x = bank - 0.30 + 0.12 * i
            b = c.box(x - 0.050, x + 0.050, 0.092, 0.108, -0.120, 0.180, slot="metal", bev=0.001, seg=1)
            p.add("body", b.rot("X", tilt, (x, 0.100, 0.030)))
    # the baffle frame rails the filters sit in
    for x in (-0.855, -0.120, 0.120, 0.855):
        p.add("body", c.box(x - 0.045, x + 0.045, 0.000, 0.030, -0.260, 0.320, slot="enamel", bev=0, seg=1))
    for z0, z1 in ((-0.260, -0.220), (0.280, 0.320)):
        p.add("body", c.box(-HW + 0.045, HW - 0.045, 0.000, 0.030, z0, z1, slot="enamel", bev=0, seg=1))
    # two long guarded work lights under the front valance
    for x in (-0.450, 0.450):
        p.add("body", c.box(x - 0.280, x + 0.280, 0.004, 0.030, 0.335, 0.390, slot="enamel", bev=0.003, seg=1))
        p.add("body", kit.cyl(0.013, x - 0.240, x + 0.240, (0.017, 0.363), "x", 10, slot="paper", bev=0))


def bakery_oven_hood():
    p = c.Prop("bakery_oven_hood", "bakery_oven_hood")
    canopy(p)
    duct(p)
    underside(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"bakery_oven_hood": bakery_oven_hood}
