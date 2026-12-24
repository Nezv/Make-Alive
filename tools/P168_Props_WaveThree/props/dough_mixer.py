"""The pizza kitchen's spiral dough mixer (P373 batch 64): `dough_mixer`. 0.66 x 1.32 x 0.98 m.

A heavy white machine on casters: the column at the back, the head reaching over a steel bowl with dough in it, the
spiral hook and breaker bar hanging in, a wire guard over the bowl, and a control panel on the right side."""
import math

import common as c
from common import kit

W, H, D = 0.66, 1.32, 0.98
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BZ = 0.165                      # the bowl's middle
BR = 0.300                      # its rim's radius


def circle(r, y, x=0.0, z=BZ, n=36):
    return [(x + r * math.cos(2 * math.pi * i / n), y, z + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def body(p):
    for sx in (-1, 1):
        for z in (-0.40, 0.38):
            x = sx * 0.235
            p.add("body", kit.cyl(0.052, x - 0.022, x + 0.022, (0.052, z), "x", 16, slot="plastic", bev=0.006))
            p.add("body", c.box(x - 0.032, x + 0.032, 0.060, 0.135, z - 0.032, z + 0.032, slot="metal", bev=0.008))
    p.add("body", kit.plan([(-0.29, -0.48, 0.07), (0.29, -0.48, 0.07), (0.29, 0.44, 0.16), (-0.29, 0.44, 0.16)],
                           0.125, 0.420, slot="enamel", bev=0.022, seg=3))
    # the column and the head over the bowl
    p.add("body", kit.prism([(-0.470, 0.40), (-0.165, 0.40), (-0.175, 0.80), (-0.155, 0.99), (0.215, 1.02, 0.03),
                             (0.245, 1.12, 0.08), (0.180, 1.27, 0.10), (-0.400, H - 0.005, 0.14), (-0.475, 1.12, 0.08)],
                            -0.190, 0.190, slot="enamel", bev=0.035, seg=3))
    for s in (-1, 1):
        for i in range(5):
            y = 0.55 + 0.045 * i
            x0, x1 = sorted((s * 0.188, s * 0.194))
            p.add("body", c.box(x0, x1, y, y + 0.016, -0.42, -0.26, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.12, 0.12, 0.20, 0.31, 0.436, 0.443, slot="metal", bev=0.003, seg=1))


def bowl(p):
    p.add("body", kit.cyl(0.215, 0.420, 0.455, (0.0, BZ), "y", 32, slot="metal", bev=0.006))
    prof = [(0.455, 0.150), (0.475, 0.235), (0.540, 0.280), (0.780, BR - 0.006), (0.795, BR + 0.008), (0.806, BR - 0.004),
            (0.790, BR - 0.016), (0.550, 0.262), (0.490, 0.215), (0.478, 0.05)]
    p.add("body", kit.lathe(prof, (0.0, 0, BZ), "y", 40, slot="metal", bev=0))
    # the dough, a lumpy mound
    size = (0.40, 0.16, 0.38)
    p.add("body", c.soft_box(size, 0.075, lambda q: q + c.Vector((
        0.0, 0.565 + 0.020 * math.sin(q.x * 23) * math.cos(q.z * 19), BZ)), flat=(8, 2, 8), round_=3, slot="paper"))
    # spiral hook on its shaft, the breaker bar
    hx, hz = 0.085, BZ + 0.030
    p.add("body", kit.cyl(0.065, 0.945, 1.025, (hx, hz), "y", 20, slot="metal", bev=0.006))
    pts = [(hx, 0.955, hz), (hx, 0.865, hz)]
    for i in range(1, 29):
        a = i / 28 * 3.2 * math.pi
        r = 0.020 + 0.070 * i / 28
        pts.append((hx + r * math.cos(a) - 0.020, 0.865 - 0.300 * i / 28, hz + r * math.sin(a)))
    p.add("body", c.tube(pts, 0.018, 8, closed=False, slot="metal"))
    p.add("body", c.tube([(-0.075, 0.99, BZ - 0.04), (-0.090, 0.82, BZ - 0.02), (-0.075, 0.55, BZ)], 0.016, 8,
                         closed=False, slot="metal"))
    # the wire guard: two hoops and rods across the front half
    p.add("body", c.tube(circle(BR + 0.012, 0.850), 0.008, 6, slot="metal"))
    for a in range(0, 360, 45):
        x, z = (BR + 0.012) * math.cos(math.radians(a)), BZ + (BR + 0.012) * math.sin(math.radians(a))
        p.add("body", kit.cyl(0.006, 0.850, 0.930, (x, z), "y", 6, slot="metal", bev=0))
    p.add("body", c.tube(circle(BR + 0.012, 0.930), 0.010, 6, slot="metal"))
    for x in (-0.225, -0.150, 0.225):
        half = math.sqrt((BR + 0.012) ** 2 - x * x)
        p.add("body", kit.cyl(0.006, BZ - 0.02, BZ + half, (x, 0.930), "z", 6, slot="metal", bev=0))
    for z in (BZ + 0.17, BZ + 0.24):
        half = math.sqrt((BR + 0.012) ** 2 - (z - BZ) ** 2)
        p.add("body", kit.cyl(0.006, -half, half, (0.930, z), "x", 6, slot="metal", bev=0))


def controls(p):
    x = 0.190
    p.add("body", c.box(x, x + 0.022, 0.93, 1.19, -0.30, -0.08, slot="metal", bev=0.004))
    p.add("body", c.box(x + 0.022, x + 0.026, 1.115, 1.170, -0.265, -0.115, slot="plastic", bev=0.001, seg=1))
    for y, z, r, slot in ((1.05, -0.235, 0.026, "plastic"), (1.05, -0.145, 0.026, "plastic"),
                          (0.975, -0.235, 0.020, "enamel"), (0.975, -0.145, 0.032, "fabric")):
        p.add("body", kit.cyl(r * 1.25, x + 0.022, x + 0.030, (y, z), "x", 16, slot="metal", bev=0.002))
        p.add("body", kit.cyl(r, x + 0.030, x + 0.052, (y, z), "x", 16, slot=slot, bev=0.005))


def dough_mixer():
    p = c.Prop("dough_mixer", "dough_mixer")
    body(p)
    bowl(p)
    controls(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.85, FRONT - 0.02)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"dough_mixer": dough_mixer}
