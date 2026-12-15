"""The hospital beam weighing scale (S107 batch 39), not lootable: `weighing_scale`. 0.56 x 1.92 x 0.52 m.

A low enamel platform with a dark tread mat on levelling feet, a column at the
back carrying the horizontal graduated beam with its sliding counterweight, and
a tall height rod at the left end with a forward measuring arm: the scale a
patient stands on in triage and exam rooms."""
import math

import common as c
from common import kit

W, H, D = 0.56, 1.92, 0.52
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BEAM_Y = 1.01


def platform(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.026, 0.0, 0.045, (sx * 0.150, sz * 0.150 + 0.010), "y", 12, slot="plastic",
                                  bev=0.002))
    p.add("body", c.box(-0.200, 0.200, 0.040, 0.102, -0.220, 0.240, slot="enamel", bev=0.008, seg=2))
    p.add("body", c.box(-0.168, 0.168, 0.102, 0.114, -0.180, 0.205, slot="plastic", bev=0.003, seg=1))
    # tread ribs across the mat and a metal toe strip at the front edge
    for i in range(6):
        z = -0.145 + i * 0.058
        p.add("body", c.box(-0.150, 0.150, 0.114, 0.118, z - 0.007, z + 0.007, slot="fabric", bev=0.001, seg=1))
    p.add("body", c.box(-0.200, 0.200, 0.058, 0.082, 0.238, 0.246, slot="metal", bev=0.002, seg=1))


def column_and_beam(p):
    p.add("body", c.box(-0.048, 0.048, 0.100, 1.020, -0.240, -0.168, slot="enamel", bev=0.006, seg=2))
    p.add("body", c.box(-0.060, 0.060, 0.100, 0.180, -0.252, -0.160, slot="metal", bev=0.004, seg=1))
    # the spirit-level bubble on the column front
    p.add("body", kit.cyl(0.011, -0.168, -0.160, (0.0, 0.300), "z", 12, slot="enamel", bev=0.001))
    p.add("body", kit.cyl(0.005, -0.160, -0.157, (0.0, 0.300), "z", 8, slot="plastic", bev=0))
    # the beam, with graduation ticks standing just proud of its front face
    p.add("body", c.box(-0.235, 0.255, BEAM_Y - 0.028, BEAM_Y + 0.028, -0.208, -0.164, slot="metal", bev=0.003, seg=1))
    for i in range(11):
        x = -0.190 + i * 0.040
        tall = 0.026 if i % 5 == 0 else 0.016
        p.add("body", c.box(x - 0.002, x + 0.002, BEAM_Y - tall / 2, BEAM_Y + tall / 2, -0.164, -0.161,
                            slot="plastic", bev=0, seg=1))
    # the sliding counterweight with its pointer, and fixed discs at the right end
    p.add("body", c.box(0.045, 0.125, BEAM_Y + 0.028, BEAM_Y + 0.092, -0.232, -0.140, slot="plastic", bev=0.005))
    p.add("body", c.box(0.080, 0.090, BEAM_Y - 0.040, BEAM_Y + 0.028, -0.200, -0.172, slot="plastic", bev=0.002, seg=1))
    for i, r in enumerate((0.034, 0.028, 0.022)):
        p.add("body", kit.cyl(r, -0.172 + i * 0.004, -0.148 + i * 0.004, (0.210, BEAM_Y + 0.010), "z", 16,
                              slot="metal", bev=0.001))
    # the beam's left pivot housing
    p.add("body", kit.cyl(0.024, -0.216, -0.156, (-0.215, BEAM_Y), "z", 14, slot="plastic", bev=0.002))


def height_rod(p):
    x, z = -0.215, -0.190
    p.add("body", kit.cyl(0.009, 1.020, 1.895, (x, z), "y", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.016, 1.885, 1.910, (x, z), "y", 12, slot="plastic", bev=0.002))
    # graduation ticks on the rod's front
    for i in range(9):
        y = 1.10 + i * 0.095
        p.add("body", c.box(x - 0.002, x + 0.002, y, y + 0.007, z + 0.008, z + 0.011, slot="plastic", bev=0, seg=1))
    # the sliding head and its forward measuring arm over the platform
    p.add("body", c.box(x - 0.036, x + 0.036, 1.520, 1.585, z - 0.032, z + 0.030, slot="plastic", bev=0.004))
    p.add("body", c.box(x - 0.012, x + 0.012, 1.545, 1.572, z + 0.028, 0.145, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(x - 0.030, x + 0.030, 1.500, 1.575, 0.140, 0.152, slot="enamel", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.010, x - 0.050, x - 0.036, (1.552, z), "x", 10, slot="plastic", bev=0.001))


def weighing_scale():
    p = c.Prop("weighing_scale", "weighing_scale")
    platform(p)
    column_and_beam(p)
    height_rod(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, BEAM_Y, -0.140)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"weighing_scale": weighing_scale}
