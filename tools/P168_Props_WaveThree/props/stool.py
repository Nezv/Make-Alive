"""The round stool (S107 batch 23), not lootable: `stool`. 0.35 x 0.45 x 0.35 m.

A turned wooden seat with a dished top and a rounded edge, four splayed legs with a turned ring stretcher between
them and a rubber cap on each foot, and a thin apron collar under the seat."""
import math

import common as c
from common import kit

W, H, D = 0.35, 0.45, 0.35
HW = W / 2
SEAT0 = 0.410
LEG_TOP, LEG_BOT = 0.105, 0.152          # leg centre radius at the seat and at the floor


def stool():
    p = c.Prop("stool", "stool")
    p.add("body", kit.lathe([(SEAT0, 0.0), (SEAT0, 0.150), (SEAT0 + 0.004, 0.166), (SEAT0 + 0.016, 0.174), (SEAT0 + 0.032, 0.173),
                             (H, 0.160), (H - 0.003, 0.110), (H - 0.006, 0.0)], (0, 0, 0), "y", 36, slot="wood", bev=0))
    p.add("body", kit.lathe([(0.375, 0.135), (SEAT0, 0.135), (SEAT0, 0.120), (0.375, 0.120)], (0, 0, 0), "y", 24,
                            closed=True, slot="wood", bev=0))
    for i in range(4):
        a = math.radians(45 + 90 * i)
        top = (LEG_TOP * math.cos(a), LEG_TOP * math.sin(a))
        bot = (LEG_BOT * math.cos(a), LEG_BOT * math.sin(a))

        def ring(centre, r, y, n=10):
            return [(centre[0] + r * math.cos(2 * math.pi * k / n), y, centre[1] + r * math.sin(2 * math.pi * k / n))
                    for k in range(n)]

        mid = ((top[0] + bot[0]) / 2, (top[1] + bot[1]) / 2)
        rings = [ring(bot, 0.0125, 0.020), ring(bot, 0.0130, 0.032), ((ring(mid, 0.0145, 0.200))),
                 ring(top, 0.0210, SEAT0 - 0.005)]
        # keep the middle turn: a gentle swell
        p.add("body", c.loft(rings, "wood", 0.0004, 1))
        p.add("body", kit.lathe([(0.0, 0.0105), (0.006, 0.0135), (0.020, 0.0128)], (bot[0], 0, bot[1]), "y", 10,
                                slot="plastic", bev=0))
    # the ring stretcher
    n = 28
    r = 0.1340
    p.add("body", c.tube([(r * math.cos(2 * math.pi * i / n), 0.160, r * math.sin(2 * math.pi * i / n)) for i in range(n)],
                         0.0090, 6, slot="wood"))
    p.anchors["front"] = (0.0, 0.0, HW + 0.45)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, -HW, HW)]
    return p


BUILDERS = {"stool": stool}
