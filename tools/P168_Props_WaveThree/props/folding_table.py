"""The folding trestle table (S107 batch 34), not lootable: `folding_table`. 1.80 x 0.75 x 0.76 m.

Open and standing: a pale top in two halves on a centre hinge with dark edge bands and apron rails under it, two
U-frame leg assemblies hinged under the top near its ends and splayed across the width, locking brace bars
diagonal under the top between the legs, and plastic foot caps. Used folded flat for storing in the linen room."""

import common as c
from common import kit

W, H, D = 1.80, 0.75, 0.76
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.75
UNDER = 0.705                     # the underside of the top


def top(p):
    # the two halves of the top, their meeting seam down the middle, and the hinge barrels under the seam
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.004, s * HW))
        p.add("body", c.box(x0, x1, UNDER, TOP - 0.012, BACK, FRONT, slot="enamel", bev=0.006, seg=2))
        p.add("body", c.box(x0, x1, TOP - 0.014, TOP, BACK, FRONT, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-0.004, 0.004, UNDER + 0.006, TOP - 0.010, BACK + 0.020, FRONT - 0.020, slot="plastic",
                        bev=0))
    for z in (-0.250, 0.250):
        p.add("body", kit.cyl(0.014, -0.055, 0.055, (UNDER - 0.004, z), "x", 12, slot="metal", bev=0.001))
    # apron rails under the top along both long sides and across the ends
    for z0, z1 in ((BACK + 0.045, BACK + 0.075), (FRONT - 0.075, FRONT - 0.045)):
        p.add("body", c.box(-0.800, 0.800, UNDER - 0.055, UNDER, z0, z1, slot="metal", bev=0.003, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.770, s * 0.800))
        p.add("body", c.box(x0, x1, UNDER - 0.055, UNDER, BACK + 0.045, FRONT - 0.045, slot="metal", bev=0.003,
                            seg=1))


def legs(p):
    # two U-frames hinged under the ends of the top: each a pair of legs across the width with a foot bar between
    # their feet, splayed so the feet stand wider than the top's underside
    for sx in (-1, 1):
        x = sx * 0.720
        for sz in (-1, 1):
            z = sz * 0.290
            leg = c.box(x - 0.022, x + 0.022, 0.035, UNDER - 0.010, z - 0.022, z + 0.022, slot="metal", bev=0.004)
            p.add("body", leg.rot("X", -sz * 0.07, (x, 0.035, z)))
            # the foot cap
            p.add("body", c.box(x - 0.030, x + 0.030, 0.0, 0.038, z + sz * 0.030 - 0.050, z + sz * 0.030 + 0.050,
                                slot="plastic", bev=0.006))
            # the hinge bracket where the leg meets the apron
            p.add("body", c.box(x - 0.032, x + 0.032, UNDER - 0.085, UNDER - 0.005, z - 0.034, z + 0.034,
                                slot="plastic", bev=0.003))
            p.add("body", kit.cyl(0.013, x - 0.040, x + 0.040, (UNDER - 0.045, z), "x", 10, slot="metal", bev=0))
        # the cross bar between this frame's feet, low at the back and front edges of the splay... along z
        p.add("body", kit.cyl(0.016, -0.310, 0.310, (x, 0.075), "z", 12, slot="metal", bev=0.001))
        # and a stretcher across that bar's middle up to the apron: the folding brace's mount
        p.add("body", c.box(x - 0.020, x + 0.020, 0.075, 0.300, -0.020, 0.020, slot="metal", bev=0.003, seg=1))


def braces(p):
    # the locking braces: flat bars diagonal under the top, from each leg frame's mount to the centre hinge plate
    for s in (-1, 1):
        bar = c.box(-0.018, 0.018, 0.0, 0.740, -0.014, 0.014, slot="metal", bev=0.002, seg=1)
        bar.move(s * 0.720, 0.300, 0.0)
        # swung in the x-y plane from vertical toward the centre, its foot at the leg mount, head at the hinge
        p.add("body", bar.rot("Z", s * 1.03, (s * 0.720, 0.300, 0.0)))
        p.add("body", kit.cyl(0.012, -0.028, 0.028, (s * 0.090, 0.681), "z", 10, slot="plastic", bev=0))
        p.add("body", kit.cyl(0.012, -0.028, 0.028, (s * 0.720, 0.300), "z", 10, slot="plastic", bev=0))
    p.add("body", c.box(-0.090, 0.090, UNDER - 0.040, UNDER - 0.005, -0.050, 0.050, slot="plastic", bev=0.003))


def folding_table():
    p = c.Prop("folding_table", "folding_table")
    top(p)
    legs(p)
    braces(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.72, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"folding_table": folding_table}
