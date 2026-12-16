"""The tamper-proof rodent bait station (S107 batch 56), not lootable: `pest_trap`. 0.30 x 0.10 x 0.15 m.

A black plastic box that sits along the foot of a storeroom wall: a long body with a round entry hole in each end,
a ridged hinged lid, a keyed latch on the front and two screw-down ears at the back; flat backed."""
import common as c
from common import kit

W, H, D = 0.30, 0.10, 0.15
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LID = 0.062


def pest_trap():
    p = c.Prop("pest_trap", "pest_trap")
    p.add("body", c.box(-HW + 0.004, HW - 0.004, 0.0, LID, BACK, FRONT - 0.008, slot="plastic", bev=0.006))
    # the lid: a shallow roof with a ridge, a lip overhanging the body
    prof = [(BACK - 0.0, LID - 0.004), (FRONT, LID - 0.004), (FRONT, LID + 0.014), (0.045, 0.092), (0.020, H),
            (-0.020, H), (-0.045, 0.092), (BACK, LID + 0.014)]
    p.add("lid", kit.prism(prof, -HW, HW, slot="plastic", bev=0.004, seg=2))
    # the entry holes, one in each end, dark rings round them
    for s in (-1, 1):
        x = s * (HW - 0.004)
        p.add("body", kit.lathe([(0.0, 0.0), (0.0, 0.022), (s * 0.002, 0.022)], (x, 0.030, 0.0), "x", 16, slot="paper",
                                bev=0))
    # the latch plate, its key hole and the lid's two finger grooves
    p.add("body", c.box(-0.026, 0.026, 0.040, 0.078, FRONT - 0.008, FRONT - 0.002, slot="metal", bev=0.001, seg=1))
    p.add("body", kit.cyl(0.006, FRONT - 0.003, FRONT - 0.001, (0.0, 0.062), "z", 10, slot="plastic", bev=0))
    for x in (-0.08, 0.08):
        p.add("body", c.box(x - 0.02, x + 0.02, H - 0.014, H - 0.010, -0.05, 0.05, slot="plastic", bev=0, seg=1))
    # the screw-down ears at the back
    for x in (-0.10, 0.10):
        p.add("body", c.box(x - 0.025, x + 0.025, 0.0, 0.010, BACK, BACK + 0.028, slot="plastic", bev=0.002, seg=1))
        p.add("body", kit.cyl(0.0045, 0.010, 0.014, (x, BACK + 0.014), "y", 8, slot="metal", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.4)
    p.anchors["interact"] = (0.0, 0.07, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pest_trap": pest_trap}
