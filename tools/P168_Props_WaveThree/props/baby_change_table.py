"""The baby changing table (S107 batch 57), not lootable: `baby_change_table`. 0.90 x 1.00 x 0.56 m.

A freestanding wooden changing unit for the burger bar's toilets, flat backed: four legs, two open shelves with a
pack of nappies, a wipes tub and a folded towel (`clutter`), a changing top with a firm rim on all four sides, a
dark wipe-clean pad with a raised head end, and a safety strap across it."""
import common as c
from common import kit

W, H, D = 0.90, 1.00, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.86                        # the underside of the pad's tray


def frame(p):
    for x in (-0.405, 0.405):
        for z in (BACK + 0.025, FRONT - 0.025):
            p.add("body", c.box(x - 0.025, x + 0.025, 0.0, TOP, z - 0.025, z + 0.025, slot="wood", bev=0.004))
    # two shelves and a plinth rail
    for y in (0.14, 0.47):
        p.add("body", c.box(-0.405, 0.405, y, y + 0.022, BACK, FRONT, slot="wood", bev=0.003))
    # the back panel and the two side rails of the carcase
    p.add("body", c.box(-0.405, 0.405, 0.14, TOP, BACK, BACK + 0.012, slot="wood", bev=0.003))
    for x in (-0.405, 0.405):
        p.add("body", c.box(x - 0.009, x + 0.009, 0.62, TOP, BACK + 0.012, FRONT - 0.05, slot="wood", bev=0.002, seg=1))
    # the tray: a flat deck and four rims
    p.add("body", c.box(-HW, HW, TOP, TOP + 0.030, BACK, FRONT, slot="wood", bev=0.004))
    p.add("body", c.box(-HW, HW, TOP + 0.030, 0.99, BACK, BACK + 0.040, slot="wood", bev=0.006))
    p.add("body", c.box(-HW, HW, TOP + 0.030, 0.95, FRONT - 0.040, FRONT, slot="wood", bev=0.006))
    for x0, x1 in ((-HW, -HW + 0.040), (HW - 0.040, HW)):
        p.add("body", c.box(x0, x1, TOP + 0.030, 0.99, BACK + 0.040, FRONT - 0.040, slot="wood", bev=0.006))


def pad(p):
    z0, z1 = BACK + 0.045, FRONT - 0.045
    x0, x1 = -HW + 0.045, HW - 0.045
    y = TOP + 0.030
    p.add("body", c.box(x0, x1, y, y + 0.045, z0, z1, slot="plastic", bev=0.014, seg=3))
    # the head end rises: a wedge-ish bolster along the back
    p.add("body", c.box(x0, x1, y + 0.045, y + 0.075, z0, z0 + 0.10, slot="plastic", bev=0.012, seg=3))
    # the safety strap and its buckle
    p.add("body", c.box(x0 + 0.01, x1 - 0.01, y + 0.045, y + 0.049, 0.02, 0.07, slot="fabric", bev=0, seg=1))
    p.add("body", c.box(-0.035, 0.035, y + 0.049, y + 0.056, 0.015, 0.075, slot="metal", bev=0.002, seg=1))


def stock(p):
    # nappies on the upper shelf, a tub of wipes and a folded towel on the lower
    y = 0.47 + 0.022
    p.add("clutter", c.box(-0.36, -0.12, y, y + 0.16, -0.18, 0.06, slot="paper", bev=0.014, seg=3))
    p.add("clutter", c.box(-0.355, -0.125, y + 0.10, y + 0.108, -0.175, 0.055, slot="enamel", bev=0, seg=1))
    p.add("clutter", kit.cyl(0.055, y, y + 0.17, (0.12, -0.05), "y", 14, slot="enamel", bev=0.002))
    p.add("clutter", kit.cyl(0.058, y + 0.17, y + 0.185, (0.12, -0.05), "y", 14, slot="plastic", bev=0.002))
    y = 0.14 + 0.022
    for k in range(3):
        p.add("clutter", c.box(0.08, 0.36, y + k * 0.045, y + k * 0.045 + 0.040, -0.17, 0.12, slot="fabric", bev=0.012,
                               seg=2))
    p.add("clutter", c.box(-0.36, -0.10, y, y + 0.12, -0.18, 0.10, slot="plastic", bev=0.01, seg=2))


def baby_change_table():
    p = c.Prop("baby_change_table", "baby_change_table")
    frame(p)
    pad(p)
    stock(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.7)
    p.anchors["interact"] = (0.0, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"baby_change_table": baby_change_table}
