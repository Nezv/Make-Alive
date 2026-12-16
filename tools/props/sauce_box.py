"""The sauce box (S107 batch 58), not lootable: `sauce_box`. 0.52 x 0.36 x 0.36 m.

A delivery crate of squeeze-bottle sauces for the burger bar's store room: a stackable plastic crate with hand holds
and a blank label panel, holding twelve upright bottles (three rows of four) with wide shoulders and flip-top caps,
a slim cardboard divider laid across them."""
import common as c
from common import kit

W, H, D = 0.52, 0.36, 0.36
HW, BACK, FRONT = W / 2, -D / 2, D / 2
WALL = 0.130


def crate(p):
    p.add("body", c.box(-HW, HW, 0.0, 0.012, BACK, FRONT, slot="enamel", bev=0.002, seg=1))
    for xa, xb, za, zb in ((-HW, -HW + 0.014, BACK, FRONT), (HW - 0.014, HW, BACK, FRONT),
                           (-HW + 0.014, HW - 0.014, BACK, BACK + 0.014), (-HW + 0.014, HW - 0.014, FRONT - 0.014, FRONT)):
        p.add("body", c.box(xa, xb, 0.012, WALL, za, zb, slot="enamel", bev=0.003, seg=1))
    # the hand holds in both short sides: a dark slot
    for s in (-1, 1):
        xa, xb = sorted((s * (HW - 0.0145), s * (HW - 0.0005)))
        p.add("body", c.box(xa, xb, 0.070, 0.110, -0.075, 0.075, slot="plastic", bev=0, seg=1))
    # a label panel on the front, plain
    p.add("body", c.box(-0.12, 0.12, 0.040, 0.092, FRONT - 0.003, FRONT, slot="paper", bev=0, seg=1))
    # a stiffening rim round the top edge
    for xa, xb, za, zb in ((-HW, HW, BACK, BACK + 0.020), (-HW, HW, FRONT - 0.020, FRONT),
                           (-HW, -HW + 0.020, BACK + 0.020, FRONT - 0.020), (HW - 0.020, HW, BACK + 0.020, FRONT - 0.020)):
        p.add("body", c.box(xa, xb, WALL - 0.014, WALL, za, zb, slot="enamel", bev=0.002, seg=1))


def bottles(p):
    for i in range(4):
        for j in range(3):
            x = -0.185 + i * 0.123
            z = -0.115 + j * 0.115
            slot = ("enamel", "plastic", "paper")[j]
            p.add("body", kit.lathe([(0.012, 0.0), (0.012, 0.040), (0.200, 0.043), (0.245, 0.036), (0.265, 0.020),
                                     (0.282, 0.016), (0.296, 0.0)], (x, 0.0, z), "y", 12, slot=slot, bev=0))
            p.add("body", kit.lathe([(0.282, 0.014), (0.282, 0.021), (0.320, 0.021), (0.328, 0.014), (0.328, 0.0)],
                                    (x, 0.0, z), "y", 12, slot="metal", bev=0))


def sauce_box():
    p = c.Prop("sauce_box", "sauce_box")
    crate(p)
    bottles(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"sauce_box": sauce_box}
