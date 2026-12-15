"""The steel storage shelving (S107), not lootable: `metal_shelving`. 1.20 x 1.90 x 0.45 m.

Flat backed against a wall: four angle posts with shelf clips and foot plates, four board shelves with a turned-up
front lip, an X brace across the back, and the stored goods a storeroom holds: taped cardboard boxes, a crate and tins."""

import math

import common as c
from common import kit

W, H, D = 1.20, 1.90, 0.45
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LEVELS = (0.250, 0.750, 1.250, 1.600)      # the tops of the shelves
PX, PZ = 0.565, 0.190                      # the posts' centres


def frame(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * PX, sz * PZ
            p.add("body", c.box(x - 0.024, x + 0.024, 0.0, H, z - 0.024, z + 0.024, slot="metal", bev=0.003, seg=1))
            p.add("body", c.box(x - 0.031, x + 0.031, 0.0, 0.010, z - 0.031, z + 0.031, slot="plastic", bev=0.002,
                                seg=1))
    for y in LEVELS:
        p.add("body", c.box(-PX - 0.010, PX + 0.010, y - 0.030, y, BACK + 0.018, FRONT - 0.018, slot="metal",
                            bev=0.003, seg=1))
        # the turned-up front lip and the clips at its ends
        p.add("body", c.box(-PX - 0.010, PX + 0.010, y, y + 0.032, FRONT - 0.032, FRONT - 0.018, slot="metal",
                            bev=0.002, seg=1))
        for sx in (-1, 1):
            for sz in (-1, 1):
                p.add("body", c.box(sx * PX - 0.030, sx * PX + 0.030, y - 0.055, y - 0.020,
                                    sz * PZ - 0.030, sz * PZ + 0.030, slot="plastic", bev=0.002, seg=1))
    # the X brace across the back, in the plane of the back posts
    ang = math.atan2(1.560, 1.020)
    for s in (-1, 1):
        brace = c.box(-0.930, 0.930, 0.940, 0.965, BACK + 0.016, BACK + 0.032, slot="metal", bev=0.001, seg=1)
        p.add("body", brace.rot("Z", s * ang, (0.0, 0.952, BACK + 0.024)))


def carton(p, x, y, z, w, h, d, slot="paper", turn=0.0):
    # one layer of grid tiles (the label is the middle tile, standing proud), with the sealing tape as
    # proud strips segmented on the tile rows: a label box laid on a plain carton face paints across it
    got = []
    xs = (x - w / 2, x - w * 0.30, x + w * 0.30, x + w / 2)
    ys = (y, y + h * 0.28, y + h * 0.62, y + h)
    for i in range(3):
        for j in range(3):
            label = i == 1 and j == 1
            got.append(c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], z - d / 2,
                             z + d / 2 + (0.0015 if label else 0.0),
                             slot=("paper" if slot != "paper" else "enamel") if label else slot, bev=0, seg=1))
    for ya, yb in ((y + h * 0.55, y + h * 0.62), (y + h * 0.62, y + h)):
        got.append(c.box(x - 0.028, x + 0.028, ya, yb, z + d / 2, z + d / 2 + 0.003, slot="wood", bev=0, seg=1))
        got.append(c.box(x - 0.028, x + 0.028, ya, yb, z - d / 2 - 0.003, z - d / 2, slot="wood", bev=0, seg=1))
    got.append(c.box(x - 0.028, x + 0.028, y + h, y + h + 0.0015, z - d / 2, z + d / 2, slot="wood", bev=0, seg=1))
    for q in got:
        q.rot("Y", turn, (x, y, z))
    p.add("body", *got)


def goods(p):
    # bottom shelf: two taped cartons and a sack
    carton(p, -0.340, LEVELS[0], -0.010, 0.440, 0.300, 0.360, "paper", 0.04)
    carton(p, 0.300, LEVELS[0], -0.020, 0.400, 0.260, 0.340, "wood", -0.03)
    # second: a crate-like carton, tins, a bottle crate's worth of jars
    carton(p, -0.370, LEVELS[1], 0.000, 0.360, 0.300, 0.350, "paper")
    for i, x in enumerate((0.120, 0.255, 0.390)):
        p.add("body", kit.cyl(0.052, LEVELS[1], LEVELS[1] + 0.170, (x, -0.030), "y", 14, slot="metal", bev=0.002))
        p.add("body", kit.cyl(0.0535, LEVELS[1] + 0.045, LEVELS[1] + 0.120, (x, -0.030), "y", 14,
                              slot=("paper", "fabric", "plastic")[i], bev=0))
    # third: one carton and a stack of flat boxes
    carton(p, 0.360, LEVELS[2], -0.010, 0.420, 0.280, 0.350, "paper", -0.05)
    for i in range(3):
        p.add("body", c.box(-0.520, -0.160, LEVELS[2] + i * 0.062, LEVELS[2] + i * 0.062 + 0.058, -0.165, 0.150,
                            slot="wood" if i % 2 else "paper", bev=0.003, seg=1))
    # top shelf: two smaller cartons, clear near the lip
    carton(p, -0.280, LEVELS[3], -0.040, 0.380, 0.270, 0.320, "paper", 0.03)
    carton(p, 0.320, LEVELS[3], -0.050, 0.340, 0.240, 0.300, "wood", -0.04)


def metal_shelving():
    p = c.Prop("metal_shelving", "metal_shelving")
    frame(p)
    goods(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"metal_shelving": metal_shelving}
