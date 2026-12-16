"""The bag-in-box syrup stock (S107 batch 57), not lootable: `bag_in_box`. 0.78 x 0.55 x 0.46 m.

Syrup for the burger bar's drink machine, as it sits on the back-room floor: two cardboard boxes stacked on the left
and one on the right, each a printed-free kraft carton with its flap seam, a strip of tape and a hand slot; the
right-hand one has its connector pulled out of the front on a short tube, ready to clip on."""
import math

import common as c
from common import kit

W, H, D = 0.78, 0.55, 0.46
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BW, BH, BD = 0.37, 0.27, 0.40            # one box


def carton(p, x0, y0, tag):
    x1, y1 = x0 + BW, y0 + BH
    z0, z1 = BACK + 0.01, BACK + 0.01 + BD - 0.01
    p.add("body", c.box(x0, x1, y0, y1, z0, z1, slot="paper", bev=0.006))
    # the tape strip over the top flaps and down the front
    p.add("body", c.box((x0 + x1) / 2 - 0.025, (x0 + x1) / 2 + 0.025, y1, y1 + 0.001, z0 + 0.01, z1 - 0.01, slot="enamel",
                        bev=0, seg=1))
    p.add("body", c.box((x0 + x1) / 2 - 0.025, (x0 + x1) / 2 + 0.025, y1 - 0.05, y1, z1, z1 + 0.0015, slot="enamel",
                        bev=0, seg=1))
    # hand slots on both sides
    for x in (x0, x1):
        s = 1 if x == x1 else -1
        p.add("body", c.box(x - 0.0006 if s < 0 else x, x if s < 0 else x + 0.0006, y0 + 0.14, y0 + 0.18, -0.07, 0.07,
                            slot="plastic", bev=0, seg=1))
    # a dark band round the box (the print area, plain)
    p.add("body", c.box(x0, x1, y0 + 0.04, y0 + 0.09, z1, z1 + 0.0012, slot="fabric", bev=0, seg=1))


def fitting(p, cx, y):
    z = BACK + 0.01 + BD - 0.01
    p.add("body", kit.cyl(0.020, z, z + 0.020, (cx, y), "z", 10, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.027, z + 0.020, z + 0.026, (cx, y), "z", 10, slot="metal", bev=0))


def bag_in_box():
    p = c.Prop("bag_in_box", "bag_in_box")
    carton(p, -HW + 0.02, 0.0, "a")
    carton(p, -HW + 0.02, BH, "b")
    carton(p, HW - 0.02 - BW, 0.0, "c")
    fitting(p, -HW + 0.02 + BW / 2, 0.12)
    fitting(p, -HW + 0.02 + BW / 2, 0.12 + BH)
    # the right-hand box's connector out on its tube, hanging in front
    cx = HW - 0.02 - BW / 2
    z = FRONT - 0.0
    fitting(p, cx, 0.10)
    p.add("body", c.tube([(cx, 0.10, FRONT - 0.04), (cx + 0.02, 0.08, FRONT - 0.02), (cx + 0.06, 0.04, FRONT - 0.03)],
                         0.008, 6, closed=False, slot="plastic"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.3, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"bag_in_box": bag_in_box}
