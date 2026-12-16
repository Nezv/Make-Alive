"""The pass heat lamp (S107 batch 56), not lootable: `heat_lamp`. 0.90 x 0.236 x 0.36 m.

Hangs on the kitchen wall over the pass: the origin is at its own bottom, flat backed, the room lifts it. Two wall
plates with arms carry a bar, and two domed reflector shades with a hot bulb each and a wire guard hang from it."""
import math

import common as c
from common import kit

W, H, D = 0.90, 0.236, 0.36
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BAR_Y, BAR_Z = 0.300, 0.035
DROP = 0.1046


def frame(p):
    for s in (-1, 1):
        x = s * 0.34
        p.add("body", c.box(x - 0.040, x + 0.040, 0.20, 0.34, BACK, BACK + 0.012, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(x - 0.015, x + 0.015, BAR_Y - 0.025, BAR_Y + 0.020, BACK + 0.012, BAR_Z, slot="metal",
                            bev=0.004, seg=1))
        for dx in (-0.025, 0.025):
            p.add("body", kit.cyl(0.008, BACK + 0.012, BACK + 0.016, (x + dx, 0.28), "z", 8, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.016, -HW + 0.02, HW - 0.02, (BAR_Y, BAR_Z), "x", 12, slot="metal", bev=0.001))
    for s in (-1, 1):
        p.add("body", kit.cyl(0.019, s * (HW - 0.02), s * (HW - 0.008), (BAR_Y, BAR_Z), "x", 12, slot="plastic", bev=0))


def lamp(p, x):
    shade = [(0.296, 0.022), (0.275, 0.066), (0.205, 0.108), (0.135, 0.137), (0.130, 0.128), (0.200, 0.100),
             (0.270, 0.058), (0.292, 0.0)]
    p.add("body", kit.lathe(shade, (x, 0.0, BAR_Z), "y", 20, closed=True, slot="enamel", bev=0))
    p.add("body", kit.lathe([(0.296, 0.026), (0.312, 0.026), (0.312, 0.0)], (x, 0.0, BAR_Z), "y", 12, slot="metal",
                            bev=0))
    # the bulb: a fat reflector globe, dark glass
    p.add("body", kit.lathe([(0.128, 0.0), (0.130, 0.030), (0.152, 0.044), (0.185, 0.046), (0.215, 0.030),
                             (0.235, 0.0)], (x, 0.0, BAR_Z), "y", 16, slot="plastic", bev=0))
    # the wire guard: a ring and a cross under the rim
    ring = [(x + 0.140 * math.cos(2 * math.pi * k / 16), 0.108, BAR_Z + 0.140 * math.sin(2 * math.pi * k / 16))
            for k in range(16)]
    p.add("body", c.tube(ring, 0.0035, 6, closed=True, slot="metal"))
    p.add("body", kit.cyl(0.003, x - 0.14, x + 0.14, (0.108, BAR_Z), "x", 6, slot="metal", bev=0))
    p.add("body", kit.cyl(0.003, BAR_Z - 0.14, BAR_Z + 0.14, (x, 0.108), "z", 6, slot="metal", bev=0))
    for a in range(0, 360, 90):
        t = math.radians(a + 45)
        p.add("body", kit.cyl(0.003, 0.108, 0.130, (x + 0.138 * math.cos(t), BAR_Z + 0.138 * math.sin(t)), "y", 6,
                              slot="metal", bev=0))


def heat_lamp():
    p = c.Prop("heat_lamp", "heat_lamp")
    frame(p)
    for x in (-0.22, 0.22):
        lamp(p, x)
    for pieces in p.parts.values():       # the ring's low edge is the bottom
        for q in pieces:
            q.move(0.0, -DROP, 0.0)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.5)
    p.anchors["interact"] = (0.0, 0.12, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"heat_lamp": heat_lamp}
