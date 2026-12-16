"""The stair nosing (S107 batch 54), not lootable: `stair_nosing`. 0.90 x 0.055 x 0.30 m.

One tread's worth of nosing as it lands in the supermarket and pizza stair rooms: a shallow concrete tread
slab in three tiles, with the aluminium L-profile nosing screwed along its front edge -- the top leg lying
on the tread, the front leg wrapping the edge, two dark grip grooves down its face, four countersunk
screws along the top leg and end caps at both ends. The protruding metal edge is the read."""
import common as c
from common import kit

W, H, D = 0.90, 0.055, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TREAD_Z = 0.130                   # the tread slab's front face; the nosing wraps past it to FRONT
TREAD_TOP = 0.042
COLS = (-HW, -0.150, 0.150, HW)


def tread(p):
    for i in range(3):
        p.add("body", c.box(COLS[i], COLS[i + 1], 0.0, TREAD_TOP, BACK, TREAD_Z, slot="fabric", bev=0.001,
                            seg=1))
    # a shadow line under the tread's front face, split on the tile columns
    for i in range(3):
        p.add("body", c.box(COLS[i], COLS[i + 1], 0.002, 0.010, TREAD_Z, TREAD_Z + 0.002, slot="plastic", bev=0,
                            seg=1))


def nosing(p):
    # the L profile extruded across the tread: top leg on the tread, front leg down its edge
    prof = [(0.082, 0.049), (0.142, 0.049), (0.149, 0.043), (0.149, 0.014), (0.142, 0.011),
            (0.140, 0.042), (0.082, 0.042)]
    p.add("body", kit.prism(prof, -HW + 0.004, HW - 0.004, slot="metal", bev=0.001, seg=1))
    # two grip grooves down the front leg, each split on the tread tile columns
    for y0, y1 in ((0.020, 0.025), (0.032, 0.037)):
        for i in range(3):
            p.add("body", c.box(COLS[i] + 0.004, COLS[i + 1] - 0.004, y0, y1, 0.148, FRONT, slot="plastic",
                                bev=0, seg=1))
    # countersunk screws along the top leg
    for x in (-0.375, -0.125, 0.125, 0.375):
        p.add("body", kit.cyl(0.006, 0.0485, 0.0515, (x, 0.108), "y", 12, slot="plastic", bev=0))
    # end caps closing the profile at both ends
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.004), s * HW))
        p.add("body", c.box(x0, x1, 0.011, 0.049, 0.140, 0.150, slot="metal", bev=0.001, seg=1))
        p.add("body", c.box(x0, x1, 0.042, 0.049, 0.082, 0.140, slot="metal", bev=0.001, seg=1))


def stair_nosing():
    p = c.Prop("stair_nosing", "stair_nosing")
    tread(p)
    nosing(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, TREAD_TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"stair_nosing": stair_nosing}
