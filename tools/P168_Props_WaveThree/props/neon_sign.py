"""The neon sign (P373), not lootable: `neon_sign`. 1.00 x 0.56 x 0.085 m.

A wall piece, flat backed, origin at its own bottom: a dark backing panel in a thin frame, glass tube letters
reading BAR and a cocktail glass with an olive, on stand-offs, with a transformer box and a lead."""
import math

import common as c
from common import kit

W, H, D = 1.00, 0.56, 0.085
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = BACK + 0.022
Z = FACE + 0.038


def arc(cx, cy, rx, ry, a0, a1, n=12):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def line(p, pts, slot="enamel", r=0.011):
    dense = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        k = max(1, int(math.hypot(x1 - x0, y1 - y0) / 0.05))
        dense += [(x0 + (x1 - x0) * i / k, y0 + (y1 - y0) * i / k, Z) for i in range(k)]
    dense.append((*pts[-1], Z))
    p.add("body", c.tube(dense, r, 8, closed=False, slot=slot))
    for i in (0, len(pts) - 1, len(pts) // 2):
        x, y = pts[i]
        p.add("body", kit.cyl(0.007, FACE, Z, (x, y), "z", 8, slot="metal", bev=0))
    for i in (0, len(pts) - 1):
        x, y = pts[i]
        p.add("body", kit.cyl(0.013, Z - 0.012, Z + 0.012, (x, y), "z", 10, slot="plastic", bev=0.002))


def neon_sign():
    p = c.Prop("neon_sign", "neon_sign")
    p.add("body", c.box(-HW + 0.01, HW - 0.01, 0.010, H - 0.01, BACK, FACE, slot="plastic", bev=0.003))
    p.add("body", c.frame_loft(-HW, HW, 0.0, H, [(0.0, BACK), (0.0, FACE + 0.012), (0.006, FACE + 0.016),
                                                  (0.022, FACE + 0.016), (0.026, FACE)], slot="metal"))
    y0, y1 = 0.135, 0.420
    mid = (y0 + y1) / 2
    # B
    x = -0.430
    line(p, [(x, y0), (x, y1)])
    line(p, [(x + 0.035, y1)] + arc(x + 0.070, (y1 + mid) / 2, 0.065, (y1 - mid) / 2, 90, -90) + [(x + 0.035, mid)])
    line(p, [(x + 0.035, mid - 0.004)] + arc(x + 0.080, (y0 + mid) / 2, 0.075, (mid - y0) / 2 - 0.002, 90, -90) + [(x + 0.035, y0)])
    # A
    x = -0.225
    line(p, [(x, y0), (x + 0.090, y1), (x + 0.180, y0)])
    line(p, [(x + 0.052, y0 + 0.095), (x + 0.128, y0 + 0.095)])
    # R
    x = 0.010
    line(p, [(x, y0), (x, y1)])
    line(p, [(x + 0.035, y1)] + arc(x + 0.080, (y1 + mid) / 2, 0.070, (y1 - mid) / 2, 90, -90) + [(x + 0.035, mid)])
    line(p, [(x + 0.070, mid - 0.020), (x + 0.150, y0)])
    # the cocktail glass
    line(p, [(0.215, 0.430), (0.445, 0.430), (0.330, 0.275), (0.215, 0.430)], "paper")
    line(p, [(0.330, 0.262), (0.330, 0.120)], "paper")
    line(p, [(0.265, 0.105), (0.395, 0.105)], "paper")
    line(p, [(0.345, 0.365), (0.420, 0.490)], "metal", 0.006)
    line(p, arc(0.337, 0.368, 0.030, 0.022, 0, 360, 14), "wood", 0.009)
    # underline and the transformer
    line(p, [(-0.430, 0.075), (0.150, 0.075)], "paper", 0.008)
    p.add("body", c.box(0.300, 0.440, 0.035, 0.080, FACE, FACE + 0.035, slot="metal", bev=0.004))
    p.add("body", c.tube([(0.300, 0.055, FACE + 0.012), (0.220, 0.040, FACE + 0.008), (0.150, 0.075, FACE + 0.010)],
                         0.005, 6, closed=False, slot="fabric"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 1.0)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT + 0.015)]
    return p


BUILDERS = {"neon_sign": neon_sign}
