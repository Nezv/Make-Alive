"""The waist-high tripod turnstile (batch 66), not lootable: `turnstile`. 0.90 x 1.06 x 1.20 m.

It stands in the middle of the floor, people pass along z: a steel cabinet on the left with a sloped lid, card reader
and arrow lamps, the tripod hub on its inner face with three arms (one across the passage), and a rail post on the
right with a bar that closes the gap."""
import math

import common as c
from common import kit
import gym66kit as g

W, H, D = 0.90, 1.06, 1.20
CX0, CX1 = -0.450, -0.170


def cabinet(p):
    g.box(p, CX0 + 0.020, CX1 - 0.020, 0.0, 0.070, -0.560, 0.560, "plastic", 0.006)
    side = [(-0.600, 0.070), (-0.600, 0.920, 0.06), (-0.520, 0.985, 0.05), (0.520, 0.985, 0.05), (0.600, 0.920, 0.06),
            (0.600, 0.070)]
    p.add("body", kit.prism(side, CX0, CX1, slot="metal", bev=0.014, seg=2))
    g.box(p, CX0, CX1, 0.985, 1.010, -0.530, 0.530, "plastic", 0.012, 2)
    mid = (CX0 + CX1) / 2
    for s in (-1, 1):
        # the end doors with their locks
        z0, z1 = sorted((s * 0.600, s * 0.606))
        g.box(p, CX0 + 0.040, CX1 - 0.040, 0.140, 0.820, z0, z1, "metal", 0.002)
        g.cyl(p, "z", *sorted((s * 0.606, s * 0.612)), (CX1 - 0.075, 0.700), 0.016, "enamel", 12)
        # reader on top at each end, with its arrow lamp
        g.box(p, mid - 0.070, mid + 0.070, 1.010, 1.028, s * 0.360 - 0.080, s * 0.360 + 0.080, "enamel", 0.008, 2)
        g.box(p, mid - 0.045, mid + 0.045, 1.028, 1.031, s * 0.360 - 0.050, s * 0.360 + 0.050, "plastic", 0.001)
        for i in range(3):
            g.box(p, mid - 0.022 + 0.0 * i, mid + 0.022, 1.031, 1.033, s * 0.360 - 0.030 + 0.025 * i,
                  s * 0.360 - 0.022 + 0.025 * i, "paper", 0)
        p.add("body", c.disc((mid, 0.860, s * 0.6065), ("+z" if s > 0 else "-z"), 0.030, 16, slot="plastic"))
        arrow = [(mid - 0.018, 0.848), (mid + 0.018, 0.848), (mid + 0.018, 0.862), (mid + 0.026, 0.862), (mid, 0.882),
                 (mid - 0.026, 0.862), (mid - 0.018, 0.862)]
        z0, z1 = sorted((s * 0.6065, s * 0.609))
        p.add("body", kit.section(arrow, z0, z1, slot="paper", bev=0))
    g.box(p, mid - 0.060, mid + 0.060, 1.010, 1.016, -0.090, 0.090, "metal", 0.002)


def tripod(p):
    hub = c.Vector((CX1 + 0.060, 0.775, 0.0))
    # the hub's axis leans 45 degrees down into the passage; the three arms make a cone round it
    axis = c.Vector((1.0, -1.0, 0.0)).normalized()
    u = c.Vector((1.0, 1.0, 0.0)).normalized()
    v = c.Vector((0.0, 0.0, 1.0))
    g.box(p, CX1, CX1 + 0.022, 0.660, 0.900, -0.120, 0.120, "plastic", 0.010, 2)
    p.add("body", g.taper([hub - axis * 0.085, hub - axis * 0.020, hub + axis * 0.022, hub + axis * 0.040],
                          [0.085, 0.078, 0.060, 0.030], 20, "enamel"))
    half = math.radians(45)
    for k in range(3):
        a = 2 * math.pi * k / 3
        d = axis * math.cos(half) + (u * math.cos(a) + v * math.sin(a)) * math.sin(half)
        d.normalize()
        g.bar(p, [hub + d * 0.040, hub + d * 0.495], 0.019, "metal", 0, 12)
        g.bar(p, [hub + d * 0.488, hub + d * 0.505], 0.022, "plastic", 0, 12)


def post(p):
    x = 0.405
    g.cyl(p, "y", 0.0, 0.016, (x, 0.0), 0.045, "plastic", 20, 0.004)
    g.cyl(p, "y", 0.012, 0.960, (x, 0.0), 0.026, "metal", 16)
    g.cyl(p, "y", 0.955, 0.985, (x, 0.0), 0.034, "plastic", 16, 0.008)
    g.bar(p, [(x, 0.775, 0.0), (0.385, 0.775, 0.0)], 0.019, "metal", 0, 12)
    g.cyl(p, "y", 0.745, 0.805, (x, 0.0), 0.032, "enamel", 16, 0.003)


def turnstile():
    p = c.Prop("turnstile", "turnstile")
    cabinet(p)
    tripod(p)
    post(p)
    return g.finish(p, W, H, D, 0.90, 0.36,
                    col=[(CX0, CX1, 0.0, H, -0.612, 0.612), (CX1, W / 2, 0.73, 0.82, -0.05, 0.05),
                         (0.36, W / 2, 0.0, 0.73, -0.05, 0.05)])


BUILDERS = {"turnstile": turnstile}
