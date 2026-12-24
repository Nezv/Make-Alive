"""The upright vacuum cleaner (P373), not lootable: `vacuum_cleaner`. 0.36 x 1.14 x 0.40 m.

A wide brush head with a soft bumper, headlight and rear wheels, a neck pivot, the motor housing, a clear-style dust
cylinder with its latch and cyclone cap, the suction hose looping round the side, the handle tube with its looped grip,
and the cord wound on two hooks at the back."""
import math

import common as c
from common import kit

W, H, D = 0.36, 1.14, 0.40
BACK, FRONT = -D / 2, D / 2


def vacuum_cleaner():
    p = c.Prop("vacuum_cleaner", "vacuum_cleaner")
    # the head
    head = [(-0.020, 0.012), (0.175, 0.012), (0.192, 0.040), (0.175, 0.075, 0.020), (0.060, 0.115, 0.030), (-0.020, 0.115, 0.020)]
    p.add("body", kit.prism(head, -0.170, 0.170, slot="plastic", bev=0.012, seg=2))
    ring = [(x, 0.042, z) for x, z in ((-0.168, 0.060), (-0.168, 0.170), (-0.150, 0.190), (0.150, 0.190), (0.168, 0.170), (0.168, 0.060))]
    p.add("body", c.tube(ring, 0.010, 8, closed=False, slot="fabric"))
    p.add("body", c.box(-0.115, 0.115, 0.074, 0.084, 0.150, 0.172, slot="enamel", bev=0.003).rot_x(0.35, (0, 0.079, 0.161)))
    p.add("body", c.box(-0.140, 0.140, 0.0, 0.012, 0.130, 0.165, slot="fabric", bev=0.002, seg=1))
    for s in (-1, 1):
        p.add("body", kit.lathe([(-0.018, 0.035), (-0.012, 0.050), (0.012, 0.050), (0.018, 0.035)], (s * 0.140, 0.050, -0.040), "x", 18, slot="metal", bev=0))
        p.add("body", kit.cyl(0.022, s * 0.140 - 0.022, s * 0.140 + 0.022, (0.050, -0.040), "x", 12, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.045, -0.100, 0.100, (0.100, -0.030), "x", 18, slot="metal", bev=0.006))
    # motor housing
    p.add("body", c.box(-0.120, 0.120, 0.120, 0.310, -0.105, 0.045, slot="enamel", bev=0.040, seg=3))
    for i in range(6):
        y = 0.165 + 0.018 * i
        for s in (-1, 1):
            x0, x1 = sorted((s * 0.118, s * 0.123))
            p.add("body", c.box(x0, x1, y, y + 0.008, -0.070, 0.010, slot="plastic", bev=0))
    # the spine behind the bin
    p.add("body", c.box(-0.055, 0.055, 0.280, 0.780, -0.100, -0.045, slot="enamel", bev=0.018, seg=2))
    # dust cylinder: base, bin, rings, cyclone cap, dirt inside shows as a band
    p.add("body", kit.lathe([(0.300, 0.085), (0.310, 0.100), (0.345, 0.100), (0.350, 0.092), (0.420, 0.092),
                             (0.420, 0.0)], (0, 0, 0.040), "y", 28, slot="fabric", bev=0))
    p.add("body", kit.lathe([(0.420, 0.092), (0.600, 0.096)], (0, 0, 0.040), "y", 28, slot="metal", bev=0))
    for y in (0.430, 0.600):
        p.add("body", kit.lathe([(y, 0.101), (y + 0.022, 0.101)], (0, 0, 0.040), "y", 28, slot="plastic", bev=0.004))
    p.add("body", kit.lathe([(0.622, 0.098), (0.660, 0.096), (0.710, 0.075), (0.730, 0.040), (0.735, 0.0)], (0, 0, 0.040), "y", 28, slot="enamel", bev=0))
    for k in range(9):
        a = math.radians(20 + 17.5 * k)
        x, z = 0.098 * math.cos(a), 0.040 + 0.098 * math.sin(a)
        p.add("body", c.tube([(x, 0.455, z), (x, 0.595, z)], 0.0035, 5, closed=False, slot="plastic"))
    p.add("body", c.box(-0.028, 0.028, 0.625, 0.665, 0.128, 0.152, slot="plastic", bev=0.007))
    p.add("body", c.box(-0.040, 0.040, 0.230, 0.265, 0.043, 0.052, slot="paper", bev=0.002, seg=1))
    # hose: from the head's neck up round the right side into the top of the bin
    hose = [(0.060, 0.140, -0.095), (0.135, 0.190, -0.090), (0.150, 0.330, -0.070), (0.145, 0.500, -0.060),
            (0.130, 0.650, -0.050), (0.095, 0.740, -0.040), (0.030, 0.755, -0.030)]
    p.add("body", c.tube(hose, 0.024, 10, closed=False, slot="plastic"))
    for i in range(1, len(hose)):
        a, b = c.Vector(hose[i - 1]), c.Vector(hose[i])
        for t in (0.25, 0.75):
            m, d = a.lerp(b, t), (b - a).normalized()
            p.add("body", c.tube([m - d * 0.006, m + d * 0.006], 0.028, 10, closed=False, slot="fabric"))
    # handle
    p.add("body", c.tube([(0.0, 0.720, -0.070), (0.0, 0.980, -0.085)], 0.019, 12, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.028, 0.750, 0.800, (0.0, -0.072), "y", 14, slot="plastic", bev=0.006))
    grip = [(0.0, 0.960, -0.085), (0.0, 1.050, -0.095), (0.0, 1.105, -0.085), (0.0, 1.120, -0.050), (0.0, 1.105, -0.020),
            (0.0, 1.060, -0.022), (0.0, 1.010, -0.055), (0.0, 0.975, -0.080)]
    p.add("body", c.tube(grip, 0.018, 10, closed=False, slot="plastic"))
    p.add("body", c.box(-0.010, 0.010, 1.118, 1.140, -0.064, -0.036, slot="fabric", bev=0.004))
    # cord hooks and the wound cord
    for y in (0.420, 0.720):
        p.add("body", c.tube([(0.0, y, -0.095), (0.0, y, -0.150), (0.0, y + (0.030 if y > 0.5 else -0.030), -0.160)], 0.010, 8, closed=False, slot="plastic"))
    for k in range(4):
        x, z = -0.024 + 0.016 * k, -0.135 - 0.004 * (k % 2)
        p.add("body", c.tube([(x, 0.425, z + 0.012), (x + 0.004, 0.405, z), (x - 0.025, 0.480, z - 0.006), (x - 0.022, 0.660, z - 0.006),
                              (x, 0.735, z), (x + 0.004, 0.715, z + 0.012), (x + 0.025, 0.650, z + 0.008), (x + 0.022, 0.490, z + 0.008)],
                             0.0055, 6, slot="fabric"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.90, FRONT)
    p.col = [(-W / 2, W / 2, 0.0, 0.15, BACK, FRONT), (-0.16, 0.17, 0.15, H, -0.18, 0.15)]
    return p


BUILDERS = {"vacuum_cleaner": vacuum_cleaner}
