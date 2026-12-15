"""The sports equipment rack (S107 batch 48), not lootable: `sports_equipment`. 1.50 x 1.12 x 0.55 m.

Free standing in the school gym: an open tubular rack on castors with three barred shelves holding the games
kit -- large balls on the bottom shelf, traffic cones on the middle shelf, rolled gym mats on the top shelf --
with cricket bats standing in a row at the left end, a skipping rope hanging on hooks at the right end, and a
push handle across the top. The mixed kit on shelves sets it apart from the ball-only `ball_cart`."""
import math

import common as c
from common import kit

W, H, D = 1.50, 1.12, 0.55
HW, BACK, FRONT = W / 2, -D / 2, D / 2
EX, EZ = 0.680, 0.220             # end frame centres
SHELVES = (0.200, 0.580, 0.900)  # shelf bar heights


def castor(p, x, z):
    p.add("body", kit.cyl(0.050, x - 0.030, x + 0.030, (0.050, z), "x", 16, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.016, x - 0.036, x + 0.036, (0.050, z), "x", 10, slot="metal", bev=0))
    for s in (-1, 1):
        xa, xb = sorted((x + s * 0.024, x + s * 0.036))
        p.add("body", c.box(xa, xb, 0.045, 0.125, z - 0.014, z + 0.014, slot="metal", bev=0, seg=1))
    p.add("body", c.box(x - 0.040, x + 0.040, 0.120, 0.150, z - 0.030, z + 0.030, slot="metal", bev=0.002, seg=1))


def frame(p):
    for s in (-1, 1):
        x = s * EX
        for sz in (-1, 1):
            z = sz * EZ
            castor(p, x, z)
            p.add("body", kit.cyl(0.017, 0.140, 1.080, (x, z), "y", 12, slot="metal", bev=0))
            p.add("body", kit.cyl(0.022, 1.070, 1.100, (x, z), "y", 12, slot="plastic", bev=0))
        # end frame rails between the posts at each shelf and at the top and bottom
        for y in (0.150,) + SHELVES + (1.075,):
            p.add("body", kit.cyl(0.014, -EZ, EZ, (x, y), "z", 10, slot="metal", bev=0))
        # end foot bars joining the castors
        p.add("body", c.box(x - 0.018, x + 0.018, 0.125, 0.155, -EZ, EZ, slot="metal", bev=0.002, seg=1))
    # long rails front and back at the top and at every shelf
    for y in SHELVES + (1.075,):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.013, -EX, EX, (y, sz * EZ), "x", 10, slot="metal", bev=0))
    # push handle across the top at the right end, out beyond the frame on two arms
    for sz in (-1, 1):
        p.add("body", c.tube([(EX, 1.075, sz * EZ), (HW - 0.030, 1.095, sz * EZ)], 0.013, 10, closed=False,
                             slot="metal"))
    p.add("body", kit.cyl(0.016, -EZ, EZ, (HW - 0.030, 1.095), "z", 12, slot="plastic", bev=0))
    # shelf bars: rods along z under each shelf, spaced along x
    for y in SHELVES:
        for i in range(7):
            x = -EX + 2 * EX * i / 6
            p.add("body", kit.cyl(0.008, -EZ, EZ, (x, y), "z", 8, slot="metal", bev=0))
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.009, -EX, EX, (y + 0.012, sz * EZ), "x", 8, slot="metal", bev=0))


def ball(p, cx, cy, cz, r):
    prof = [(-r, 0.001), (-0.86 * r, 0.52 * r), (-0.52 * r, 0.86 * r), (0.0, r), (0.52 * r, 0.86 * r),
            (0.86 * r, 0.52 * r), (r, 0.001)]
    p.add("body", kit.lathe(prof, (cx, cy, cz), "y", 14, slot="fabric", bev=0))
    eq = [(cx + r * 1.002 * math.cos(2 * math.pi * i / 14), cy, cz + r * 1.002 * math.sin(2 * math.pi * i / 14))
          for i in range(14)]
    p.add("body", c.tube(eq, 0.004, 6, closed=True, slot="plastic"))


def cone(p, cx, cz, y):
    p.add("body", c.box(cx - 0.095, cx + 0.095, y, y + 0.018, cz - 0.095, cz + 0.095, slot="plastic", bev=0.004,
                        seg=1))
    p.add("body", kit.lathe([(y + 0.018, 0.082), (y + 0.110, 0.058), (y + 0.190, 0.032), (y + 0.230, 0.026)],
                            (cx, 0, cz), "y", 12, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.047, y + 0.095, y + 0.140, (cx, cz), "y", 12, slot="enamel", bev=0))


def bat(p, x, y0, z, tilt):
    bits = [c.box(x - 0.030, x + 0.030, y0, y0 + 0.560, z - 0.014, z + 0.014, slot="wood", bev=0.004, seg=1),
            kit.cyl(0.030, x - 0.030, x + 0.030, (y0 + 0.560, z), "x", 14, slot="wood", bev=0),
            kit.cyl(0.011, y0 + 0.545, y0 + 0.800, (x, z), "y", 10, slot="fabric", bev=0),
            kit.cyl(0.017, y0 + 0.795, y0 + 0.825, (x, z), "y", 12, slot="plastic", bev=0)]
    for q in bits:
        p.add("body", q.rot("X", tilt, (x, y0, z)))


def contents(p):
    # bottom shelf: three large balls between the end frames
    for cx in (-0.380, 0.0, 0.380):
        ball(p, cx, SHELVES[0] + 0.145, -0.020, 0.140)
    # middle shelf: four cones in a row
    for cx in (-0.200, 0.120, 0.440, 0.640):
        if cx < 0.700:
            cone(p, cx, 0.0, SHELVES[1] + 0.012)
    # top shelf: rolled gym mats lying front to back, three side by side, plus one along the front
    for cx in (-0.300, 0.0, 0.300):
        p.add("body", kit.cyl(0.072, -0.180, 0.180, (cx, SHELVES[2] + 0.085), "z", 18, slot="fabric",
                              bev=0.002))
        p.add("body", kit.cyl(0.030, -0.185, -0.170, (cx, SHELVES[2] + 0.085), "z", 12, slot="plastic",
                              bev=0))
    p.add("body", kit.cyl(0.062, -0.520, 0.520, (SHELVES[2] + 0.075, 0.150), "x", 18, slot="fabric",
                          bev=0.002))
    # bats standing at the left end in front of the shelves, leaning back a shade
    for i, x in enumerate((-0.620, -0.540, -0.460)):
        bat(p, x, 0.205, 0.185, -0.06 - 0.02 * i)
    # skipping rope hanging from hooks on the right end frame
    for z in (-0.080, 0.080):
        p.add("body", kit.cyl(0.007, EX - 0.030, EX + 0.010, (0.950, z), "x", 8, slot="metal", bev=0))
    p.add("body", c.tube([(EX + 0.005, 0.945, -0.080), (EX - 0.060, 0.560, -0.050), (EX - 0.060, 0.360, 0.0),
                          (EX - 0.060, 0.560, 0.050), (EX + 0.005, 0.945, 0.080)], 0.007, 8, closed=False,
                         slot="plastic"))
    for z in (-0.080, 0.080):
        p.add("body", kit.cyl(0.011, 0.820, 0.950, (EX + 0.005, z), "y", 10, slot="wood", bev=0))


def sports_equipment():
    p = c.Prop("sports_equipment", "sports_equipment")
    frame(p)
    contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.80, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"sports_equipment": sports_equipment}
