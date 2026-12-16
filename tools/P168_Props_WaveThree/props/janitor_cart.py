"""The janitor's cart (S107 batch 35), not lootable: `janitor_cart`. 1.12 x 1.02 x 0.56 m.

Free standing in the store room: a housekeeping cart on castors with a closed lower cabinet (door, latch and
vent slots on the front), an open middle shelf behind a front rail, a work deck on top with a back lip carrying
spray bottles, a canister, a small bucket and folded cloths, a refuse bag slung on the left end, a mop clipped
up the back and a push handle at the right end."""
import math

import common as c
from common import kit

W, H, D = 1.12, 1.02, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def castor(p, x, z, swing):
    r, trail = 0.055, 0.018
    wz = z - trail
    parts = [kit.cyl(r, x - 0.017, x + 0.017, (r, wz), "x", 16, slot="plastic", bev=0.002),
             kit.cyl(0.010, x - 0.028, x + 0.028, (r, wz), "x", 10, slot="metal", bev=0),
             c.box(x - 0.028, x + 0.028, 0.068, 0.112, wz - 0.014, wz - 0.010, slot="metal", bev=0.001, seg=1),
             c.box(x - 0.028, x + 0.028, 0.068, 0.112, wz + 0.010, wz + 0.014, slot="metal", bev=0.001, seg=1)]
    for q in parts:
        q.rot("Y", swing, (x, 0.0, z))
        p.add("body", q)
    p.add("body", kit.cyl(0.015, 0.110, 0.130, (x, z), "y", 12, slot="metal", bev=0.001))


def lower_cabinet(p):
    # the closed cabinet below, on its castor frame, with the door on the front
    p.add("body", c.box(-0.480, 0.480, 0.160, 0.200, -0.240, 0.240, slot="plastic", bev=0.004))
    p.add("body", c.box(-0.480, 0.480, 0.200, 0.620, BACK + 0.020, 0.220, slot="plastic", bev=0.006))
    p.add("body", c.box(-0.420, 0.420, 0.240, 0.580, 0.220, 0.242, slot="fabric", bev=0.004))
    p.add("body", c.frame_loft(-0.385, 0.385, 0.275, 0.545,
                               [(0.0, 0.241), (0.004, 0.245), (0.012, 0.245), (0.014, 0.241)], slot="plastic"))
    # latch handle at the door's right edge and vent slots low on the front frame
    p.add("body", kit.cyl(0.011, 0.330, 0.470, (0.400, 0.248), "y", 10, slot="metal", bev=0.001))
    for i in range(4):
        x = -0.300 + i * 0.200
        p.add("body", c.box(x - 0.055, x + 0.055, 0.205, 0.225, 0.238, 0.243, slot="plastic", bev=0.001, seg=1))


def middle_and_deck(p):
    # end panels between cabinet and deck, a back panel, and the open shelf's floor
    for s in (-1, 1):
        p.add("body", c.box(min(s * 0.460, s * 0.480), max(s * 0.460, s * 0.480), 0.620, 0.865, -0.240, 0.240,
                            slot="plastic", bev=0.003))
    p.add("body", c.box(-0.480, 0.480, 0.620, 0.865, BACK + 0.020, BACK + 0.040, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.480, 0.480, 0.620, 0.640, -0.240, 0.240, slot="plastic", bev=0.002, seg=1))
    # the retaining rail across the open front of the middle shelf
    p.add("body", kit.cyl(0.011, -0.460, 0.460, (0.830, 0.235), "x", 10, slot="metal", bev=0.001))
    # the work deck with its raised back and end lips
    p.add("body", c.box(-0.520, 0.520, 0.865, 0.895, BACK + 0.020, FRONT - 0.020, slot="enamel", bev=0.005))
    p.add("body", c.box(-0.520, 0.520, 0.895, 0.975, BACK + 0.020, BACK + 0.042, slot="enamel", bev=0.003))
    for s in (-1, 1):
        p.add("body", c.box(min(s * 0.498, s * 0.520), max(s * 0.498, s * 0.520), 0.895, 0.950, BACK + 0.020,
                            FRONT - 0.020, slot="enamel", bev=0.003))
    # a rolled front edge to the deck
    p.add("body", kit.cyl(0.013, -0.520, 0.520, (0.895, FRONT - 0.033), "x", 12, slot="metal", bev=0.001))


def bottles(p):
    # two spray bottles and a canister along the back of the deck
    for x, slot in ((-0.380, "enamel"), (-0.265, "paper")):
        p.add("body", kit.lathe([(0.895, 0.0), (0.895, 0.034), (0.905, 0.038), (0.975, 0.038), (0.990, 0.022),
                                 (1.000, 0.018)], (x, 0, -0.150), "y", 16, slot=slot, bev=0))
        p.add("body", kit.cyl(0.040, 0.935, 0.960, (x, -0.150), "y", 16, slot="fabric", bev=0))
        p.add("body", kit.cyl(0.016, 0.995, 1.008, (x, -0.150), "y", 12, slot="plastic", bev=0.001))
        p.add("body", c.box(x - 0.016, x + 0.016, 1.004, 1.020, -0.175, -0.125, slot="plastic", bev=0.002, seg=1))
        p.add("body", c.box(x - 0.016, x + 0.016, 0.994, 1.004, -0.130, -0.085, slot="plastic", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.052, 0.895, 1.005, (-0.120, -0.150), "y", 18, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.054, 0.960, 0.980, (-0.120, -0.150), "y", 18, slot="fabric", bev=0.001))
    p.add("body", kit.cyl(0.024, 1.005, 1.020, (-0.120, -0.150), "y", 12, slot="plastic", bev=0.001))
    # folded cloths stacked at the left of the deck
    for i, (turn, zz) in enumerate(((0.06, -0.020), (-0.05, 0.010), (0.10, -0.005))):
        cloth = c.soft_box((0.200, 0.022, 0.150), 0.009, flat=(6, 1, 4), round_=2, slot="paper" if i else "fabric")
        p.add("body", cloth.rot("Y", turn, (-0.360, 0.0, zz)).move(-0.360, 0.906 + i * 0.023, zz))
    # the small bucket at the right of the deck, tapered, with its handle dropped to the front lip
    rings = []
    for hw_, hd, y in ((0.085, 0.065, 0.895), (0.108, 0.085, 1.005)):
        pts = kit.fillet(kit.rrect(2 * hw_, 2 * hd, 0.030))
        rings.append([(q.x + 0.330, y, q.y + 0.055) for q in pts])
    p.add("body", c.loft(rings, "plastic", bev=0.001))
    p.add("body", c.box(0.238, 0.422, 0.968, 0.978, -0.010, 0.120, slot="fabric", bev=0.0005, seg=1))
    handle = c.tube([(0.232, 0.995, 0.055), (0.245, 0.910, 0.150), (0.330, 0.895, 0.185),
                     (0.415, 0.910, 0.150), (0.428, 0.995, 0.055)], 0.006, 8, closed=False, slot="metal")
    p.add("body", handle)


def ends(p):
    # the refuse bag slung on the left end: a fabric sack under a rim bar
    p.add("body", kit.cyl(0.010, -0.150, 0.150, (-0.500, 0.820), "z", 10, slot="metal", bev=0.001))
    sack = c.soft_box((0.060, 0.340, 0.300), 0.020, flat=(2, 8, 8), round_=2, slot="fabric")
    p.add("body", sack.move(-0.520, 0.630, 0.0))
    p.add("body", c.box(-0.550, -0.495, 0.795, 0.815, -0.155, 0.155, slot="plastic", bev=0.003))
    # the mop clipped up the back: handle to the top of the back lip, head hanging at shelf height
    p.add("body", kit.cyl(0.011, 0.430, 1.015, (0.300, BACK + 0.016), "y", 10, slot="wood", bev=0.001))
    p.add("body", c.box(0.262, 0.338, 0.400, 0.445, BACK + 0.002, BACK + 0.030, slot="plastic", bev=0.002))
    strands = c.soft_box((0.090, 0.180, 0.045), 0.018, flat=(3, 6, 2), round_=2, slot="fabric")
    p.add("body", strands.move(0.300, 0.305, BACK + 0.028))
    for y in (0.500, 0.930):
        p.add("body", c.box(0.282, 0.318, y - 0.014, y + 0.014, BACK + 0.002, BACK + 0.030, slot="metal",
                            bev=0.001, seg=1))
    # the push handle at the right end
    for z in (-0.180, 0.180):
        p.add("body", kit.cyl(0.012, 0.480, 0.540, (0.900, z), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.014, -0.180, 0.180, (0.540, 0.900), "z", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.016, -0.110, 0.110, (0.540, 0.900), "z", 12, slot="fabric", bev=0.001))


def janitor_cart():
    p = c.Prop("janitor_cart", "janitor_cart")
    for x, z, a in ((-0.440, -0.190, 0.35), (0.440, -0.190, -0.20), (-0.440, 0.190, -0.45), (0.440, 0.190, 0.28)):
        castor(p, x, z, a)
    lower_cabinet(p)
    middle_and_deck(p)
    bottles(p)
    ends(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.45, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"janitor_cart": janitor_cart}
