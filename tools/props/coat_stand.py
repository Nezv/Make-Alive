"""The standing coat stand (S107 batch 61), not lootable: `coat_stand`. 0.56 x 1.82 x 0.56 m.

A turned wooden pole on a heavy round base with a four-footed spider under it, a ball finial, and two tiers of curled
hooks: four on top and four lower, offset by a half turn, each with a ball tip; a dark rubber ring where the pole meets
the base. Free standing, an umbrella ring of steel half way down."""
import math

import common as c
from common import kit

W, H, D = 0.56, 1.82, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def hook(p, y, a):
    ca, sa = math.cos(a), math.sin(a)

    def pt(r, h):
        return (r * ca, y + h, r * sa)

    p.add("body", c.tube([pt(0.02, 0.0), pt(0.10, 0.025), pt(0.19, 0.065), pt(0.235, 0.12), pt(0.225, 0.150)], 0.0075, 8, closed=False,
                         slot="wood"))
    bx, by, bz = pt(0.225, 0.165)
    p.add("body", kit.lathe([(-0.014, 0.0), (-0.010, 0.011), (0.0, 0.014), (0.010, 0.011), (0.014, 0.0)], (bx, by, bz), "y", 10,
                            slot="wood", bev=0))


def coat_stand():
    p = c.Prop("coat_stand", "coat_stand")
    p.add("body", kit.lathe([(0.0, 0.250), (0.014, 0.250), (0.026, 0.240), (0.045, 0.200), (0.060, 0.100), (0.062, 0.050)],
                            (0, 0, 0), "y", 28, slot="wood", bev=0.001))
    p.add("body", kit.lathe([(0.062, 0.050), (0.090, 0.040), (0.110, 0.034), (0.112, 0.020)], (0, 0, 0), "y", 20, slot="wood", bev=0.001))
    p.add("body", kit.cyl(0.030, 0.100, 0.130, (0.0, 0.0), "y", 16, slot="plastic", bev=0.001))
    # the pole with a few turned rings and the finial
    p.add("body", kit.lathe([(0.100, 0.026), (0.120, 0.022), (0.130, 0.018), (1.300, 0.018), (1.380, 0.0185), (1.700, 0.017),
                             (1.740, 0.019), (1.760, 0.030), (1.790, 0.036), (1.812, 0.028), (1.820, 0.0)], (0, 0, 0), "y", 18,
                            slot="wood", bev=0))
    for y in (0.58, 1.40, 1.66):
        p.add("body", kit.lathe([(y - 0.012, 0.018), (y - 0.006, 0.026), (y + 0.006, 0.026), (y + 0.012, 0.018)], (0, 0, 0), "y", 16,
                                slot="wood", bev=0))
    # umbrella ring
    p.add("body", c.tube([(0.20 * math.cos(2 * math.pi * k / 20), 0.30, 0.20 * math.sin(2 * math.pi * k / 20)) for k in range(20)],
                         0.0045, 6, closed=True, slot="metal"))
    for k in range(4):
        a = math.pi / 2 * k + math.pi / 4
        p.add("body", c.tube([(0.02 * math.cos(a), 0.34, 0.02 * math.sin(a)), (0.20 * math.cos(a), 0.30, 0.20 * math.sin(a))], 0.0035, 5,
                             closed=False, slot="metal"))
    for k in range(4):
        hook(p, 1.575, math.pi / 2 * k)
        hook(p, 1.300, math.pi / 2 * k + math.pi / 4)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 1.3, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"coat_stand": coat_stand}
