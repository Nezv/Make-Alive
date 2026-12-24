"""Strapped banknotes (S107 batch 68): `cash_bundle`. 0.19 x 0.066 x 0.12 m, hand sized.

Three strapped wads, two side by side and one laid across them: each a block of slightly uneven notes with a printed
top note (border, oval portrait) and a paper band round its middle."""
import math

import common as c
from common import kit

W, H, D = 0.19, 0.066, 0.17
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def wad(p, cx, y, cz, turn):
    got = []
    L, T, B = 0.156, 0.0022, 0.066
    n = 10
    for k in range(n):
        dx, dz = 0.0012 * math.sin(k * 2.3 + cx * 40), 0.0010 * math.sin(k * 1.7)
        got.append(c.box(cx - L / 2 + dx, cx + L / 2 + dx, y + k * T, y + (k + 1) * T, cz - B / 2 + dz,
                         cz + B / 2 + dz, "paper", 0))
    top = y + n * T
    got.append(c.frame_loft(cx - L / 2 + 0.006, cx + L / 2 - 0.006, -B / 2 + 0.006, B / 2 - 0.006,
                            [(0.0, 0.0), (0.0, 0.0005), (0.004, 0.0005), (0.004, 0.0)], "plastic")
               .rot("X", -math.pi / 2).move(0, top, cz))
    for dx, r in ((-0.045, 0.019), (0.050, 0.009)):
        got.append(kit.lathe([(top, r), (top + 0.0006, r)], (cx + dx, 0, cz), "y", 12, slot="fabric", bev=0))
    got.append(c.box(cx - 0.019, cx + 0.019, y - 0.0004, top + 0.0014, cz - B / 2 - 0.0018, cz + B / 2 + 0.0018,
                     "enamel", 0.001, 1))
    got.append(c.box(cx - 0.012, cx + 0.012, top + 0.0014, top + 0.0019, cz - 0.020, cz + 0.010, "plastic", 0))
    for q in got:
        q.rot("Y", turn, (cx, 0, cz))
    p.add("body", *got)


def cash_bundle():
    p = c.Prop("cash_bundle", "cash_bundle")
    wad(p, -0.004, 0.0004, -0.043, 0.04)
    wad(p, 0.006, 0.0004, 0.040, -0.06)
    wad(p, 0.0, 0.0244, 0.0, 0.42)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.35)
    p.anchors["interact"] = (0.0, 0.03, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cash_bundle": cash_bundle}
