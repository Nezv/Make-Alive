"""A wooden feed trough (P373, batch 71), not lootable: `feed_trough`. 1.60 x 0.70 x 0.56 m.

A V sided plank trough on two crossed leg frames with a stretcher, iron bands and a capping rail, half full of grain
and hay, a scoop lying in it."""
import math
import random

import common as c
from common import kit

W, H, D = 1.62, 0.70, 0.59
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP, BOT = 0.64, 0.34
ZT, ZB = 0.265, 0.115


def side(p, s):
    dz, dy = ZT - ZB, TOP - BOT
    length = math.hypot(dz, dy)
    ang = math.atan2(dz, dy)
    for i in range(3):
        u0, u1 = length * i / 3, length * (i + 1) / 3 - 0.006
        q = c.box(-HW + 0.03, HW - 0.03, BOT + u0, BOT + u1, s * ZB - 0.014, s * ZB + 0.014, bev=0.004, seg=1)
        p.add("body", q.rot("X", s * ang, (0, BOT, s * ZB)))
    for x in (-0.50, 0.0, 0.50):
        q = c.box(x - 0.020, x + 0.020, BOT - 0.01, BOT + length, s * ZB + s * 0.012 - 0.005, s * ZB + s * 0.012 + 0.005,
                  slot="metal", bev=0.001, seg=1)
        p.add("body", q.rot("X", s * ang, (0, BOT, s * ZB)))
    p.add("body", c.box(-HW, HW, TOP - 0.012, TOP + 0.022, s * ZT - 0.025, s * ZT + 0.015 if s > 0 else s * ZT + 0.025,
                        bev=0.006, seg=1))


def feed_trough():
    p = c.Prop("feed_trough", "feed_trough")
    for s in (-1, 1):
        side(p, s)
        # end boards
        x0, x1 = sorted((s * (HW - 0.045), s * (HW - 0.010)))
        p.add("body", kit.prism([(-ZB - 0.02, BOT - 0.03), (ZB + 0.02, BOT - 0.03), (ZT, TOP + 0.02), (-ZT, TOP + 0.02)],
                                x0, x1, slot="wood", bev=0.005, seg=1))
    p.add("body", c.box(-HW + 0.03, HW - 0.03, BOT - 0.028, BOT + 0.004, -ZB, ZB, bev=0.003, seg=1))
    for x in (-0.55, 0.55):
        for s in (-1, 1):
            z0, z1 = s * 0.23, -s * 0.09
            off = 0.036 * (1 if s > 0 else -1)
            pts = [(z0 - 0.035, 0.0), (z0 + 0.035, 0.0), (z1 + 0.035, BOT - 0.02), (z1 - 0.035, BOT - 0.02)]
            p.add("body", kit.prism(pts, x + off - 0.035, x + off + 0.035, slot="wood", bev=0.005, seg=1))
    p.add("body", c.box(-0.55, 0.55, 0.12, 0.18, -0.030, 0.030, bev=0.006, seg=1))
    # grain: a low uneven bed, hay over one end
    rnd = random.Random(9)
    rings = []
    for k in range(13):
        x = -HW + 0.05 + (W - 0.10) * k / 12
        y = 0.485 + rnd.uniform(-0.018, 0.020)
        zz = ZB + (ZT - ZB) * (y - 0.03 - BOT) / (TOP - BOT)
        rings.append([(x, BOT, -ZB + 0.02), (x, y - 0.025, -zz), (x, y + 0.012, -0.07), (x, y + rnd.uniform(0, 0.02), 0.02),
                      (x, y + 0.005, 0.09), (x, y - 0.025, zz), (x, BOT, ZB - 0.02)])
    p.add("body", c.loft(rings, "paper"))
    for _ in range(220):
        x, z = rnd.uniform(-0.72, -0.18), rnd.uniform(-0.15, 0.15)
        y = 0.49 + rnd.uniform(0.0, 0.085) * (1 - abs(x + 0.45) / 0.3)
        q = c.box(-0.09, 0.09, -0.0025, 0.0025, -0.0035, 0.0035, slot="enamel", bev=0)
        p.add("body", q.rot("Z", rnd.uniform(-0.3, 0.3)).rot("Y", rnd.uniform(-1.0, 1.0)).move(x, y, z))
    # the scoop
    at = (0.33, 0.535, 0.02)
    p.add("body", kit.lathe([(-0.10, 0.0), (-0.098, 0.050), (0.07, 0.062), (0.07, 0.054), (-0.085, 0.043), (-0.085, 0.0)],
                            at, "x", 14, slot="metal", bev=0).rot("Z", -0.12, at))
    p.add("body", c.tube([(0.23, 0.55, 0.02), (0.12, 0.60, 0.03)], 0.016, 8, closed=False, slot="plastic"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"feed_trough": feed_trough}
