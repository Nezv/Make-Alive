"""The 20 litre steel jerry can (P373 batch 65), not lootable: `jerry_can`. 0.34 x 0.47 x 0.17 m.

The classic pressed can: rounded body with the welded seam round its middle, the raised X with its centre panel on
both broad faces, the three parallel carry handles and the lever cap on its short neck."""
import math

import common as c
from common import kit

HW, HD = 0.1725, 0.0825


def body(p):
    outline = [(-HW, 0.0, 0.028), (HW, 0.0, 0.028), (HW, 0.385, 0.030), (0.125, 0.420, 0.015), (-0.070, 0.420, 0.010),
               (-HW, 0.355, 0.030)]
    p.add("body", kit.section(outline, -0.070, 0.070, slot="metal", bev=0.016, seg=3))
    # the welded seam, a flange all round the middle
    path = [(v.x, v.y, 0.0) for v in kit.fillet(outline)]
    p.add("body", c.tube(path, 0.0055, 6, closed=True, slot="metal"))
    for s in (-1, 1):
        for sx in (-1, 1):
            for x0, y0, x1, y1 in ((0.035, 0.218, 0.128, 0.325), (0.035, 0.165, 0.128, 0.058)):
                p.add("body", c.tube([(sx * x0, y0, s * 0.070), (sx * x1, y1, s * 0.070)], 0.011, 8, closed=False,
                                     slot="metal"))
        z0, z1 = sorted((s * 0.068, s * 0.078))
        p.add("body", c.box(-0.045, 0.045, 0.165, 0.218, z0, z1, slot="metal", bev=0.004, seg=2))


def top(p):
    # three handle bars along x, on their posts
    for z in (-0.038, 0.0, 0.038):
        p.add("body", c.tube([(-0.062, 0.416, z), (-0.052, 0.458, z), (0.068, 0.458, z), (0.078, 0.416, z)], 0.0085, 8,
                             closed=False, slot="metal"))
    # the neck leaning out over the slanted shoulder, its cap, hinge lever and pin
    tilt, at = 0.60, (-0.122, 0.385, 0.0)
    for q in (kit.cyl(0.028, 0.375, 0.425, (-0.122, 0.0), "y", 16, slot="metal", bev=0.002),
              kit.cyl(0.034, 0.425, 0.447, (-0.122, 0.0), "y", 16, slot="plastic", bev=0.004),
              c.box(-0.128, -0.070, 0.446, 0.455, -0.008, 0.008, slot="metal", bev=0.002, seg=1),
              kit.cyl(0.0055, -0.038, 0.038, (-0.158, 0.436), "z", 8, slot="metal", bev=0)):
        p.add("body", q.rot("Z", tilt, at))


def jerry_can():
    p = c.Prop("jerry_can", "jerry_can")
    body(p)
    top(p)
    for q in p.parts["body"]:
        q.move(y=0.0055)        # the seam flange is what stands on the floor
    p.anchors["front"] = (0.0, 0.0, HD + 0.55)
    p.anchors["interact"] = (0.0, 0.30, HD)
    p.col = [(-0.187, 0.187, 0.0, 0.478, -HD, HD)]
    return p


BUILDERS = {"jerry_can": jerry_can}
