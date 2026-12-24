"""The gym duffel bag (batch 66), not lootable: `gym_bag`. 0.62 x 0.37 x 0.32 m.

A soft barrel bag lying along the wall, sagging a little: the zipper over its top with a pull, piped end panels, two
webbing handles with a grip wrap, a front pocket with its own zipper, a shoulder strap draped to the floor."""
import math

import common as c
from common import kit
import gym66kit as g

W, H, D = 0.62, 0.37, 0.32
RY, RZ = 0.135, 0.125


def ring(x, k, n=28):
    """The bag's cross section at x: an ellipse, flattened where it rests."""
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        y = math.sin(a) * RY * k
        y = max(y, -0.0935)
        out.append((x, 0.100 + y * (1.0 if y < 0 else 0.93 + 0.07 * (x / 0.27) ** 2), math.cos(a) * RZ * k))
    return out


def body(p):
    stations = [(-0.290, 0.60), (-0.283, 0.80), (-0.262, 0.95), (-0.215, 1.0), (-0.110, 0.985), (0.0, 0.965), (0.110, 0.985),
                (0.215, 1.0), (0.262, 0.95), (0.283, 0.80), (0.290, 0.60)]
    p.add("body", c.loft([ring(x, k) for x, k in stations], "fabric"))
    for x, k in ((-0.262, 0.955), (-0.150, 1.0), (0.150, 1.0), (0.262, 0.955)):
        p.add("body", c.tube(ring(x, k + 0.008), 0.0055, 5, closed=True, slot="plastic"))
    for s in (-1, 1):       # the end pockets' panels
        p.add("body", c.tube(ring(s * 0.291, 0.47, 20), 0.004, 5, closed=True, slot="paper"))


def top_y(x):
    k = 0.965 + 0.035 * min(1.0, abs(x) / 0.215)
    return ring(x, k)[7][1]


def zipper(p):
    xs = [-0.245 + 0.049 * i for i in range(11)]
    for dz in (-0.010, 0.010):
        g.bar(p, [(x, top_y(x) + 0.003, dz) for x in xs], 0.0045, "plastic", 0, 5)
    g.bar(p, [(x, top_y(x) + 0.001, 0.0) for x in xs], 0.004, "metal", 0, 4)
    y = top_y(0.19)
    g.box(p, 0.180, 0.200, y + 0.002, y + 0.014, -0.006, 0.006, "metal", 0.002)
    g.box(p, 0.200, 0.236, y + 0.004, y + 0.009, -0.007, 0.007, "enamel", 0.0015)


def pocket(p):
    def shape(q):
        return c.Vector((q.x, q.y + 0.090, q.z + 0.120 - 0.7 * max(0.0, q.y) ** 2))

    p.add("body", c.soft_box((0.260, 0.120, 0.045), 0.018, shape, flat=(8, 3, 1), round_=2, slot="fabric"))
    g.bar(p, [(-0.110, 0.125, 0.140), (0.110, 0.125, 0.140)], 0.004, "plastic", 0, 5)
    g.box(p, 0.090, 0.102, 0.100, 0.128, 0.142, 0.148, "metal", 0.002)
    g.box(p, -0.050, 0.050, 0.055, 0.090, 0.1405, 0.1445, "paper", 0.001)


def handles(p):
    for s in (-1, 1):
        pts = [(-0.100, 0.030, s * 0.119), (-0.100, 0.170, s * 0.118), (-0.095, 0.262, s * 0.060),
               (-0.060, 0.340, s * 0.012), (0.060, 0.340, s * 0.012), (0.095, 0.262, s * 0.060),
               (0.100, 0.170, s * 0.118), (0.100, 0.030, s * 0.119)]
        g.bar(p, pts, 0.008, "plastic", 0.04, 6)
    g.bar(p, [(-0.048, 0.340, 0.0), (0.048, 0.340, 0.0)], 0.024, "fabric", 0, 10)


def strap(p):
    for s in (-1, 1):
        g.box(p, s * 0.288 - 0.010, s * 0.288 + 0.010, 0.150, 0.185, -0.018, 0.018, "metal", 0.003)
    pts = [(-0.290, 0.170, 0.0), (-0.300, 0.150, -0.070), (-0.290, 0.010, -0.140), (-0.150, 0.008, -0.150),
           (0.150, 0.008, -0.150), (0.290, 0.010, -0.140), (0.300, 0.150, -0.070), (0.290, 0.170, 0.0)]
    g.bar(p, pts, 0.008, "plastic", 0.06, 6)


def gym_bag():
    p = c.Prop("gym_bag", "gym_bag")
    body(p)
    zipper(p)
    pocket(p)
    handles(p)
    strap(p)
    return g.finish(p, W, H, D, 0.25, 0.10)


BUILDERS = {"gym_bag": gym_bag}
