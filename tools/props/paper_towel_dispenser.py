"""The office paper towel dispenser (S107 batch 61), not lootable: `paper_towel_dispenser`. 0.30 x 0.38 x 0.22 m.

Wall hung, flat backed, origin at its own bottom. A roll dispenser as in an office kitchenette or washroom: a plastic
cover with a rounded front and a sloped shoulder, a dark roll-level window, a lock slot on the side of the top, a
dark chute under the front lip with a sheet of towel hanging from it, and a push lever on the right."""
import common as c
from common import kit

W, H, D = 0.30, 0.38, 0.22
HW, BACK, FRONT = W / 2, -D / 2, D / 2
F2 = FRONT - 0.016     # the cover's front; the lever and window stand out of it


def dispenser(p):
    # wall plate and the cover: a profile in the side view (z, y) pushed across x
    p.add("body", c.box(-HW + 0.006, HW - 0.006, 0.010, H - 0.010, BACK, BACK + 0.008, slot="plastic", bev=0.002, seg=1))
    prof = [(BACK + 0.008, 0.045), (0.060, 0.030), (F2, 0.060), (F2, 0.300),
            (0.070, H - 0.004), (BACK + 0.008, H - 0.004)]
    p.add("body", kit.prism(prof, -HW, HW, 0.012, slot="enamel", bev=0.003, seg=2))
    # the dark chute under the front, and the sheet of towel hanging out of it
    p.add("body", c.box(-0.115, 0.115, 0.020, 0.062, 0.020, FRONT - 0.003, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(-0.095, 0.095, 0.0, 0.050, FRONT - 0.070, FRONT - 0.066, slot="paper", bev=0.0006, seg=1))
    p.add("body", c.box(-0.095, 0.095, 0.014, 0.017, FRONT - 0.066, FRONT - 0.064, slot="fabric", bev=0, seg=1))
    # the roll window: a dark slit with the roll showing at the bottom
    p.add("body", c.box(-0.050, 0.050, 0.130, 0.275, F2 - 0.006, F2 + 0.002, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.042, 0.042, 0.136, 0.200, F2 + 0.002, F2 + 0.004, slot="paper", bev=0.0006, seg=1))
    # the lever on the right and a small lock slot on the top
    p.add("body", c.box(0.060, 0.125, 0.150, 0.168, F2, F2 + 0.014, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(-0.012, 0.012, 0.318, 0.352, F2 - 0.005, F2 + 0.001, slot="plastic", bev=0.001, seg=1))


def paper_towel_dispenser():
    p = c.Prop("paper_towel_dispenser", "paper_towel_dispenser")
    dispenser(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.19, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"paper_towel_dispenser": paper_towel_dispenser}
