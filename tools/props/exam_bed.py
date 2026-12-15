"""The examination bed (S107 batch 34), not lootable: `exam_bed`. 0.76 x 1.05 x 1.95 m.

Free standing in the triage and exam rooms, head at the back (-z): a padded top in two sections, the head section
raised on its hinge with the support strut under it, a paper roll across the head end with a sheet trailing down the
raised section, all on a steel underframe with splayed end legs, a stretcher bar, foot pads and the height crank
at the side."""
import math

import common as c
from common import kit

W, H, D = 0.76, 1.05, 1.95
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.680                       # the flat section's top face
PAD_T = 0.075
HINGE_Z = -0.320                  # where the raised head section hinges
HEAD_ANG = 0.62                   # how far it is raised (rotation about x)


def frame(p):
    # end legs, splayed a little, with foot pads; a stretcher bar low between them
    for zc in (-0.780, 0.780):
        for sx in (-1, 1):
            x = sx * 0.250
            leg = c.box(x - 0.026, x + 0.026, 0.030, 0.560, zc - 0.026, zc + 0.026, slot="metal", bev=0.004)
            p.add("body", leg.rot("Z", -sx * 0.08, (x, 0.030, zc)))
            p.add("body", c.box(x - 0.055, x + 0.055, 0.0, 0.032, zc - 0.065, zc + 0.065, slot="plastic", bev=0.006))
            p.add("body", c.box(x - 0.034, x + 0.034, 0.470, 0.560, zc - 0.034, zc + 0.034, slot="metal", bev=0.003))
        p.add("body", kit.cyl(0.017, -0.250, 0.250, (0.190, zc), "x", 12, slot="metal", bev=0.001))
    # the deck rails the pads rest on, and the hinge knuckles between the sections
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.255, sx * 0.305))
        p.add("body", c.box(x0, x1, 0.540, TOP - PAD_T, BACK + 0.060, FRONT - 0.060, slot="metal", bev=0.004))
    p.add("body", c.box(-0.260, 0.260, 0.545, 0.585, HINGE_Z - 0.030, HINGE_Z + 0.030, slot="plastic", bev=0.003))
    for x in (-0.200, 0.0, 0.200):
        p.add("body", kit.cyl(0.020, x - 0.035, x + 0.035, (TOP - PAD_T - 0.010, HINGE_Z), "x", 12,
                              slot="metal", bev=0.001))
    # the support strut under the raised head section, from the deck to its underside
    strut = c.box(-0.020, 0.020, 0.560, 0.800, HINGE_Z - 0.120, HINGE_Z - 0.085, slot="metal", bev=0.002, seg=1)
    p.add("body", strut.rot("X", -0.45, (0.0, 0.560, HINGE_Z - 0.100)))
    # the height crank on the right side, its wheel in the x-y plane
    p.add("body", kit.cyl(0.013, 0.305, 0.365, (0.430, 0.420), "x", 10, slot="metal", bev=0.001))
    rim = [(0.365 + 0.002, 0.430 + 0.058 * math.cos(2 * math.pi * i / 12),
            0.420 + 0.058 * math.sin(2 * math.pi * i / 12)) for i in range(12)]
    p.add("body", c.tube(rim, 0.008, 8, closed=True, slot="plastic"))
    p.add("body", kit.cyl(0.011, 0.360, 0.375, (0.430, 0.420), "x", 10, slot="plastic", bev=0.001))


def pad(p, z0, z1, raised=False):
    # one padded section: a vinyl top over a thin base board, its piping along the top edges
    base = c.box(-0.320, 0.320, TOP - PAD_T - 0.022, TOP - PAD_T, z0, z1, slot="plastic", bev=0.005, seg=1)
    top = c.soft_box((0.640, PAD_T, z1 - z0), 0.030, flat=(5, 1, 8), round_=2, slot="fabric")
    top.move(0.0, TOP - PAD_T / 2, (z0 + z1) / 2)
    pieces = [base, top]
    if raised:
        pieces = [q.rot("X", HEAD_ANG, (0.0, TOP - PAD_T, HINGE_Z)) for q in pieces]
    p.add("body", *pieces)


def paper(p):
    # the roll across the head end and the sheet trailing down the raised section
    p.add("body", kit.cyl(0.055, -0.290, 0.290, (0.880, BACK + 0.110), "x", 18, slot="enamel", bev=0.002))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.290, sx * 0.330))
        p.add("body", c.box(x0, x1, 0.800, 0.900, BACK + 0.075, BACK + 0.115, slot="metal", bev=0.003))
    sheet = c.box(-0.260, 0.260, TOP + 0.004, TOP + 0.010, HINGE_Z - 0.560, HINGE_Z + 0.020, slot="paper",
                  bev=0.001, seg=1)
    p.add("body", sheet.rot("X", HEAD_ANG, (0.0, TOP, HINGE_Z)))


def exam_bed():
    p = c.Prop("exam_bed", "exam_bed")
    frame(p)
    pad(p, HINGE_Z + 0.015, FRONT - 0.030)
    pad(p, BACK + 0.105, HINGE_Z - 0.015, raised=True)
    paper(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.68, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"exam_bed": exam_bed}
