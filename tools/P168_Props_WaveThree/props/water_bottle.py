"""The water bottle (S107 batch 21), not lootable: `water_bottle`. 0.08 x 0.25 x 0.08 m.

A sports bottle standing on its base: a ribbed grip waist, a label band, a rounded shoulder, a short neck, a push-pull
nozzle cap with a carry loop, and a dimpled base."""
import math

import common as c
from common import kit

W, H, D = 0.08, 0.25, 0.08
HW = W / 2


def water_bottle():
    p = c.Prop("water_bottle", "water_bottle")
    r = 0.0385
    body = [(0.0, 0.026), (0.002, 0.032), (0.006, 0.0375), (0.020, r), (0.060, 0.0355), (0.090, 0.0325),
            (0.120, 0.0355), (0.150, r), (0.168, 0.037), (0.182, 0.032), (0.194, 0.0235), (0.200, 0.0175)]
    p.add("body", kit.lathe(body, (0, 0, 0), "y", 28, slot="enamel", bev=0))
    # the label: a paper band on the straight part
    def body_r(y):
        for (y0, r0), (y1, r1) in zip(body, body[1:]):
            if y0 <= y <= y1:
                return r0 + (r1 - r0) * (y - y0) / (y1 - y0)
        return body[-1][1]

    ys = [0.100 + 0.010 * i for i in range(5)]
    p.add("body", kit.lathe([(y, body_r(y) + 0.0009) for y in ys] + [(y, body_r(y) - 0.0004) for y in reversed(ys)],
                            (0, 0, 0), "y", 28, closed=True, slot="paper", bev=0))
    # grip ribs on the waist
    for y in (0.050, 0.062, 0.074):
        rr = body_r(y) + 0.0006
        p.add("body", c.tube([(rr * math.cos(2 * math.pi * i / 28), y, rr * math.sin(2 * math.pi * i / 28))
                              for i in range(28)], 0.0016, 5, slot="enamel"))
    # the neck ring and the cap
    p.add("body", kit.lathe([(0.198, 0.0185), (0.202, 0.0200), (0.206, 0.0185)], (0, 0, 0), "y", 20, slot="plastic", bev=0))
    p.add("body", kit.lathe([(0.204, 0.0205), (0.212, 0.0215), (0.226, 0.0215), (0.232, 0.0185), (0.234, 0.0090),
                             (0.236, 0.0)], (0, 0, 0), "y", 20, slot="plastic", bev=0))
    # the nozzle
    p.add("body", kit.lathe([(0.232, 0.0095), (0.240, 0.0075), (0.248, 0.0062), (H, 0.0)], (0, 0, 0), "y", 12,
                            slot="plastic", bev=0))
    # a carry loop at the back of the cap
    p.add("body", c.tube([(0.0, 0.226, -0.016), (0.0, 0.238, -0.028), (0.0, 0.232, -0.036), (0.0, 0.218, -0.032),
                          (0.0, 0.212, -0.022)], 0.0030, 6, closed=False, slot="plastic"))
    p.anchors["front"] = (0.0, 0.0, HW + 0.45)
    p.anchors["interact"] = (0.0, 0.12, 0.0)
    p.col = [(-HW, HW, 0.0, H, -HW, HW)]
    return p


BUILDERS = {"water_bottle": water_bottle}
