"""The water fountain (S107 batch 49), not lootable: `water_fountain`. 0.44 x 1.06 x 0.48 m.

Against the wall in the school canteen: a floor-standing filling station, a tiled enamel cabinet on a
dark kick carrying a stainless basin with a bubbler dome at its back, and above the basin a bottle-filler
tower whose gooseneck spout hangs over it, with a sensor eye and a push button on the front. Basin under
a filler spout on a cabinet, not the open pedestal bubbler of the `drinking_fountain`."""
import math

import common as c
from common import kit
from toilet import oval

W, H, D = 0.44, 1.06, 0.48
HW, BACK, FRONT = W / 2, -D / 2, D / 2
DECK = 0.820
BCZ = 0.050                        # the basin's centre in z


def cabinet(p):
    # kick plinth in tiles
    for i in range(3):
        x = -0.200 + i * 0.400 / 3
        p.add("body", c.box(x, x + 0.400 / 3 - 0.003, 0.0, 0.060, BACK + 0.020, 0.150, slot="plastic",
                            bev=0.003, seg=1))
    # sides and back of the carcass, the front face tiled behind the basin deck
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.190, s * HW))
        p.add("body", c.box(x0, x1, 0.060, DECK, BACK, 0.170, slot="enamel", bev=0.004, seg=2))
    for i in range(3):
        x = -0.190 + i * 0.380 / 3
        for y0, y1 in ((0.060, 0.440), (0.443, DECK)):
            p.add("body", c.box(x, x + 0.380 / 3 - 0.003, y0, y1, BACK, BACK + 0.018, slot="enamel",
                                bev=0.002, seg=1))
    for x0, x1 in ((-0.190, 0.190),):
        for y0, y1 in ((0.060, 0.470), (0.473, DECK)):
            step = (x1 - x0) / 3
            for i in range(3):
                p.add("body", c.box(x0 + i * step, x0 + (i + 1) * step - 0.003, y0, y1, 0.148, 0.172,
                                    slot="enamel", bev=0.002, seg=1))
    # vent slots low on the front, and the push button for the basin bubbler
    for i in range(4):
        x = -0.120 + i * 0.080
        p.add("body", c.box(x - 0.026, x + 0.026, 0.120, 0.170, 0.172, 0.176, slot="plastic", bev=0.001,
                            seg=1))
    p.add("body", kit.cyl(0.027, 0.165, 0.182, (0.0, 0.680), "z", 16, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.017, 0.180, 0.190, (0.0, 0.680), "z", 14, slot="plastic", bev=0.001))
    # the stainless deck the basin sits in, in tiles across and front to back
    for i in range(3):
        x = -HW + i * W / 3
        for z0, z1 in ((BACK, -0.020), (-0.017, FRONT)):
            p.add("body", c.box(x, x + W / 3 - 0.003, DECK - 0.025, DECK, z0, z1, slot="metal", bev=0.002,
                                seg=1))


def basin(p):
    # the bowl stands on the deck: underside on the deck top, over the rim and down inside to its floor
    rings = [oval(y, hw, zb, zf) for y, hw, zb, zf in (
        (DECK, 0.095, -0.050, 0.150), (0.875, 0.150, -0.080, 0.200), (0.923, 0.172, -0.100, 0.220),
        (0.925, 0.175, -0.102, 0.222), (0.925, 0.155, -0.080, 0.200), (0.895, 0.118, -0.035, 0.155),
        (0.863, 0.055, 0.015, 0.095))]
    p.add("body", c.loft(rings, "metal"))
    # drain in the basin floor, and the bubbler dome at its back
    p.add("body", kit.cyl(0.034, 0.861, 0.867, (0.0, BCZ), "y", 18, slot="plastic", bev=0.0008))
    bz = BCZ - 0.105
    p.add("body", kit.lathe([(0.865, 0.034), (0.885, 0.032), (0.899, 0.020), (0.905, 0.010), (0.907, 0.001)],
                            (0.0, 0, bz), "y", 16, slot="metal", bev=0))
    p.add("body", kit.cyl(0.006, 0.901, 0.913, (0.0, bz), "y", 10, slot="plastic", bev=0))


def filler_tower(p):
    # the tower at the back over the basin, in tiles across its front, with a cap
    for i in range(2):
        x = -0.110 + i * 0.220 / 2
        p.add("body", c.box(x, x + 0.220 / 2 - 0.002, DECK, 1.045, BACK, -0.120, slot="enamel", bev=0.003,
                            seg=1))
    p.add("body", c.box(-0.110, 0.110, 1.020, H, BACK, -0.115, slot="metal", bev=0.002, seg=1))
    # the sensor eye and its indicator on the tower's front
    p.add("body", c.box(-0.035, 0.035, 0.935, 0.985, -0.120, -0.108, slot="plastic", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.009, -0.108, -0.098, (0.0, 0.960), "z", 12, slot="enamel", bev=0.001))
    # the gooseneck spout arching forward from the tower and hanging over the basin
    pts = [(0.0, 1.000, -0.115), (0.0, 1.038, -0.095), (0.0, 1.040, -0.040), (0.0, 1.020, 0.020),
           (0.0, 0.985, 0.038)]
    p.add("body", c.tube(pts, 0.0125, 10, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.016, 0.955, 0.988, (0.0, 0.038), "y", 14, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.010, 0.948, 0.958, (0.0, 0.038), "y", 10, slot="plastic", bev=0.001))


def water_fountain():
    p = c.Prop("water_fountain", "water_fountain")
    cabinet(p)
    basin(p)
    filler_tower(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, DECK, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"water_fountain": water_fountain}
