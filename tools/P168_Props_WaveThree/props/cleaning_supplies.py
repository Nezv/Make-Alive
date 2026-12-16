"""The cleaning supplies (S107 batch 46), not lootable: `cleaning_supplies`. 0.88 x 0.46 x 0.42 m.

A floor grouping in the school store against the wall: an open slatted crate of bottles and jugs (trigger
sprays, handled detergent jugs, tall canisters) packed with boxes and cloths, and a bucket beside it on the
floor. Flat backed at the crate's back. A cluster of unlike containers at mixed heights in a crate, not a
shelved unit (the store room's `metal_shelving`) and not a cart."""
import math

import common as c
from common import kit

W, H, D = 0.88, 0.46, 0.42
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CRATE_Y = 0.300


def crate(p):
    # a shallow open crate: a floor, corner posts, slatted sides with gaps, a rim round the top
    p.add("body", c.box(-0.330, 0.150, 0.015, 0.045, -0.180, 0.140, slot="plastic", bev=0.003, seg=1))
    for sx in (-1, 1):
        for sz in (-1, 1):
            x = -0.090 + sx * 0.240
            z = -0.020 + sz * 0.155
            p.add("body", c.box(x - 0.016, x + 0.016, 0.0, CRATE_Y, z - 0.016, z + 0.016, slot="plastic",
                                bev=0.002, seg=1))
    for sz in (-1, 1):
        zc = -0.020 + sz * 0.155
        for y in (0.070, 0.150, 0.230):
            p.add("body", c.box(-0.330, 0.150, y, y + 0.034, zc - 0.008, zc + 0.008, slot="plastic",
                                bev=0.002, seg=1))
        p.add("body", c.box(-0.335, 0.155, CRATE_Y - 0.030, CRATE_Y, zc - 0.010, zc + 0.010, slot="plastic",
                            bev=0.003, seg=1))
    for sx in (-1, 1):
        xc = -0.090 + sx * 0.240
        for y in (0.070, 0.150, 0.230):
            p.add("body", c.box(xc - 0.008, xc + 0.008, y, y + 0.034, -0.175, 0.135, slot="plastic",
                                bev=0.002, seg=1))


def spray(p, x, y, z, slot, turn):
    parts = [kit.lathe([(0.0, 0.0), (0.0, 0.036), (0.010, 0.040), (0.170, 0.040), (0.195, 0.024),
                        (0.210, 0.017)], (0, 0, 0), "y", 14, slot=slot, bev=0),
             kit.cyl(0.017, 0.210, 0.232, (0.0, 0.0), "y", 10, slot="plastic", bev=0.001),
             c.box(-0.017, 0.017, 0.226, 0.256, -0.012, 0.062, slot="plastic", bev=0.002, seg=1),
             kit.cyl(0.0075, 0.055, 0.068, (0.0, 0.242), "z", 8, slot="plastic", bev=0),
             kit.cyl(0.0415, 0.060, 0.115, (0.0, 0.0), "y", 14, slot="paper", bev=0)]
    trig = c.box(-0.004, 0.004, 0.168, 0.232, 0.042, 0.053, slot="plastic", bev=0.001, seg=1)
    parts.append(trig.rot("X", 0.35, (0.0, 0.232, 0.047)))
    for q in parts:
        q.rot("Y", turn, (0.0, 0.0, 0.0)).move(x, y, z)
        p.add("body", q)


def jug(p, x, y, z, slot, turn=0.0):
    parts = [kit.lathe([(0.0, 0.0), (0.0, 0.058), (0.014, 0.064), (0.210, 0.064), (0.240, 0.042),
                        (0.252, 0.030)], (0, 0, 0), "y", 16, slot=slot, bev=0),
             kit.cyl(0.022, 0.252, 0.276, (0.0, 0.0), "y", 12, slot="fabric", bev=0.001),
             kit.cyl(0.0655, 0.085, 0.135, (0.0, 0.0), "y", 16, slot="paper", bev=0)]
    arch = c.tube([(0.012, 0.262, 0.0), (0.050, 0.305, 0.0), (0.082, 0.262, 0.0)], 0.010, 8, closed=False,
                  slot="plastic")
    parts.append(arch)
    for q in parts:
        q.rot("Y", turn, (0.0, 0.0, 0.0)).move(x, y, z)
        p.add("body", q)


def contents(p):
    y = 0.045
    spray(p, -0.260, y, -0.090, "enamel", 0.4)
    spray(p, -0.150, y, -0.110, "paper", -0.3)
    jug(p, -0.020, y, -0.080, "plastic", 0.5)
    jug(p, -0.220, y, 0.055, "enamel", -0.4)
    # tall canisters at the crate's right end, behind a stack of boxes and folded cloths
    for x, z, slot in ((0.070, -0.110, "metal"), (0.070, 0.010, "fabric")):
        p.add("body", kit.cyl(0.046, y, y + 0.400, (x, z), "y", 16, slot=slot, bev=0.002))
        p.add("body", kit.cyl(0.048, y + 0.368, y + 0.400, (x, z), "y", 16, slot="plastic", bev=0.002))
        p.add("body", kit.cyl(0.0475, y + 0.180, y + 0.250, (x, z), "y", 16, slot="paper", bev=0))
    p.add("body", c.box(-0.290, -0.120, y, y + 0.090, 0.050, 0.130, slot="paper", bev=0.003, seg=1))
    for i, (turn, dx) in enumerate(((0.06, 0.0), (-0.05, 0.010))):
        cloth = c.soft_box((0.190, 0.026, 0.130), 0.010, flat=(6, 1, 4), round_=2,
                           slot="fabric" if i else "paper")
        p.add("body", cloth.rot("Y", turn, (0.0, 0.0, 0.0)).move(-0.050 + dx, y + 0.013 + i * 0.027, 0.075))
    # a bucket beside the crate (right), on the floor
    rings = []
    for hw_, hd, yy in ((0.095, 0.075, 0.0), (0.118, 0.095, 0.230)):
        pts = kit.fillet(kit.rrect(2 * hw_, 2 * hd, 0.035))
        rings.append([(q.x + 0.300, yy, q.y + 0.020) for q in pts])
    p.add("body", c.loft(rings, "fabric", bev=0.001))
    p.add("body", c.box(0.195, 0.405, 0.205, 0.215, -0.040, 0.085, slot="plastic", bev=0.001, seg=1))
    handle = c.tube([(0.195, 0.215, 0.020), (0.220, 0.120, 0.130), (0.300, 0.105, 0.150),
                     (0.382, 0.120, 0.130), (0.405, 0.215, 0.020)], 0.006, 8, closed=False, slot="metal")
    p.add("body", handle)


def cleaning_supplies():
    p = c.Prop("cleaning_supplies", "cleaning_supplies")
    crate(p)
    contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.35, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cleaning_supplies": cleaning_supplies}
