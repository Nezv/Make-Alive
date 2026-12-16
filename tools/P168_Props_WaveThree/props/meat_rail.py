"""The meat rail (S107 batch 58), not lootable: `meat_rail`. 1.60 x 2.06 x 0.70 m.

A butcher's hanging rail for the burger bar's cold room: two end frames (a floor bar, a post each) carrying a stainless
I-section rail overhead, sliding hooks on it and three hanging sides of beef (each a tapering carcass with a pale fat
cap and a ribbed cut face), over a shallow steel drip tray that runs the length of the rail on the floor."""
import math

import common as c
from common import kit

W, H, D = 1.60, 2.06, 0.70
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RAILY = 1.98                       # the rail's centre height


def ring(y, hw, hd, n=10, cx=0.0, cz=0.0):
    return [(cx + hw * math.cos(2 * math.pi * k / n), y, cz + hd * math.sin(2 * math.pi * k / n)) for k in range(n)]


def frame(p):
    for s in (-1, 1):
        x = s * 0.75
        p.add("body", c.box(x - 0.025, x + 0.025, 0.0, 0.035, BACK + 0.04, FRONT - 0.04, slot="metal", bev=0.003))
        p.add("body", c.box(x - 0.025, x + 0.025, 0.035, RAILY - 0.04, -0.025, 0.025, slot="metal", bev=0.003))
        p.add("body", c.box(x - 0.025, x + 0.025, RAILY - 0.04, H, -0.050, 0.050, slot="metal", bev=0.003))
        # a brace from the foot bar to the post
        for z in (-0.30, 0.30):
            p.add("body", c.box(x - 0.010, x + 0.010, 0.035, 0.26, z * 0.98 - 0.010, z * 0.98 + 0.010, slot="metal",
                                bev=0.001, seg=1))
    # the I-section rail: a web and two flanges along x
    p.add("body", c.box(-0.78, 0.78, RAILY - 0.035, RAILY + 0.030, -0.006, 0.006, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-0.78, 0.78, RAILY + 0.030, H, -0.045, 0.045, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.78, 0.78, RAILY - 0.055, RAILY - 0.035, -0.045, 0.045, slot="metal", bev=0.002, seg=1))


def tray(p):
    p.add("body", c.box(-0.74, 0.74, 0.0, 0.015, -0.30, 0.30, slot="metal", bev=0.002))
    for xa, xb, za, zb in ((-0.74, -0.724, -0.30, 0.30), (0.724, 0.74, -0.30, 0.30),
                           (-0.724, 0.724, -0.30, -0.284), (-0.724, 0.724, 0.284, 0.30)):
        p.add("body", c.box(xa, xb, 0.015, 0.050, za, zb, slot="metal", bev=0.001, seg=1))


def side(p, x, k):
    """One hanging side: a trolley, a hook, and the carcass."""
    p.add("body", c.box(x - 0.025, x + 0.025, RAILY - 0.085, RAILY - 0.055, -0.020, 0.020, slot="metal", bev=0.003))
    p.add("body", kit.cyl(0.007, RAILY - 0.17, RAILY - 0.085, (x, 0.0), "y", 6, slot="metal", bev=0))
    top = RAILY - 0.17
    rings = [ring(top, 0.020, 0.020, 10, x, 0.0),
             ring(top - 0.10, 0.075, 0.065, 10, x, 0.0),
             ring(top - 0.30, 0.140, 0.095, 10, x, 0.0),
             ring(top - 0.55, 0.150, 0.100, 10, x, 0.0),
             ring(top - 0.80, 0.115, 0.080, 10, x, 0.0),
             ring(top - 1.00, 0.070, 0.052, 10, x, 0.0),
             ring(top - 1.12, 0.030, 0.030, 10, x, 0.0)]
    p.add("body", c.loft(rings, slot="fabric", bev=0.0, cap0=True, cap1=True))
    # the fat cap down the back of the side and the pale cut face of the ribs on its front
    fat = [ring(top - 0.18, 0.040, 0.030, 8, x, -0.085), ring(top - 0.40, 0.060, 0.034, 8, x, -0.094),
           ring(top - 0.70, 0.050, 0.030, 8, x, -0.086), ring(top - 0.95, 0.034, 0.024, 8, x, -0.060)]
    p.add("body", c.loft(fat, slot="paper", bev=0.0, cap0=True, cap1=True))
    for i in range(6):
        y = top - 0.30 - i * 0.075
        p.add("body", c.box(x - 0.10, x + 0.10, y, y + 0.012, 0.090, 0.102, slot="paper", bev=0.002, seg=1))


def meat_rail():
    p = c.Prop("meat_rail", "meat_rail")
    frame(p)
    tray(p)
    for k, x in enumerate((-0.48, 0.0, 0.48)):
        side(p, x, k)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.8)
    p.anchors["interact"] = (0.0, 1.2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"meat_rail": meat_rail}
