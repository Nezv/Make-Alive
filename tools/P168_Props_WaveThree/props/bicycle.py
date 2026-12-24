"""The parked bicycle (P373 batch 62): `bicycle`. 1.82 x 1.06 x 0.60 m.

A town bicycle seen side on, on its side stand: two spoked wheels with tyres, rims and hubs, a diamond frame,
fork, mudguards, chain wheel, chain and sprocket, cranks and pedals, saddle, raised handlebar with grips and
brake levers, a rear rack and a lamp. Runs along x, front wheel to the right."""
import math

import common as c
from common import kit

W, H, D = 1.82, 1.06, 0.60
R = 0.340
RW, FW = (-0.540, R), (0.540, R)              # axles
BB = (-0.070, 0.290)
SEAT = (-0.200, 0.750)
HEAD_T, HEAD_B = (0.330, 0.790), (0.375, 0.650)


def tube(p, a, b, r, slot="metal", z=0.0, n=10):
    p.add("body", c.tube([(a[0], a[1], z), (b[0], b[1], z)], r, n, closed=False, slot=slot))


def circle(cx, cy, r, z, n=36, a0=0.0, a1=math.tau):
    m = n if a1 - a0 >= math.tau else n + 1
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n), z) for i in range(m)]


def wheel(p, x, y):
    p.add("body", c.tube(circle(x, y, R - 0.022, 0.0, 40), 0.022, 8, slot="plastic"))
    p.add("body", c.tube(circle(x, y, R - 0.052, 0.0, 40), 0.011, 6, slot="metal"))
    p.add("body", kit.cyl(0.026, -0.045, 0.045, (x, y), "z", 14, slot="metal", bev=0.003))
    p.add("body", kit.cyl(0.008, -0.075, 0.075, (x, y), "z", 8, slot="metal", bev=0))
    for i in range(24):
        a = math.tau * i / 24
        z = 0.032 if i % 2 else -0.032
        b = a + (0.22 if i % 4 < 2 else -0.22)
        p.add("body", c.tube([(x + 0.022 * math.cos(a), y + 0.022 * math.sin(a), z),
                              (x + (R - 0.055) * math.cos(b), y + (R - 0.055) * math.sin(b), 0.0)],
                             0.0022, 4, closed=False, slot="metal"))


def guard(p, x, y, a0, a1):
    sec = []
    for i in range(17):
        a = a0 + (a1 - a0) * i / 16
        ca, sa = math.cos(a), math.sin(a)
        sec.append([(x + (R + d) * ca, y + (R + d) * sa, z) for d, z in ((0.008, -0.034), (0.022, -0.020),
                    (0.026, 0.0), (0.022, 0.020), (0.008, 0.034), (0.017, 0.0))])
    p.add("body", c.loft(sec, "enamel"))


def bicycle():
    p = c.Prop("bicycle", "bicycle")
    for x, y in (RW, FW):
        wheel(p, x, y)
    guard(p, *RW, math.radians(15), math.radians(190))
    guard(p, *FW, math.radians(20), math.radians(150))
    # frame
    tube(p, BB, SEAT, 0.018)
    tube(p, SEAT, HEAD_T, 0.017)
    tube(p, BB, HEAD_B, 0.022)
    tube(p, HEAD_B, HEAD_T, 0.026)
    p.add("body", kit.cyl(0.036, -0.045, 0.045, BB, "z", 16, slot="metal", bev=0.004))
    for s in (-1, 1):
        for a, b, r in ((BB, RW, 0.010), (SEAT, RW, 0.009)):
            p.add("body", c.tube([(a[0], a[1], s * 0.018), (b[0], b[1], s * 0.058)], r, 8, closed=False, slot="metal"))
        fork = [(HEAD_B[0], HEAD_B[1], s * 0.030), (0.470, 0.470, s * 0.055), (FW[0], FW[1], s * 0.055)]
        p.add("body", c.tube(fork, 0.012, 8, closed=False, slot="metal"))
        # mudguard stays
        for x, y, a in ((RW[0], RW[1], 2.75), (FW[0], FW[1], 1.05)):
            p.add("body", c.tube([(x, y, s * 0.065), (x + (R + 0.016) * math.cos(a), y + (R + 0.016) * math.sin(a),
                                  s * 0.030)], 0.0035, 5, closed=False, slot="metal"))
    tube(p, HEAD_B, (0.385, 0.635), 0.036)
    # saddle
    tube(p, SEAT, (-0.230, 0.855), 0.012)
    saddle = []
    for x, hw, y0, y1 in ((-0.350, 0.075, 0.862, 0.895), (-0.320, 0.088, 0.855, 0.910), (-0.230, 0.060, 0.858, 0.900),
                          (-0.160, 0.026, 0.866, 0.896), (-0.085, 0.018, 0.872, 0.893)):
        saddle.append([(x, y0, -hw * 0.7), (x, y0, hw * 0.7), (x, (y0 + y1) / 2, hw), (x, y1, hw * 0.6),
                       (x, y1, -hw * 0.6), (x, (y0 + y1) / 2, -hw)])
    p.add("body", c.loft(saddle, "fabric", bev=0.006, seg=2))
    for x in (-0.310, -0.270):
        p.add("body", c.tube([(x, 0.860, -0.035), (x + 0.02, 0.835, 0.0), (x, 0.860, 0.035)], 0.005, 6, closed=False,
                             slot="metal"))
    # stem, bar, grips, levers, bell
    tube(p, HEAD_T, (0.305, 0.950), 0.016)
    tube(p, (0.305, 0.950), (0.375, 0.975), 0.016)
    bar = [(0.250, 1.020, -0.270), (0.330, 1.025, -0.230), (0.380, 0.978, -0.090), (0.380, 0.975, 0.090),
           (0.330, 1.025, 0.230), (0.250, 1.020, 0.270)]
    p.add("body", c.tube(bar, 0.012, 8, closed=False, slot="metal"))
    for s in (-1, 1):
        p.add("body", c.tube([(0.238, 1.018, s * 0.276), (0.335, 1.025, s * 0.228)], 0.019, 10, closed=False,
                             slot="plastic"))
        p.add("body", c.tube([(0.360, 1.005, s * 0.190), (0.405, 1.000, s * 0.220), (0.350, 0.985, s * 0.280)],
                             0.006, 6, closed=False, slot="metal"))
        p.add("body", c.tube([(0.360, 1.005, s * 0.185), (0.450, 0.900, s * 0.100), (0.405, 0.720, s * 0.020)],
                             0.004, 5, closed=False, slot="plastic"))
    p.add("body", kit.lathe([(0.985, 0.028), (1.000, 0.030), (1.018, 0.018), (1.024, 0.001)], (0.360, 0.0, 0.140), "y",
                            16, slot="metal"))
    # lamp
    p.add("body", kit.lathe([(0.410, 0.014), (0.440, 0.042), (0.485, 0.046)], (0.0, 0.760, 0.0), "x", 18, slot="plastic"))
    p.add("body", kit.cyl(0.040, 0.485, 0.492, (0.760, 0.0), "x", 18, slot="enamel", bev=0.002))
    tube(p, (0.365, 0.720), (0.440, 0.755), 0.008)
    # drivetrain on the near side
    for (cx, cy), r in ((BB, 0.092), (RW, 0.040)):
        p.add("body", c.tube(circle(cx, cy, r, 0.052, 28), 0.006, 5, slot="metal"))
        n = 20 if r > 0.05 else 12
        for i in range(n):
            a = math.tau * i / n
            tooth = c.box(cx + r - 0.001, cx + r + 0.011, cy - 0.004, cy + 0.004, 0.049, 0.055, slot="metal", bev=0)
            p.add("body", tooth.rot("Z", a, (cx, cy, 0.0)))
    for i in range(5):
        a = math.tau * i / 5 + 0.3
        p.add("body", c.tube([(BB[0], BB[1], 0.052), (BB[0] + 0.088 * math.cos(a), BB[1] + 0.088 * math.sin(a), 0.052)],
                             0.007, 6, closed=False, slot="metal"))
    for y0, y1 in ((0.382, 0.382), (0.194, 0.298)):
        pts = [(RW[0], 0.380 if y0 > 0.3 else 0.299, 0.052), (BB[0], BB[1] + (0.096 if y0 > 0.3 else -0.096), 0.052)]
        p.add("body", c.tube(pts, 0.005, 5, closed=False, slot="plastic"))
    for s, a in ((1, -0.55), (-1, math.pi - 0.55)):
        end = (BB[0] + 0.170 * math.cos(a), BB[1] + 0.170 * math.sin(a))
        p.add("body", c.tube([(BB[0], BB[1], s * 0.070), (end[0], end[1], s * 0.080)], 0.013, 8, closed=False,
                             slot="metal"))
        z0, z1 = sorted((s * 0.085, s * 0.180))
        p.add("body", c.box(end[0] - 0.045, end[0] + 0.045, end[1] - 0.014, end[1] + 0.014, z0, z1, slot="plastic",
                            bev=0.005))
    p.add("body", kit.cyl(0.020, -0.082, 0.082, BB, "z", 12, slot="metal", bev=0.002))
    # rear rack
    for s in (-1, 1):
        p.add("body", c.tube([(-0.250, 0.700, s * 0.020), (-0.330, 0.722, s * 0.065), (-0.780, 0.722, s * 0.065)],
                             0.007, 6, closed=False, slot="metal"))
        p.add("body", c.tube([(RW[0], RW[1], s * 0.072), (-0.680, 0.722, s * 0.065)], 0.007, 6, closed=False,
                             slot="metal"))
    for x in (-0.780, -0.680, -0.570, -0.460):
        p.add("body", c.tube([(x, 0.722, -0.065), (x, 0.722, 0.065)], 0.006, 6, closed=False, slot="metal"))
    p.add("body", c.box(-0.905, -0.880, 0.360, 0.420, -0.022, 0.022, slot="enamel", bev=0.006))
    # side stand down to the floor on the near side
    p.add("body", c.tube([(-0.180, 0.300, 0.055), (-0.250, 0.016, 0.215)], 0.011, 8, closed=False, slot="metal"))
    p.add("body", c.box(-0.280, -0.220, 0.0, 0.016, 0.190, 0.245, slot="metal", bev=0.003))
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.45)
    p.anchors["interact"] = (0.0, 0.70, 0.10)
    p.col = [(-W / 2, W / 2, 0.0, H, -D / 2, D / 2)]
    return p


BUILDERS = {"bicycle": bicycle}
