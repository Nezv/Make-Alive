"""The examination table (S107 batch 42), not lootable: `exam_table`. 1.90 x 1.06 x 0.72 m.

Free standing in the military medical bay, its long side to the front: a padded top in two sections, the head
section at the left raised on its hinge with the support strut under it and a paper roll behind it feeding a sheet
over the pad, all on a square-tube steel frame with stretchers, a drawer under the front edge and a step plate low
at the front. The flat pad and the raised back read as an exam table, not a bed: no pillow end, no paper roll
across the head of a bed frame."""
import math

import common as c
from common import kit

W, H, D = 1.90, 1.06, 0.72
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.700                       # the underside of the pads' base boards
PAD = 0.790                       # the top face of the flat pad
HINGE_X = -0.180                  # where the raised head section hinges (a line along z)
HEAD_ANG = -0.38                  # raised: the head end goes up (rotation about z)
HEAD_LEN = 0.680


def frame(p):
    # four square-tube legs with foot pads, stretchers between them low down
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.820, sz * 0.280
            p.add("body", c.box(x - 0.056, x + 0.056, 0.0, 0.030, z - 0.056, z + 0.056, slot="plastic", bev=0.005))
            p.add("body", c.box(x - 0.027, x + 0.027, 0.030, TOP, z - 0.027, z + 0.027, slot="metal", bev=0.003))
    for sz in (-1, 1):
        p.add("body", c.box(-0.820, 0.820, 0.150, 0.200, sz * 0.280 - 0.020, sz * 0.280 + 0.020, slot="metal",
                            bev=0.002, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.800, sx * 0.840))
        p.add("body", c.box(x0, x1, 0.150, 0.200, -0.280, 0.280, slot="metal", bev=0.002, seg=1))
    # apron rails under the pad, front and back and across the ends
    for z0, z1 in ((0.245, 0.300), (-0.300, -0.245)):
        p.add("body", c.box(-0.850, 0.850, TOP - 0.120, TOP, z0, z1, slot="metal", bev=0.002, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.795, sx * 0.850))
        p.add("body", c.box(x0, x1, TOP - 0.120, TOP, -0.245, 0.245, slot="metal", bev=0.002, seg=1))
    # the support strut under the raised section, from the front-back centre rail to its underside
    p.add("body", c.tube([(-0.300, TOP - 0.080, 0.0), (-0.440, TOP + 0.050, 0.0), (-0.560, TOP + 0.120, 0.0)],
                         0.017, 10, closed=False, slot="metal"))
    # hinge knuckles between the sections
    for z in (-0.200, 0.0, 0.200):
        p.add("body", kit.cyl(0.019, z - 0.035, z + 0.035, (HINGE_X, TOP + 0.012), "z", 12, slot="metal", bev=0.001))
    # the step plate at the front, low between the front legs, on two arms out of them
    for x in (0.360, 0.660):
        p.add("body", c.box(x - 0.022, x + 0.022, 0.110, 0.150, 0.260, 0.340, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(0.300, 0.720, 0.140, 0.170, 0.300, FRONT, slot="plastic", bev=0.004, seg=1))
    for i in range(4):
        x = 0.340 + i * 0.105
        p.add("body", c.box(x - 0.030, x + 0.030, 0.170, 0.176, 0.312, 0.348, slot="fabric", bev=0.001, seg=1))


def drawer(p):
    # the drawer front under the flat pad's front edge, in tiles aligned on its pull handle
    xs = (0.010, 0.300, 0.520, 0.740)
    ys = (0.475, 0.545, 0.595, 0.665)
    for i in range(3):
        for j in range(3):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], 0.300, 0.318, slot="enamel", bev=0.001, seg=1))
    p.add("body", c.box(0.300, 0.520, 0.560, 0.580, 0.336, 0.352, slot="metal", bev=0.003, seg=1))
    for x in (0.325, 0.495):
        p.add("body", kit.cyl(0.009, 0.318, 0.340, (x, 0.570), "z", 10, slot="metal", bev=0.001))
    p.add("body", c.disc((0.410, 0.525, 0.319), "+z", 0.011, 12, slot="plastic"))


def pads(p):
    # the flat section: a base board and the pad on it, in three tiles along its length
    p.add("body", c.box(HINGE_X + 0.020, 0.920, TOP, TOP + 0.025, -0.325, 0.325, slot="plastic", bev=0.003, seg=1))
    for x0, x1 in ((-0.140, 0.210), (0.210, 0.560), (0.560, 0.900)):
        p.add("body", c.box(x0, x1, TOP + 0.025, PAD, -0.315, 0.315, slot="fabric", bev=0.008, seg=2))
    # the raised head section, drawn flat then swung up about the hinge line
    base = c.box(HINGE_X - HEAD_LEN - 0.020, HINGE_X - 0.020, TOP, TOP + 0.025, -0.325, 0.325, slot="plastic",
                 bev=0.003, seg=1)
    p.add("body", base.rot("Z", HEAD_ANG, (HINGE_X, TOP, 0.0)))
    for x0, x1 in ((-0.840, -0.610), (-0.610, -0.380), (-0.380, -0.220)):
        pad = c.box(x0, x1, TOP + 0.025, PAD, -0.315, 0.315, slot="fabric", bev=0.008, seg=2)
        p.add("body", pad.rot("Z", HEAD_ANG, (HINGE_X, TOP, 0.0)))


def paper(p):
    # the roll across the head end, on two brackets rising behind the raised pad
    for sz in (-1, 1):
        z0, z1 = sorted((sz * 0.285, sz * 0.325))
        p.add("body", c.box(-0.915, -0.875, TOP - 0.040, 1.045, z0, z1, slot="metal", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.056, -0.285, 0.285, (-0.885, 1.000), "z", 20, slot="enamel", bev=0.002))
    for sz in (-1, 1):
        z0, z1 = sorted((sz * 0.285, sz * 0.340))
        p.add("body", kit.cyl(0.020, z0, z1, (-0.885, 1.000), "z", 12, slot="plastic", bev=0.001))
    # the sheet: over the raised pad, trailing a little onto the flat one, in tiles along its length
    for x0, x1 in ((-0.820, -0.600), (-0.600, -0.380), (-0.380, -0.160)):
        sheet = c.box(x0, x1, PAD + 0.002, PAD + 0.007, -0.270, 0.270, slot="paper", bev=0, seg=1)
        p.add("body", sheet.rot("Z", HEAD_ANG, (HINGE_X, PAD, 0.0)))
    for x0, x1 in ((-0.160, 0.060), (0.060, 0.280)):
        p.add("body", c.box(x0, x1, PAD + 0.002, PAD + 0.007, -0.270, 0.270, slot="paper", bev=0, seg=1))


def exam_table():
    p = c.Prop("exam_table", "exam_table")
    frame(p)
    drawer(p)
    pads(p)
    paper(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.20, PAD, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"exam_table": exam_table}
