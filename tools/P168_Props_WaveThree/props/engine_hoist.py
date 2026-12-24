"""The folding engine hoist, or shop crane (P373 batch 65), not lootable: `engine_hoist`. 1.04 x 1.90 x 1.86 m.

Two splayed legs on castors reaching forward, the rear crossmember and mast with its braces, the long boom with its
extension and pin holes, the bottle jack with pump handle, and a swivel hook hanging on its chain. Open between the
legs."""
import math

import common as c
from common import kit

MZ = -0.700          # the mast


def castor(p, x, z):
    p.add("body", kit.cyl(0.060, x - 0.028, x + 0.028, (0.060, z), "x", 16, slot="plastic", bev=0.008))
    p.add("body", kit.cyl(0.022, x - 0.042, x + 0.042, (0.060, z), "x", 10, slot="metal", bev=0.002))
    for s in (-1, 1):
        a, b = sorted((x + s * 0.032, x + s * 0.042))
        p.add("body", c.box(a, b, 0.050, 0.135, z - 0.025, z + 0.025, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(x - 0.045, x + 0.045, 0.130, 0.150, z - 0.040, z + 0.040, slot="metal", bev=0.003, seg=1))


def base(p):
    for s in (-1, 1):
        a, b = (s * 0.200, MZ), (s * 0.470, 0.850)
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        ang = math.atan2(b[0] - a[0], b[1] - a[1])
        leg = c.box(a[0] - 0.038, a[0] + 0.038, 0.140, 0.215, a[1], a[1] + length, slot="enamel", bev=0.010)
        p.add("body", leg.rot("Y", ang, (a[0], 0.0, a[1])))
        castor(p, b[0] - s * 0.008, b[1] - 0.030)
        castor(p, s * 0.320, MZ - 0.120)
        p.add("body", c.box(s * 0.320 - 0.045, s * 0.320 + 0.045, 0.148, 0.180, MZ - 0.165, MZ + 0.010, slot="metal",
                            bev=0.004))
    p.add("body", c.box(-0.380, 0.380, 0.150, 0.230, MZ - 0.045, MZ + 0.045, slot="enamel", bev=0.010))


def mast(p):
    p.add("body", c.box(-0.048, 0.048, 0.230, 1.660, MZ - 0.055, MZ + 0.045, slot="enamel", bev=0.010))
    for s in (-1, 1):
        p.add("body", c.tube([(s * 0.310, 0.220, MZ), (s * 0.040, 0.800, MZ)], 0.026, 8, closed=False, slot="metal"))
    p.add("body", c.tube([(0.0, 0.220, MZ + 0.500), (0.0, 0.230, MZ + 0.040)], 0.022, 8, closed=False, slot="metal"))


def boom(p):
    # from the pivot on the mast head, rising forward
    z0, y0, rise, reach = MZ - 0.040, 1.620, 0.200, 1.180
    ang = math.atan2(rise, reach)
    length = math.hypot(rise, reach)
    pivot = (0.0, y0, z0)

    def beam(t0, t1, half, hh, slot):
        q = c.box(-half, half, y0 - hh, y0 + hh, z0 + t0, z0 + t1, slot=slot, bev=0.008)
        return q.rot_x(-ang, pivot)

    p.add("body", beam(-0.060, length, 0.045, 0.048, "enamel"))
    p.add("body", beam(length - 0.050, length + 0.300, 0.032, 0.035, "metal"))
    for i in range(3):
        t = length + 0.060 + 0.085 * i
        for s in (-1, 1):
            q = c.disc((s * 0.0325, y0, z0 + t), "+x" if s > 0 else "-x", 0.012, 8, slot="plastic")
            p.add("body", q.rot_x(-ang, pivot))
    for s in (-1, 1):
        a, b = sorted((s * 0.048, s * 0.062))
        p.add("body", c.box(a, b, 1.560, 1.690, MZ - 0.070, MZ + 0.050, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.018, -0.080, 0.080, (y0, z0), "x", 10, slot="metal", bev=0.003))
    return z0 + (length + 0.270) * math.cos(ang), y0 + (length + 0.270) * math.sin(ang)


def jack(p):
    foot, head = (0.0, 0.640, MZ + 0.120), (0.0, 1.680, MZ + 0.560)
    mid = tuple(a + (b - a) * 0.58 for a, b in zip(foot, head))
    p.add("body", c.tube([foot, mid], 0.050, 16, closed=False, slot="metal"))
    p.add("body", c.tube([mid, head], 0.028, 12, closed=False, slot="enamel"))
    for at in (foot, head):
        p.add("body", kit.cyl(0.024, -0.072, 0.072, (at[1], at[2]), "x", 10, slot="metal", bev=0.003))
    for s in (-1, 1):
        a, b = sorted((s * 0.056, s * 0.068))
        p.add("body", c.box(a, b, 0.605, 0.675, MZ + 0.040, MZ + 0.155, slot="metal", bev=0.003, seg=1))
    p.add("body", c.tube([(0.050, 0.720, MZ + 0.155), (0.110, 0.780, MZ + 0.120), (0.200, 0.960, MZ - 0.100)], 0.014,
                         8, closed=False, slot="metal"))
    p.add("body", c.tube([(0.200, 0.960, MZ - 0.100), (0.245, 1.045, MZ - 0.205)], 0.020, 10, closed=False,
                         slot="plastic"))


def hook(p, z, y):
    # chain links, alternately turned, then the swivel and the hook
    top = y - 0.035
    for i in range(10):
        cy = top - 0.048 * i
        ring = [(0.017 * math.cos(t), 0.031 * math.sin(t)) for t in [2 * math.pi * k / 10 for k in range(10)]]
        pts = [(u, cy + v, z) if i % 2 == 0 else (0.0, cy + v, z + u) for u, v in ring]
        p.add("body", c.tube(pts, 0.0065, 5, slot="metal"))
    y1 = top - 0.048 * 10
    p.add("body", kit.lathe([(y1 - 0.060, 0.018), (y1 - 0.045, 0.030), (y1 + 0.010, 0.022), (y1 + 0.020, 0.010)],
                            (0, 0, z), "y", 12, slot="metal", bev=0))
    curve = [(0.0, y1 - 0.055, z), (0.0, y1 - 0.100, z)]
    for k in range(10):
        a = math.radians(180 + 24 * k)
        curve.append((0.0, y1 - 0.145 + 0.050 * math.sin(a), z + 0.050 + 0.050 * math.cos(a)))
    p.add("body", c.tube(curve, 0.014, 8, closed=False, slot="wood"))


def engine_hoist():
    p = c.Prop("engine_hoist", "engine_hoist")
    base(p)
    mast(p)
    z, y = boom(p)
    jack(p)
    hook(p, z, y)
    p.anchors["front"] = (0.0, 0.0, 1.55)
    p.anchors["interact"] = (0.0, 1.00, MZ)
    p.col = [(-0.520, 0.520, 0.0, 0.240, -0.930, -0.640), (-0.520, -0.230, 0.0, 0.240, -0.640, 0.930),
             (0.230, 0.520, 0.0, 0.240, -0.640, 0.930), (-0.100, 0.100, 0.240, 1.500, -0.780, -0.420),
             (-0.090, 0.260, 1.500, 1.910, -0.930, 0.930)]
    return p


BUILDERS = {"engine_hoist": engine_hoist}
