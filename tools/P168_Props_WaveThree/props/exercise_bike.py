"""The upright exercise bike (batch 66), not lootable: `exercise_bike`. 0.56 x 1.29 x 1.12 m.

Handlebars and flywheel towards the back wall, the saddle towards the front: two floor stabilisers, a welded frame,
a flywheel in its shroud, cranks and strapped pedals, a saddle on a pinned post, bent bars with grips and a small
tilted screen."""
import math

import common as c
from common import kit
import gym66kit as g

W, H, D = 0.56, 1.29, 1.12
FY, FZ = 0.350, -0.230          # the flywheel's axle


def base(p):
    for z, half in ((-0.500, 0.250), (0.500, 0.230)):
        g.cyl(p, "x", -half, half, (0.050, z), 0.032, "metal", 16)
        for s in (-1, 1):
            a, b = sorted((s * (half - 0.030), s * (half + 0.030)))
            g.cyl(p, "x", a, b, (0.047, z), 0.047, "plastic", 16, 0.008)
    g.bar(p, [(0, 0.060, -0.500), (0, 0.110, -0.320), (0, 0.130, 0.020), (0, 0.110, 0.360), (0, 0.060, 0.500)],
          0.036, "metal", 0.12, 12)
    g.bar(p, [(0, 0.120, -0.420), (0, FY, FZ)], 0.032, "metal", 0, 10)


def drive(p):
    for s in (-1, 1):             # the flywheel's cheeks
        a, b = sorted((s * 0.040, s * 0.075))
        p.add("body", kit.lathe([(a, 0.150), (a, 0.205), (b - 0.006 if s > 0 else a + 0.006, 0.212), (b, 0.190), (b, 0.150)],
                                (0, FY, FZ), "x", 32, slot="plastic", bev=0.003, closed=True))
    p.add("body", kit.lathe([(-0.022, 0.190), (-0.022, 0.232), (0.022, 0.232), (0.022, 0.190)], (0, FY, FZ), "x", 40,
                            slot="metal", bev=0.006, closed=True))
    for i in range(6):
        sp = c.box(-0.010, 0.010, FY - 0.014, FY + 0.014, FZ + 0.030, FZ + 0.195, slot="metal", bev=0.003, seg=1)
        p.add("body", sp.rot("X", i * math.pi / 3 + 0.3, (0, FY, FZ)))
    g.cyl(p, "x", -0.090, 0.090, (FY, FZ), 0.045, "metal", 20)
    # the belt cover running back to the crank
    cover = [(-0.260, 0.270, 0.06), (-0.230, 0.420, 0.06), (0.060, 0.410, 0.08), (0.130, 0.300, 0.07), (0.080, 0.200, 0.07),
             (-0.120, 0.210, 0.08)]
    p.add("body", kit.prism(cover, -0.062, 0.062, slot="enamel", bev=0.022, seg=2))
    cy, cz = 0.305, 0.030
    g.cyl(p, "x", -0.075, 0.075, (cy, cz), 0.050, "plastic", 20)
    for s, ang in ((1, 0.55), (-1, 0.55 + math.pi)):
        ey, ez = cy - 0.155 * math.cos(ang), cz + 0.155 * math.sin(ang)
        x = s * 0.092
        g.bar(p, [(x, cy, cz), (x, ey, ez)], 0.016, "metal", 0, 8)
        a, b = sorted((s * 0.105, s * 0.205))
        g.cyl(p, "x", *sorted((s * 0.085, s * 0.115)), (ey, ez), 0.012, "metal", 10)
        g.box(p, a, b, ey - 0.018, ey + 0.012, ez - 0.055, ez + 0.055, "plastic", 0.006)
        for dz in (-0.047, 0.047):
            g.box(p, a + 0.006, b - 0.006, ey + 0.012, ey + 0.020, ez + dz - 0.006, ez + dz + 0.006, "metal", 0.001)
        g.bar(p, [(a + 0.008, ey + 0.008, ez), (a + 0.015, ey + 0.055, ez), (b - 0.015, ey + 0.055, ez), (b - 0.008, ey + 0.008, ez)],
              0.007, "fabric", 0.03, 6)


def seat(p):
    g.bar(p, [(0, 0.130, 0.090), (0, 0.660, 0.230)], 0.040, "metal", 0, 12)
    g.bar(p, [(0, 0.620, 0.219), (0, 0.860, 0.283)], 0.028, "metal", 0, 12)
    g.cyl(p, "x", 0.030, 0.085, (0.630, 0.222), 0.017, "plastic", 12)
    g.box(p, -0.030, 0.030, 0.850, 0.885, 0.230, 0.340, "metal")

    def shape(q):
        t = max(0.0, min(1.0, (0.07 - q.z) / 0.19))        # narrow towards the nose (-z)
        return c.Vector((q.x * (1 - 0.68 * t), q.y * (1 - 0.25 * t) + 0.915, q.z + 0.280))

    p.add("body", c.soft_box((0.250, 0.065, 0.270), 0.028, shape, flat=(6, 1, 8), slot="fabric"))


def bars(p):
    g.bar(p, [(0, 0.330, -0.300), (0, 0.780, -0.400), (0, 1.070, -0.420)], 0.036, "metal", 0.2, 12)
    g.cyl(p, "x", -0.055, 0.055, (1.075, -0.420), 0.030, "plastic", 16)
    for s in (-1, 1):
        g.bar(p, [(s * 0.030, 1.075, -0.420), (s * 0.220, 1.075, -0.420), (s * 0.240, 1.085, -0.250), (s * 0.240, 1.180, -0.200)],
              0.018, "metal", 0.07, 10)
        g.bar(p, [(s * 0.234, 1.076, -0.350), (s * 0.240, 1.085, -0.270)], 0.025, "fabric", 0, 10)
        g.bar(p, [(s * 0.240, 1.120, -0.230), (s * 0.240, 1.182, -0.198)], 0.024, "fabric", 0, 10)
    g.bar(p, [(0, 1.075, -0.420), (0, 1.170, -0.460)], 0.022, "metal", 0, 10)
    tilt, pivot = math.radians(-30), (0.0, 1.200, -0.460)

    def on(x0, x1, y0, y1, z0, z1, slot, bev=0.003):
        p.add("body", c.box(x0, x1, y0, y1, z0, z1, slot=slot, bev=bev, seg=2).rot("X", tilt, pivot))

    on(-0.110, 0.110, 1.140, 1.280, -0.485, -0.445, "plastic", 0.014)
    on(-0.085, 0.085, 1.185, 1.265, -0.445, -0.440, "metal")
    on(-0.072, 0.072, 1.197, 1.253, -0.440, -0.438, "enamel", 0.001)
    for i in range(4):
        x = -0.060 + 0.040 * i
        on(x - 0.014, x + 0.014, 1.153, 1.172, -0.445, -0.439, "paper", 0.002)


def exercise_bike():
    p = c.Prop("exercise_bike", "exercise_bike")
    base(p)
    drive(p)
    seat(p)
    bars(p)
    return g.finish(p, W, H, D, 0.95, 0.30,
                    col=[(-0.21, 0.21, 0.0, 0.60, -D / 2, D / 2), (-0.14, 0.14, 0.60, 0.96, 0.12, 0.42),
                         (-W / 2, W / 2, 0.60, H, -0.52, -0.16)])


BUILDERS = {"exercise_bike": exercise_bike}
