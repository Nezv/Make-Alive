"""The wall cross (P373 batch 62): `wall_cross`. 0.62 x 1.05 x 0.06 m.

A wooden church cross with flared ends and a raised inner fillet, brass end caps with studs, a brass medallion with
short rays at the crossing and a hanging loop. Flat backed, origin at its own bottom: hung with its foot about
1.7 m up."""
import math

import common as c
from common import kit

W, H, D = 0.62, 1.05, 0.06
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CY = 0.720


def cross(out, z0, z1, slot, bev):
    """The twelve-cornered outline, shrunk by `out` from the full one, with flared ends."""
    a, f = 0.055 - out, 0.078 - out
    top, bot, arm = 1.020 - out, 0.0 + out, HW - out
    pts = [(-f, bot), (f, bot), (a, bot + 0.090), (a, CY - a), (arm - 0.085, CY - a), (arm, CY - f), (arm, CY + f),
           (arm - 0.085, CY + a), (a, CY + a), (a, top - 0.085), (f, top), (-f, top), (-a, top - 0.085), (-a, CY + a),
           (-arm + 0.085, CY + a), (-arm, CY + f), (-arm, CY - f), (-arm + 0.085, CY - a), (-a, CY - a),
           (-a, bot + 0.090)]
    return kit.section(pts, z0, z1, slot=slot, bev=bev, seg=2)


def wall_cross():
    p = c.Prop("wall_cross", "wall_cross")
    p.add("body", cross(0.0, BACK, 0.004, "wood", 0.006))
    p.add("body", cross(0.022, 0.004, 0.015, "wood", 0.004))
    # brass end plates with three studs each
    for x, y, dx, dy in ((0, 0.045, 1, 0), (0, 0.975, 1, 0), (-HW + 0.040, CY, 0, 1), (HW - 0.040, CY, 0, 1)):
        p.add("body", c.box(x - (0.040 if dx else 0.016), x + (0.040 if dx else 0.016), y - (0.016 if dx else 0.040),
                            y + (0.016 if dx else 0.040), 0.014, 0.020, slot="metal", bev=0.002))
        for k in (-1, 0, 1):
            p.add("body", kit.cyl(0.006, 0.019, 0.025, (x + k * 0.026 * dx, y + k * 0.026 * dy), "z", 8,
                                  slot="metal", bev=0.002))
    for i in range(12):
        a = math.pi * 2 * i / 12 + math.pi / 12
        ln = 0.105 if i % 3 == 1 else 0.090
        ray = c.box(-0.006, 0.006, CY + 0.030, CY + ln, 0.014, 0.019, slot="metal", bev=0.001)
        p.add("body", ray.rot("Z", a, (0.0, CY, 0.0)))
    p.add("body", kit.cyl(0.052, 0.012, 0.024, (0.0, CY), "z", 28, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.030, 0.022, FRONT, (0.0, CY), "z", 24, slot="enamel", bev=0.004))
    loop = [(0.026 * math.cos(math.pi * 2 * i / 14), 1.024 + 0.022 * math.sin(math.pi * 2 * i / 14), BACK + 0.008)
            for i in range(14)]
    p.add("body", c.tube(loop, 0.004, 6, slot="metal"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, CY, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"wall_cross": wall_cross}
