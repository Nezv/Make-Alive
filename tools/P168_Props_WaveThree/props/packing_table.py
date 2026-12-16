"""The packing table (S107 batch 37), not lootable: `packing_table`. 1.80 x 1.33 x 0.80 m.

Free standing in the hospital loading room. A thick wooden top on a steel frame
with a slatted lower shelf holding closed cartons, stretchers between the legs
and feet pads. On the top an open cardboard carton with its four flaps folded
back and packing paper inside it, a tape dispenser with its roll, and a sheet
of packing paper laid out beside them."""
import math

import common as c
from common import kit

W, H, D = 1.80, 1.33, 0.80
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.90


def frame(p):
    for x in (-0.800, 0.800):
        for z in (-0.300, 0.300):
            p.add("body", c.box(x - 0.030, x + 0.030, 0.035, 0.850, z - 0.030, z + 0.030, slot="metal", bev=0.004))
            p.add("body", c.box(x - 0.050, x + 0.050, 0.0, 0.038, z - 0.050, z + 0.050, slot="plastic", bev=0.005))
    # aprons under the top, stretchers low between the legs
    for z0, z1 in ((-0.330, -0.270), (0.270, 0.330)):
        p.add("body", c.box(-0.800, 0.800, 0.760, 0.850, z0, z1, slot="metal", bev=0.003, seg=1))
    for x in (-0.800, 0.800):
        p.add("body", c.box(x - 0.030, x + 0.030, 0.150, 0.220, -0.300, 0.300, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.770, 0.770, 0.150, 0.220, -0.330, -0.270, slot="metal", bev=0.003, seg=1))
    # the slatted lower shelf
    for i in range(5):
        z = -0.280 + i * 0.140
        p.add("body", c.box(-0.800, 0.800, 0.220, 0.248, z - 0.055, z + 0.055, slot="wood", bev=0.002, seg=1))
    # closed cartons stored on the lower shelf
    p.add("body", c.box(-0.680, -0.220, 0.248, 0.528, -0.175, 0.175, slot="paper", bev=0.004))
    p.add("body", c.box(-0.690, -0.210, 0.510, 0.528, -0.045, 0.045, slot="fabric", bev=0.001, seg=1))
    p.add("body", c.box(0.180, 0.560, 0.248, 0.468, -0.150, 0.150, slot="paper", bev=0.004))
    p.add("body", c.box(0.170, 0.570, 0.450, 0.468, -0.040, 0.040, slot="fabric", bev=0.001, seg=1))


def top(p):
    p.add("body", c.box(-HW, HW, 0.850, TOP, -0.380, 0.380, slot="wood", bev=0.006))
    p.add("body", c.box(-HW, HW, 0.852, 0.898, 0.380, 0.392, slot="fabric", bev=0.002, seg=1))
    # a sheet of packing paper laid out on the right of the top
    sheet = c.box(0.080, 0.580, TOP, TOP + 0.004, -0.320, -0.040, slot="paper", bev=0.001, seg=1)
    p.add("body", sheet.rot("Y", 0.10, (0.330, TOP, -0.180)))


def open_carton(p):
    cx, cz = -0.380, 0.0
    x0, x1, z0, z1 = cx - 0.260, cx + 0.260, cz - 0.190, cz + 0.190
    y0, y1 = TOP, TOP + 0.300
    t = 0.012
    p.add("body", c.box(x0, x1, y0, y0 + 0.014, z0, z1, slot="paper", bev=0.002, seg=1))
    for za, zb in ((z0, z0 + t), (z1 - t, z1)):
        p.add("body", c.box(x0, x1, y0, y1, za, zb, slot="paper", bev=0.002, seg=1))
    for xa, xb in ((x0, x0 + t), (x1 - t, x1)):
        p.add("body", c.box(xa, xb, y0, y1, z0 + t, z1 - t, slot="paper", bev=0.002, seg=1))
    # the four flaps folded back out of the top rim
    front = c.box(x0, x1, y1, y1 + 0.180, z1 - 0.008, z1 + 0.004, slot="paper", bev=0.001, seg=1)
    p.add("body", front.rot("X", 0.90, (cx, y1, z1)))
    back = c.box(x0, x1, y1, y1 + 0.180, z0 - 0.004, z0 + 0.008, slot="paper", bev=0.001, seg=1)
    p.add("body", back.rot("X", -0.90, (cx, y1, z0)))
    left = c.box(x0 - 0.004, x0 + 0.008, y1, y1 + 0.180, z0 + 0.020, z1 - 0.020, slot="paper", bev=0.001, seg=1)
    p.add("body", left.rot("Z", 0.90, (x0, y1, cz)))
    right = c.box(x1 - 0.008, x1 + 0.004, y1, y1 + 0.180, z0 + 0.020, z1 - 0.020, slot="paper", bev=0.001, seg=1)
    p.add("body", right.rot("Z", -0.90, (x1, y1, cz)))
    # packing paper heaped inside the carton, below its rim
    heap = c.soft_box((0.360, 0.110, 0.260), 0.035, flat=(5, 2, 4), round_=2, slot="paper")
    p.add("body", heap.move(cx, y1 - 0.070, cz))
    heap2 = c.soft_box((0.260, 0.090, 0.190), 0.030, flat=(4, 2, 3), round_=2, slot="enamel")
    p.add("body", heap2.rot("Y", 0.4, (0.0, 0.0, 0.0)).move(cx + 0.030, y1 - 0.015, cz - 0.020))


def tape(p):
    x, z = 0.520, 0.120
    p.add("body", c.box(x - 0.100, x + 0.100, TOP, TOP + 0.070, z - 0.045, z + 0.045, slot="plastic", bev=0.006))
    for dx in (-0.035, 0.035):
        p.add("body", c.box(x + dx - 0.008, x + dx + 0.008, TOP + 0.055, TOP + 0.125, z - 0.040, z + 0.040,
                            slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.055, x - 0.026, x + 0.026, (TOP + 0.125, z), "x", 22, slot="enamel", bev=0.002))
    p.add("body", kit.cyl(0.020, x - 0.032, x + 0.032, (TOP + 0.125, z), "x", 16, slot="plastic", bev=0.001))
    strip = c.box(x - 0.026, x + 0.026, TOP + 0.070, TOP + 0.130, z + 0.045, z + 0.142, slot="paper", bev=0.001, seg=1)
    p.add("body", strip.rot("X", 0.35, (x, TOP + 0.130, z + 0.045)))
    # the cutter teeth bar at the front of the dispenser
    p.add("body", c.box(x - 0.055, x + 0.055, TOP + 0.075, TOP + 0.095, z + 0.045, z + 0.060, slot="metal",
                        bev=0.002, seg=1))


def packing_table():
    p = c.Prop("packing_table", "packing_table")
    frame(p)
    top(p)
    open_carton(p)
    tape(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"packing_table": packing_table}
