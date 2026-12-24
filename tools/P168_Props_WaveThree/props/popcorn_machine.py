"""The popcorn cart (P373 batch 63), not lootable: `popcorn_machine`. 0.94 x 1.72 x 0.62 m.

A theatre popcorn maker on its cart: two spoked wheels and two stub legs, a panelled base cabinet with a drawer and a
push handle, the open glass case's corner posts and rails with the hanging kettle and a heap of popcorn, a domed
roof with a lamp box and a finial, and a metal scoop."""
import math
import random

import common as c
from common import kit

W, H, D = 0.94, 1.72, 0.62
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BW, BD = 0.330, 0.260           # the case's half width and half depth
FLOOR = 0.860                   # the case's floor
TOP = 1.420                     # under the roof


def wheel(p, x, s):
    r, y, z = 0.200, 0.200, -0.050
    xa, xb = sorted((x, x + s * 0.036))
    p.add("body", kit.lathe([(xa, r - 0.030), (xa, r), (xb, r), (xb, r - 0.030)], (0, y, z), "x", 28, closed=True,
                            slot="plastic", bev=0.006))
    p.add("body", kit.lathe([(xa + 0.008, r - 0.052), (xa + 0.008, r - 0.030), (xb - 0.008, r - 0.030),
                             (xb - 0.008, r - 0.052)], (0, y, z), "x", 28, closed=True, slot="metal", bev=0.002))
    for k in range(4):
        spoke = c.box(xa + 0.012, xb - 0.012, y - 0.010, y + 0.010, z - r + 0.045, z + r - 0.045, slot="metal",
                      bev=0.003, seg=1)
        p.add("body", spoke.rot_x(math.pi * k / 4, (0, y, z)))
    xa, xb = sorted((x - s * 0.040, x + s * 0.052))
    p.add("body", kit.cyl(0.034, xa, xb, (y, z), "x", 16, slot="metal", bev=0.004))


def cart(p):
    for s in (-1, 1):
        wheel(p, s * 0.360, s)
        x = s * 0.270                   # the front legs
        p.add("body", c.box(x - 0.028, x + 0.028, 0.030, 0.400, 0.170, 0.226, slot="wood", bev=0.008, seg=1))
        p.add("body", kit.cyl(0.036, 0.0, 0.030, (x, 0.198), "y", 14, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.016, -0.350, 0.350, (0.200, -0.050), "x", 10, slot="metal", bev=0.001))
    # the cabinet
    p.add("body", c.box(-0.320, 0.320, 0.370, 0.815, -0.245, 0.245, slot="enamel", bev=0.010))
    p.add("body", c.box(-0.345, 0.345, 0.815, FLOOR, -0.272, 0.272, slot="wood", bev=0.010, seg=2))
    p.add("body", c.box(-0.335, 0.335, 0.355, 0.385, -0.258, 0.258, slot="wood", bev=0.006, seg=1))
    for x0, x1 in ((-0.280, -0.015), (0.015, 0.280)):
        p.add("body", c.frame_loft(x0, x1, 0.420, 0.680, [(0.0, 0.245), (0.0, 0.256), (0.012, 0.260),
                                                          (0.022, 0.248), (0.022, 0.245)], slot="metal"))
    p.add("body", c.box(-0.270, 0.270, 0.705, 0.795, 0.245, 0.258, slot="plastic", bev=0.004, seg=1))   # drawer
    p.add("body", c.tube([(-0.080, 0.750, 0.258), (-0.075, 0.750, 0.285), (0.075, 0.750, 0.285),
                          (0.080, 0.750, 0.258)], 0.008, 8, closed=False, slot="metal"))
    # the push handle on the left
    p.add("body", c.tube([(-0.320, 0.780, -0.180), (-0.440, 0.800, -0.180), (-0.455, 0.800, -0.140),
                          (-0.455, 0.800, 0.140), (-0.440, 0.800, 0.180), (-0.320, 0.780, 0.180)], 0.013, 10,
                         closed=False, slot="metal"))


def case(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * BW, sz * BD
            p.add("body", c.box(x - 0.015, x + 0.015, FLOOR, TOP, z - 0.015, z + 0.015, slot="metal", bev=0.006,
                                seg=1))
    for y0, y1 in ((FLOOR, FLOOR + 0.040), (TOP - 0.040, TOP)):
        for z in (-BD, BD):
            p.add("body", c.box(-BW, BW, y0, y1, z - 0.010, z + 0.010, slot="metal", bev=0.003, seg=1))
        for x in (-BW, BW):
            p.add("body", c.box(x - 0.010, x + 0.010, y0, y1, -BD, BD, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-BW, BW, FLOOR, TOP, -BD - 0.006, -BD + 0.004, slot="paper", bev=0.001, seg=1))  # back wall
    # the kettle hung from the roof, its lids, the crank and the cord
    y, x = 1.130, -0.050
    p.add("body", kit.lathe([(y - 0.005, 0.070), (y + 0.020, 0.108), (y + 0.125, 0.115), (y + 0.135, 0.122),
                             (y + 0.145, 0.108), (y + 0.165, 0.030), (y + 0.185, 0.026)], (x, 0, -0.040), "y", 20,
                            slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.014, y + 0.180, TOP, (x, -0.040), "y", 8, slot="metal", bev=0))
    p.add("body", c.tube([(x + 0.110, y + 0.080, -0.040), (x + 0.190, y + 0.090, -0.040),
                          (x + 0.190, y + 0.090, 0.040)], 0.008, 8, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.017, 0.030, 0.085, (x + 0.190, y + 0.090), "z", 10, slot="plastic", bev=0.003))
    p.add("body", c.tube([(x - 0.050, y + 0.165, -0.040), (x - 0.150, y + 0.130, -0.150),
                          (x - 0.180, TOP, -0.220)], 0.006, 6, closed=False, slot="plastic"))


def popcorn(p):
    rnd = random.Random(5)
    for _ in range(190):
        x, z = rnd.uniform(-0.295, 0.295), rnd.uniform(-0.230, 0.230)
        top = 0.135 * max(0.15, 1 - ((x - 0.08) / 0.36) ** 2 - (z / 0.34) ** 2)
        y = FLOOR + 0.014 + rnd.uniform(0.35, 1.0) * top
        r = rnd.uniform(0.016, 0.026)
        kernel = kit.lathe([(y - r * 0.8, 0.0), (y - r * 0.2, r), (y + r * 0.5, r * 0.75), (y + r * 0.8, 0.0)],
                           (x, 0, z), "y", 5, slot="paper", bev=0, phase=rnd.uniform(0, 3))
        kernel.rot("X", rnd.uniform(-0.5, 0.5), (x, y, z))
        p.add("body", kernel)
    p.add("body", c.box(-BW + 0.012, BW - 0.012, FLOOR, FLOOR + 0.040, -BD + 0.006, BD - 0.012, slot="paper",
                        bev=0.01, seg=1))
    # the scoop stuck in the heap
    scoop = [kit.lathe([(0.0, 0.040), (0.095, 0.048)], (0.110, 1.010, 0.090), "x", 12, slot="metal", bev=0.001),
             kit.cyl(0.012, 0.010, 0.120, (1.010, 0.090), "x", 8, slot="plastic", bev=0.002)]
    for q in scoop:
        q.rot("Z", 0.45, (0.110, 1.010, 0.090))
    p.add("body", *scoop)


def roof(p):
    def ring(hx, hz, y):
        return [(-hx, y, -hz), (hx, y, -hz), (hx, y, hz), (-hx, y, hz)]
    p.add("body", c.loft([ring(0.380, 0.300, TOP), ring(0.380, 0.300, TOP + 0.030)], "wood", 0.006, 1))
    # the lamp box with a scalloped awning under its front edge
    p.add("body", c.box(-0.360, 0.360, TOP + 0.030, TOP + 0.150, -0.285, 0.285, slot="enamel", bev=0.008))
    for i in range(9):
        x = -0.320 + 0.080 * i
        p.add("body", kit.section([(x - 0.040, TOP + 0.150), (x - 0.040, TOP + 0.075), (x, TOP + 0.045),
                                   (x + 0.040, TOP + 0.075), (x + 0.040, TOP + 0.150)], 0.285, 0.296,
                                  slot="fabric" if i % 2 else "paper", bev=0.002, seg=1))
    p.add("body", c.loft([ring(0.380, 0.305, TOP + 0.150), ring(0.370, 0.295, TOP + 0.175),
                          ring(0.290, 0.230, TOP + 0.225), ring(0.150, 0.120, TOP + 0.262),
                          ring(0.040, 0.035, TOP + 0.270)], "metal", 0.005, 1))
    p.add("body", kit.lathe([(TOP + 0.265, 0.022), (TOP + 0.285, 0.012), (TOP + 0.300, 0.026), (TOP + 0.300, 0.0)],
                            (0, 0, 0), "y", 12, slot="metal", bev=0))


def popcorn_machine():
    p = c.Prop("popcorn_machine", "popcorn_machine")
    cart(p)
    case(p)
    popcorn(p)
    roof(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 1.10, BD)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"popcorn_machine": popcorn_machine}
