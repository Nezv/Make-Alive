"""The round dining table (S107 batch 24), not lootable: `table_round`. 1.00 x 0.76 x 1.00 m.

A round wooden top with a rounded, slightly overhanging edge and a fine inlaid ring, an apron collar, a turned central
pedestal (base block, vase, collar, column, capital) and four curved feet with metal caps."""
import math

import common as c
from common import kit

W, H, D = 1.00, 0.76, 1.00
HW = W / 2
TOP0 = 0.730
HT = H - 0.0025                 # the top's face; the inlay ring stands on it


def table_round():
    p = c.Prop("table_round", "table_round")
    p.add("body", kit.lathe([(TOP0, 0.0), (TOP0, 0.470), (TOP0 + 0.004, 0.488), (TOP0 + 0.014, 0.497), (HT - 0.008, 0.500),
                             (HT - 0.002, 0.494), (HT, 0.485), (HT, 0.0)], (0, 0, 0), "y", 64, slot="wood", bev=0))
    p.add("body", c.tube([(0.420 * math.cos(2 * math.pi * i / 64), HT + 0.0003, 0.420 * math.sin(2 * math.pi * i / 64))
                          for i in range(64)], 0.0022, 5, slot="plastic"))
    # the apron under the top, and the pedestal
    p.add("body", kit.lathe([(0.690, 0.215), (TOP0, 0.215), (TOP0, 0.205), (0.690, 0.205)], (0, 0, 0), "y", 32,
                            closed=True, slot="wood", bev=0))
    # the pedestal: base block, vase, collar, column, capital, in one turning
    p.add("body", kit.lathe([(0.045, 0.0), (0.045, 0.150), (0.060, 0.165), (0.100, 0.165), (0.118, 0.150), (0.132, 0.108),
                             (0.150, 0.082), (0.170, 0.074), (0.200, 0.080), (0.230, 0.066), (0.300, 0.048),
                             (0.345, 0.058), (0.360, 0.048), (0.470, 0.046), (0.540, 0.050), (0.560, 0.064),
                             (0.590, 0.050), (0.640, 0.046), (0.660, 0.060), (0.680, 0.095), (0.705, 0.135),
                             (0.722, 0.150), (TOP0, 0.140)], (0, 0, 0), "y", 28, slot="wood", bev=0))
    # a metal collar at the foot of the column
    p.add("body", kit.lathe([(0.205, 0.084), (0.213, 0.092), (0.225, 0.092), (0.232, 0.080)], (0, 0, 0), "y", 24,
                            slot="metal", bev=0.0008))
    # four feet, curved out to the corners: a side-plane path swung round
    for i in range(4):
        a = math.radians(45 + 90 * i)
        foot = kit.sweep([(0.100, 0.115), (0.170, 0.088, 0.10), (0.285, 0.052, 0.12), (0.395, 0.032, 0.05),
                          (0.440, 0.026)], 0.060, 0.050, x=0.0, slot="wood", bev=0.002, seg=1)
        cap = c.box(-0.033, 0.033, 0.0, 0.010, 0.415, 0.447, slot="metal", bev=0.002, seg=1)
        for q in (foot, cap):
            q.rot("Y", a - math.pi / 2)
            p.add("body", q)
    p.anchors["front"] = (0.0, 0.0, HW + 0.50)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, TOP0, H, -HW, HW), (-0.14, 0.14, 0.0, TOP0, -0.14, 0.14), (-0.31, 0.31, 0.0, 0.10, -0.31, 0.31)]
    return p


BUILDERS = {"table_round": table_round}
