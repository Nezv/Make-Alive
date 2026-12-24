"""The air rowing machine (batch 66), not lootable: `rowing_machine`. 2.20 x 1.04 x 0.62 m.

It lies along the wall: the caged fan flywheel on the left, the long monorail to the right with its sliding seat,
two tilted footplates with straps, the handle on its chain and a small monitor on a jointed arm."""
import math

import common as c
from common import kit
import gym66kit as g

W, H, D = 2.20, 1.04, 0.62
FX, FY = -0.760, 0.380


def flywheel(p):
    p.add("body", kit.lathe([(-0.100, 0.250), (-0.100, 0.290), (-0.070, 0.305), (0.070, 0.305), (0.100, 0.290), (0.100, 0.250)],
                            (FX, FY, 0), "z", 40, slot="plastic", bev=0.006, closed=True))
    g.cyl(p, "z", -0.020, 0.020, (FX, FY), 0.250, "plastic", 32)
    for i in range(10):          # the fan's blades
        b = c.box(FX + 0.080, FX + 0.235, FY - 0.006, FY + 0.006, 0.020, 0.075, slot="metal", bev=0.001, seg=1)
        p.add("body", b.rot("Z", i * math.pi / 5, (FX, FY, 0)))
    for s in (-1, 1):
        z = s * 0.100
        for r in (0.085, 0.140, 0.195, 0.250):
            pts = [(FX + r * math.cos(2 * math.pi * i / 36), FY + r * math.sin(2 * math.pi * i / 36), z) for i in range(36)]
            p.add("body", c.tube(pts, 0.0045, 5, closed=True, slot="metal"))
        for i in range(16):
            a = 2 * math.pi * i / 16
            g.bar(p, [(FX + 0.060 * math.cos(a), FY + 0.060 * math.sin(a), z + s * 0.006),
                      (FX + 0.262 * math.cos(a), FY + 0.262 * math.sin(a), z)], 0.004, "metal", 0, 5)
        g.cyl(p, "z", *sorted((z, z + s * 0.022)), (FX, FY), 0.068, "enamel", 24)
    # damper lever
    g.box(p, FX + 0.180, FX + 0.215, FY + 0.130, FY + 0.180, 0.100, 0.135, "enamel", 0.006)


def frame(p):
    g.box(p, -0.640, 1.060, 0.290, 0.350, -0.035, 0.035, "metal", 0.008, 2)
    g.box(p, -0.600, 1.050, 0.350, 0.362, -0.026, 0.026, "enamel", 0.002)
    g.box(p, 1.055, 1.100, 0.285, 0.400, -0.042, 0.042, "plastic", 0.012, 2)
    for s in (-1, 1):
        z = s * 0.200
        g.bar(p, [(FX - 0.240, 0.040, z), (FX - 0.040, FY - 0.100, s * 0.115), (FX, FY, s * 0.115)], 0.030, "metal", 0.1, 10)
        g.bar(p, [(FX + 0.260, 0.040, z), (FX + 0.090, FY - 0.110, s * 0.115), (FX, FY, s * 0.115)], 0.030, "metal", 0.1, 10)
        g.bar(p, [(FX - 0.310, 0.030, z), (FX + 0.320, 0.030, z)], 0.028, "metal", 0, 10)
        for x in (FX - 0.310, FX + 0.320):
            g.box(p, x - 0.030, x + 0.030, 0.0, 0.066, z - 0.040, z + 0.040, "plastic", 0.012)
    g.cyl(p, "z", -0.230, 0.230, (FX + 0.010, 0.050), 0.022, "metal", 12)
    g.bar(p, [(FX + 0.100, 0.270, 0), (-0.580, 0.310, 0)], 0.040, "metal", 0, 10)
    g.box(p, 0.960, 1.030, 0.050, 0.300, -0.030, 0.030, "metal", 0.008)
    g.cyl(p, "z", -0.270, 0.270, (0.995, 0.035), 0.030, "metal", 16)
    for s in (-1, 1):
        g.cyl(p, "z", *sorted((s * 0.250, s * 0.310)), (0.995, 0.042), 0.042, "plastic", 16, 0.008)


def seat(p):
    x = 0.420
    g.box(p, x - 0.110, x + 0.110, 0.362, 0.415, -0.075, 0.075, "plastic", 0.010, 2)
    for s in (-1, 1):
        for dx in (-0.070, 0.070):
            g.cyl(p, "z", *sorted((s * 0.074, s * 0.088)), (x + dx, 0.368), 0.022, "metal", 14)

    def shape(q):
        dip = 0.016 * max(0.0, 1 - (q.x / 0.10) ** 2) if q.y > 0 else 0.0
        return c.Vector((q.x + x, q.y - dip + 0.450, q.z))

    p.add("body", c.soft_box((0.270, 0.072, 0.300), 0.030, shape, flat=(8, 1, 6), slot="fabric"))


def feet(p):
    for s in (-1, 1):
        z = s * 0.135
        tilt, pivot = math.radians(42), (-0.420, 0.320, z)

        def on(x0, x1, y0, y1, z0, z1, slot, bev=0.008):
            p.add("body", c.box(x0, x1, y0, y1, z + z0, z + z1, slot=slot, bev=bev, seg=2).rot("Z", tilt, pivot))

        on(-0.445, -0.405, 0.180, 0.480, -0.070, 0.070, "plastic", 0.014)
        on(-0.405, -0.375, 0.180, 0.215, -0.060, 0.060, "metal")
        for i in range(5):
            on(-0.405, -0.398, 0.250 + 0.040 * i, 0.262 + 0.040 * i, -0.055, 0.055, "metal", 0.001)
        on(-0.400, -0.378, 0.375, 0.415, -0.078, 0.078, "fabric", 0.006)
    g.cyl(p, "z", -0.200, 0.200, (-0.420, 0.320), 0.018, "metal", 10)


def handle(p):
    x, y = -0.420, 0.600
    g.bar(p, [(x, y - 0.020, -0.215), (x, y, -0.150), (x, y, 0.150), (x, y - 0.020, 0.215)], 0.018, "metal", 0.04, 10)
    for s in (-1, 1):
        g.bar(p, [(x, y, s * 0.085), (x, y, s * 0.150)], 0.024, "fabric", 0, 12)
    g.bar(p, [(x, y, 0), (x - 0.075, y - 0.035, 0)], 0.014, "plastic", 0, 8)
    pts = [(x - 0.070 - 0.011 * i, y - 0.033 - 0.0052 * i, 0) for i in range(12)]
    for i, q in enumerate(pts):
        link = c.box(q[0] - 0.008, q[0] + 0.008, q[1] - 0.004, q[1] + 0.004, -0.007 if i % 2 else -0.003,
                     0.007 if i % 2 else 0.003, slot="metal", bev=0.001, seg=1)
        p.add("body", link.rot("Z", 0.44, q))
    g.bar(p, [(x, y - 0.030, 0), (-0.470, 0.350, 0)], 0.014, "metal", 0, 8)          # the handle's rest
    g.box(p, -0.570, -0.490, FY + 0.080, FY + 0.140, -0.050, 0.050, "plastic", 0.012)


def monitor(p):
    g.bar(p, [(FX, FY + 0.290, 0), (FX - 0.020, 0.760, 0), (-0.570, 0.920, 0)], 0.022, "metal", 0.08, 10)
    g.cyl(p, "z", -0.035, 0.035, (-0.570, 0.920), 0.028, "plastic", 16)
    # the screen faces the rower and turns a little to the room
    parts = [c.box(-0.545, -0.505, 0.860, 1.010, -0.095, 0.095, slot="plastic", bev=0.012, seg=2),
             c.box(-0.505, -0.501, 0.925, 0.995, -0.072, 0.072, slot="enamel", bev=0.001, seg=1)]
    for i in range(3):
        z = -0.045 + 0.045 * i
        parts.append(c.box(-0.505, -0.500, 0.880, 0.905, z - 0.016, z + 0.016, slot="paper", bev=0.002, seg=1))
    for q in parts:
        p.add("body", q.rot("Y", math.radians(-35), (-0.545, 0.930, 0)))


def rowing_machine():
    p = c.Prop("rowing_machine", "rowing_machine")
    flywheel(p)
    frame(p)
    seat(p)
    feet(p)
    handle(p)
    monitor(p)
    return g.finish(p, W, H, D, 0.55,
                    col=[(-W / 2, -0.36, 0.0, 0.70, -D / 2, D / 2), (-0.66, -0.48, 0.70, H, -0.11, 0.11),
                         (-0.36, W / 2, 0.0, 0.49, -0.16, 0.16), (0.93, 1.06, 0.0, 0.10, -D / 2, D / 2)])


BUILDERS = {"rowing_machine": rowing_machine}
