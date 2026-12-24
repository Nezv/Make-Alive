"""The indoor flag on its pole (P373 batch 62): `flag_on_pole`. 0.75 x 2.35 x 0.48 m.

A presentation flag: a heavy stepped brass stand, a jointed wooden pole with an eagle-less spear finial, and a
generic municipal flag hanging in deep folds from its hoist, a broad band and a round seal on it, a gold fringe
down the free edges and two tasselled cords."""
import math

import common as c
from common import kit

W, H, D = 0.75, 2.35, 0.48
PX = -0.150                                   # the pole
TOPY = 2.150


def cloth_point(u, v):
    """u 0..1 away from the pole, v 0..1 down the hoist: a hanging flag, gathered and drooping."""
    x = PX + 0.016 + 0.500 * u
    top = TOPY - 0.720 * u ** 1.3
    y = top - 0.950 * v * (1 - 0.10 * u)
    fold = math.sin(u * 12.5 + v * 1.2) * (0.008 + 0.036 * min(1.0, u * 2.2))
    return (x, y, fold)


def panel(p, u0, u1, v0, v1, slot, off=0.0, nu=30, nv=8):
    """A strip of the cloth with a little thickness; `off` lifts it off both faces."""
    half = 0.0025 + off
    rows = []
    for j in range(nv + 1):
        v = v0 + (v1 - v0) * j / nv
        ring = []
        for i in range(nu + 1):
            x, y, z = cloth_point(u0 + (u1 - u0) * i / nu, v)
            ring.append((x, y, z + half))
        for i in range(nu, -1, -1):
            x, y, z = cloth_point(u0 + (u1 - u0) * i / nu, v)
            ring.append((x, y, z - half))
        rows.append(ring)
    p.add("body", c.loft(rows, slot))


def flag_on_pole():
    p = c.Prop("flag_on_pole", "flag_on_pole")
    base = [(0.0, 0.205), (0.030, 0.205), (0.040, 0.165), (0.065, 0.155), (0.085, 0.075), (0.120, 0.040),
            (0.200, 0.030), (0.215, 0.022)]
    p.add("body", kit.lathe(base, (PX, 0.0, 0.0), "y", 28, slot="metal"))
    p.add("body", kit.cyl(0.018, 0.200, 2.180, (PX, 0.0), "y", 14, slot="wood", bev=0))
    for y in (0.900, 1.560):
        p.add("body", kit.cyl(0.0225, y, y + 0.045, (PX, 0.0), "y", 14, slot="metal", bev=0.003))
    finial = [(2.170, 0.024), (2.190, 0.014), (2.205, 0.030), (2.225, 0.014), (2.255, 0.036), (2.290, 0.022),
              (H, 0.001)]
    p.add("body", kit.lathe(finial, (PX, 0.0, 0.0), "y", 16, slot="metal"))
    # the flag: a broad middle band in another cloth
    panel(p, 0.0, 1.0, 0.0, 0.34, "fabric", nv=6)
    panel(p, 0.0, 1.0, 0.34, 0.66, "paper", nv=6)
    panel(p, 0.0, 1.0, 0.66, 1.0, "fabric", nv=6)
    # the seal, lying on the folds: rings and a rayed centre as patches of the same surface
    for r, slot, off in ((0.160, "metal", 0.0030), (0.128, "enamel", 0.0050), (0.062, "metal", 0.0070)):
        rows = []
        for j in range(21):
            t = -1 + 2 * j / 20
            half = math.sqrt(max(1 - t * t, 0.03))
            ring = []
            for side in (1, -1):
                for i in range(25)[::side]:
                    x, y, z = cloth_point(0.40 + r * half * (-1 + i / 12) / 0.50, 0.50 + r * t / 0.95)
                    ring.append((x, y, z + side * (0.0025 + off)))
            rows.append(ring)
        p.add("body", c.loft(rows, slot))
    # fringe along the bottom and the free edge
    for i in range(46):
        x, y, z = cloth_point((i + 0.5) / 46, 1.0)
        p.add("body", c.box(x - 0.0035, x + 0.0035, y - 0.040, y + 0.004, z - 0.0035, z + 0.0035, slot="metal", bev=0))
    edge = [cloth_point(1.0, j / 20) for j in range(21)]
    p.add("body", c.tube(edge, 0.008, 6, closed=False, slot="metal"))
    p.add("body", c.tube([cloth_point(i / 28, 0.0) for i in range(29)], 0.006, 6, closed=False, slot="metal"))
    # cords and tassels from under the finial
    for s, drop in ((1, 0.560), (-1, 0.700)):
        end = (PX + 0.055, 2.170 - drop, s * 0.085)
        p.add("body", c.tube([(PX, 2.175, s * 0.018), (PX + 0.040, 2.050, s * 0.075), end], 0.006, 6, closed=False,
                             slot="metal"))
        tassel = [(end[1] - 0.110, 0.028), (end[1] - 0.040, 0.020), (end[1] - 0.025, 0.010), (end[1] - 0.012, 0.019),
                  (end[1] + 0.008, 0.005)]
        p.add("body", kit.lathe(tassel, (end[0], 0.0, end[2]), "y", 10, slot="metal"))
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.45)
    p.anchors["interact"] = (0.0, 1.30, 0.08)
    p.col = [(PX - 0.205, PX + 0.205, 0.0, 0.215, -0.205, 0.205), (PX - 0.040, W / 2, 0.215, H, -0.120, 0.120),
             (-W / 2, W / 2, 0.0, 0.010, -D / 2, D / 2)]
    return p


BUILDERS = {"flag_on_pole": flag_on_pole}
