"""The overbed table (S107 batch 37), not lootable: `overbed_table`. 0.90 x 1.10 x 0.42 m.

Free standing beside a hospital bed, its low feet sliding under the bed. The
tray top spans across the bed on a lip all round, carried at its right-hand end
by a telescoping column; the column drops to a cross bar whose two feet run out
to the left under the bed on small castors. A book and a cup sit on the tray."""
import math

import common as c
from common import kit

W, H, D = 0.90, 1.10, 0.42
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP_Y = 1.000


def wheel(p, x, z):
    p.add("body", kit.cyl(0.028, z - 0.013, z + 0.013, (x, 0.028), "z", 16, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.009, z - 0.019, z + 0.019, (x, 0.028), "z", 10, slot="metal", bev=0))
    p.add("body", c.box(x - 0.020, x + 0.020, 0.042, 0.068, z - 0.017, z + 0.017, slot="metal", bev=0.001, seg=1))


def base(p):
    for z in (-0.140, 0.140):
        for x in (-0.330, 0.320):
            wheel(p, x, z)
        # the foot bar running out under the bed, with its end cap
        p.add("body", c.box(-0.400, 0.370, 0.020, 0.070, z - 0.035, z + 0.035, slot="metal", bev=0.004))
        p.add("body", c.box(-0.405, -0.360, 0.016, 0.074, z - 0.042, z + 0.042, slot="plastic", bev=0.004))
    # the cross bar at the column foot joining the two feet
    p.add("body", c.box(0.270, 0.370, 0.070, 0.145, -0.175, 0.175, slot="enamel", bev=0.006))
    # the telescoping column and its collar, the height crank on its front face
    p.add("body", c.box(0.270, 0.370, 0.140, 0.610, -0.055, 0.055, slot="enamel", bev=0.008))
    p.add("body", c.box(0.260, 0.380, 0.585, 0.660, -0.066, 0.066, slot="plastic", bev=0.005))
    p.add("body", c.box(0.290, 0.350, 0.640, 0.940, -0.045, 0.045, slot="metal", bev=0.006))
    p.add("body", kit.cyl(0.011, 0.055, 0.095, (0.320, 0.480), "z", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.020, 0.095, 0.120, (0.320, 0.480), "z", 12, slot="plastic", bev=0.002))
    # the adjustment lever under the top at the column head
    lever = c.box(0.300, 0.332, 0.850, 0.866, 0.040, 0.190, slot="plastic", bev=0.003, seg=1)
    p.add("body", lever.rot("X", -0.18, (0.316, 0.858, 0.040)))


def tray(p):
    p.add("body", c.box(-0.380, 0.380, 0.920, 0.970, -0.150, 0.150, slot="metal", bev=0.004))
    p.add("body", c.box(-0.420, 0.420, 0.970, TOP_Y, -0.190, 0.190, slot="enamel", bev=0.006))
    p.add("body", c.box(-0.380, 0.380, TOP_Y, TOP_Y + 0.006, -0.155, 0.155, slot="plastic", bev=0.002, seg=1))
    # the raised lip round the tray's edge
    for z0, z1 in ((-0.190, -0.175), (0.175, 0.190)):
        p.add("body", c.box(-0.420, 0.420, TOP_Y, 1.035, z0, z1, slot="metal", bev=0.003, seg=1))
    for x0, x1 in ((-0.420, -0.405), (0.405, 0.420)):
        p.add("body", c.box(x0, x1, TOP_Y, 1.035, -0.175, 0.175, slot="metal", bev=0.003, seg=1))


def on_tray(p):
    y = TOP_Y + 0.006
    # a book lying open-flat on the left of the tray
    book = [c.box(-0.320, -0.080, y, y + 0.005, -0.110, 0.090, slot="fabric", bev=0.002, seg=1),
            c.box(-0.315, -0.085, y + 0.005, y + 0.018, -0.104, 0.084, slot="paper", bev=0.001, seg=1),
            c.box(-0.205, -0.195, y + 0.005, y + 0.021, -0.104, 0.084, slot="fabric", bev=0.001, seg=1)]
    for q in book:
        p.add("body", q.rot("Y", 0.15, (-0.200, y, -0.010)))
    # a cup on its saucer at the right of the tray
    p.add("body", kit.lathe([(y, 0.0), (y, 0.052), (y + 0.005, 0.058), (y + 0.008, 0.050)], (0.220, 0, 0.050), "y",
                            20, slot="enamel", bev=0))
    cup = [(0.007, 0.026), (0.018, 0.034), (0.070, 0.040), (0.082, 0.038)]
    p.add("body", kit.lathe(cup, (0.220, y, 0.050), "y", 20, slot="enamel", bev=0))
    handle = c.tube([(0.258, y + 0.065, 0.050), (0.282, y + 0.055, 0.050), (0.258, y + 0.035, 0.050)],
                    0.005, 8, closed=False, slot="enamel")
    p.add("body", handle)


def overbed_table():
    p = c.Prop("overbed_table", "overbed_table")
    base(p)
    tray(p)
    on_tray(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, TOP_Y, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"overbed_table": overbed_table}
