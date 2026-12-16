"""The bun rack (S107 batch 57), not lootable: `bun_rack`. 0.64 x 1.76 x 0.72 m.

The burger kitchen's mobile sheet-pan rack: four angle-steel uprights with fifteen pairs of slide rails, a top cap
and a push handle, four casters, and a run of full-size sheet pans slid in, six of them loaded with rows of round
buns (domes), two empty and the rest slots left free."""
import common as c
from common import kit

W, H, D = 0.64, 1.76, 0.72
HW, BACK, FRONT = W / 2, -D / 2, D / 2
UX, UZ = 0.295, 0.335                    # the uprights
LEVELS = [0.22 + 0.095 * i for i in range(15)]
BUN_PANS = (1, 3, 5, 7, 9, 11)
EMPTY_PANS = (4, 8)


def frame(p):
    for x in (-UX, UX):
        for z in (-UZ, UZ):
            p.add("body", c.box(x - 0.020, x + 0.020, 0.10, H - 0.04, z - 0.020, z + 0.020, slot="metal", bev=0.002))
    # the top cap and a handle across the front, and a bottom frame
    p.add("body", c.box(-HW + 0.01, HW - 0.01, H - 0.04, H, BACK + 0.02, FRONT - 0.02, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.014, -UX, UX, (H - 0.12, FRONT - 0.02), "x", 10, slot="metal", bev=0))
    for z in (-UZ, UZ):
        p.add("body", c.box(-UX - 0.02, UX + 0.02, 0.10, 0.13, z - 0.015, z + 0.015, slot="metal", bev=0.002, seg=1))
    for x in (-UX, UX):
        p.add("body", c.box(x - 0.015, x + 0.015, 0.10, 0.13, -UZ, UZ, slot="metal", bev=0.002, seg=1))
    # slide rails, an angle on the inside of each upright, at every level
    for y in LEVELS:
        for x, s in ((-UX, 1), (UX, -1)):
            xa, xb = sorted((x + s * 0.020, x + s * 0.050))
            p.add("body", c.box(xa, xb, y - 0.012, y, -UZ, UZ, slot="metal", bev=0, seg=1))
    # casters
    for x in (-0.28, 0.28):
        for z in (-0.31, 0.31):
            p.add("body", c.box(x - 0.022, x + 0.022, 0.082, 0.100, z - 0.022, z + 0.022, slot="metal", bev=0.001, seg=1))
            p.add("body", c.box(x - 0.016, x + 0.016, 0.046, 0.082, z - 0.004, z + 0.004, slot="metal", bev=0.001, seg=1))
            p.add("body", kit.cyl(0.046, x - 0.010, x + 0.010, (0.046, z), "x", 12, slot="plastic", bev=0))


def pans(p):
    for i, y in enumerate(LEVELS):
        if i not in BUN_PANS and i not in EMPTY_PANS:
            continue
        x0, x1, z0, z1 = -0.262, 0.262, -0.325, 0.325
        p.add("body", c.box(x0, x1, y, y + 0.004, z0, z1, slot="metal", bev=0.001, seg=1))
        for xa, xb, za, zb in ((x0, x0 + 0.010, z0, z1), (x1 - 0.010, x1, z0, z1),
                               (x0 + 0.010, x1 - 0.010, z0, z0 + 0.010), (x0 + 0.010, x1 - 0.010, z1 - 0.010, z1)):
            p.add("body", c.box(xa, xb, y + 0.004, y + 0.020, za, zb, slot="metal", bev=0.001, seg=1))
        if i in BUN_PANS:
            for ix in range(3):
                for iz in range(5):
                    x = -0.140 + ix * 0.140
                    z = -0.26 + iz * 0.13
                    p.add("body", kit.lathe([(y + 0.004, 0.050), (y + 0.014, 0.054), (y + 0.034, 0.046),
                                             (y + 0.052, 0.030), (y + 0.060, 0.0)], (x, 0.0, z), "y", 10,
                                            slot="paper", bev=0))


def bun_rack():
    p = c.Prop("bun_rack", "bun_rack")
    frame(p)
    pans(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.7)
    p.anchors["interact"] = (0.0, 1.0, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"bun_rack": bun_rack}
