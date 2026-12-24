"""The wheeled rack of dough trays (P373 batch 64): `dough_tray_rack`. 0.70 x 1.78 x 0.55 m.

An open angle-steel trolley on casters with runners: lidded dough boxes pushed in and stacked at odd depths, and
one open tray of dough balls pulled a little forward."""
import math

import common as c
from common import kit

W, H, D = 0.70, 1.78, 0.55
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def frame(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.325, sz * 0.225
            p.add("body", c.box(x - 0.016, x + 0.016, 0.110, H, z - 0.016, z + 0.016, slot="metal", bev=0.004))
            p.add("body", kit.cyl(0.048, x - 0.017, x + 0.017, (0.048, z), "x", 14, slot="plastic", bev=0.006))
            p.add("body", c.box(x - 0.023, x + 0.023, 0.062, 0.110, z - 0.023, z + 0.023, slot="metal", bev=0.005))
        for y in (0.130, H - 0.020):
            x = sx * 0.325
            p.add("body", c.box(x - 0.013, x + 0.013, y - 0.016, y + 0.016, -0.225, 0.225, slot="metal", bev=0.002, seg=1))
    for y in (0.130, H - 0.020):
        p.add("body", c.box(-0.325, 0.325, y - 0.016, y + 0.016, -0.238, -0.214, slot="metal", bev=0.002, seg=1))
    # the push bar on the right
    p.add("body", c.tube([(0.325, 1.00, 0.200), (0.343, 1.00, 0.180), (0.343, 1.00, -0.180), (0.325, 1.00, -0.200)],
                         0.0065, 8, closed=False, slot="metal"))
    for i in range(8):
        y = 0.200 + 0.195 * i
        for s in (-1, 1):
            x0, x1 = sorted((s * 0.285, s * 0.312))
            p.add("body", c.box(x0, x1, y - 0.010, y, -0.225, 0.225, slot="metal", bev=0.001, seg=1))
            x0, x1 = sorted((s * 0.308, s * 0.315))
            p.add("body", c.box(x0, x1, y - 0.010, y + 0.022, -0.225, 0.225, slot="metal", bev=0.001, seg=1))


def tray(p, y, z, lid, balls=0, seed=0):
    """A dough box: tapered walls with a rolled rim; `lid` closes it."""
    hx, hz = 0.295, 0.200
    p.add("body", c.box(-hx + 0.015, hx - 0.015, y, y + 0.012, z - hz + 0.015, z + hz - 0.015, slot="plastic", bev=0.004))
    rings = [[(-hx + u, y + v, z - hz + u), (hx - u, y + v, z - hz + u), (hx - u, y + v, z + hz - u),
              (-hx + u, y + v, z + hz - u)] for u, v in ((0.018, 0.004), (0.006, 0.076), (0.0, 0.082), (0.0, 0.095),
                                                          (0.014, 0.095), (0.026, 0.012))]
    p.add("body", c.loft(rings, "enamel", 0.003, 1, cap0=False, cap1=False))
    if lid:
        p.add("body", c.box(-hx - 0.004, hx + 0.004, y + 0.095, y + 0.108, z - hz - 0.004, z + hz + 0.004,
                            slot="plastic", bev=0.005))
        p.add("body", c.box(-0.21, 0.21, y + 0.108, y + 0.113, z - 0.12, z + 0.12, slot="plastic", bev=0.003))
        p.add("body", c.box(-0.07, 0.07, y + 0.030, y + 0.066, z + hz - 0.008, z + hz - 0.001, slot="paper", bev=0.001, seg=1))
    for i in range(balls):
        x = -0.19 + 0.127 * (i % 4)
        bz = z - 0.09 + 0.155 * (i // 4)
        r = 0.058 + 0.004 * math.sin(i * 2.3 + seed)
        p.add("body", kit.lathe([(0.0, r * 0.85), (r * 0.35, r), (r * 0.72, r * 0.80), (r * 0.98, r * 0.45),
                                 (r * 1.06, 0.0)], (x, y + 0.012, bz), "y", 12, slot="paper", bev=0))


def dough_tray_rack():
    p = c.Prop("dough_tray_rack", "dough_tray_rack")
    frame(p)
    tray(p, 0.200, -0.010, True)
    tray(p, 0.395, 0.020, True)
    tray(p, 0.590, -0.015, True)
    tray(p, 0.985, 0.005, True)
    tray(p, 1.180, 0.055, False, 8, 1)
    tray(p, 1.375, -0.020, True)
    tray(p, 1.570, 0.0, True)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 1.20, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"dough_tray_rack": dough_tray_rack}
