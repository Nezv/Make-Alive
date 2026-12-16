"""The wet-floor sign (S107 batch 49), not lootable: `wet_floor_sign`. 0.34 x 0.64 x 0.35 m.

A free-standing A-frame in the pizza kitchen, the school janitor's room and the supermarket aisle: two
tiled panels hinged at the top and spread at the feet, a dark warning triangle with its mark on each face,
a hinge barrel on top and spreader bars between the panels at the sides. The pale `paper` panels stand in
for the usual bright sign colour, the dark tiles are the print."""
import math

import common as c
from common import kit

W, H, D = 0.34, 0.64, 0.35
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PIVOT_Y = 0.62
TILT = 0.24                        # each panel leans out this far from vertical


def panel(p, s):
    """One panel, s +1 the front (+z) face. Built upright about z 0 with its top at the pivot, then
    tipped out so its foot lands forward; the tiles are three across and four down."""
    pivot = (0.0, PIVOT_Y, 0.0)
    rows = ((-0.012, 0.148), (0.150, 0.310), (0.312, 0.472), (0.474, 0.610))
    z0, z1 = -0.006, 0.006
    for y0, y1 in rows:
        for i in range(3):
            x = -0.150 + i * 0.300 / 3
            tile = c.box(x, x + 0.300 / 3 - 0.002, y0, y1, z0, z1, slot="paper", bev=0.0015, seg=1)
            p.add("body", tile.rot("X", -s * TILT, pivot))
    # the dark band near the top of the face and the bottom edge bar, proud of the tiles
    for y0, y1 in ((0.505, 0.545),):
        for i in range(3):
            x = -0.150 + i * 0.300 / 3
            face = z1 if s > 0 else z0
            za, zb = (face + 0.002, face + 0.005) if s > 0 else (face - 0.005, face - 0.002)
            strip = c.box(x, x + 0.300 / 3 - 0.002, y0, y1, za, zb, slot="plastic", bev=0, seg=1)
            p.add("body", strip.rot("X", -s * TILT, pivot))
    # the warning triangle on the face, with its bar and dot, no lettering
    tri = [(-0.062, 0.225), (0.062, 0.225), (0.0, 0.350)]
    face = z1 if s > 0 else z0
    za, zb = (face + 0.004, face + 0.009) if s > 0 else (face - 0.009, face - 0.004)
    t = kit.section(tri, za, zb, bev=0, seg=1, slot="plastic")
    p.add("body", t.rot("X", -s * TILT, pivot))
    for y0, y1, x0, x1 in ((0.282, 0.330, -0.008, 0.008), (0.238, 0.256, -0.008, 0.008)):
        f2 = zb if s > 0 else za
        qa, qb = (f2, f2 + 0.003) if s > 0 else (f2 - 0.003, f2)
        mark = c.box(x0, x1, y0, y1, qa, qb, slot="paper", bev=0, seg=1)
        p.add("body", mark.rot("X", -s * TILT, pivot))
    # a foot bar on the floor under this panel's bottom edge, in three tiles
    fz = s * 0.142
    for i in range(3):
        x = -0.155 + i * 0.310 / 3
        p.add("body", c.box(x, x + 0.310 / 3 - 0.002, 0.0, 0.010, fz - 0.020, fz + 0.020, slot="plastic",
                            bev=0.002, seg=1))


def hinge_and_spreaders(p):
    p.add("body", kit.cyl(0.017, -0.162, 0.162, (PIVOT_Y, 0.0), "x", 14, slot="plastic", bev=0.001))
    for s in (-1, 1):
        xa, xb = sorted((s * 0.155, s * 0.169))
        p.add("body", kit.cyl(0.021, xa, xb, (PIVOT_Y, 0.0), "x", 12, slot="metal", bev=0.001))
        # the spreader bar joining the two panels at this side, at the end of its travel
        y = 0.240
        dz = (PIVOT_Y - y) * math.tan(TILT)
        p.add("body", kit.cyl(0.006, -dz, dz, (s * 0.157, y), "z", 10, slot="metal", bev=0.001))
        for zz in (-dz, dz):
            p.add("body", kit.cyl(0.011, s * 0.150, s * 0.163, (y, zz), "x", 10, slot="plastic", bev=0))


def wet_floor_sign():
    p = c.Prop("wet_floor_sign", "wet_floor_sign")
    panel(p, 1)
    panel(p, -1)
    hinge_and_spreaders(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.38, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"wet_floor_sign": wet_floor_sign}
