"""The mobile X-ray machine (S107 batch 40), not lootable: `xray_machine`. 0.75 x 1.75 x 0.95 m.

Free standing in the hospital imaging room beside the xray_table: a wheeled base with castors and bumpers, a tall
column at the back carrying a forward arm, and the tube head hanging from the arm's end with its collimator cone
pointed down at the table. A control panel with dials on the column's front and a handle grip on the arm make it
read as the radiography unit, not a surgical light or a monitor stand."""
import math

import common as c
from common import kit

W, H, D = 0.75, 1.75, 0.95
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BASE_T = 0.180                    # the top of the wheeled base
COL_Z = -0.300                    # the column's centre, towards the back
HEAD_Z = 0.180                    # the tube head, swung out over the table


def xray_machine():
    p = c.Prop("xray_machine", "xray_machine")
    # the base: a chamfered plinth on four castors, bumpers all round
    p.add("body", c.box(-0.360, 0.360, 0.075, BASE_T, -0.450, 0.450, slot="enamel", bev=0.008, seg=2))
    p.add("body", c.box(-0.330, 0.330, BASE_T, BASE_T + 0.025, -0.420, 0.420, slot="plastic", bev=0.004, seg=1))
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.290, sz * 0.370
            wheel = kit.cyl(0.038, x - 0.020, x + 0.020, (0.038, z), "x", 14, slot="plastic", bev=0.001)
            p.add("body", wheel)
            p.add("body", c.box(x - 0.032, x + 0.032, 0.055, 0.100, z - 0.014, z + 0.014, slot="metal", bev=0.002, seg=1))
            p.add("body", kit.cyl(0.011, x - 0.026, x + 0.026, (0.038, z), "x", 8, slot="metal", bev=0))
    for s in (-1, 1):
        p.add("body", c.box(-0.300, 0.300, 0.095, 0.140, s * 0.450 - (0.0 if s > 0 else 0.022),
                            s * 0.450 + (0.022 if s > 0 else 0.0), slot="fabric", bev=0.004, seg=1))
    # the column at the back, with a bellows section and a side counterweight box
    p.add("body", c.box(-0.200, 0.200, BASE_T, 1.520, COL_Z - 0.160, COL_Z + 0.160, slot="enamel", bev=0.006, seg=2))
    p.add("body", c.box(-0.170, 0.170, BASE_T + 0.020, 0.520, COL_Z + 0.160, COL_Z + 0.180, slot="plastic",
                        bev=0.002, seg=1))
    for i in range(3):
        y = 1.150 + i * 0.090
        p.add("body", c.box(-0.205, 0.205, y, y + 0.030, COL_Z - 0.165, COL_Z + 0.165, slot="fabric", bev=0.002, seg=1))
    p.add("body", c.box(-0.230, -0.195, 1.300, 1.650, COL_Z - 0.120, COL_Z + 0.120, slot="metal", bev=0.004, seg=1))
    # the control panel on the column's front: enamel face, dials, buttons and a small screen slot
    pz = COL_Z + 0.180
    p.add("body", c.box(-0.150, 0.150, 0.980, 1.380, pz, pz + 0.030, slot="plastic", bev=0.005, seg=1))
    p.add("body", c.box(-0.125, 0.125, 1.230, 1.345, pz + 0.030, pz + 0.034, slot="enamel", bev=0.001, seg=1))
    for i, x in enumerate((-0.075, 0.0, 0.075)):
        p.add("body", kit.cyl(0.026 if i == 1 else 0.020, pz + 0.030, pz + 0.055, (x, 1.080), "z", 16,
                              slot="metal" if i == 1 else "plastic", bev=0.001))
    for i, x in enumerate((-0.055, 0.000, 0.055)):
        p.add("body", kit.cyl(0.011, pz + 0.030, pz + 0.048, (x, 1.170), "z", 10,
                              slot=("fabric", "paper", "plastic")[i], bev=0.001))
    p.add("body", c.box(-0.100, 0.100, 1.000, 1.030, pz + 0.030, pz + 0.040, slot="metal", bev=0.001, seg=1))
    # the arm reaching forward from the column top, with its grip handle and the head's yoke
    p.add("body", c.box(-0.140, 0.140, 1.560, 1.720, COL_Z - 0.140, HEAD_Z, slot="enamel", bev=0.006, seg=2))
    p.add("body", c.box(-0.150, 0.150, 1.720, 1.750, COL_Z - 0.050, HEAD_Z - 0.080, slot="plastic", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.055, -0.150, 0.150, (1.640, COL_Z), "x", 16, slot="metal", bev=0.002))   # pivot drum
    p.add("body", kit.cyl(0.016, -0.130, 0.130, (1.520, HEAD_Z - 0.020), "x", 10, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.020, HEAD_Z - 0.140, HEAD_Z + 0.100, (0.0, 1.470), "z", 12, slot="plastic", bev=0.002))
    for x in (-0.150, 0.150):
        x0, x1 = sorted((x - 0.004, x + 0.004))
        p.add("body", c.box(x0, x1, 1.460, 1.520, HEAD_Z - 0.010, HEAD_Z + 0.010, slot="metal", bev=0.001, seg=1))
    # the tube head hanging at the arm's end: housing, handles, collimator cone down
    p.add("body", kit.cyl(0.030, 1.470, 1.575, (0.0, HEAD_Z), "y", 12, slot="metal", bev=0.001))
    p.add("body", c.box(-0.170, 0.170, 1.300, 1.480, HEAD_Z - 0.130, HEAD_Z + 0.130, slot="enamel", bev=0.010, seg=2))
    p.add("body", c.box(-0.120, 0.120, 1.480, 1.500, HEAD_Z - 0.080, HEAD_Z + 0.080, slot="plastic", bev=0.002, seg=1))
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.013, HEAD_Z + sx * 0.130, HEAD_Z + sx * 0.210, (0.0, 1.390), "z", 10,
                              slot="plastic", bev=0.001))
        p.add("body", kit.cyl(0.013, 1.360, 1.470, (0.0, HEAD_Z + sx * 0.205), "y", 10, slot="plastic", bev=0.001))
    cone = kit.lathe([(0.0, 0.068), (0.030, 0.078), (0.120, 0.108), (0.175, 0.128)], (0, 1.100, HEAD_Z), "y", 20,
                     slot="metal", bev=0.001)
    p.add("body", cone)
    p.add("body", kit.cyl(0.050, 1.093, 1.103, (0.0, HEAD_Z), "y", 16, slot="plastic", bev=0))
    # trailing flex from the column base to the floor at the back
    p.add("body", c.tube([(0.0, 0.420, COL_Z - 0.160), (0.060, 0.180, -0.440), (0.030, 0.015, -0.455)], 0.009, 8,
                         closed=False, slot="plastic"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 1.20, COL_Z + 0.220)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"xray_machine": xray_machine}
