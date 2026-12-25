"""The shop mannequin (S107 batch 68): `mannequin`. 0.56 x 1.84 x 0.50 m.

A plain shop dummy: a smooth glossy figure without face or clothes on a round steel base with its calf rod: egg head,
neck, one-piece torso, bare arms with mitten hands and thumbs, legs and moulded feet."""
import math

import common as c
from common import kit

N = 18


def body(rings, slot, caps=True):
    """Elliptic rings (y, cx, cz, rx, rz) skinned upwards."""
    R = [[(cx + rx * math.cos(-2 * math.pi * i / N), y, cz + rz * math.sin(-2 * math.pi * i / N)) for i in range(N)]
         for y, cx, cz, rx, rz in rings]
    return c.loft(R, slot, cap0=caps, cap1=caps)


def mannequin():
    p = c.Prop("mannequin", "mannequin")
    add = lambda *q: p.add("body", *q)
    add(kit.lathe([(0.0, 0.232), (0.010, 0.240), (0.022, 0.232), (0.030, 0.06)], (0, 0, 0), "y", 40, slot="metal",
                  bev=0))
    add(kit.cyl(0.012, 0.028, 0.42, (0.105, -0.095), "y", 10, slot="metal", bev=0))
    add(c.box(0.085, 0.125, 0.39, 0.42, -0.095, -0.020, "metal", 0.004))
    for s in (-1, 1):
        x = s * 0.105
        # foot and leg, one smooth shell from the toe to the hip
        add(body([(0.028, x * 1.04, 0.035, 0.050, 0.120), (0.055, x * 1.04, 0.030, 0.052, 0.115),
                  (0.080, x, 0.000, 0.038, 0.070), (0.14, x, -0.015, 0.033, 0.036)], "enamel"))
        add(body([(0.12, x, -0.014, 0.034, 0.038), (0.30, x, -0.020, 0.050, 0.056), (0.50, x * 0.96, -0.012, 0.047, 0.052),
                  (0.60, x * 0.94, -0.010, 0.060, 0.066), (0.76, x * 0.90, -0.008, 0.078, 0.086),
                  (0.88, x * 0.82, -0.006, 0.088, 0.098), (0.96, x * 0.70, -0.008, 0.086, 0.100)], "enamel"))
    # hips, waist, chest and shoulders in one
    add(body([(0.84, 0, -0.008, 0.11, 0.090), (0.90, 0, -0.010, 0.166, 0.112), (0.98, 0, -0.008, 0.158, 0.106),
              (1.06, 0, -0.004, 0.130, 0.088), (1.14, 0, 0.000, 0.126, 0.086), (1.25, 0, 0.006, 0.150, 0.108),
              (1.33, 0, 0.010, 0.166, 0.118), (1.41, 0, 0.000, 0.186, 0.102), (1.47, 0, -0.008, 0.176, 0.080),
              (1.50, 0, -0.010, 0.110, 0.064), (1.525, 0, -0.010, 0.052, 0.050)], "enamel"))
    # neck and the smooth egg of a head
    add(body([(1.50, 0, -0.012, 0.048, 0.048), (1.56, 0, -0.010, 0.040, 0.042), (1.62, 0, -0.002, 0.044, 0.048)],
             "enamel"))
    add(body([(1.575, 0, 0.022, 0.030, 0.038), (1.60, 0, 0.016, 0.054, 0.064), (1.65, 0, 0.004, 0.072, 0.086),
              (1.72, 0, -0.002, 0.082, 0.096), (1.78, 0, -0.008, 0.076, 0.090), (1.82, 0, -0.010, 0.054, 0.064),
              (1.84, 0, -0.010, 0.018, 0.022)], "enamel"))
    # arms a little out from the body, mitten hands with thumbs
    for s in (-1, 1):
        add(body([(0.855, s * 0.250, 0.026, 0.022, 0.027), (0.96, s * 0.245, 0.012, 0.030, 0.033),
                  (1.08, s * 0.236, -0.008, 0.033, 0.036), (1.15, s * 0.231, -0.012, 0.031, 0.034),
                  (1.30, s * 0.214, -0.006, 0.039, 0.042), (1.42, s * 0.188, -0.008, 0.050, 0.055),
                  (1.465, s * 0.166, -0.010, 0.042, 0.048), (1.492, s * 0.140, -0.010, 0.022, 0.030)], "enamel"))
        add(body([(0.70, s * 0.252, 0.040, 0.008, 0.014), (0.73, s * 0.253, 0.040, 0.014, 0.030),
                  (0.79, s * 0.253, 0.034, 0.018, 0.040), (0.86, s * 0.250, 0.026, 0.020, 0.025)], "enamel"))
        add(body([(0.755, s * 0.240, 0.084, 0.007, 0.008), (0.79, s * 0.244, 0.072, 0.010, 0.012),
                  (0.83, s * 0.248, 0.045, 0.012, 0.015)], "enamel"))
    p.anchors["front"] = (0.0, 0.0, 0.25 + 0.6)
    p.anchors["interact"] = (0.0, 1.20, 0.13)
    p.col = [(-0.28, 0.28, 0.0, 1.84, -0.25, 0.25)]
    return p


BUILDERS = {"mannequin": mannequin}
