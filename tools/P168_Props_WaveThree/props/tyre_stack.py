"""Worn car tyres piled flat (P373 batch 65), not lootable: `tyre_stack`. 0.69 x 1.02 x 0.69 m.

Five 16 inch tyres lying on one another, each shifted and turned a little, the top one still on its steel rim.
The tyre and the wheel made here are also what the tyre rack and the tyre changer hold."""
import math

import common as c
from common import kit

R, BEAD, TW = 0.320, 0.205, 0.205          # outer radius, bead (rim) radius, width


def tyre(centre, axis="y", n=24, turn=0.0, lugs=True):
    """One tyre about `centre`, its axle along `axis`: tread grooves, raised sidewall rings, shoulder blocks."""
    h = TW / 2
    prof = [(-0.070, BEAD), (-0.092, 0.222), (-0.100, 0.250), (-h, 0.258), (-h, 0.266), (-0.097, 0.272),
            (-0.092, 0.300), (-0.078, R - 0.004), (-0.050, R), (-0.044, R - 0.010), (-0.036, R - 0.010),
            (-0.030, R), (-0.006, R), (0.0, R - 0.010), (0.006, R), (0.030, R), (0.036, R - 0.010),
            (0.044, R - 0.010), (0.050, R), (0.078, R - 0.004), (0.092, 0.300), (0.097, 0.272), (h, 0.266),
            (h, 0.258), (0.100, 0.250), (0.092, 0.222), (0.070, BEAD)]
    got = [kit.lathe(prof, centre, axis, n, closed=True, phase=turn, slot="plastic", bev=0)]
    if lugs:
        x, y, z = centre
        for i in range(n):
            a = turn + 2 * math.pi * (i + 0.5) / n
            for s in (-1, 1):
                if axis == "y":
                    q = c.box(x + R - 0.012, x + R + 0.002, y + s * 0.052 - 0.020, y + s * 0.052 + 0.020,
                              z - 0.014, z + 0.014, slot="plastic", bev=0)
                    q.rot("Y", -a, centre)
                else:
                    q = c.box(x + s * 0.052 - 0.020, x + s * 0.052 + 0.020, y + R - 0.012, y + R + 0.002,
                              z - 0.014, z + 0.014, slot="plastic", bev=0)
                    q.rot("X", a, centre)
                got.append(q)
    return got


def wheel(centre, axis="y", n=28):
    """A pressed steel rim filling a tyre: flanges, a dished face with vent holes, hub and five nuts.
    The face looks along +axis (y or z)."""
    x, y, z = centre
    prof = [(-0.085, 0.214), (-0.075, BEAD - 0.012), (0.060, BEAD - 0.012), (0.075, 0.216), (0.084, 0.216),
            (0.084, 0.198), (0.050, 0.185), (0.030, 0.130), (0.055, 0.085), (0.062, 0.045), (0.062, 0.0)]
    got = [kit.lathe([(-0.085, 0.0)] + prof, centre, axis, n, slot="metal", bev=0)]

    def at(u, v, t):
        return (x + u, y + t, z + v) if axis == "y" else (x + u, y + v, z + t)

    for i in range(5):
        a = 2 * math.pi * i / 5 + 0.3
        u, v = 0.145 * math.cos(a), 0.145 * math.sin(a)
        got.append(kit.lathe([(0.026, 0.030), (0.042, 0.028), (0.043, 0.020)], at(u, v, 0), axis, 10,
                             slot="plastic", bev=0))
        u, v = 0.060 * math.cos(a + 0.6), 0.060 * math.sin(a + 0.6)
        got.append(kit.lathe([(0.056, 0.011), (0.074, 0.011), (0.076, 0.008)], at(u, v, 0), axis, 6,
                             slot="metal", bev=0))
    got.append(kit.lathe([(0.062, 0.034), (0.082, 0.030), (0.086, 0.015)], centre, axis, 14, slot="enamel", bev=0))
    return got


def tyre_stack():
    p = c.Prop("tyre_stack", "tyre_stack")
    offsets = [(0.000, 0.000, 0.0), (0.014, -0.010, 0.07), (-0.012, 0.008, 0.19), (0.008, 0.014, 0.11),
               (-0.016, -0.012, 0.02)]
    for i, (x, z, turn) in enumerate(offsets):
        p.add("body", *tyre((x, TW / 2 + i * (TW - 0.001), z), turn=turn, n=28, lugs=False))
    p.add("body", *wheel((offsets[-1][0], TW / 2 + 4 * (TW - 0.001), offsets[-1][1])))
    half, top = 0.345, TW * 5 - 0.003
    p.anchors["front"] = (0.0, 0.0, half + 0.55)
    p.anchors["interact"] = (0.0, 0.80, half)
    p.col = [(-half, half, 0.0, top, -half, half)]
    return p


BUILDERS = {"tyre_stack": tyre_stack}
