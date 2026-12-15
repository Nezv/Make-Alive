"""The winged drying rack (S107 batch 41), not lootable: `drying_rack`. 0.96 x 1.14 x 0.68 m.

A folding clothes airer for the laundry, wings raised: splayed end-frame legs with feet and stretchers, a
flat centre platform of rungs between the side rails, and a wing panel hinged along each side rail and lifted
to about 35 degrees, a towel draped over the centre rungs."""
import math

import common as c
from common import kit

W, H, D = 0.96, 1.14, 0.68
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP_Y = 0.980
HX = 0.270
WING = math.radians(35)


def end_frame(p, sx):
    x = sx * HX
    for sz in (-1, 1):
        p.add("body", c.tube([(x, TOP_Y, sz * 0.210), (x, 0.040, sz * 0.300)], 0.011, 10, closed=False,
                             slot="metal"))
        p.add("body", c.box(x - 0.030, x + 0.030, 0.0, 0.018, sz * 0.300 - 0.035, sz * 0.300 + 0.035,
                            slot="plastic", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.008, -0.270, 0.270, (x, 0.350), "z", 8, slot="metal", bev=0))


def centre(p):
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.011, -0.240, 0.240, (sx * HX, TOP_Y), "z", 12, slot="metal", bev=0.001))
    for sz in (-1, 1):
        p.add("body", kit.cyl(0.009, -HX, HX, (TOP_Y, sz * 0.240), "x", 10, slot="metal", bev=0.001))
    for z in (-0.180, -0.090, 0.0, 0.090, 0.180):
        p.add("body", kit.cyl(0.008, -HX, HX, (TOP_Y, z), "x", 10, slot="metal", bev=0))


def wing(p, s):
    """One raised wing: built flat from the hinge line, then turned up about it (axis along z)."""
    pieces = []
    x0, x1 = sorted((s * HX, s * (HX + 0.240)))
    outer = s * (HX + 0.240)
    pieces.append(kit.cyl(0.010, -0.240, 0.240, (outer, TOP_Y), "z", 12, slot="metal", bev=0.001))
    for z in (-0.240, 0.240):
        pieces.append(kit.cyl(0.009, x0, x1, (TOP_Y, z), "x", 10, slot="metal", bev=0.001))
    for z in (-0.180, -0.090, 0.0, 0.090, 0.180):
        pieces.append(kit.cyl(0.008, x0, x1, (TOP_Y, z), "x", 10, slot="metal", bev=0))
    for q in pieces:
        p.add("body", q.rot("Z", s * WING, (s * HX, TOP_Y, 0.0)))


def towel(p):
    # a towel folded over a centre rung: an inverted-U slab in the (z, y) plane, run across x
    prof = [(-0.105, 0.875), (-0.105, 1.002), (0.105, 1.002), (0.105, 0.875), (0.050, 0.875),
            (0.050, 0.948), (-0.050, 0.948), (-0.050, 0.875)]
    p.add("body", kit.prism(prof, -0.130, 0.130, slot="fabric", bev=0.004, seg=1))


def drying_rack():
    p = c.Prop("drying_rack", "drying_rack")
    for sx in (-1, 1):
        end_frame(p, sx)
    # the stretchers between the end frames, front and back, low down
    for sz in (-1, 1):
        z = sz * 0.270
        p.add("body", kit.cyl(0.008, -HX, HX, (0.350, z), "x", 10, slot="metal", bev=0))
    centre(p)
    wing(p, 1)
    wing(p, -1)
    towel(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, TOP_Y, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"drying_rack": drying_rack}
