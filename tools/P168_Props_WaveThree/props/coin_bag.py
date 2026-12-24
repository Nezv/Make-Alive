"""The bank's coin sack (S107 batch 68): `coin_bag`. 0.28 x 0.27 x 0.24 m, hand sized.

A slumped canvas bag with creases, tied at the neck with cord under a flared, ruffled mouth, a paper tag hanging from
the tie, a printed patch, and a few coins spilled by its foot."""
import math

import common as c
from common import kit

W, H, D = 0.28, 0.27, 0.24
HW, BACK, FRONT = W / 2, -D / 2, D / 2
N = 22


def coin_bag():
    p = c.Prop("coin_bag", "coin_bag")
    add = lambda *q: p.add("body", *q)

    def ring(y, r, crease=0.0, ruffle=0.0, lift=0.0):
        out = []
        for i in range(N):
            a = -2 * math.pi * i / N
            k = 1 + crease * (math.sin(5 * a + y * 25) + 0.6 * math.sin(9 * a - y * 40)) + ruffle * math.sin(7 * a)
            out.append((r * k * math.cos(a), y + lift * math.sin(6 * a + 1), r * k * 0.88 * math.sin(a) - 0.010))
        return out

    prof = [(0.0, 0.070, 0.02), (0.012, 0.094, 0.025), (0.045, 0.104, 0.035), (0.085, 0.098, 0.04),
            (0.125, 0.080, 0.05), (0.160, 0.052, 0.07), (0.185, 0.030, 0.10), (0.198, 0.024, 0.08)]
    rings = [ring(y, r, cr) for y, r, cr in prof]
    rings += [ring(0.215, 0.032, ruffle=0.14), ring(0.242, 0.050, ruffle=0.22, lift=0.008),
              ring(0.258, 0.062, ruffle=0.26, lift=0.012), ring(0.250, 0.052, ruffle=0.24, lift=0.012),
              ring(0.215, 0.018)]
    add(c.loft(rings, "fabric"))
    for y in (0.196, 0.204):
        add(c.tube(ring(y, 0.029)[::2], 0.0045, 4, slot="wood"))
    add(c.tube([(0.012, 0.200, 0.018), (0.040, 0.180, 0.055), (0.052, 0.140, 0.078)], 0.0028, 4, closed=False,
               slot="wood"))
    add(c.tube([(0.012, 0.200, 0.018), (0.012, 0.165, 0.052), (0.020, 0.135, 0.066)], 0.0028, 4, closed=False,
               slot="wood"))
    tag = c.box(0.030, 0.078, 0.085, 0.145, 0.078, 0.082, "paper", 0)
    add(tag.rot("Z", 0.25, (0.052, 0.14, 0.08)))
    for i in range(3):
        y = 0.096 + 0.012 * i
        add(c.box(0.037, 0.070, y, y + 0.004, 0.082, 0.0826, "plastic", 0).rot("Z", 0.25, (0.052, 0.14, 0.08)))
    patch = c.box(-0.052, 0.008, 0.050, 0.095, 0.077, 0.083, "enamel", 0)
    add(patch.rot("Y", -0.18, (-0.022, 0.07, 0.08)))
    for x, z, y in ((0.110, 0.070, 0), (0.093, 0.095, 0), (0.118, 0.045, 0), (-0.105, 0.090, 0), (0.106, 0.068, 1),
                    (-0.078, 0.101, 0), (0.060, 0.103, 0)):
        add(kit.cyl(0.0135, 0.003 * y, 0.003 * y + 0.0028, (x, z), "y", 9, slot="metal", bev=0))
        add(kit.cyl(0.008, 0.003 * y + 0.0028, 0.003 * y + 0.0033, (x, z), "y", 8, slot="metal", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.4)
    p.anchors["interact"] = (0.0, 0.15, 0.08)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"coin_bag": coin_bag}
