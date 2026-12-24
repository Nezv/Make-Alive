"""The commercial six-burner gas range (P373), not lootable: `gas_range`. 0.95 x 1.30 x 0.82 m.

Steel body on four adjustable legs, a wide oven door with a bar handle and window slot, a sloped control rail with
seven knobs, six burners under heavy bar grates, a backguard with a slatted shelf."""
import math

import common as c
from common import kit

W, H, D = 0.95, 1.30, 0.87
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.880


def body(p):
    for x in (-0.420, 0.420):
        for z in (-0.340, 0.270):
            p.add("body", kit.lathe([(0.0, 0.034), (0.020, 0.032), (0.030, 0.022), (0.160, 0.025)], (x, 0, z), "y", 14,
                                    slot="metal", bev=0))
    p.add("body", c.box(-HW, HW, 0.160, TOP, BACK, 0.320, slot="metal", bev=0.006))
    # the oven door
    p.add("body", c.box(-0.445, 0.445, 0.200, 0.690, 0.320, 0.352, slot="metal", bev=0.006))
    p.add("body", c.frame_loft(-0.300, 0.300, 0.330, 0.560, [(0.0, 0.352), (0.008, 0.362), (0.022, 0.362), (0.030, 0.353)],
                               slot="metal"))
    p.add("body", c.box(-0.272, 0.272, 0.358, 0.532, 0.350, 0.354, slot="plastic", bev=0))
    for x in (-0.370, 0.370):
        p.add("body", c.box(x - 0.015, x + 0.015, 0.625, 0.660, 0.350, 0.400, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.018, -0.420, 0.420, (0.643, 0.404), "x", 14, slot="metal", bev=0.004))
    for i in range(12):
        x = -0.275 + i * 0.050
        p.add("body", c.box(x - 0.016, x + 0.016, 0.228, 0.242, 0.352, 0.354, slot="plastic", bev=0))
    # the control rail: a sloped face with knobs
    p.add("body", kit.prism([(0.300, 0.710), (0.395, 0.720, 0.008), (0.375, 0.845, 0.008), (0.300, TOP)], -HW, HW,
                            slot="metal", bev=0.003, seg=1))
    a = math.atan2(0.020, 0.125)
    for i in range(7):
        x = -0.375 + i * 0.125
        mid = (x, 0.783, 0.385)
        for piece in (kit.cyl(0.036, 0.382, 0.394, (x, 0.783), "z", 16, slot="enamel", bev=0.001),
                      kit.cyl(0.027, 0.394, 0.422, (x, 0.783), "z", 16, slot="plastic", bev=0.004),
                      c.box(x - 0.006, x + 0.006, 0.757, 0.809, 0.418, 0.430, slot="plastic", bev=0.003)):
            p.add("body", piece.rot_x(-a, mid))


def top(p):
    p.add("body", c.box(-HW, HW, TOP, TOP + 0.020, BACK, 0.385, slot="metal", bev=0.005))
    for i, x in enumerate((-0.300, 0.0, 0.300)):
        for z in (-0.165, 0.180):
            y = TOP + 0.020
            p.add("body", kit.lathe([(y, 0.105), (y + 0.006, 0.100), (y + 0.006, 0.070), (y + 0.002, 0.066)], (x, 0, z),
                                    "y", 18, slot="plastic", bev=0))
            p.add("body", kit.lathe([(y, 0.050), (y + 0.022, 0.048), (y + 0.022, 0.030), (y + 0.032, 0.028),
                                     (y + 0.034, 0.0)], (x, 0, z), "y", 16, slot="metal", bev=0))
        # one grate over the two burners of a column
        y0, y1 = TOP + 0.052, TOP + 0.070
        for dx in (-0.138, 0.138):
            p.add("body", c.box(x + dx - 0.008, x + dx + 0.008, y0, y1, -0.335, 0.350, slot="plastic", bev=0.003, seg=1))
            for z in (-0.320, 0.005, 0.335):
                p.add("body", c.box(x + dx - 0.010, x + dx + 0.010, TOP + 0.020, y0, z - 0.012, z + 0.012,
                                    slot="plastic", bev=0))
        for z in (-0.327, 0.005, 0.342):
            p.add("body", c.box(x - 0.138, x + 0.138, y0, y1, z - 0.008, z + 0.008, slot="plastic", bev=0.003, seg=1))
        for z in (-0.165, 0.180):
            for dx0, dx1 in ((-0.138, -0.030), (0.030, 0.138)):
                p.add("body", c.box(x + dx0, x + dx1, y0, y1 + 0.004, z - 0.007, z + 0.007, slot="plastic", bev=0.002, seg=1))
            for dz0, dz1 in ((-0.160, -0.030), (0.030, 0.160)):
                p.add("body", c.box(x - 0.007, x + 0.007, y0, y1 + 0.004, z + dz0, z + dz1, slot="plastic", bev=0.002, seg=1))


def backguard(p):
    p.add("body", c.box(-HW, HW, TOP + 0.020, 1.270, BACK, -0.360, slot="metal", bev=0.004))
    for x in (-0.455, 0.455):
        p.add("body", kit.prism([(-0.360, 1.160), (-0.360, 1.262), (-0.170, 1.262)], x - 0.008, x + 0.008,
                                slot="metal", bev=0.002, seg=1))
    for i in range(5):
        z = -0.340 + i * 0.042
        p.add("body", c.box(-0.470, 0.470, 1.262, 1.276, z, z + 0.026, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, 1.270, H, BACK, -0.375, slot="metal", bev=0.006))


def gas_range():
    p = c.Prop("gas_range", "gas_range")
    body(p)
    top(p)
    backguard(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.80, FRONT)
    p.col = [(-HW, HW, 0.0, TOP + 0.075, BACK, FRONT), (-HW, HW, TOP + 0.075, H, BACK, -0.170)]
    return p


BUILDERS = {"gas_range": gas_range}
