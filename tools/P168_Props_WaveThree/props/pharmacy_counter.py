"""The pharmacy counter (S107 batch 37), not lootable: `pharmacy_counter`. 2.00 x 1.46 x 0.70 m.

Free standing as the serving counter of the hospital pharmacy, customer side to
the front (+z). A panelled cabinet base under a thick overhanging worktop, a
riser shelf along the back of the top carrying a row of medicine bottles, and a
framed transaction screen in the middle of the top with a speaking gap under it
and a pass ledge. Prescription forms lie on the worktop at the left."""
import math

import common as c
from common import kit

W, H, D = 2.00, 1.46, 0.70
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.97


def base(p):
    p.add("body", c.box(-0.960, 0.960, 0.0, 0.090, -0.300, 0.280, slot="plastic", bev=0.004))
    p.add("body", c.box(-0.980, 0.980, 0.090, 0.920, -0.310, 0.300, slot="enamel", bev=0.006))
    # the frieze along the front top of the cabinet, with a plain plate on it
    p.add("body", c.box(-0.980, 0.980, 0.845, 0.920, 0.300, 0.320, slot="enamel", bev=0.003, seg=1))
    p.add("body", c.box(-0.360, 0.360, 0.858, 0.907, 0.320, 0.326, slot="paper", bev=0.001, seg=1))
    # three cabinet doors on the front, framed panels with bar handles
    for cx in (-0.640, 0.0, 0.640):
        x0, x1 = cx - 0.290, cx + 0.290
        p.add("body", c.box(x0, x1, 0.160, 0.830, 0.300, 0.318, slot="wood", bev=0.003, seg=1))
        prof = [(0.0, 0.318), (0.005, 0.330), (0.030, 0.330), (0.035, 0.318)]
        p.add("body", c.frame_loft(x0 + 0.045, x1 - 0.045, 0.230, 0.760, prof, slot="wood", cap=True, bev=0.001))
        p.add("body", kit.cyl(0.008, cx - 0.090, cx + 0.090, (0.790, 0.338), "x", 10, slot="metal", bev=0.001))
        for dx in (-0.075, 0.075):
            p.add("body", c.box(cx + dx - 0.007, cx + dx + 0.007, 0.782, 0.798, 0.318, 0.340, slot="metal",
                                bev=0.001, seg=1))
    # end panels on the flanks
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.960, s * 0.980))
        p.add("body", c.box(x0, x1, 0.200, 0.800, -0.240, 0.230, slot="wood", bev=0.002, seg=1))


def top_and_shelf(p):
    p.add("body", c.box(-HW, HW, 0.920, TOP, -0.330, 0.330, slot="wood", bev=0.008))
    # the riser shelf along the back of the worktop
    p.add("body", c.box(-0.950, 0.950, 1.065, 1.095, -0.330, -0.165, slot="wood", bev=0.005))
    for x in (-0.900, 0.0, 0.900):
        p.add("body", c.box(x - 0.015, x + 0.015, TOP, 1.065, -0.325, -0.180, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.950, 0.950, 1.095, 1.110, -0.330, -0.318, slot="metal", bev=0.002, seg=1))


def bottle(p, x, h, r):
    y = 1.095
    p.add("body", kit.cyl(r, y, y + h - 0.025, (x, -0.248), "y", 18, slot="enamel", bev=0.002))
    p.add("body", kit.cyl(r * 0.58, y + h - 0.028, y + h - 0.004, (x, -0.248), "y", 14, slot="enamel", bev=0.001))
    p.add("body", kit.cyl(r * 0.66, y + h - 0.004, y + h, (x, -0.248), "y", 14, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(r + 0.0015, y + h * 0.30, y + h * 0.62, (x, -0.248), "y", 18, slot="paper", bev=0))


def bottles(p):
    heights = (0.150, 0.185, 0.135, 0.170, 0.145, 0.190, 0.140, 0.165)
    radii = (0.042, 0.038, 0.045, 0.036, 0.041, 0.037, 0.044, 0.039)
    for i, (h, r) in enumerate(zip(heights, radii)):
        bottle(p, -0.770 + i * 0.220, h, r)


def screen(p):
    z = 0.180
    for x in (-0.520, 0.520):
        p.add("body", kit.cyl(0.012, TOP, 1.430, (x, z), "y", 12, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.030, TOP, TOP + 0.010, (x, z), "y", 14, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.011, -0.520, 0.520, (1.430, z), "x", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.011, -0.520, 0.520, (1.125, z), "x", 12, slot="metal", bev=0.001))
    p.add("body", c.box(-0.505, 0.505, 1.135, 1.420, z - 0.005, z + 0.005, slot="enamel", bev=0.001, seg=1))
    # the pass ledge under the speaking gap, and the counter's working side clear
    p.add("body", c.box(-0.450, 0.450, TOP, TOP + 0.014, 0.100, 0.300, slot="metal", bev=0.003, seg=1))


def forms(p):
    y = TOP
    for i, turn in enumerate((0.06, -0.05, 0.12)):
        sheet = c.box(-0.880, -0.580, y + i * 0.0022, y + i * 0.0022 + 0.002, -0.030, 0.240, slot="paper",
                      bev=0.0005, seg=1)
        p.add("body", sheet.rot("Y", turn, (-0.730, y, 0.105)))
    pen = kit.cyl(0.006, -0.830, -0.660, (y + 0.010, 0.150), "x", 10, slot="plastic", bev=0.001)
    p.add("body", pen.rot("Y", 0.5, (-0.745, y + 0.010, 0.150)))
    # a small tray of bottles ready on the right of the worktop
    p.add("body", c.box(0.580, 0.860, y, y + 0.018, -0.060, 0.180, slot="metal", bev=0.003, seg=1))
    for x, h in ((0.650, 0.110), (0.730, 0.135), (0.800, 0.100)):
        p.add("body", kit.cyl(0.030, y + 0.018, y + 0.018 + h - 0.018, (x, 0.060), "y", 16, slot="enamel", bev=0.001))
        p.add("body", kit.cyl(0.019, y + h, y + h + 0.014, (x, 0.060), "y", 12, slot="plastic", bev=0.001))


def pharmacy_counter():
    p = c.Prop("pharmacy_counter", "pharmacy_counter")
    base(p)
    top_and_shelf(p)
    bottles(p)
    screen(p)
    forms(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.80, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pharmacy_counter": pharmacy_counter}
