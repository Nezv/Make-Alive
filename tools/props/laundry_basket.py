"""The laundry basket (S107 batch 42), not lootable: `laundry_basket`. 0.70 x 0.52 x 0.50 m.

Free standing in the military laundry and dormitory: a low moulded plastic basket, wider at the rim than at
the foot, with a rolled lip round the top, hand slots in its ends, grip slots down its front and back, and a
heap of laundry in it with a towel draped over the front rim. Low and tub-shaped, unlike the tall canvas
laundry bin on its frame."""
import math

import common as c
from common import kit

W, H, D = 0.70, 0.52, 0.50
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def ring(hw, hd, r, y):
    pts = kit.fillet(kit.rrect(2 * hw, 2 * hd, r))
    return [(q.x, y, q.y) for q in pts]


def basket(p):
    # the moulded body: out up the outside, over the rim, and down the inside to the inner floor
    rings = [ring(0.270, 0.185, 0.055, 0.0),
             ring(0.285, 0.195, 0.055, 0.100),
             ring(0.315, 0.215, 0.060, 0.300),
             ring(0.335, 0.230, 0.060, 0.440),
             ring(0.345, 0.240, 0.065, 0.465),
             ring(0.325, 0.220, 0.055, 0.472),
             ring(0.290, 0.195, 0.050, 0.300),
             ring(0.255, 0.170, 0.045, 0.095)]
    p.add("body", c.loft(rings, "plastic", bev=0.0015, seg=1))
    # the foot band round the bottom and the rolled lip round the rim
    foot = [ring(0.272, 0.187, 0.055, 0.0), ring(0.278, 0.190, 0.055, 0.045)]
    p.add("body", c.loft(foot, "fabric", bev=0.001, seg=1, cap0=False, cap1=False))
    p.add("body", c.tube(ring(0.335, 0.230, 0.065, 0.468), 0.012, 8, closed=True, slot="plastic"))
    # hand slots in the end walls under the rim, dark against the plastic
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.329, s * 0.341))
        p.add("body", c.box(x0, x1, 0.355, 0.415, -0.085, 0.085, slot="fabric", bev=0.002, seg=1))
        p.add("body", c.box(x0, x1, 0.345, 0.355, -0.085, 0.085, slot="plastic", bev=0.001, seg=1))


def grips(p):
    # grip slots down the front and back faces, following the body's taper
    for sz in (-1, 1):
        z0, z1 = sorted((sz * 0.208, sz * 0.218))
        for x in (-0.200, -0.100, 0.0, 0.100, 0.200):
            grip = c.box(x - 0.014, x + 0.014, 0.150, 0.320, z0, z1, slot="fabric", bev=0.001, seg=1)
            p.add("body", grip.rot("X", sz * 0.12, (x, 0.235, sz * 0.213)))


def laundry(p):
    # a heap of laundry in the top, and a towel draped over the front rim hanging down the front face
    for x, z, w, h, dep, turn, cy in ((-0.120, 0.020, 0.380, 0.115, 0.270, 0.15, 0.430),
                                      (0.150, -0.030, 0.340, 0.100, 0.250, -0.20, 0.430),
                                      (0.020, 0.060, 0.290, 0.085, 0.210, 0.40, 0.452)):
        lump = c.soft_box((w, h, dep), 0.035, flat=(6, 2, 5), round_=2, slot="enamel")
        p.add("body", lump.rot("Y", turn, (0.0, 0.0, 0.0)).move(x, cy, z))
    hang = c.box(-0.280, -0.020, 0.300, 0.470, 0.232, 0.244, slot="paper", bev=0.004, seg=1)
    p.add("body", hang.rot("X", 0.10, (-0.150, 0.470, 0.238)))
    p.add("body", c.box(-0.280, -0.020, 0.462, 0.488, 0.205, 0.245, slot="paper", bev=0.004, seg=1))
    for y in (0.340, 0.395):
        stripe = c.box(-0.280, -0.020, y, y + 0.018, 0.244, 0.247, slot="fabric", bev=0)
        p.add("body", stripe.rot("X", 0.10, (-0.150, 0.470, 0.238)))


def laundry_basket():
    p = c.Prop("laundry_basket", "laundry_basket")
    basket(p)
    grips(p)
    laundry(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.42, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"laundry_basket": laundry_basket}
