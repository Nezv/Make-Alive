"""The operating table (S107 batch 37), not lootable: `operating_table`. 0.92 x 1.04 x 2.14 m.

Free standing in the operating room, head at the back (-z). A narrow segmented
surgical top (head, back, seat and a split leg section) on a steel frame over a
telescoping centre column and a low mobile base on castors. Side accessory rails
run along both flanks, arm boards are clamped out sideways over the back section,
patient straps lie across the pads, a head cushion sits on the head section, and
the handset hangs on the right rail with its cord down to the column."""
import math

import common as c
from common import kit

W, H, D = 0.92, 1.04, 2.14
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PAD_Y = 0.930                          # centre of the pad tops' layer
FRAME_Y = 0.860                        # underside of the pad base boards


def castor(p, x, z):
    p.add("body", kit.cyl(0.055, x - 0.021, x + 0.021, (0.055, z), "x", 18, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.011, x - 0.031, x + 0.031, (0.055, z), "x", 10, slot="metal", bev=0))
    for dx in (-0.028, 0.028):
        p.add("body", c.box(x + dx - 0.004, x + dx + 0.004, 0.060, 0.120, z - 0.030, z + 0.030, slot="metal",
                            bev=0.001, seg=1))
    p.add("body", kit.cyl(0.016, 0.110, 0.175, (x, z), "y", 12, slot="metal", bev=0.001))


def base(p):
    for x in (-0.240, 0.240):
        for z in (-0.500, 0.500):
            castor(p, x, z)
    p.add("body", c.box(-0.300, 0.300, 0.045, 0.095, -0.620, 0.620, slot="plastic", bev=0.006))
    p.add("body", c.box(-0.260, 0.260, 0.095, 0.200, -0.550, 0.550, slot="enamel", bev=0.008))
    for z in (-0.620, 0.620):
        z0, z1 = sorted((z - 0.025, z + 0.025))
        p.add("body", c.box(-0.300, 0.300, 0.045, 0.095, z0, z1, slot="metal", bev=0.002, seg=1))
    # the telescoping column: fat outer shroud, slimmer inner lift, collar between
    p.add("body", c.box(-0.190, 0.190, 0.200, 0.520, -0.280, 0.280, slot="enamel", bev=0.010))
    p.add("body", c.box(-0.200, 0.200, 0.500, 0.560, -0.290, 0.290, slot="plastic", bev=0.006))
    p.add("body", c.box(-0.150, 0.150, 0.540, FRAME_Y, -0.220, 0.220, slot="metal", bev=0.008))
    # the control panel on the foot face of the shroud, with three buttons
    p.add("body", c.box(-0.120, 0.120, 0.320, 0.470, 0.280, 0.298, slot="plastic", bev=0.004))
    for x in (-0.065, 0.0, 0.065):
        p.add("body", kit.cyl(0.013, 0.298, 0.314, (x, 0.395), "z", 12, slot="enamel", bev=0.001))
    p.add("body", c.box(-0.045, 0.045, 0.345, 0.365, 0.298, 0.304, slot="metal", bev=0.001, seg=1))


def pad(p, x0, x1, z0, z1):
    p.add("body", c.box(x0, x1, FRAME_Y - 0.005, FRAME_Y + 0.030, z0, z1, slot="plastic", bev=0.004, seg=1))
    top = c.soft_box((x1 - x0, 0.090, z1 - z0), 0.030, flat=(6, 1, max(2, int((z1 - z0) * 8))), round_=2,
                     slot="fabric")
    p.add("body", top.move((x0 + x1) / 2, PAD_Y, (z0 + z1) / 2))


def top_and_pads(p):
    p.add("body", c.box(-0.280, 0.280, 0.800, FRAME_Y, -1.000, 1.000, slot="metal", bev=0.006))
    for x0, x1, z0, z1 in ((-0.290, 0.290, -1.040, -0.740),      # head
                           (-0.290, 0.290, -0.720, -0.180),      # back
                           (-0.290, 0.290, -0.160, 0.280),       # seat
                           (-0.290, -0.020, 0.300, 1.040),       # leg, split
                           (0.020, 0.290, 0.300, 1.040)):
        pad(p, x0, x1, z0, z1)
    # gaps between sections show the steel deck and the hinge barrels at each joint
    for z in (-0.730, -0.170, 0.290):
        p.add("body", kit.cyl(0.016, -0.200, 0.200, (FRAME_Y + 0.012, z), "x", 12, slot="metal", bev=0.001))
    # the head cushion on the head section
    head = c.soft_box((0.340, 0.050, 0.240), 0.020, flat=(4, 1, 3), round_=2, slot="fabric")
    p.add("body", head.move(0.0, 0.995, -0.890))
    # patient straps across the back and seat sections, their ends dropping to the frame
    for z in (-0.450, 0.050):
        p.add("body", c.box(-0.310, 0.310, 0.972, 0.982, z - 0.035, z + 0.035, slot="plastic", bev=0.002, seg=1))
        for s in (-1, 1):
            p.add("body", c.box(min(s * 0.295, s * 0.318), max(s * 0.295, s * 0.318), 0.905, 0.978,
                                z - 0.035, z + 0.035, slot="plastic", bev=0.002, seg=1))


def rails_and_boards(p):
    for s in (-1, 1):
        x = s * 0.320
        p.add("body", kit.cyl(0.011, -0.660, 0.660, (x, 0.820), "z", 12, slot="metal", bev=0.001))
        for z in (-0.500, 0.0, 0.500):
            p.add("body", c.box(min(x - 0.032, s * 0.270), max(x + 0.006, s * 0.290), 0.790, 0.845,
                                z - 0.025, z + 0.025, slot="plastic", bev=0.002, seg=1))
        # the arm board clamped out sideways over the back section, on its bracket
        board = c.soft_box((0.170, 0.035, 0.560), 0.014, flat=(2, 1, 6), round_=2, slot="fabric")
        p.add("body", board.move(s * 0.365, 0.905, -0.450))
        for z in (-0.620, -0.280):
            p.add("body", c.box(min(s * 0.280, s * 0.370), max(s * 0.280, s * 0.370), 0.845, 0.888,
                                z - 0.020, z + 0.020, slot="metal", bev=0.002, seg=1))
    # the pendant handset clipped to the right rail, cord down to the column
    p.add("body", c.box(0.325, 0.360, 0.700, 0.785, 0.330, 0.480, slot="plastic", bev=0.006))
    for z in (0.365, 0.405, 0.445):
        p.add("body", kit.cyl(0.009, 0.725, 0.740, (0.342, z), "y", 10, slot="enamel", bev=0.001))
    cord = c.tube([(0.340, 0.700, 0.405), (0.300, 0.620, 0.360), (0.230, 0.560, 0.270), (0.180, 0.540, 0.230)],
                  0.004, 6, closed=False, slot="plastic")
    p.add("body", cord)


def operating_table():
    p = c.Prop("operating_table", "operating_table")
    base(p)
    top_and_pads(p)
    rails_and_boards(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (HW, 0.82, 0.30)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"operating_table": operating_table}
