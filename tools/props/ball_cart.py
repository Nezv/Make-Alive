"""The ball cart (S107 batch 45), not lootable: `ball_cart`. 1.02 x 0.92 x 0.68 m.

Free standing in the school gym: a tubular wire cage on four castors, its
corner posts and top rim in heavier tube, vertical bars round all four
sides with horizontal rails, a barred floor and a push handle across one
end. Basketballs (0.24 m, seamed) are stacked inside in three layers,
the top layer nestled up at the rim. A cage full of balls on wheels,
unlike the shopping basket of the `shopping_cart`."""
import math

import common as c
from common import kit

W, H, D = 1.02, 0.92, 0.68
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PX, PZ = 0.420, 0.270             # corner post centres
TOP = 0.880
BALL_R = 0.120


def castor(p, x, z):
    p.add("body", kit.lathe([(-0.017, 0.055), (-0.012, 0.065), (0.012, 0.065), (0.017, 0.055)],
                            (x, 0.065, z), "x", 14, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.016, x - 0.022, x + 0.022, (0.065, z), "x", 10, slot="metal", bev=0.001))
    for s in (-1, 1):
        xa, xb = sorted((x + s * 0.020, x + s * 0.028))
        p.add("body", c.box(xa, xb, 0.060, 0.140, z - 0.016, z + 0.016, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(x - 0.028, x + 0.028, 0.135, 0.155, z - 0.028, z + 0.028, slot="metal", bev=0.002,
                        seg=1))
    p.add("body", kit.cyl(0.014, 0.155, 0.195, (x, z), "y", 10, slot="metal", bev=0.001))


def frame(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            castor(p, sx * PX, sz * PZ)
            p.add("body", kit.cyl(0.017, 0.170, TOP, (sx * PX, sz * PZ), "y", 12, slot="metal", bev=0.001))
            p.add("body", kit.cyl(0.024, TOP - 0.006, H, (sx * PX, sz * PZ), "y", 12, slot="plastic",
                                  bev=0.001))
    # top rim and mid rail rectangles in tube, and the bottom frame
    for y, r in ((TOP - 0.010, 0.015), (0.580, 0.008)):
        for sz in (-1, 1):
            p.add("body", kit.cyl(r, -PX, PX, (y, sz * PZ), "x", 10, slot="metal", bev=0.001))
        for sx in (-1, 1):
            p.add("body", kit.cyl(r, -PZ, PZ, (sx * PX, y), "z", 10, slot="metal", bev=0.001))
    for sz in (-1, 1):
        p.add("body", c.box(-PX, PX, 0.170, 0.200, sz * PZ - 0.012, sz * PZ + 0.012, slot="metal",
                            bev=0.002, seg=1))
    for sx in (-1, 1):
        p.add("body", c.box(sx * PX - 0.012, sx * PX + 0.012, 0.170, 0.200, -PZ, PZ, slot="metal",
                            bev=0.002, seg=1))
    # vertical bars round the front and back and both ends
    for sz in (-1, 1):
        for i in range(7):
            x = -PX + (2 * PX) * (i + 1) / 8
            p.add("body", kit.cyl(0.005, 0.200, TOP - 0.006, (x, sz * PZ), "y", 8, slot="metal", bev=0))
    for sx in (-1, 1):
        for i in range(3):
            z = -PZ + (2 * PZ) * (i + 1) / 4
            p.add("body", kit.cyl(0.005, 0.200, TOP - 0.006, (sx * PX, z), "y", 8, slot="metal", bev=0))
    # horizontal bars across the long sides, and the barred floor
    for sz in (-1, 1):
        for y in (0.380, 0.780):
            p.add("body", kit.cyl(0.005, -PX, PX, (y, sz * PZ), "x", 8, slot="metal", bev=0))
    for i in range(7):
        z = -PZ + (2 * PZ) * (i + 1) / 8
        p.add("body", kit.cyl(0.005, -PX, PX, (0.205, z), "x", 8, slot="metal", bev=0))
    for i in range(5):
        x = -PX + (2 * PX) * (i + 1) / 6
        p.add("body", kit.cyl(0.005, -PZ, PZ, (x, 0.208), "z", 8, slot="metal", bev=0))
    # the push handle across the left end, standing out beyond the posts
    p.add("body", c.tube([(-PX, 0.830, -PZ), (-0.490, 0.885, -PZ), (-0.490, 0.885, PZ),
                          (-PX, 0.830, PZ)], 0.014, 10, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.017, -PZ + 0.060, PZ - 0.060, (-0.490, 0.885), "z", 12, slot="plastic",
                          bev=0.001))


def ball(p, cx, cy, cz):
    prof = [(-BALL_R, 0.001), (-0.104, 0.060), (-0.060, 0.104), (0.0, BALL_R), (0.060, 0.104),
            (0.104, 0.060), (BALL_R, 0.001)]
    p.add("body", kit.lathe(prof, (cx, cy, cz), "y", 16, slot="fabric", bev=0))
    # the equator seam and one meridian seam, dark cords on the surface
    eq = [(cx + (BALL_R + 0.001) * math.cos(2 * math.pi * i / 20), cy,
           cz + (BALL_R + 0.001) * math.sin(2 * math.pi * i / 20)) for i in range(20)]
    p.add("body", c.tube(eq, 0.0035, 6, closed=True, slot="plastic"))
    mer = [(cx + (BALL_R + 0.001) * math.cos(2 * math.pi * i / 20),
            cy + (BALL_R + 0.001) * math.sin(2 * math.pi * i / 20), cz) for i in range(20)]
    p.add("body", c.tube(mer, 0.0035, 6, closed=True, slot="plastic"))


def balls(p):
    # three layers nested in the cage: each upper ball sits in the pocket
    # between the pair below it (0.205 up for 0.13 across, balls touching)
    for x in (-0.260, 0.0, 0.260):
        for z in (-0.130, 0.130):
            ball(p, x, 0.325, z)
    for x in (-0.130, 0.130):
        for z in (-0.130, 0.130):
            ball(p, x, 0.530, z)
    for z in (-0.130, 0.130):
        ball(p, 0.0, 0.735, z)


def ball_cart():
    p = c.Prop("ball_cart", "ball_cart")
    frame(p)
    balls(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.80, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"ball_cart": ball_cart}
