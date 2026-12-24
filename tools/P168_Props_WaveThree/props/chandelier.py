"""The chandelier (P373 batch 62): `chandelier`. 1.10 x 1.20 x 1.10 m.

A brass hall chandelier with two tiers of S-curved arms (eight below, four above), candle lamps in drip pans,
strings of crystal drops between the arms and under the bowl, a turned centre column, a chain and a ceiling rose.
It hangs: the origin is its lowest point, the top of the rose goes on the ceiling (hang the origin 1.20 m under
it)."""
import math

import common as c
from common import kit

W, H, D = 1.10, 1.20, 1.10


def turned(prof, slot="metal", n=20, at=(0.0, 0.0, 0.0)):
    return kit.lathe(prof, at, "y", n, slot=slot, bev=0)


def drop(p, x, y, z, s=1.0):
    """A cut crystal pendant hanging from (x, y, z)."""
    prof = [(y - 0.060 * s, 0.001), (y - 0.042 * s, 0.015 * s), (y - 0.016 * s, 0.006 * s), (y - 0.008 * s, 0.001)]
    p.add("body", turned(prof, "enamel", 6, (x, 0.0, z)))
    p.add("body", turned([(y - 0.010 * s, 0.002), (y - 0.005 * s, 0.005 * s), (y, 0.002)], "enamel", 6, (x, 0.0, z)))


def arm(p, a, r, y, rise):
    ca, sa = math.cos(a), math.sin(a)
    path = [(0.055, y), (0.140, y - 0.075), (0.250, y - 0.095), (0.360, y - 0.060), (0.430, y + 0.010),
            (r * 1.0, y + rise)]
    k = r / 0.470
    pts = [(d * k * ca, h, d * k * sa) for d, h in path]
    pts[-1] = (r * ca, y + rise, r * sa)
    p.add("body", c.tube(pts, 0.011, 7, closed=False, slot="metal"))
    curl = [(0.150 + 0.045 * math.cos(t) * (1 - t / 11), y - 0.030 + 0.045 * math.sin(t) * (1 - t / 11))
            for t in [i * 0.55 for i in range(14)]]
    p.add("body", c.tube([(d * k * ca, h, d * k * sa) for d, h in curl], 0.006, 5, closed=False, slot="metal"))
    at = (r * ca, 0.0, r * sa)
    top = y + rise
    p.add("body", turned([(top - 0.010, 0.012), (top + 0.004, 0.050), (top + 0.016, 0.056), (top + 0.010, 0.020)],
                         n=14, at=at))
    p.add("body", kit.cyl(0.015, top + 0.008, top + 0.105, (at[0], at[2]), "y", 8, slot="enamel", bev=0))
    flame = [(top + 0.105, 0.007), (top + 0.125, 0.016), (top + 0.145, 0.011), (top + 0.170, 0.001)]
    p.add("body", turned(flame, "paper", 8, at))
    drop(p, at[0] * 1.09, top + 0.002, at[2] * 1.09)


def swag(p, a0, a1, r, y, sag, beads=9):
    pts = []
    for i in range(beads):
        t = i / (beads - 1)
        a = a0 + (a1 - a0) * t
        q = (r * math.cos(a), y - sag * 4 * t * (1 - t), r * math.sin(a))
        pts.append(q)
        if 0 < i < beads - 1:
            p.add("body", turned([(q[1] - 0.012, 0.001), (q[1], 0.011), (q[1] + 0.012, 0.001)], "enamel", 6,
                                 (q[0], 0.0, q[2])))
    p.add("body", c.tube(pts, 0.0025, 4, closed=False, slot="metal"))
    mid = pts[beads // 2]
    drop(p, mid[0], mid[1] - 0.008, mid[2], 0.9)


def chandelier():
    p = c.Prop("chandelier", "chandelier")
    # the column: finial, bowl, baluster, upper hub
    p.add("body", turned([(0.075, 0.008), (0.095, 0.036), (0.120, 0.012), (0.150, 0.030), (0.185, 0.120),
                          (0.245, 0.170), (0.260, 0.165), (0.270, 0.060), (0.310, 0.035), (0.360, 0.080),
                          (0.410, 0.075), (0.440, 0.030), (0.560, 0.022), (0.600, 0.065), (0.635, 0.060),
                          (0.660, 0.020), (0.760, 0.018), (0.800, 0.045), (0.830, 0.012)], n=24))
    drop(p, 0.0, 0.075, 0.0, 1.25)
    for i in range(8):
        a = math.tau * i / 8
        arm(p, a, 0.490, 0.375, 0.055)
        swag(p, a, a + math.tau / 8, 0.445, 0.385, 0.085)
        drop(p, 0.160 * math.cos(a + 0.39), 0.235, 0.160 * math.sin(a + 0.39))
    for i in range(4):
        a = math.tau * i / 4 + math.pi / 8
        arm(p, a, 0.290, 0.615, 0.045)
        # crystal strings from the crown down to the upper candles
        pts = [(0.012 * math.cos(a), 0.825, 0.012 * math.sin(a)), (0.120 * math.cos(a), 0.715, 0.120 * math.sin(a)),
               (0.280 * math.cos(a), 0.655, 0.280 * math.sin(a))]
        p.add("body", c.tube(pts, 0.004, 5, closed=False, slot="enamel"))
    # chain: links turned alternately, then the ceiling rose
    for i in range(7):
        y = 0.855 + 0.044 * i
        ring = [(0.017 * math.cos(math.tau * k / 10), y + 0.031 * math.sin(math.tau * k / 10)) for k in range(10)]
        pts = [(u, v, 0.0) if i % 2 else (0.0, v, u) for u, v in ring]
        p.add("body", c.tube(pts, 0.005, 5, slot="metal"))
    p.add("body", turned([(1.145, 0.012), (1.165, 0.040), (1.185, 0.085), (H, 0.095)], n=24))
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.45)
    p.anchors["interact"] = (0.0, 0.40, 0.0)
    p.col = [(-W / 2, W / 2, 0.0, 0.85, -D / 2, D / 2), (-0.095, 0.095, 0.85, H, -0.095, 0.095)]
    return p


BUILDERS = {"chandelier": chandelier}
