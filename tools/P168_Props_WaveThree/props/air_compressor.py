"""The workshop air compressor (P373 batch 65), not lootable: `air_compressor`. 1.16 x 0.90 x 0.52 m.

A lying pressure tank on two wheels and a foot, the finned twin-cylinder pump and the ribbed motor on top with their
pulleys under a wire belt guard, pressure switch, two gauges, regulator, drain cock and a coiled air hose; push
handle at the left."""
import math

import common as c
from common import kit

TY, TR = 0.350, 0.180          # the tank's axis and radius
DECK = TY + TR


def tank(p):
    prof = [(-0.480, 0.0), (-0.475, 0.070), (-0.455, 0.135), (-0.420, 0.170), (-0.390, TR), (-0.375, TR + 0.004),
            (-0.360, TR), (0.360, TR), (0.375, TR + 0.004), (0.390, TR), (0.420, 0.170), (0.455, 0.135),
            (0.475, 0.070), (0.480, 0.0)]
    p.add("body", kit.lathe(prof, (0, TY, 0), "x", 28, slot="enamel", bev=0))
    p.add("body", c.box(-0.140, 0.140, TY - 0.050, TY + 0.040, TR - 0.006, TR + 0.002, slot="paper", bev=0))
    p.add("body", c.box(-0.110, 0.110, TY + 0.000, TY + 0.022, TR, TR + 0.004, slot="plastic", bev=0))
    p.add("body", c.box(-0.110, 0.040, TY - 0.030, TY - 0.014, TR, TR + 0.004, slot="plastic", bev=0))
    # wheels on the left, a foot with a rubber pad on the right
    for s in (-1, 1):
        z0, z1 = sorted((s * 0.190, s * 0.250))
        p.add("body", kit.lathe([(z0, 0.085), (z0 + 0.012, 0.100), (z1 - 0.012, 0.100), (z1, 0.085)],
                                (-0.320, 0.100, 0), "z", 20, slot="plastic", bev=0))
        p.add("body", kit.cyl(0.045, z0 - 0.002, z1 + 0.004, (-0.320, 0.100), "z", 14, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.015, -0.200, 0.200, (-0.320, 0.100), "z", 8, slot="metal", bev=0))
    p.add("body", c.box(-0.345, -0.295, 0.090, TY - 0.150, -0.090, 0.090, slot="metal", bev=0.006))
    p.add("body", c.box(0.290, 0.350, 0.035, TY - 0.140, -0.100, 0.100, slot="metal", bev=0.006))
    p.add("body", c.box(0.270, 0.370, 0.0, 0.035, -0.130, 0.130, slot="plastic", bev=0.008))
    p.add("body", kit.cyl(0.012, 0.130, 0.175, (0.150, 0.0), "y", 8, slot="metal", bev=0.001))
    p.add("body", c.box(0.125, 0.175, 0.120, 0.132, -0.006, 0.006, slot="wood", bev=0.001, seg=1))


def motor_pump(p):
    p.add("body", c.box(-0.360, 0.340, DECK - 0.010, DECK + 0.015, -0.120, 0.120, slot="metal", bev=0.004))
    y = DECK + 0.015
    # motor, ribbed, lying along z
    p.add("body", kit.cyl(0.090, -0.150, 0.085, (-0.200, y + 0.105), "z", 24, slot="metal", bev=0.012))
    for i in range(7):
        p.add("body", kit.cyl(0.099, -0.130 + 0.030 * i, -0.118 + 0.030 * i, (-0.200, y + 0.105), "z", 24,
                              slot="metal", bev=0.002))
    p.add("body", c.box(-0.250, -0.150, y, y + 0.030, -0.110, 0.060, slot="metal", bev=0.004))
    p.add("body", c.box(-0.240, -0.160, y + 0.195, y + 0.240, -0.090, 0.000, slot="plastic", bev=0.010))
    # crankcase and two finned cylinders in a V
    p.add("body", c.box(0.070, 0.270, y, y + 0.130, -0.110, 0.070, slot="metal", bev=0.030))
    for s in (-1, 1):
        at = (0.170, y + 0.110, -0.020)
        parts = [kit.cyl(0.042, y + 0.110, y + 0.260, (0.170, -0.020), "y", 16, slot="metal", bev=0.002)]
        for i in range(6):
            fy = y + 0.140 + 0.020 * i
            parts.append(c.box(0.112, 0.228, fy, fy + 0.007, -0.082, 0.042, slot="metal", bev=0.002, seg=1))
        parts.append(c.box(0.118, 0.222, y + 0.262, y + 0.295, -0.075, 0.035, slot="plastic", bev=0.010))
        for q in parts:
            q.rot("Z", s * 0.50, at)
        p.add("body", *parts)
    # pulleys, belt and the wire guard in front
    for x, r in ((-0.200, 0.055), (0.170, 0.125)):
        cy = y + (0.105 if x < 0 else 0.130)
        p.add("body", kit.lathe([(0.100, r), (0.135, r), (0.135, r - 0.020), (0.100, r - 0.020)], (x, cy, 0), "z", 24,
                                closed=True, slot="metal", bev=0))
        p.add("body", kit.cyl(0.020, 0.060, 0.140, (x, cy), "z", 10, slot="metal", bev=0.002))
        for k in range(3):
            q = c.box(x - r + 0.01, x + r - 0.01, cy - 0.010, cy + 0.010, 0.108, 0.124, slot="metal", bev=0)
            p.add("body", q.rot("Z", math.pi * k / 3, (x, cy, 0.116)))
    for a, b in (((-0.200, y + 0.160), (0.170, y + 0.255)), ((-0.200, y + 0.050), (0.170, y + 0.005))):
        p.add("body", c.tube([(a[0], a[1], 0.117), (b[0], b[1], 0.117)], 0.008, 6, closed=False, slot="plastic"))
    outline = [(x, y + h) for x, h in ((-0.290, 0.060), (-0.230, 0.015), (0.170, -0.010), (0.300, 0.050),
                                       (0.320, 0.150), (0.270, 0.250), (0.170, 0.285), (-0.220, 0.190),
                                       (-0.290, 0.130))]
    p.add("body", c.tube([(x, h, 0.158) for x, h in outline], 0.008, 6, slot="wood"))
    for x in (-0.180, -0.100, -0.020, 0.060, 0.140, 0.220):
        top = y + 0.190 + (x + 0.220) * 0.24
        p.add("body", c.tube([(x, y + 0.008, 0.158), (x, min(top, y + 0.280), 0.158)], 0.004, 4, closed=False,
                             slot="wood"))


def fittings(p):
    y = DECK + 0.015
    # pressure switch, gauges and regulator on a manifold at the right
    p.add("body", kit.cyl(0.020, y - 0.020, y + 0.090, (0.380, 0.040), "y", 10, slot="metal", bev=0.002))
    p.add("body", c.box(0.345, 0.425, y + 0.085, y + 0.180, -0.005, 0.085, slot="plastic", bev=0.016))
    p.add("body", kit.cyl(0.012, y + 0.180, y + 0.205, (0.385, 0.040), "y", 8, slot="wood", bev=0.002))
    p.add("body", c.box(0.350, 0.470, y + 0.030, y + 0.070, 0.020, 0.075, slot="metal", bev=0.006))
    for x, r in ((0.385, 0.034), (0.465, 0.028)):
        p.add("body", kit.cyl(r, 0.085, 0.112, (x, y + 0.045), "z", 18, slot="metal", bev=0.003))
        p.add("body", kit.cyl(r * 0.80, 0.111, 0.114, (x, y + 0.045), "z", 18, slot="paper", bev=0))
        needle = c.box(x - 0.002, x + 0.002, y + 0.045, y + 0.045 + r * 0.7, 0.114, 0.116, slot="plastic", bev=0)
        p.add("body", needle.rot("Z", 0.8, (x, y + 0.045, 0.115)))
        p.add("body", kit.cyl(0.010, 0.070, 0.086, (x, y + 0.045), "z", 8, slot="metal", bev=0))
    p.add("body", kit.cyl(0.026, y + 0.068, y + 0.105, (0.445, 0.048), "y", 10, slot="plastic", bev=0.006))
    # delivery pipe from the pump to the tank
    p.add("body", c.tube([(0.260, y + 0.250, -0.050), (0.340, y + 0.210, -0.090), (0.360, y + 0.050, -0.095),
                          (0.350, DECK - 0.040, -0.080)], 0.011, 8, closed=False, slot="metal"))
    # push handle
    p.add("body", c.tube([(-0.420, TY + 0.110, -0.110), (-0.550, DECK + 0.120, -0.110), (-0.550, DECK + 0.120, 0.110),
                          (-0.420, TY + 0.110, 0.110)], 0.018, 10, closed=False, slot="metal"))
    p.add("body", c.tube([(-0.550, DECK + 0.120, -0.070), (-0.550, DECK + 0.120, 0.070)], 0.025, 12, closed=False,
                         slot="plastic"))
    # the coiled hose hanging in front of the right end
    coil = []
    for i in range(97):
        t = i / 96
        a = 2 * math.pi * 3 * t + math.pi / 2
        r = 0.110 - 0.012 * t
        coil.append((0.420 + r * math.cos(a) + 0.030 * t, 0.320 + r * math.sin(a), 0.190 + 0.062 * t))
    p.add("body", c.tube([(0.470, y + 0.045, 0.060), (0.490, y + 0.010, 0.150)] + coil, 0.0065, 6, closed=False,
                         slot="plastic"))
    p.add("body", c.box(0.405, 0.435, 0.420, 0.440, 0.120, 0.250, slot="metal", bev=0.004))


def air_compressor():
    p = c.Prop("air_compressor", "air_compressor")
    tank(p)
    motor_pump(p)
    fittings(p)
    p.anchors["front"] = (0.0, 0.0, 0.270 + 0.55)
    p.anchors["interact"] = (0.0, 0.60, 0.270)
    p.col = [(-0.580, 0.580, 0.0, 0.900, -0.262, 0.262)]
    return p


BUILDERS = {"air_compressor": air_compressor}
