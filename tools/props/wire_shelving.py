"""The chrome wire shelving unit (S107 batch 61), not lootable: `wire_shelving`. 0.92 x 1.80 x 0.46 m.

A stock-room rack: four round posts with tapered clip sleeves, five wire shelves each a frame of rod with cross rods
every 3 cm and two support rods underneath, adjustable feet, and a few cartons and a plastic bin standing on the
shelves. Open on every side, flat backed (the back rods run along the wall)."""
import common as c
from common import kit

W, H, D = 0.92, 1.80, 0.46
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LEVELS = (0.16, 0.56, 0.96, 1.36, 1.74)
PX, PZ = HW - 0.020, FRONT - 0.020
R = 0.0035


def shelf(p, y):
    x0, x1, z0, z1 = -HW + 0.008, HW - 0.008, BACK + 0.008, FRONT - 0.008
    for z in (z0, z1):
        p.add("body", c.box(x0, x1, y, y + 2 * R, z - R, z + R, slot="metal", bev=0.0008, seg=1))
    for x in (x0, x1):
        p.add("body", c.box(x - R, x + R, y, y + 2 * R, z0, z1, slot="metal", bev=0.0008, seg=1))
    n = 29
    for i in range(1, n):
        x = x0 + (x1 - x0) * i / n
        p.add("body", c.box(x - 0.0025, x + 0.0025, y + 0.001, y + 0.006, z0, z1, slot="metal", bev=0, seg=1))
    for z in (-0.12, 0.12):
        p.add("body", c.box(x0, x1, y - 0.008, y + 0.001, z - 0.004, z + 0.004, slot="metal", bev=0, seg=1))


def wire_shelving():
    p = c.Prop("wire_shelving", "wire_shelving")
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * PX, sz * PZ
            p.add("body", kit.cyl(0.0125, 0.020, 1.795, (x, z), "y", 10, slot="metal", bev=0))
            p.add("body", kit.cyl(0.020, 0.0, 0.040, (x, z), "y", 10, slot="plastic", bev=0.001))
            for y in LEVELS:
                p.add("body", kit.lathe([(y - 0.016, 0.0125), (y - 0.012, 0.018), (y + 0.012, 0.018), (y + 0.014, 0.0125)],
                                        (x, 0.0, z), "y", 10, slot="metal", bev=0))
    for y in LEVELS:
        shelf(p, y)
    # stock: cartons, a bin and tins
    p.add("body", c.box(-0.40, -0.12, 0.166, 0.360, -0.19, 0.17, slot="paper", bev=0.003, seg=1))
    p.add("body", c.box(-0.08, 0.14, 0.166, 0.300, -0.17, 0.17, slot="wood", bev=0.003, seg=1))
    p.add("body", c.box(0.18, 0.42, 0.166, 0.420, -0.19, 0.17, slot="plastic", bev=0.006, seg=1))
    p.add("body", c.box(-0.42, -0.04, 0.566, 0.700, -0.19, 0.18, slot="paper", bev=0.003, seg=1))
    for k in range(4):
        p.add("body", kit.cyl(0.040, 0.566, 0.676, (0.10 + 0.088 * k, -0.10), "y", 14, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.040, 0.566, 0.676, (0.10, 0.06), "y", 14, slot="enamel", bev=0.001))
    p.add("body", c.box(-0.36, 0.20, 0.966, 1.120, -0.17, 0.17, slot="paper", bev=0.003, seg=1))
    p.add("body", c.box(0.24, 0.42, 0.966, 1.060, -0.15, 0.15, slot="wood", bev=0.003, seg=1))
    p.add("body", c.box(-0.40, 0.10, 1.366, 1.470, -0.18, 0.17, slot="plastic", bev=0.006, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.7)
    p.anchors["interact"] = (0.0, 0.9, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"wire_shelving": wire_shelving}
