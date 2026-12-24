"""The petrol push mower (P373), not lootable: `lawn_mower`. 0.60 x 1.02 x 1.40 m.

A steel cutting deck with a side chute, four treaded wheels, the engine with its finned cylinder, air filter, fuel
tank, pull cord and muffler, the folding tube handle running back up towards whoever pushes it (+z), its control bail,
and the grass bag behind the deck."""
import math

import common as c
from common import kit

W, H, D = 0.60, 1.02, 1.40
BACK, FRONT = -D / 2, D / 2
CZ = -0.310                     # the deck's middle


def wheel(p, x, z, r):
    s = 1 if x > 0 else -1
    p.add("body", kit.lathe([(-0.028, r - 0.018), (-0.022, r - 0.003), (-0.012, r), (0.012, r), (0.022, r - 0.003),
                             (0.028, r - 0.018)], (x, r, z), "x", 24, slot="plastic", bev=0))
    for k in range(16):
        lug = c.box(x - 0.022, x + 0.022, r + r - 0.006, r + r, z - 0.006, z + 0.006, slot="plastic", bev=0)
        p.add("body", lug.rot_x(2 * math.pi * (k + 0.5) / 16, (x, r, z)))
    x0, x1 = sorted((x + s * 0.020, x + s * 0.034))
    p.add("body", kit.cyl(r * 0.55, x0, x1, (r, z), "x", 16, slot="enamel", bev=0.005))
    x0, x1 = sorted((x + s * 0.032, x + s * 0.044))
    p.add("body", kit.cyl(0.015, x0, x1, (r, z), "x", 8, slot="metal", bev=0.002))
    x0, x1 = sorted((x - s * 0.085, x - s * 0.02))
    p.add("body", c.box(x0, x1, r - 0.012, r + 0.012, z - 0.012, z + 0.012, slot="metal", bev=0.002, seg=1))


def lawn_mower():
    p = c.Prop("lawn_mower", "lawn_mower")
    for sx in (-1, 1):
        wheel(p, sx * 0.254, CZ - 0.250, 0.090)
        wheel(p, sx * 0.254, CZ + 0.245, 0.105)
    # the deck
    p.add("body", kit.plan(kit.rrect(0.440, 0.620, 0.19, 0.0, CZ), 0.075, 0.160, slot="metal", bev=0.020, seg=3))
    p.add("body", kit.plan(kit.rrect(0.380, 0.500, 0.17, 0.0, CZ - 0.01), 0.150, 0.195, slot="metal", bev=0.016, seg=2))
    p.add("body", kit.plan(kit.rrect(0.450, 0.630, 0.195, 0.0, CZ), 0.075, 0.095, slot="plastic", bev=0.005))
    p.add("body", c.box(0.180, 0.290, 0.090, 0.150, CZ - 0.090, CZ + 0.090, slot="plastic", bev=0.020).rot("Z", -0.12, (0.2, 0.12, CZ)))
    # engine
    ez = CZ - 0.03
    p.add("body", kit.cyl(0.125, 0.192, 0.230, (0.0, ez), "y", 24, slot="metal", bev=0.004))
    p.add("body", c.box(-0.095, 0.095, 0.230, 0.340, ez - 0.095, ez + 0.095, slot="metal", bev=0.025))
    for i in range(6):            # cooling fins on the cylinder, to the front
        y = 0.238 + 0.017 * i
        p.add("body", c.box(-0.070, 0.070, y, y + 0.006, ez - 0.160, ez - 0.090, slot="metal", bev=0.001, seg=1))
    p.add("body", c.tube([(0.020, 0.335, ez - 0.140), (0.020, 0.370, ez - 0.150)], 0.012, 8, closed=False, slot="enamel"))
    # blower cover with its starter and vents
    p.add("body", kit.lathe([(0.335, 0.120), (0.380, 0.118), (0.410, 0.095), (0.418, 0.060), (0.420, 0.0)], (0.0, 0.0, ez), "y", 28, slot="enamel", bev=0))
    p.add("body", kit.lathe([(0.416, 0.055), (0.432, 0.050), (0.436, 0.0)], (0.0, 0.0, ez), "y", 20, slot="plastic", bev=0))
    for k in range(12):
        a = 2 * math.pi * k / 12
        slot = c.box(0.066, 0.100, 0.412, 0.420, ez - 0.005, ez + 0.005, slot="plastic", bev=0)
        p.add("body", slot.rot("Y", a, (0.0, 0.41, ez)))
    # fuel tank and cap, air filter, muffler
    p.add("body", c.box(-0.160, -0.080, 0.255, 0.355, ez - 0.075, ez + 0.085, slot="plastic", bev=0.028, seg=3))
    p.add("body", kit.cyl(0.024, 0.355, 0.380, (-0.122, ez + 0.02), "y", 14, slot="plastic", bev=0.005))
    p.add("body", c.box(0.092, 0.165, 0.265, 0.350, ez - 0.020, ez + 0.085, slot="plastic", bev=0.016))
    p.add("body", kit.cyl(0.040, 0.095, 0.175, (0.245, ez - 0.075), "x", 16, slot="metal", bev=0.010))
    for i in range(4):
        x = 0.108 + 0.018 * i
        p.add("body", kit.lathe([(x, 0.043), (x + 0.007, 0.043)], (0.0, 0.245, ez - 0.075), "x", 16, slot="metal", bev=0))
    # the handle
    for sx in (-1, 1):
        x = sx * 0.225
        p.add("body", c.box(x - 0.014, x + 0.014, 0.100, 0.200, CZ + 0.215, CZ + 0.280, slot="plastic", bev=0.006))
        p.add("body", c.tube([(x, 0.140, CZ + 0.250), (x, 0.300, -0.010), (x, 0.480, 0.170), (x, 0.940, 0.590),
                              (x, 0.985, 0.645), (sx * 0.195, 0.995, 0.680)], 0.013, 8, closed=False, slot="metal"))
        p.add("body", kit.cyl(0.024, x - 0.022, x + 0.022, (0.480, 0.170), "x", 8, slot="plastic", bev=0.004))
    p.add("body", c.tube([(-0.200, 0.995, 0.680), (0.200, 0.995, 0.680)], 0.014, 10, closed=False, slot="metal"))
    p.add("body", c.tube([(-0.180, 0.995, 0.680), (0.180, 0.995, 0.680)], 0.019, 12, closed=False, slot="fabric"))
    p.add("body", c.tube([(-0.225, 0.480, 0.170), (0.225, 0.480, 0.170)], 0.010, 8, closed=False, slot="metal"))
    p.add("body", c.tube([(-0.225, 0.930, 0.580), (-0.215, 0.965, 0.545), (-0.150, 0.990, 0.560), (0.150, 0.990, 0.560),
                          (0.215, 0.965, 0.545), (0.225, 0.930, 0.580)], 0.008, 8, closed=False, slot="enamel"))
    # pull cord to its grip on the handle, and the throttle cable
    p.add("body", c.tube([(0.030, 0.415, ez + 0.050), (0.130, 0.560, 0.080), (0.226, 0.720, 0.380)], 0.004, 5, closed=False, slot="paper"))
    p.add("body", c.tube([(0.245, 0.715, 0.345), (0.245, 0.750, 0.410)], 0.015, 10, closed=False, slot="plastic"))
    p.add("body", c.tube([(-0.180, 0.985, 0.565), (-0.240, 0.850, 0.500), (-0.230, 0.500, 0.160), (-0.130, 0.300, ez + 0.110)], 0.005, 5, closed=False, slot="plastic"))
    # grass bag on its frame behind the deck, under the handle
    bag = [(0.010, 0.140), (0.300, 0.110), (0.360, 0.180), (0.350, 0.330, 0.060), (0.230, 0.420, 0.060), (0.010, 0.330, 0.030)]
    p.add("body", kit.prism(bag, -0.185, 0.185, slot="fabric", bev=0.020, seg=2))
    for x in (-0.188, 0.188):
        p.add("body", c.tube([(x, y, z) for z, y in ((0.010, 0.140), (0.300, 0.110), (0.360, 0.180), (0.348, 0.320), (0.235, 0.418), (0.010, 0.330))],
                             0.006, 6, slot="plastic"))
    p.add("body", c.tube([(-0.080, 0.375, 0.130), (-0.060, 0.415, 0.165), (0.060, 0.415, 0.165), (0.080, 0.375, 0.130)], 0.009, 8, closed=False, slot="plastic"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.99, FRONT)
    p.col = [(-W / 2, W / 2, 0.0, 0.44, BACK, 0.07), (-0.24, 0.24, 0.0, H, 0.07, FRONT)]
    return p


BUILDERS = {"lawn_mower": lawn_mower}
