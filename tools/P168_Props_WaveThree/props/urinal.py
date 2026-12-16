"""The urinal (S107 batch 49), not lootable: `urinal`. 0.44 x 0.64 x 0.40 m.

Wall-hung in the school boys' toilet, flat backed so the origin is at its own bottom and the room lifts
it: a china bowl projecting from a tiled back plate, its hollow running up the wall side, a rolled rim
round the top, a flush valve on the plate above the bowl with its pipe dropping into the bowl's back,
and the drain grate low in the bowl. A wall bowl with flush pipe, not the pedestal `toilet`."""
import math

import common as c
from common import kit
from toilet import oval

W, H, D = 0.44, 0.64, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2
ZB = BACK + 0.020                  # the bowl's back wall, just off the plate


def bowl(p):
    rings = [oval(y, hw, zb, zf) for y, hw, zb, zf in (
        (0.085, 0.115, -0.150, 0.060), (0.115, 0.150, -0.165, 0.115), (0.180, 0.175, ZB, 0.165),
        (0.280, 0.195, ZB, 0.195), (0.420, 0.200, ZB, 0.200), (0.520, 0.200, ZB, 0.200),
        (0.535, 0.188, -0.165, 0.188), (0.520, 0.168, -0.155, 0.168), (0.360, 0.148, -0.145, 0.140),
        (0.200, 0.112, -0.120, 0.090), (0.145, 0.060, -0.070, 0.040), (0.140, 0.020, -0.040, 0.005))]
    p.add("body", c.loft(rings, "enamel"))
    # the rolled rim round the bowl's top opening
    ring = oval(0.533, 0.190, -0.163, 0.186)
    p.add("body", c.tube(ring, 0.009, 8, closed=True, slot="enamel"))
    # the drain grate low in the bowl
    p.add("body", kit.cyl(0.036, 0.138, 0.146, (0.0, -0.015), "y", 18, slot="plastic", bev=0.001))
    for i in range(3):
        z = -0.030 + i * 0.015
        p.add("body", c.box(-0.026, 0.026, 0.146, 0.149, z - 0.003, z + 0.003, slot="metal", bev=0,
                            seg=1))


def back_plate_and_flush(p):
    # the back plate in tiles, two across and three up, flat on the wall plane
    for y0, y1 in ((0.0, 0.210), (0.213, 0.425), (0.428, 0.640)):
        for i in range(2):
            x = -0.170 + i * 0.340 / 2
            p.add("body", c.box(x, x + 0.340 / 2 - 0.003, y0, y1, BACK, BACK + 0.018, slot="enamel",
                                bev=0.002, seg=1))
    for x in (-0.130, 0.130):
        for y in (0.055, 0.585):
            p.add("body", kit.cyl(0.006, BACK + 0.016, BACK + 0.022, (x, y), "z", 10, slot="metal",
                                  bev=0.001))
    # the flush valve body on the plate, its cap and lever
    p.add("body", kit.cyl(0.030, BACK + 0.010, BACK + 0.085, (0.0, 0.585), "z", 16, slot="metal",
                          bev=0.001))
    p.add("body", kit.cyl(0.024, BACK + 0.082, BACK + 0.098, (0.0, 0.585), "z", 14, slot="plastic",
                          bev=0.001))
    p.add("body", c.box(-0.055, 0.055, 0.612, 0.624, BACK + 0.040, BACK + 0.075, slot="metal", bev=0.002,
                        seg=1))
    # the flush pipe dropping from the valve into the back of the bowl, and the supply up the plate
    pts = [(0.0, 0.575, BACK + 0.048), (0.0, 0.545, BACK + 0.048), (0.0, 0.515, -0.130),
           (0.0, 0.495, -0.110)]
    p.add("body", c.tube(pts, 0.013, 10, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.015, 0.475, 0.500, (0.0, -0.110), "y", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.011, 0.580, H, (0.0, BACK + 0.048), "y", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.022, BACK + 0.002, BACK + 0.012, (0.0, 0.618), "z", 12, slot="plastic",
                          bev=0.001))


def urinal():
    p = c.Prop("urinal", "urinal")
    bowl(p)
    back_plate_and_flush(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 0.42, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"urinal": urinal}
