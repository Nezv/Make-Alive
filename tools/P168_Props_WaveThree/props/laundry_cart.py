"""The laundry cart (S107 batch 42), not lootable: `laundry_cart`. 1.18 x 1.02 x 0.64 m (the push handle sets the length).

Free standing in the military laundry: a rigid moulded cart body, narrower at the foot than at the rim, on a
steel chassis with four swivelling castors, a rolled rim tube round the top, a push handle across one end and
a pull handle across the other, stiffening ribs and a hand slot on its long sides, and clean linen heaped in
the top with a sheet draped over the front rim. Solid-sided with a heap, unlike the open cage of the linen cart."""
import math

import common as c
from common import kit

W, H, D = 1.18, 1.02, 0.64
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def ring(hw, hd, r, y):
    pts = kit.fillet(kit.rrect(2 * hw, 2 * hd, r))
    return [(q.x, y, q.y) for q in pts]


def castor(p, x, z, swing):
    r = 0.075
    wz = z - 0.020
    parts = [kit.cyl(r, x - 0.022, x + 0.022, (r, wz), "x", 16, slot="plastic", bev=0.002),
             kit.cyl(0.012, x - 0.034, x + 0.034, (r, wz), "x", 10, slot="metal", bev=0),
             c.box(x - 0.032, x + 0.032, 0.085, 0.145, wz - 0.016, wz - 0.012, slot="metal", bev=0.001, seg=1),
             c.box(x - 0.032, x + 0.032, 0.085, 0.145, wz + 0.012, wz + 0.016, slot="metal", bev=0.001, seg=1)]
    for q in parts:
        q.rot("Y", swing, (x, 0.0, z))
        p.add("body", q)
    p.add("body", kit.cyl(0.018, 0.140, 0.175, (x, z), "y", 12, slot="metal", bev=0.001))
    p.add("body", c.box(x - 0.045, x + 0.045, 0.170, 0.200, z - 0.040, z + 0.040, slot="metal", bev=0.001, seg=1))


def chassis(p):
    # the steel chassis under the body, castors at its corners
    p.add("body", c.box(-0.360, 0.360, 0.200, 0.270, -0.210, 0.210, slot="metal", bev=0.003, seg=1))
    for sz in (-1, 1):
        p.add("body", kit.cyl(0.014, -0.320, 0.320, (0.215, sz * 0.200), "x", 10, slot="metal", bev=0.001))
    for x, z, a in ((-0.300, -0.180, 0.35), (0.300, -0.180, -0.20), (-0.300, 0.180, -0.45), (0.300, 0.180, 0.28)):
        castor(p, x, z, a)


def body_cart(p):
    # the moulded body: out up the outside, over the rim, down the inside to the inner floor
    rings = [ring(0.360, 0.220, 0.055, 0.280),
             ring(0.410, 0.250, 0.060, 0.520),
             ring(0.460, 0.275, 0.065, 0.760),
             ring(0.480, 0.290, 0.065, 0.880),
             ring(0.490, 0.300, 0.070, 0.905),
             ring(0.460, 0.270, 0.060, 0.905),
             ring(0.420, 0.250, 0.055, 0.620),
             ring(0.380, 0.230, 0.050, 0.360)]
    p.add("body", c.loft(rings, "plastic", bev=0.0015, seg=1))
    # the foot band and the rolled rim tube
    foot = [ring(0.363, 0.223, 0.055, 0.280), ring(0.370, 0.228, 0.055, 0.320)]
    p.add("body", c.loft(foot, "fabric", bev=0.001, seg=1, cap0=False, cap1=False))
    p.add("body", c.tube(ring(0.492, 0.302, 0.070, 0.908), 0.016, 8, closed=True, slot="plastic"))
    # stiffening ribs down the long sides, following the taper, and the hand slot on the front face
    for sz in (-1, 1):
        z0, z1 = sorted((sz * 0.255, sz * 0.268))
        for x in (-0.320, -0.160, 0.0, 0.160, 0.320):
            rib = c.box(x - 0.016, x + 0.016, 0.340, 0.850, z0, z1, slot="plastic", bev=0.002, seg=1)
            p.add("body", rib.rot("X", sz * 0.115, (x, 0.595, sz * 0.261)))
    slot = c.box(-0.190, 0.190, 0.700, 0.760, 0.272, 0.284, slot="fabric", bev=0.002, seg=1)
    p.add("body", slot.rot("X", 0.115, (0.0, 0.730, 0.278)))
    back_slot = c.box(-0.190, 0.190, 0.700, 0.760, -0.284, -0.272, slot="fabric", bev=0.002, seg=1)
    p.add("body", back_slot.rot("X", -0.115, (0.0, 0.730, -0.278)))
    # the label plate on the front, between the ribs
    p.add("body", c.box(-0.085, 0.085, 0.520, 0.600, 0.248, 0.255, slot="enamel", bev=0.001, seg=1).rot(
        "X", 0.115, (0.0, 0.560, 0.251)))


def handles(p):
    # the push handle across the right end, up from the rim on two arms, with a grip sleeve
    for sz in (-1, 1):
        p.add("body", c.tube([(0.470, 0.890, sz * 0.210), (0.545, 0.960, sz * 0.210)], 0.015, 10, closed=False,
                             slot="metal"))
    p.add("body", kit.cyl(0.018, -0.210, 0.210, (0.545, 0.960), "z", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.021, -0.090, 0.090, (0.545, 0.960), "z", 12, slot="fabric", bev=0.001))
    # the pull handle low across the left end
    for sz in (-1, 1):
        p.add("body", kit.cyl(0.013, -0.485, -0.455, (0.780, sz * 0.180), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.015, -0.180, 0.180, (-0.495, 0.780), "z", 12, slot="plastic", bev=0.001))


def laundry(p):
    # clean linen heaped in the top, kept inside the handles' height, a sheet over the front rim
    for x, z, w, h, dep, turn, cy in ((-0.200, 0.020, 0.420, 0.120, 0.300, 0.12, 0.885),
                                     (0.180, -0.030, 0.380, 0.105, 0.270, -0.18, 0.885),
                                     (0.0, 0.050, 0.320, 0.090, 0.230, 0.35, 0.905)):
        lump = c.soft_box((w, h, dep), 0.040, flat=(6, 2, 5), round_=2, slot="enamel")
        p.add("body", lump.rot("Y", turn, (0.0, 0.0, 0.0)).move(x, cy, z))
    hang = c.box(0.120, 0.360, 0.720, 0.910, 0.288, 0.300, slot="paper", bev=0.004, seg=1)
    p.add("body", hang.rot("X", 0.115, (0.240, 0.910, 0.294)))
    p.add("body", c.box(0.120, 0.360, 0.902, 0.928, 0.265, 0.305, slot="paper", bev=0.004, seg=1))


def laundry_cart():
    p = c.Prop("laundry_cart", "laundry_cart")
    chassis(p)
    body_cart(p)
    handles(p)
    laundry(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (HW, 0.96, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"laundry_cart": laundry_cart}
