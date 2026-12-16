"""The hospital laundry bin (S107 batch 36), not lootable: `laundry_bin`. 0.95 x 1.02 x 0.60 m.

Free standing in the linen room: a canvas hamper bag sagging in a tubular steel frame on castors, the bag
tapered in at the foot and bulging a little at mid height, with a rolled top rim, a dark opening just under
it and a heap of white linen heaped in the top. A push bar crosses the right-hand end."""
import math

import common as c
from common import kit

W, H, D = 0.95, 1.02, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def ring(hw, hd, r, y):
    pts = kit.fillet(kit.rrect(2 * hw, 2 * hd, r))
    return [(q.x, y, q.y) for q in pts]


def castor(p, x, z, swing):
    r, trail = 0.055, 0.018
    wz = z - trail
    parts = [kit.cyl(r, x - 0.018, x + 0.018, (r, wz), "x", 16, slot="plastic", bev=0.002),
             kit.cyl(0.010, x - 0.030, x + 0.030, (r, wz), "x", 10, slot="metal", bev=0),
             c.box(x - 0.028, x + 0.028, 0.065, 0.115, wz - 0.014, wz - 0.010, slot="metal", bev=0.001, seg=1),
             c.box(x - 0.028, x + 0.028, 0.065, 0.115, wz + 0.010, wz + 0.014, slot="metal", bev=0.001, seg=1)]
    for q in parts:
        q.rot("Y", swing, (x, 0.0, z))
        p.add("body", q)
    p.add("body", kit.cyl(0.016, 0.110, 0.135, (x, z), "y", 12, slot="metal", bev=0.001))


def frame(p):
    # four legs splaying outward from the castor plates to the rim corners, as plain tubes between the two points
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", c.tube([(sx * 0.345, 0.125, sz * 0.205), (sx * 0.405, 0.940, sz * 0.260)],
                                 0.017, 10, closed=False, slot="metal"))
    # low rectangular stretcher between the legs, just above the castors
    for z in (-0.225, 0.225):
        p.add("body", kit.cyl(0.013, -0.360, 0.360, (0.175, z), "x", 10, slot="metal", bev=0.001))
    for x in (-0.360, 0.360):
        p.add("body", kit.cyl(0.013, -0.225, 0.225, (x, 0.175), "z", 10, slot="metal", bev=0.001))
    # the top rim: a steel tube rectangle the bag is laced over
    for z in (-0.265, 0.265):
        p.add("body", kit.cyl(0.016, -0.410, 0.410, (0.940, z), "x", 12, slot="metal", bev=0.001))
    for x in (-0.410, 0.410):
        p.add("body", kit.cyl(0.016, -0.265, 0.265, (x, 0.940), "z", 12, slot="metal", bev=0.001))
    # push bar across the right end, on two arms out of the rim's end tube
    for z in (-0.200, 0.200):
        p.add("body", kit.cyl(0.013, 0.410, 0.445, (0.940, z), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.015, -0.200, 0.200, (0.445, 0.940), "z", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.018, -0.090, 0.090, (0.445, 0.940), "z", 12, slot="fabric", bev=0.001))


def bag(p):
    # the canvas bag: tapered foot, a gentle bulge, a straight run to the rim; capped flat under the linen
    rings = [ring(0.335, 0.200, 0.055, 0.180),
             ring(0.380, 0.235, 0.060, 0.420),
             ring(0.395, 0.250, 0.060, 0.620),
             ring(0.390, 0.245, 0.060, 0.760),
             ring(0.385, 0.240, 0.060, 0.920)]
    p.add("body", c.loft(rings, "fabric", bev=0.002, seg=1))
    # two stitched seams round the bag, as slightly larger thin bands
    for y, hw, hd in ((0.460, 0.384, 0.239), (0.700, 0.397, 0.252)):
        band = [ring(hw, hd, 0.060, y), ring(hw, hd, 0.060, y + 0.022)]
        p.add("body", c.loft(band, "plastic", bev=0.0005, seg=1))
    # the dark mouth of the bag just under the rim
    p.add("body", c.loft([ring(0.345, 0.205, 0.050, 0.895), ring(0.360, 0.220, 0.050, 0.925)],
                         "plastic", bev=0.001, seg=1))
    # heaped linen in the top: soft lumps, the topmost still inside the prop's height
    for x, z, w, h, d, turn in ((-0.150, 0.020, 0.380, 0.110, 0.280, 0.15),
                                (0.170, -0.030, 0.340, 0.095, 0.260, -0.20),
                                (0.010, 0.050, 0.300, 0.085, 0.220, 0.40)):
        lump = c.soft_box((w, h, d), 0.035, flat=(6, 2, 5), round_=2, slot="enamel")
        p.add("body", lump.rot("Y", turn, (0.0, 0.0, 0.0)).move(x, 0.905, z))
    # a folded sheet draped over the front rim, hanging a little down the bag's front
    draped = c.soft_box((0.340, 0.280, 0.030), 0.012, flat=(6, 6, 1), round_=2, slot="paper")
    p.add("body", draped.rot("X", -0.10, (0.0, 0.0, 0.0)).move(-0.180, 0.800, 0.262))
    p.add("body", c.box(-0.350, -0.010, 0.920, 0.945, 0.230, 0.265, slot="paper", bev=0.004, seg=1))


def laundry_bin():
    p = c.Prop("laundry_bin", "laundry_bin")
    for x, z, a in ((-0.345, -0.205, 0.30), (0.345, -0.205, -0.20), (-0.345, 0.205, -0.45), (0.345, 0.205, 0.28)):
        castor(p, x, z, a)
    frame(p)
    bag(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.85, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"laundry_bin": laundry_bin}
