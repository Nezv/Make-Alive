"""A builder's hard hat (P373, batch 71), not lootable: `hard_hat`. 0.23 x 0.16 x 0.29 m, the peak to the front.

A moulded shell with a raised centre ridge and two side ribs, a short brim with a longer peak, accessory slots at the
sides, a badge plate, and the harness strap hanging just inside the rim."""
import math

import common as c
from common import kit

W, H, D = 0.23, 0.17, 0.31
HW, BACK, FRONT = W / 2, -D / 2, D / 2
N = 32
RX, RZ, CZ = 0.103, 0.125, -0.012


def ring(sx, sz, y, peak=0.0):
    out = []
    for i in range(N):
        a = 2 * math.pi * i / N
        co, si = math.cos(a), math.sin(a)
        f = max(0.0, si) ** 6
        out.append((sx * co, y - peak * f * 0.5, CZ + sz * si + peak * f))
    return out


def hard_hat():
    p = c.Prop("hard_hat", "hard_hat")
    rings = [ring(0.108, 0.130, 0.004, 0.026), ring(0.112, 0.134, 0.010, 0.028), ring(0.102, 0.124, 0.018, 0.006)]
    for t in (0.0, 0.25, 0.45, 0.62, 0.78, 0.90):
        a = t * math.pi / 2
        rings.append(ring(0.100 * math.cos(a) , 0.122 * math.cos(a), 0.022 + 0.125 * math.sin(a)))
    p.add("body", c.loft(rings, "enamel", 0.0, cap0=False, cap1=True))
    # inside of the shell, so it is not hollow from below
    under = [ring(0.108, 0.130, 0.004, 0.026), ring(0.095, 0.117, 0.012), ring(0.075, 0.095, 0.09), ring(0.035, 0.045, 0.125)]
    under = [list(reversed(r)) for r in under]
    p.add("body", c.loft(under, "plastic", 0.0, cap0=False, cap1=True))
    # ridges
    for x, r, top in ((0.0, 0.011, 1.0), (-0.042, 0.0055, 0.75), (0.042, 0.0055, 0.75)):
        pts = []
        sx = math.sqrt(1 - (x / 0.100) ** 2)
        for i in range(13):
            a = -top * math.pi / 2 + top * math.pi * i / 12
            pts.append((x, 0.022 + 0.125 * sx * math.cos(a), CZ + 0.122 * sx * math.sin(a)))
        p.add("body", c.tube(pts, r, 8, closed=False, slot="enamel"))
    for s in (-1, 1):
        p.add("body", c.box(s * 0.098 - 0.008, s * 0.098 + 0.008, 0.028, 0.054, CZ - 0.022, CZ + 0.022, slot="enamel",
                            bev=0.004, seg=1))
        p.add("body", c.box(s * 0.106 - 0.002, s * 0.106 + 0.002, 0.034, 0.048, CZ - 0.014, CZ + 0.014,
                            slot="plastic", bev=0.001, seg=1))
    badge = c.box(-0.024, 0.024, 0.048, 0.074, CZ + 0.114, CZ + 0.119, slot="fabric", bev=0.002, seg=1)
    p.add("body", badge.rot_x(-0.30, (0, 0.061, CZ + 0.116)))
    p.add("body", c.tube([(x, 0.008, z) for x, _, z in ring(0.090, 0.112, 0.0)], 0.0045, 6, slot="fabric"))
    for q in p.parts["body"]:
        q.move(0.0, 0.009, 0.0)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.10, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"hard_hat": hard_hat}
