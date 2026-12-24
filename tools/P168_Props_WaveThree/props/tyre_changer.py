"""The workshop's tyre changing machine (P373 batch 65), not lootable: `tyre_changer`. 1.16 x 1.80 x 1.06 m.

A cabinet with its foot pedals, the turntable with four clamp jaws holding a wheel with its tyre, the rear column
with the swing arm, square shaft and mount head, the bead breaker blade on the right side and the air gauge hose."""
import math

import common as c
from common import kit
from tyre_stack import tyre, wheel

TOP = 0.660         # the cabinet's top


def cabinet(p):
    for x in (-0.300, 0.300):
        for z in (-0.280, 0.260):
            p.add("body", c.box(x - 0.050, x + 0.050, 0.0, 0.030, z - 0.050, z + 0.050, slot="plastic", bev=0.006))
    p.add("body", c.box(-0.360, 0.360, 0.030, TOP, -0.320, 0.300, slot="enamel", bev=0.045, seg=3))
    p.add("body", c.box(-0.375, 0.375, TOP - 0.030, TOP + 0.012, -0.335, 0.315, slot="metal", bev=0.012))
    p.add("body", c.box(-0.290, 0.290, 0.070, 0.230, 0.299, 0.303, slot="plastic", bev=0))
    for x in (-0.180, 0.0, 0.180):
        p.add("body", c.tube([(x, 0.160, 0.295), (x, 0.130, 0.380), (x, 0.110, 0.440)], 0.014, 8, closed=False,
                             slot="metal"))
        pedal = c.box(x - 0.055, x + 0.055, 0.095, 0.118, 0.420, 0.500, slot="metal", bev=0.006)
        p.add("body", pedal.rot_x(0.20, (x, 0.106, 0.460)))
    p.add("body", c.box(-0.140, 0.140, 0.420, 0.500, 0.299, 0.303, slot="paper", bev=0))
    p.add("body", c.box(-0.110, 0.110, 0.450, 0.470, 0.302, 0.305, slot="plastic", bev=0))


def table(p):
    y = TOP + 0.012
    p.add("body", kit.cyl(0.100, y, y + 0.060, (0.0, 0.040), "y", 20, slot="metal", bev=0.006))
    p.add("body", kit.cyl(0.300, y + 0.060, y + 0.100, (0.0, 0.040), "y", 32, slot="metal", bev=0.010))
    for i in range(4):
        a = math.pi / 4 + math.pi / 2 * i
        at = (0.0, y, 0.040)
        for q in (c.box(0.100, 0.300, y + 0.100, y + 0.112, 0.012, 0.068, slot="plastic", bev=0.002, seg=1),
                  c.box(0.285, 0.335, y + 0.100, y + 0.165, 0.000, 0.080, slot="metal", bev=0.008)):
            p.add("body", q.rot("Y", a, at))
    # a wheel left clamped on the table
    cy = y + 0.100 + 0.103
    p.add("body", *tyre((0.0, cy, 0.040), "y", 28, lugs=False))
    p.add("body", *wheel((0.0, cy, 0.040), "y"))


def column(p):
    p.add("body", c.box(-0.075, 0.075, 0.180, 1.720, -0.475, -0.345, slot="enamel", bev=0.018))
    p.add("body", c.box(-0.100, 0.100, 0.200, 0.560, -0.355, -0.318, slot="metal", bev=0.006))
    p.add("body", c.box(-0.080, 0.080, 1.720, 1.745, -0.480, -0.340, slot="plastic", bev=0.006))
    # the arm over the wheel, its shaft and the mount head
    p.add("body", c.box(-0.050, 0.050, 1.480, 1.580, -0.350, 0.080, slot="metal", bev=0.012))
    p.add("body", c.box(-0.070, 0.070, 1.460, 1.600, -0.040, 0.100, slot="enamel", bev=0.016))
    p.add("body", c.box(-0.022, 0.022, 1.120, 1.780, 0.010, 0.054, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.032, 1.780, 1.800, (0.0, 0.032), "y", 12, slot="plastic", bev=0.004))
    for y in (1.640, 1.665, 1.690, 1.715, 1.740):
        p.add("body", c.tube([(x, y, z) for x, z in kit.ellipse(0.042, 0.042, 12, 0.0, 0.032)], 0.007, 6,
                             slot="metal"))
    p.add("body", c.tube([(0.070, 1.550, 0.040), (0.150, 1.555, 0.060), (0.190, 1.500, 0.090)], 0.011, 8,
                         closed=False, slot="metal"))
    p.add("body", kit.cyl(0.020, 1.470, 1.520, (0.190, 0.092), "y", 10, slot="plastic", bev=0.004))
    p.add("body", c.box(-0.040, 0.040, 1.060, 1.125, -0.010, 0.085, slot="plastic", bev=0.018))
    p.add("body", kit.cyl(0.022, 0.060, 0.105, (0.0, 1.072), "z", 10, slot="metal", bev=0.003))


def breaker(p):
    p.add("body", kit.cyl(0.030, 0.355, 0.440, (0.270, -0.200), "x", 14, slot="metal", bev=0.004))
    p.add("body", c.tube([(0.420, 0.270, -0.200), (0.500, 0.390, -0.080), (0.540, 0.420, 0.220)], 0.026, 10,
                         closed=False, slot="metal"))
    p.add("body", c.tube([(0.540, 0.420, 0.220), (0.545, 0.420, 0.380)], 0.020, 10, closed=False, slot="plastic"))
    blade = [(0.475, 0.200), (0.505, 0.200), (0.535, 0.330), (0.520, 0.440), (0.480, 0.440), (0.460, 0.330)]
    p.add("body", kit.section(blade, -0.110, -0.078, slot="enamel", bev=0.008))
    p.add("body", c.box(0.360, 0.385, 0.080, 0.520, -0.230, 0.150, slot="plastic", bev=0.008))


def inflator(p):
    p.add("body", c.box(-0.452, -0.370, 0.470, 0.580, 0.030, 0.120, slot="metal", bev=0.012))
    p.add("body", kit.lathe([(-0.470, 0.050), (-0.452, 0.054), (-0.440, 0.040)], (0, 0.640, 0.075), "x", 18,
                            slot="metal", bev=0))
    p.add("body", kit.cyl(0.042, -0.473, -0.468, (0.640, 0.075), "x", 18, slot="paper", bev=0))
    p.add("body", c.box(-0.476, -0.473, 0.636, 0.668, 0.072, 0.078, slot="plastic", bev=0))
    p.add("body", c.tube([(-0.420, 0.470, 0.075), (-0.440, 0.260, 0.120), (-0.470, 0.160, 0.220),
                          (-0.465, 0.300, 0.290), (-0.430, 0.420, 0.270), (-0.385, 0.500, 0.230)], 0.011, 8,
                         closed=False, slot="plastic"))
    p.add("body", c.box(-0.400, -0.360, 0.485, 0.540, 0.200, 0.260, slot="metal", bev=0.006))


def tyre_changer():
    p = c.Prop("tyre_changer", "tyre_changer")
    cabinet(p)
    table(p)
    column(p)
    breaker(p)
    inflator(p)
    p.anchors["front"] = (0.0, 0.0, 0.530 + 0.55)
    p.anchors["interact"] = (0.0, 0.90, 0.380)
    p.col = [(-0.580, 0.580, 0.0, 0.980, -0.530, 0.530), (-0.100, 0.220, 0.980, 1.800, -0.480, 0.130)]
    return p


BUILDERS = {"tyre_changer": tyre_changer}
