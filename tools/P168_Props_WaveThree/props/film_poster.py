"""The lit film poster case (P373 batch 63), not lootable: `film_poster`. 0.80 x 1.17 x 0.06 m.

It hangs on a wall, flat backed, origin at its own bottom: a slim marquee frame with corner screws and a row of
little lamps along the head, and an invented poster made of shapes: a big moon, a jagged skyline, a lone figure
with a long shadow, stars, a title of blocks and credit lines. Nothing to read."""
import math
import random

import common as c
from common import kit

W, H, D = 0.80, 1.17, 0.06
HW, BACK, FRONT = W / 2, -D / 2, D / 2
Z = -0.008                      # the poster's face


def frame(p):
    p.add("body", c.box(-HW + 0.006, HW - 0.006, 0.006, H - 0.006, BACK, BACK + 0.012, slot="metal", bev=0.002, seg=1))
    p.add("body", c.frame_loft(-HW, HW, 0.0, H, [(0.0, BACK), (0.0, FRONT - 0.014), (0.008, FRONT - 0.006),
                                                 (0.040, FRONT - 0.006), (0.050, FRONT - 0.018), (0.050, BACK)],
                               slot="metal"))
    for x in (-HW + 0.024, HW - 0.024):
        for y in (0.024, H - 0.024):
            p.add("body", kit.cyl(0.009, FRONT - 0.007, FRONT - 0.001, (x, y), "z", 10, slot="plastic", bev=0.001))
    for i in range(9):
        x = -0.300 + 0.075 * i
        p.add("body", kit.lathe([(FRONT - 0.007, 0.014), (FRONT - 0.002, 0.012), (FRONT, 0.0)], (x, H - 0.024, 0),
                                "z", 10, slot="enamel", bev=0))


def art(p):
    def flat(pts, lift, slot):
        p.add("body", kit.section(pts, Z, Z + lift, slot=slot, bev=0))

    def rect(x0, x1, y0, y1, lift, slot):
        flat([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], lift, slot)

    p.add("body", c.box(-0.352, 0.352, 0.048, H - 0.048, BACK + 0.012, Z, slot="fabric", bev=0))
    flat([(0.200 * math.cos(a) + 0.030, 0.720 + 0.200 * math.sin(a))
          for a in [2 * math.pi * i / 36 for i in range(36)]], 0.0015, "paper")
    for x, y, r in ((-0.050, 0.770, 0.040), (0.080, 0.830, 0.025), (0.100, 0.690, 0.030)):
        flat([(x + r * math.cos(a), y + r * math.sin(a)) for a in [2 * math.pi * i / 12 for i in range(12)]], 0.0022,
             "enamel")
    rnd = random.Random(3)
    for _ in range(26):
        x, y, r = rnd.uniform(-0.33, 0.33), rnd.uniform(0.86, 1.09), rnd.uniform(0.003, 0.007)
        if (x - 0.03) ** 2 + (y - 0.72) ** 2 > 0.05:
            flat([(x, y - r * 1.8), (x + r, y), (x, y + r * 1.8), (x - r, y)], 0.0015, "paper")
    skyline = [(-0.352, 0.200), (0.352, 0.200), (0.352, 0.520), (0.290, 0.520), (0.290, 0.610), (0.230, 0.610),
               (0.230, 0.440), (0.160, 0.440), (0.160, 0.560), (0.135, 0.590), (0.110, 0.560), (0.110, 0.420),
               (0.010, 0.420), (0.010, 0.470), (-0.070, 0.470), (-0.070, 0.390), (-0.150, 0.390), (-0.150, 0.580),
               (-0.230, 0.580), (-0.230, 0.490), (-0.300, 0.530), (-0.352, 0.480)]
    flat(skyline, 0.0040, "plastic")
    for _ in range(16):
        x, y = rnd.choice((-0.21, -0.18, 0.25, 0.27, -0.33, 0.14)), rnd.uniform(0.33, 0.50)
        rect(x, x + 0.012, y, y + 0.018, 0.0046, "paper")
    flat([(-0.352, 0.200), (0.352, 0.200), (0.352, 0.330), (0.050, 0.350), (-0.352, 0.310)], 0.0052, "wood")
    flat([(0.010, 0.330), (0.050, 0.330), (0.210, 0.215), (0.120, 0.205)], 0.0060, "plastic")       # the shadow
    figure = [(-0.040, 0.320), (-0.012, 0.320), (0.010, 0.400), (0.030, 0.320), (0.060, 0.320), (0.048, 0.440),
              (0.062, 0.520), (0.090, 0.450), (0.108, 0.462), (0.070, 0.570), (0.036, 0.590), (-0.020, 0.588),
              (-0.052, 0.560), (-0.068, 0.440), (-0.044, 0.436), (-0.028, 0.510), (-0.020, 0.440)]
    flat(figure, 0.0068, "plastic")
    flat([(0.008 + 0.034 * math.cos(a), 0.625 + 0.038 * math.sin(a))
          for a in [2 * math.pi * i / 14 for i in range(14)]], 0.0068, "plastic")
    # the title band and the billing lines below
    rect(-0.352, 0.352, 0.048, 0.200, 0.0040, "enamel")
    x = -0.305
    for w in (0.075, 0.075, 0.035, 0.085, 0.020, 0.075, 0.075, 0.075):
        rect(x, x + w, 0.115, 0.185, 0.0058, "plastic")
        rect(x + w * 0.3, x + w * 0.7, 0.135, 0.163, 0.0064, "enamel")
        x += w + 0.011
    for k, half in enumerate((0.270, 0.220, 0.160)):
        a = -half
        while a < half - 0.02:
            w = rnd.uniform(0.025, 0.065)
            rect(a, min(a + w, half), 0.090 - 0.014 * k, 0.096 - 0.014 * k, 0.0048, "plastic")
            a += w + 0.008


def film_poster():
    p = c.Prop("film_poster", "film_poster")
    frame(p)
    art(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"film_poster": film_poster}
