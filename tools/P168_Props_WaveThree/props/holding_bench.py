"""The holding bench (S107 batch 51), not lootable: `holding_bench`. 2.40 x 0.84 x 0.48 m.

Fixed seating for a police holding corridor, flat backed to the wall: three seats of steel slats on a central
beam carried by three bolted T-frame legs, a two-slat backrest on posts set into a wall rail, and flat
armrest dividers between the seats so nobody can lie along it. The slatted seats and dividers set it apart
from the bolted slab `cell_bench`."""
import common as c
from common import kit

W, H, D = 2.40, 0.84, 0.48
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SEAT0, SEAT1 = 0.440, 0.475


def legs_and_beam(p):
    for x in (-1.05, 0.0, 1.05):
        p.add("body", c.box(x - 0.035, x + 0.035, 0.040, SEAT0, -0.028, 0.028, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(x - 0.050, x + 0.050, 0.0, 0.040, -0.200, 0.200, slot="metal", bev=0.004, seg=1))
        for z in (-0.165, 0.165):
            p.add("body", kit.cyl(0.011, 0.038, 0.047, (x, z), "y", 8, slot="plastic", bev=0))
        # a side-to-side stretcher at the foot of each frame
        p.add("body", c.box(x - 0.050, x + 0.050, 0.110, 0.145, -0.200, 0.200, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-1.160, 1.160, 0.375, 0.440, -0.052, 0.052, slot="plastic", bev=0.004, seg=1))


def seat_and_back(p):
    for z0, z1 in ((-0.170, -0.090), (-0.060, 0.020), (0.050, 0.130), (0.160, 0.240)):
        for xa, xb in ((-1.180, -0.415), (-0.385, 0.385), (0.415, 1.180)):
            p.add("body", c.box(xa, xb, SEAT0, SEAT1, z0, z1, slot="enamel", bev=0.003, seg=1))
    # back posts onto the wall rail, and the two backrest slats in three seat tiles
    for x in (-1.05, 0.0, 1.05):
        p.add("body", c.box(x - 0.028, x + 0.028, 0.340, H, -0.225, -0.175, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-1.180, 1.180, 0.300, 0.385, BACK, -0.200, slot="metal", bev=0.003, seg=1))
    for ya, yb in ((0.615, 0.705), (0.745, 0.840)):
        for xa, xb in ((-1.180, -0.415), (-0.385, 0.385), (0.415, 1.180)):
            p.add("body", c.box(xa, xb, ya, yb, -0.205, -0.168, slot="enamel", bev=0.003, seg=1))


def dividers(p):
    for x in (-1.150, -0.400, 0.400, 1.150):
        p.add("body", c.box(x - 0.015, x + 0.015, SEAT0 - 0.020, 0.625, -0.140, 0.205, slot="metal",
                            bev=0.002, seg=1))
        p.add("body", c.box(x - 0.024, x + 0.024, 0.625, 0.650, -0.145, 0.210, slot="plastic", bev=0.003, seg=1))


def holding_bench():
    p = c.Prop("holding_bench", "holding_bench")
    legs_and_beam(p)
    seat_and_back(p)
    dividers(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, SEAT1, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"holding_bench": holding_bench}
