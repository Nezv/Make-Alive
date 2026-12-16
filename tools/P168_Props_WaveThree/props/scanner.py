"""The flatbed scanner (S107 batch 38), not lootable: `scanner`. 0.46 x 0.135 x 0.38 m.

Its origin is at its own bottom: it stands on the records desk. A low wide case
with a closed lid in tiles, a hinge barrel along its back edge, a control strip
with a small display and buttons on its front top edge, a paper sheet lying on
the lid and hanging a little over the front, and cooling slots on its flank."""
import math

import common as c
from common import kit

W, H, D = 0.46, 0.135, 0.38
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LID = 0.112


def case(p):
    for x in (-0.195, 0.195):
        for z in (-0.150, 0.150):
            p.add("body", kit.cyl(0.016, 0.0, 0.014, (x, z), "y", 12, slot="plastic", bev=0.001))
    # the lower case, its front face in tiles above the paper slot
    p.add("body", c.box(-HW, HW, 0.014, 0.048, BACK + 0.010, FRONT - 0.010, slot="enamel", bev=0.004, seg=1))
    xs = (-HW, -0.115, 0.0, 0.115, HW)
    for i in range(4):
        p.add("body", c.box(xs[i], xs[i + 1], 0.048, 0.082, BACK + 0.008, FRONT - 0.008, slot="enamel",
                            bev=0.001, seg=1))
    # the dark paper-entry slot low on the front, with a sheet edge showing in it
    p.add("body", c.box(-0.150, 0.150, 0.022, 0.040, FRONT - 0.012, FRONT - 0.004, slot="plastic",
                        bev=0.001, seg=1))
    p.add("body", c.box(-0.120, 0.120, 0.026, 0.036, FRONT - 0.004, FRONT - 0.001, slot="paper", bev=0, seg=1))
    # cooling slots standing proud of the right flank
    for i in range(5):
        z = -0.120 + 0.048 * i
        p.add("body", c.box(HW - 0.004, HW + 0.0005, 0.058, 0.074, z, z + 0.020, slot="fabric", bev=0.0005, seg=1))


def lid(p):
    # the lid slab in a tile grid, its hinge barrel along the back top edge
    xs = (-HW, -0.115, 0.0, 0.115, HW)
    zs = (BACK + 0.006, -0.095, 0.0, 0.095, FRONT - 0.006)
    for i in range(4):
        for j in range(4):
            p.add("body", c.box(xs[i], xs[i + 1], 0.082, LID, zs[j], zs[j + 1], slot="plastic", bev=0.0008, seg=1))
    p.add("body", kit.cyl(0.011, -0.180, 0.180, (LID - 0.004, BACK + 0.014), "x", 12, slot="fabric", bev=0.001))
    # a finger lip along the lid's front edge
    p.add("body", c.box(-0.160, 0.160, 0.082, 0.096, FRONT - 0.012, FRONT, slot="enamel", bev=0.002, seg=1))


def controls(p):
    # the control strip along the front top edge of the case, under the lid lip
    p.add("body", c.box(-0.200, 0.200, 0.082, 0.104, FRONT - 0.030, FRONT - 0.008, slot="plastic",
                        bev=0.002, seg=1))
    # a small pale display at the left of the strip, then three buttons
    p.add("body", c.box(-0.185, -0.105, 0.088, 0.098, FRONT - 0.009, FRONT - 0.005, slot="enamel",
                        bev=0.0008, seg=1))
    for i, x in enumerate((0.030, 0.085, 0.140)):
        p.add("body", kit.cyl(0.010, FRONT - 0.008, FRONT - 0.002, (x, 0.093), "z", 12,
                              slot="enamel" if i == 0 else "fabric", bev=0.001))
    p.add("body", kit.cyl(0.006, FRONT - 0.008, FRONT - 0.002, (-0.045, 0.093), "z", 10, slot="metal", bev=0))


def sheet(p):
    # a sheet lying on the closed lid, its front end turning down over the lip;
    # both parts are tiled, so no wide face spans the sheet
    top = LID
    xs = (-0.145, -0.058, 0.028, 0.115)
    zs = (-0.120, -0.030, 0.060, FRONT - 0.018)
    for i in range(3):
        for j in range(3):
            p.add("body", c.box(xs[i], xs[i + 1], top, top + 0.0025, zs[j], zs[j + 1], slot="paper", bev=0, seg=1))
    for i in range(3):
        p.add("body", c.box(xs[i], xs[i + 1], 0.045, top + 0.002, FRONT - 0.018, FRONT - 0.0155, slot="paper",
                            bev=0, seg=1))
    # faint lines of print on the flat part, no lettering
    for i in range(5):
        p.add("body", c.box(-0.115, 0.055 - 0.014 * i, top + 0.0025, top + 0.0035, -0.080 + 0.038 * i,
                            -0.072 + 0.038 * i, slot="plastic", bev=0, seg=1))


def scanner():
    p = c.Prop("scanner", "scanner")
    case(p)
    lid(p)
    controls(p)
    sheet(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"scanner": scanner}
