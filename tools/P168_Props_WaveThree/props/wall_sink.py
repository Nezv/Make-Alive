"""The wall sink (S107 batch 49), not lootable: `wall_sink`. 0.58 x 0.58 x 0.48 m.

Wall-hung in the school nurse's room, flat backed so the origin is at its own bottom and the room lifts
it: a china bowl on two enamel wall brackets, a back upstand with a single swan-neck pillar tap and its
cross handle over the bowl's back, and the exposed trap going back to the wall between the brackets.
Bowl and brackets only, not the vanity of the `washbasin` or the deep tub of the `utility_sink`."""
import math

import common as c
from common import kit
from toilet import oval

W, H, D = 0.58, 0.58, 0.48
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RIM = 0.475


def bowl(p):
    rings = [oval(y, hw, zb, zf) for y, hw, zb, zf in (
        (0.290, 0.150, -0.130, 0.150), (0.330, 0.215, -0.180, 0.205), (0.385, 0.255, -0.200, 0.230),
        (0.455, 0.275, -0.215, 0.240), (RIM, 0.285, -0.220, 0.240), (RIM, 0.260, -0.195, 0.215),
        (0.440, 0.240, -0.170, 0.190), (0.385, 0.195, -0.120, 0.140), (0.355, 0.110, -0.050, 0.075),
        (0.350, 0.030, -0.005, 0.030))]
    p.add("body", c.loft(rings, "enamel"))
    # the waste strainer in the bowl's floor
    p.add("body", kit.cyl(0.032, 0.352, 0.358, (0.0, 0.012), "y", 16, slot="metal", bev=0.001))
    # the upstand along the back, in tiles, with a rolled top edge
    for i in range(3):
        x = -HW + i * W / 3
        p.add("body", c.box(x, x + W / 3 - 0.003, RIM - 0.005, 0.555, BACK, BACK + 0.055, slot="enamel",
                            bev=0.003, seg=1))
    p.add("body", kit.cyl(0.012, -HW, HW, (0.560, BACK + 0.026), "x", 12, slot="enamel", bev=0.001))


def brackets(p):
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.165, s * 0.205))
        prof = [(BACK + 0.004, 0.0), (BACK + 0.004, 0.325), (0.030, 0.325), (-0.070, 0.170),
                (BACK + 0.034, 0.0)]
        p.add("body", kit.prism(prof, x0, x1, slot="enamel", bev=0.003, seg=1))
        for y, zz in ((0.060, -0.220), (0.285, -0.150)):
            p.add("body", kit.cyl(0.009, (x0 + x1) / 2 - 0.030, (x0 + x1) / 2 + 0.030, (y, zz), "x", 10,
                                  slot="metal", bev=0))
    # the trap: down from the waste, an S-bend, and back into the wall between the brackets
    pts = [(0.0, 0.350, 0.012), (0.0, 0.225, 0.012), (0.0, 0.165, -0.020), (0.0, 0.150, -0.080),
           (0.0, 0.180, -0.140), (0.0, 0.205, -0.195), (0.0, 0.205, BACK + 0.010)]
    p.add("body", c.tube(pts, 0.018, 10, closed=False, slot="plastic"))
    p.add("body", kit.cyl(0.030, BACK + 0.004, BACK + 0.016, (0.0, 0.205), "z", 14, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.026, 0.335, 0.365, (0.0, 0.012), "y", 12, slot="plastic", bev=0.002))


def tap(p):
    z = -0.158
    p.add("body", kit.lathe([(RIM - 0.006, 0.026), (0.488, 0.023), (0.512, 0.017), (0.530, 0.019)],
                            (0.0, 0, z), "y", 14, slot="metal", bev=0))
    pts = [(0.0, 0.512, z), (0.0, 0.548, z), (0.0, 0.562, z + 0.045), (0.0, 0.552, z + 0.105),
           (0.0, 0.528, z + 0.125)]
    p.add("body", c.tube(pts, 0.011, 10, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.015, 0.505, 0.530, (0.0, z + 0.125), "y", 12, slot="plastic", bev=0.001))
    # the cross handle on top of the pillar tap
    p.add("body", kit.cyl(0.009, 0.505, 0.538, (0.0, z), "y", 10, slot="metal", bev=0.001))
    p.add("body", c.box(-0.048, 0.048, 0.532, 0.546, z - 0.007, z + 0.007, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-0.007, 0.007, 0.532, 0.546, z - 0.048, z + 0.048, slot="enamel", bev=0.002, seg=1))
    p.add("body", kit.lathe([(0.546, 0.012), (0.552, 0.0)], (0.0, 0, z), "y", 10, slot="metal", bev=0))


def wall_sink():
    p = c.Prop("wall_sink", "wall_sink")
    bowl(p)
    brackets(p)
    tap(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, RIM, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"wall_sink": wall_sink}
