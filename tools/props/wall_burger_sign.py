"""The burger sign (S107 batch 59), not lootable: `wall_burger_sign`. 0.80 x 0.52 x 0.07 m.

Wall hung in a burger place: the origin is at its own bottom, flat backed, the room lifts it. A steel-framed panel
carrying a raised drawing of a burger, in relief and no lettering: a domed sesame bun, a wavy lettuce frill, a cheese
slice, a patty, a bottom bun, on a dark field with a pale ring of rules under it."""
import math

import common as c
from common import kit

W, H, D = 0.80, 0.52, 0.07
HW, BACK, FRONT = W / 2, -D / 2, D / 2
Z0 = BACK + 0.016          # the field's face


def wall_burger_sign():
    p = c.Prop("wall_burger_sign", "wall_burger_sign")
    p.add("body", c.frame_loft(-HW, HW, 0.0, H, [(0.0, BACK), (0.0, BACK + 0.03), (0.004, BACK + 0.036),
                                                  (0.022, BACK + 0.036), (0.026, BACK + 0.030), (0.026, BACK)],
                               slot="metal", bev=0.001))
    p.add("body", c.box(-HW + 0.026, HW - 0.026, 0.026, H - 0.026, BACK, Z0, slot="plastic", bev=0.001, seg=1))
    z1 = Z0 + 0.012
    # bottom bun
    bot = [(-0.25, 0.085), (0.25, 0.085), (0.27, 0.100), (0.27, 0.125), (0.25, 0.150), (-0.25, 0.150),
           (-0.27, 0.125), (-0.27, 0.100)]
    p.add("body", kit.section(bot, Z0, z1, 0.014, slot="enamel", bev=0.002, seg=2))
    # patty and a cheese slice draping over it
    p.add("body", c.box(-0.265, 0.265, 0.160, 0.215, Z0, z1 + 0.004, slot="fabric", bev=0.006, seg=2))
    p.add("body", kit.section([(-0.285, 0.222), (0.285, 0.222), (0.255, 0.205), (0.04, 0.205), (0.0, 0.17), (-0.04, 0.205),
                               (-0.255, 0.205)], Z0, z1 + 0.008, slot="paper", bev=0.0015, seg=1))
    # lettuce frill: a wavy lower edge
    top = [(-0.30, 0.238)]
    for i in range(0, 25):
        x = -0.30 + 0.60 * i / 24
        top.append((x, 0.258 + 0.014 * math.sin(i * math.pi * 0.75)))
    top.append((0.30, 0.238))
    p.add("body", kit.section(top, Z0, z1 + 0.004, 0.003, slot="plastic", bev=0.0012, seg=1))
    # the dome of the top bun, with sesame seeds
    dome = [(-0.26, 0.268)] + [(0.26 * math.cos(a), 0.268 + 0.155 * math.sin(a))
                               for a in [math.pi - math.pi * i / 16 for i in range(1, 16)]] + [(0.26, 0.268)]
    p.add("body", kit.section(dome, Z0, z1 + 0.008, 0.004, slot="enamel", bev=0.002, seg=2))
    for x, y, a in ((-0.15, 0.36, 0.3), (-0.04, 0.395, -0.2), (0.07, 0.37, 0.5), (0.17, 0.335, 0.1), (-0.10, 0.31, 0.7),
                    (0.0, 0.325, -0.4), (0.11, 0.405 - 0.04, 0.2), (-0.20, 0.333, 0.0)):
        s = c.box(-0.012, 0.012, -0.006, 0.006, 0.0, 0.004, slot="paper", bev=0.0006, seg=1)
        s.rot("Z", a).move(x, y, z1 + 0.008)
        p.add("body", s)
    # a rule under the drawing, and two spots
    p.add("body", c.box(-0.26, 0.26, 0.050, 0.060, Z0, Z0 + 0.004, slot="paper", bev=0.0008, seg=1))
    for x in (-0.31, 0.31):
        p.add("body", kit.cyl(0.011, Z0, Z0 + 0.004, (x, 0.055), "z", 10, slot="paper", bev=0))
    p.anchors["front"] = (0.0, H / 2, FRONT + 0.5)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"wall_burger_sign": wall_burger_sign}
