"""The treadmill (batch 66), not lootable: `treadmill`. 0.86 x 1.41 x 1.94 m.

The console stands at the back (-z), the running deck runs out to the front: side rails, a belt with rollers and end
caps, a motor hood, two leaning uprights, a tilted console with a screen and keys, handrails, cup holders and the red
safety key on its cord."""
import math

import common as c
from common import kit
import gym66kit as g

W, H, D = 0.86, 1.41, 1.94


def deck(p):
    for s in (-1, 1):
        a, b = sorted((s * 0.285, s * 0.385))
        g.box(p, a, b, 0.060, 0.170, -0.600, 0.880, "plastic", 0.016, 2)
        # the textured foot strip on each rail
        for i in range(16):
            z = -0.400 + 0.075 * i
            g.box(p, a + 0.012, b - 0.012, 0.170, 0.175, z, z + 0.040, "metal", 0.002)
        g.box(p, a, b, 0.055, 0.150, 0.880, 0.945, "enamel", 0.020, 2)          # rear end caps
        for z in (-0.800, 0.840):
            g.box(p, s * 0.335 - 0.040, s * 0.335 + 0.040, 0.0, 0.062, z - 0.045, z + 0.045, "plastic", 0.012)
        g.cyl(p, "x", s * 0.385 - 0.012 if s > 0 else -0.385 - 0.008, s * 0.385 + 0.008 if s > 0 else -0.385 + 0.012,
              (0.090, 0.820), 0.038, "plastic")                                    # transport wheels
    g.box(p, -0.285, 0.285, 0.085, 0.140, -0.580, 0.870, "wood", 0.003)           # the deck board
    g.box(p, -0.268, 0.268, 0.140, 0.152, -0.560, 0.870, "fabric", 0.004)         # the belt
    g.cyl(p, "x", -0.270, 0.270, (0.112, 0.870), 0.040, "fabric", 20)
    g.box(p, -0.006, 0.006, 0.152, 0.1535, -0.500, 0.800, "plastic", 0.0005)
    g.box(p, -0.290, 0.290, 0.070, 0.135, 0.900, 0.930, "plastic", 0.008)


def hood(p):
    side = [(-0.950, 0.050), (-0.950, 0.230, 0.07), (-0.800, 0.300, 0.06), (-0.580, 0.250, 0.09), (-0.500, 0.150, 0.04),
            (-0.500, 0.050)]
    p.add("body", kit.prism(side, -0.385, 0.385, slot="plastic", bev=0.018, seg=2))
    g.box(p, -0.200, 0.200, 0.296, 0.304, -0.800, -0.720, "enamel", 0.003)
    for i in range(7):
        x = -0.180 + 0.060 * i
        g.box(p, x - 0.012, x + 0.012, 0.268, 0.292, -0.700, -0.640, "metal", 0.003)


def uprights(p):
    for s in (-1, 1):
        g.bar(p, [(s * 0.360, 0.090, -0.720), (s * 0.375, 0.500, -0.840), (s * 0.375, 1.150, -0.840)], 0.038,
              "metal", 0.15, 12)
        # handrails: from the console forward, turning down to the upright
        g.bar(p, [(s * 0.375, 1.090, -0.840), (s * 0.385, 1.090, -0.420), (s * 0.385, 1.000, -0.300),
                  (s * 0.378, 0.780, -0.620), (s * 0.375, 0.780, -0.840)], 0.022, "metal", 0.08, 10)
        g.bar(p, [(s * 0.385, 1.090, -0.660), (s * 0.385, 1.090, -0.440)], 0.028, "fabric", 0, 12)


def console(p):
    tilt = math.radians(-28)          # the face leans back
    pivot = (0.0, 1.200, -0.820)

    def on(x0, x1, y0, y1, z0, z1, slot, bev=0.004, seg=1):
        p.add("body", c.box(x0, x1, y0, y1, z0, z1, slot=slot, bev=bev, seg=seg).rot("X", tilt, pivot))

    on(-0.430, 0.430, 1.120, 1.420, -0.875, -0.800, "plastic", 0.030, 3)
    on(-0.190, 0.190, 1.215, 1.395, -0.800, -0.790, "metal", 0.004)
    on(-0.172, 0.172, 1.230, 1.380, -0.790, -0.787, "enamel", 0.001)
    on(-0.155, 0.155, 1.247, 1.363, -0.787, -0.785, "plastic", 0.001)
    for i in range(9):                  # the programme graph on the screen
        h = (0.020, 0.032, 0.050, 0.040, 0.068, 0.078, 0.055, 0.035, 0.022)[i]
        x = -0.120 + 0.030 * i
        on(x - 0.009, x + 0.009, 1.262, 1.262 + h, -0.785, -0.7840, "paper", 0)
    for s in (-1, 1):
        for i in range(3):
            for j in range(3):
                x = s * (0.230 + 0.042 * i)
                y = 1.240 + 0.050 * j
                on(x - 0.015, x + 0.015, y, y + 0.030, -0.800, -0.792, "paper" if j == 2 else "enamel", 0.004)
    on(-0.060, 0.060, 1.140, 1.195, -0.800, -0.786, "enamel", 0.012, 2)        # the big stop key
    on(-0.175, -0.090, 1.150, 1.185, -0.800, -0.792, "metal")
    on(0.090, 0.175, 1.150, 1.185, -0.800, -0.792, "metal")
    for s in (-1, 1):                   # cup holders
        x = s * 0.340
        p.add("body", kit.lathe([(1.085, 0.040), (1.150, 0.048), (1.150, 0.040), (1.092, 0.034)], (x, 0, -0.760), "y", 16,
                                slot="plastic", bev=0.002, closed=True))
    # the safety key and its curly cord
    pts = [(0.0, 1.150, -0.785)]
    for i in range(1, 40):
        t = i / 40
        pts.append((0.070 * t + 0.008 * math.cos(i * 1.7), 1.150 - 0.230 * math.sin(math.pi * t * 0.7),
                    -0.775 + 0.130 * t + 0.008 * math.sin(i * 1.7)))
    g.bar(p, pts, 0.0028, "enamel", 0, 5)
    end = pts[-1]
    g.box(p, end[0] - 0.018, end[0] + 0.018, end[1] - 0.040, end[1], end[2] - 0.008, end[2] + 0.008, "enamel", 0.005)
    g.bar(p, [(-0.375, 1.140, -0.840), (0.375, 1.140, -0.840)], 0.026, "metal", 0, 10)


def treadmill():
    p = c.Prop("treadmill", "treadmill")
    deck(p)
    hood(p)
    uprights(p)
    console(p)
    return g.finish(p, W, H, D, 1.20, -0.75,
                    col=[(-0.40, 0.40, 0.0, 0.18, -0.50, 0.97), (-0.40, 0.40, 0.0, 0.31, -0.97, -0.50),
                         (-W / 2, W / 2, 0.31, H, -0.97, -0.66), (-0.41, -0.35, 0.75, 1.12, -0.66, -0.28),
                         (0.35, 0.41, 0.75, 1.12, -0.66, -0.28)])


BUILDERS = {"treadmill": treadmill}
