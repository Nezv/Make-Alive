"""The walk-in cold-room shelving (S107 batch 52), not lootable: `cold_room_shelving`. 1.50 x 1.85 x 0.60 m.

Wire shelving inside the pizza prep cold room and the supermarket's cold storage, against the wall: four posts on
castors with split-sleeve shelf clips, four wire shelves (a frame round many front-to-back wires) at working
heights, and the room's stock on them: lidded ingredient bins, stacked dough trays and covered pans. The open wire
grid, not solid boards, is what tells it from `metal_shelving`."""
import common as c
from common import kit

W, H, D = 1.50, 1.85, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PX, PZ = 0.695, 0.245                   # the posts' centres
LEVELS = (0.28, 0.78, 1.28, 1.68)       # the wire shelves' top faces


def castor(p, x, z):
    p.add("body", kit.cyl(0.038, -0.014, 0.014, (0.038, 0.0), "x", 14, slot="plastic", bev=0.001).move(x, 0.0, z))
    for s in (-1, 1):
        p.add("body", c.box(x + s * 0.016, x + s * 0.024, 0.030, 0.085, z - 0.012, z + 0.012, slot="metal",
                            bev=0.001, seg=1))
    p.add("body", c.box(x - 0.024, x + 0.024, 0.080, 0.108, z - 0.024, z + 0.024, slot="metal", bev=0.001, seg=1))


def shelf(p, y):
    # the wire deck: a perimeter frame of thicker wires and the grid running front to back
    for z in (BACK + 0.055, FRONT - 0.055):
        p.add("body", kit.cyl(0.007, -PX, PX, (y - 0.007, z), "x", 8, slot="metal", bev=0))
    for x in (-PX, PX):
        p.add("body", kit.cyl(0.007, BACK + 0.055, FRONT - 0.055, (x, y - 0.007), "z", 8, slot="metal", bev=0))
    for i in range(11):
        x = -PX + 0.10 + i * 0.119
        if abs(x) < PX - 0.05:
            p.add("body", kit.cyl(0.0035, BACK + 0.055, FRONT - 0.055, (x, y - 0.004), "z", 6, slot="metal", bev=0))
    # the turned-down front edge wire and the clips at the posts
    p.add("body", kit.cyl(0.006, -PX, PX, (y - 0.035, FRONT - 0.055), "x", 8, slot="metal", bev=0))
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", c.box(sx * PX - 0.026, sx * PX + 0.026, y - 0.045, y - 0.005, sz * PZ - 0.026,
                                sz * PZ + 0.026, slot="plastic", bev=0.002, seg=1))


def bin_(p, x, y, z, w, h, d, slot, lid=True):
    """An open ingredient bin: base and four low walls, with a lid resting askew on some."""
    p.add("body", c.box(x - w / 2, x + w / 2, y, y + 0.015, z - d / 2, z + d / 2, slot=slot, bev=0.003, seg=1))
    for xa, xb in ((x - w / 2, x - w / 2 + 0.014), (x + w / 2 - 0.014, x + w / 2)):
        p.add("body", c.box(xa, xb, y, y + h, z - d / 2, z + d / 2, slot=slot, bev=0.002, seg=1))
    for za, zb in ((z - d / 2, z - d / 2 + 0.014), (z + d / 2 - 0.014, z + d / 2)):
        p.add("body", c.box(x - w / 2, x + w / 2, y, y + h, za, zb, slot=slot, bev=0.002, seg=1))
    if lid:
        lid_ = c.box(x - w / 2 - 0.004, x + w / 2 + 0.004, y + h, y + h + 0.018, z - d / 2 - 0.004, z + d / 2 + 0.004,
                     slot="enamel", bev=0.003, seg=1)
        p.add("body", lid_.rot("Y", 0.06, (x, y + h, z)))


def cold_room_shelving():
    p = c.Prop("cold_room_shelving", "cold_room_shelving")
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * PX, sz * PZ
            castor(p, x, z)
            p.add("body", kit.cyl(0.018, 0.100, H - 0.030, (x, z), "y", 12, slot="metal", bev=0.001))
            p.add("body", kit.cyl(0.024, H - 0.045, H, (x, z), "y", 12, slot="plastic", bev=0.001))
            for i in range(16):          # the post's adjustment holes, a dark disc each side
                y = 0.22 + i * 0.095
                p.add("body", c.disc((x, y, z + sz * 0.0185), "+z" if sz > 0 else "-z", 0.004, 6, slot="plastic"))
    for y in LEVELS:
        shelf(p, y)
    # the bottom wire shelf carries a stack of dough trays and a covered pan
    y = LEVELS[0]
    for i in range(4):
        p.add("body", c.box(-0.56, -0.08, y + i * 0.045, y + i * 0.045 + 0.030, -0.16, 0.16, slot="plastic",
                            bev=0.003, seg=1))
    p.add("body", c.box(0.02, 0.52, y, y + 0.040, -0.17, 0.17, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(0.00, 0.54, y + 0.040, y + 0.055, -0.19, 0.19, slot="enamel", bev=0.002, seg=1))
    # second shelf: two lidded ingredient bins and a tub
    y = LEVELS[1]
    bin_(p, -0.36, y, 0.0, 0.44, 0.20, 0.36, "enamel")
    bin_(p, 0.28, y, 0.0, 0.50, 0.24, 0.38, "plastic", lid=False)
    # third shelf: shallow pans in a row and one bin
    y = LEVELS[2]
    for x in (-0.46, -0.16, 0.14):
        p.add("body", c.box(x - 0.12, x + 0.12, y, y + 0.030, -0.16, 0.16, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(x - 0.065, x + 0.065, y + 0.030, y + 0.070, -0.10, 0.10, slot="paper", bev=0.002, seg=1))
    bin_(p, 0.50, y, 0.0, 0.30, 0.16, 0.34, "enamel")
    # top shelf: two smaller bins, clear near the front wire
    y = LEVELS[3]
    bin_(p, -0.30, y, -0.02, 0.38, 0.14, 0.32, "plastic")
    bin_(p, 0.24, y, -0.02, 0.34, 0.12, 0.30, "enamel", lid=False)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cold_room_shelving": cold_room_shelving}
