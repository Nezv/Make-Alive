"""The pre-rinse station by the dishwasher (P373 batch 64): `dishwasher_sprayer`. 0.82 x 1.80 x 0.72 m.

A steel sink table with a deep basin, a splashback and a lower shelf; behind it the tall riser with the coiled
spring hose, the spray head with its grip hanging over the basin, the two taps, and a rack of plates waiting."""
import math

import common as c
from common import kit

W, H, D = 0.82, 1.80, 0.72
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.900


def table(p):
    for sx in (-1, 1):
        for z in (-0.31, 0.30):
            x = sx * 0.365
            p.add("body", kit.cyl(0.022, 0.030, TOP - 0.03, (x, z), "y", 12, slot="metal", bev=0.002))
            p.add("body", kit.lathe([(0.0, 0.028), (0.012, 0.030), (0.035, 0.018)], (x, 0, z), "y", 12, slot="plastic", bev=0))
    p.add("body", c.box(-0.385, 0.385, 0.240, 0.265, -0.33, 0.32, slot="metal", bev=0.006))
    # the basin: walls round a sunk floor, rolled rim
    p.add("body", c.box(-0.38, 0.38, 0.660, 0.680, -0.28, 0.32, slot="metal", bev=0.004))
    for x0, x1, z0, z1 in ((-HW, -0.355, -0.33, FRONT), (0.355, HW, -0.33, FRONT), (-0.355, 0.355, 0.315, FRONT),
                           (-0.355, 0.355, -0.33, -0.275)):
        p.add("body", c.box(x0, x1, 0.660, TOP, z0, z1, slot="metal", bev=0.012, seg=3))
    p.add("body", c.box(-HW, HW, 0.80, 1.16, BACK, -0.33, slot="metal", bev=0.006))
    p.add("body", kit.cyl(0.035, 0.680, 0.684, (0.0, 0.03), "y", 16, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.028, 0.45, 0.66, (0.0, 0.03), "y", 12, slot="plastic", bev=0.002))
    p.add("body", c.tube([(0.0, 0.47, 0.03), (0.0, 0.40, 0.0), (0.0, 0.42, -0.10), (0.0, 0.40, BACK + 0.012)], 0.028, 8,
                         closed=False, slot="plastic"))
    # a bucket on the lower shelf
    p.add("body", kit.lathe([(0.265, 0.105), (0.470, 0.130), (0.480, 0.138), (0.480, 0.122), (0.285, 0.098)], (-0.19, 0, 0.05),
                            "y", 20, slot="plastic", bev=0))


def sprayer(p):
    x, z = 0.0, -0.290
    p.add("body", kit.cyl(0.026, TOP - 0.03, TOP + 0.035, (x, z), "y", 14, slot="metal", bev=0.003))
    p.add("body", kit.cyl(0.016, TOP, 1.34, (x, z), "y", 12, slot="metal", bev=0.001))
    for s in (-1, 1):
        p.add("body", kit.cyl(0.012, s * 0.02 - 0.05, s * 0.02 + 0.05, (TOP + 0.085, z), "x", 10, slot="metal", bev=0.002))
        p.add("body", kit.cyl(0.020, s * 0.10 - 0.02, s * 0.10 + 0.02, (TOP + 0.085, z), "x", 8, slot="metal", bev=0.004))
        p.add("body", kit.cyl(0.011, z + 0.012, z + 0.030, (s * 0.10, TOP + 0.085), "z", 10,
                              slot="fabric" if s < 0 else "enamel", bev=0.002))
    # the spring hose: up from the riser, over and down to the head
    path = [c.Vector((0.0, 1.34, z))]
    path.append(c.Vector((0.0, 1.60, z)))
    cz, r = z + 0.135, 0.135
    for i in range(1, 12):
        a = math.pi * (1 - i / 12)
        path.append(c.Vector((0.0, 1.60 + 0.170 * math.sin(a), cz + r * math.cos(a))))
    path += [c.Vector((0.0, 1.60, z + 0.270)), c.Vector((0.0, 1.38, z + 0.270))]
    p.add("body", c.tube([tuple(q) for q in path], 0.010, 8, closed=False, slot="plastic"))
    length = [0.0]
    for a, b in zip(path, path[1:]):
        length.append(length[-1] + (b - a).length)
    turns = int(length[-1] / 0.026)
    coil = []
    k = 0
    for i in range(turns * 8 + 1):
        s = i / (turns * 8) * length[-1]
        while k < len(path) - 2 and length[k + 1] < s:
            k += 1
        t = (path[k + 1] - path[k]).normalized()
        q = path[k] + t * (s - length[k])
        side = c.Vector((1.0, 0.0, 0.0))
        up = t.cross(side)
        a = 2 * math.pi * i / 8
        coil.append(tuple(q + (side * math.cos(a) + up * math.sin(a)) * 0.023))
    p.add("body", c.tube(coil, 0.0045, 4, closed=False, slot="metal"))
    hz = z + 0.270
    p.add("body", kit.lathe([(1.195, 0.052), (1.215, 0.055), (1.250, 0.022), (1.330, 0.018), (1.385, 0.020)], (0.0, 0, hz),
                            "y", 16, slot="metal", bev=0))
    p.add("body", kit.cyl(0.046, 1.190, 1.196, (0.0, hz), "y", 16, slot="plastic", bev=0))
    p.add("body", c.tube([(0.0, 1.355, hz + 0.02), (0.0, 1.340, hz + 0.060), (0.0, 1.250, hz + 0.062)], 0.010, 8,
                         closed=False, slot="plastic"))
    # the arm that holds it to the riser, and the wall tie
    p.add("body", kit.cyl(0.008, z, hz - 0.018, (0.0, 1.320), "z", 8, slot="metal", bev=0))
    p.add("body", kit.cyl(0.010, BACK, z, (0.0, 1.300), "z", 8, slot="metal", bev=0))
    p.add("body", kit.cyl(0.030, BACK, BACK + 0.012, (0.0, 1.300), "z", 14, slot="metal", bev=0.002))
    # its top
    p.add("body", kit.cyl(0.010, 1.770, H, (0.0, z + 0.135), "y", 8, slot="metal", bev=0.002))


def plates(p):
    # a wire rack standing in the basin with plates on edge
    for z in (0.08, 0.24):
        p.add("body", kit.cyl(0.006, 0.05, 0.33, (0.720, z), "x", 6, slot="plastic", bev=0))
        for x in (0.05, 0.33):
            p.add("body", kit.cyl(0.006, 0.680, 0.720, (x, z), "y", 6, slot="plastic", bev=0))
    for i in range(5):
        x = 0.085 + 0.052 * i
        plate = kit.lathe([(x, 0.060), (x + 0.006, 0.075), (x + 0.012, 0.118), (x + 0.018, 0.118), (x + 0.012, 0.070),
                           (x + 0.006, 0.055)], (0, 0.835, 0.160), "x", 24, slot="enamel", bev=0)
        p.add("body", plate)


def dishwasher_sprayer():
    p = c.Prop("dishwasher_sprayer", "dishwasher_sprayer")
    table(p)
    sprayer(p)
    plates(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"dishwasher_sprayer": dishwasher_sprayer}
