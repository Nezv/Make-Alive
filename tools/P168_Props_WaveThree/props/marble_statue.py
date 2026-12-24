"""The marble statue (P373 batch 62): `marble_statue`. 0.86 x 2.37 x 0.72 m.

A robed, hooded figure on a moulded pedestal: a long gown in deep folds, a mantle over the shoulders and head,
a face with brow, nose and chin, two arms in wide sleeves with the hands pressed together, the toes showing
under the hem and a blank name tablet on the pedestal."""
import math

import common as c
from common import kit

W, H, D = 0.86, 2.37, 0.72
PED = 0.800


def ring(y, a, b, zc=0.0, fold=0.0, waves=14, seed=0.0, n=56, front_only=False):
    out = []
    for i in range(n):
        t = math.tau * i / n
        k = 1 + fold * (math.sin(t * waves + seed) + 0.4 * math.sin(t * (waves * 2 + 1) - seed * 2))
        out.append((a * k * math.sin(t), y, zc + b * k * math.cos(t)))
    return out


def ellipsoid(cx, cy, cz, rx, ry, rz, n=20, m=12):
    rows = []
    for j in range(m + 1):
        v = -math.pi / 2 * 0.98 + math.pi * 0.98 * j / m
        rows.append([(cx + rx * math.cos(v) * math.cos(math.tau * i / n), cy + ry * math.sin(v),
                      cz - rz * math.cos(v) * math.sin(math.tau * i / n)) for i in range(n)])
    return c.loft(rows, "enamel")


def pedestal(p):
    for x, y0, y1, z, bev in ((0.430, 0.0, 0.090, 0.360, 0.012), (0.385, 0.090, 0.160, 0.320, 0.028),
                              (0.310, 0.160, 0.660, 0.255, 0.010), (0.355, 0.660, 0.720, 0.295, 0.028),
                              (0.390, 0.720, PED, 0.325, 0.012)):
        p.add("body", c.box(-x, x, y0, y1, -z, z, slot="enamel", bev=bev, seg=3))
    p.add("body", c.frame_loft(-0.230, 0.230, 0.230, 0.590,
                               [(0.0, 0.253), (0.0, 0.268), (0.012, 0.272), (0.026, 0.253)], slot="enamel"))
    p.add("body", c.box(-0.150, 0.150, 0.350, 0.470, 0.253, 0.262, slot="metal", bev=0.003))


def figure(p):
    y = PED
    p.add("body", c.loft([ring(y, 0.265, 0.215, 0.0, 0.070), ring(y + 0.120, 0.235, 0.190, 0.0, 0.070),
                          ring(y + 0.450, 0.185, 0.150, 0.0, 0.060), ring(y + 0.700, 0.165, 0.130, 0.0, 0.040),
                          ring(y + 0.830, 0.150, 0.120, 0.0, 0.020), ring(y + 0.870, 0.165, 0.125),
                          ring(y + 1.080, 0.205, 0.135), ring(y + 1.200, 0.200, 0.110), ring(y + 1.260, 0.080, 0.070),
                          ring(y + 1.330, 0.055, 0.055)], "enamel"))
    p.add("body", c.tube([(0.168 * math.sin(math.tau * i / 28), y + 0.850, 0.131 * math.cos(math.tau * i / 28))
                          for i in range(28)], 0.016, 7, slot="enamel"))
    # toes under the hem
    for x in (-0.075, 0.075):
        p.add("body", ellipsoid(x, y + 0.028, 0.208, 0.045, 0.030, 0.085, 12, 8))
    # head and face
    hy = y + 1.420
    p.add("body", ellipsoid(0.0, hy, 0.022, 0.082, 0.112, 0.090))
    nose = [[(-0.014, hy - 0.030, 0.105), (0.014, hy - 0.030, 0.105), (0.0, hy - 0.022, 0.130)],
            [(-0.006, hy + 0.030, 0.102), (0.006, hy + 0.030, 0.102), (0.0, hy + 0.030, 0.112)]]
    p.add("body", c.loft(nose, "enamel"))
    for x in (-0.032, 0.032):
        p.add("body", c.tube([(x - 0.022, hy + 0.030, 0.100), (x, hy + 0.040, 0.110), (x + 0.022, hy + 0.030, 0.100)],
                             0.007, 6, closed=False, slot="enamel"))
        p.add("body", ellipsoid(x, hy + 0.012, 0.099, 0.015, 0.008, 0.010, 10, 6))
    p.add("body", c.tube([(-0.022, hy - 0.052, 0.100), (0.0, hy - 0.048, 0.108), (0.022, hy - 0.052, 0.100)],
                         0.006, 6, closed=False, slot="enamel"))
    # the mantle: a hood open at the face, falling down the back to the calves
    rows = []
    for yy, a, b, zc, gap in ((y + 0.300, 0.250, 0.150, -0.080, 1.90), (y + 0.750, 0.225, 0.140, -0.045, 1.80),
                              (y + 1.080, 0.262, 0.165, -0.010, 1.00), (y + 1.200, 0.250, 0.150, -0.012, 0.85),
                              (y + 1.290, 0.125, 0.118, -0.004, 0.75), (hy - 0.050, 0.118, 0.130, -0.002, 0.80),
                              (hy + 0.050, 0.122, 0.140, 0.000, 0.78), (hy + 0.125, 0.085, 0.115, 0.000, 0.62),
                              (hy + 0.150, 0.020, 0.045, -0.005, 0.30)):
        outer, inner = [], []
        for i in range(37):
            t = gap + (math.tau - 2 * gap) * i / 36
            k = 1 + 0.050 * math.sin(t * 11)
            outer.append((a * k * math.sin(t), yy, zc + b * k * math.cos(t)))
            inner.append(((a - 0.016) * k * math.sin(t), yy, zc + (b - 0.016) * k * math.cos(t)))
        rows.append(outer + inner[::-1])
    p.add("body", c.loft(rows, "enamel"))
    # arms: upper sleeve, a widening forearm sleeve to the wrists, hands together
    for s in (-1, 1):
        def cuff(pt, r, axis):
            ax = c.Vector(axis).normalized()
            u = ax.orthogonal().normalized()
            v = ax.cross(u)
            return [c.Vector(pt) + (u * math.cos(math.tau * i / 14) + v * math.sin(math.tau * i / 14)) * r
                    for i in range(14)]

        sh, el, wr = (s * 0.190, y + 1.140, 0.010), (s * 0.245, y + 0.880, 0.040), (s * 0.040, y + 0.985, 0.190)
        d1 = c.Vector(el) - c.Vector(sh)
        d2 = c.Vector(wr) - c.Vector(el)
        p.add("body", c.loft([cuff(sh, 0.062, d1), cuff(el, 0.068, d1)], "enamel"))
        p.add("body", ellipsoid(el[0], el[1], el[2], 0.066, 0.066, 0.066, 12, 8))
        p.add("body", c.loft([cuff(el, 0.062, d2), cuff(wr, 0.052, d2)], "enamel"))
        hand = [cuff((s * 0.022, y + 0.975, 0.190), 0.026, (0, 1, 0.3)),
                cuff((s * 0.014, y + 1.055, 0.205), 0.022, (0, 1, 0.3)),
                cuff((s * 0.006, y + 1.130, 0.205), 0.009, (0, 1, 0.1))]
        p.add("body", c.loft(hand, "enamel"))
        for k in range(3):
            p.add("body", c.box(s * 0.004 - 0.001, s * 0.004 + 0.001, y + 1.050, y + 1.115, 0.213 + 0.005 * k,
                                0.2145 + 0.005 * k, slot="enamel", bev=0))


def marble_statue():
    p = c.Prop("marble_statue", "marble_statue")
    pedestal(p)
    figure(p)
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.5)
    p.anchors["interact"] = (0.0, 0.41, 0.262)
    p.col = [(-W / 2, W / 2, 0.0, PED, -D / 2, D / 2), (-0.300, 0.300, PED, H, -0.250, 0.250)]
    return p


BUILDERS = {"marble_statue": marble_statue}
