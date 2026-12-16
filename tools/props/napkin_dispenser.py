"""The tabletop napkin dispenser (S107 batch 56), not lootable: `napkin_dispenser`. 0.15 x 0.13 x 0.12 m.

A steel box open at the front: a stack of folded napkins standing on its edge, pushed forward by a spring plate, the
top plate leaving the first napkins' folds showing, a lip at the foot, flat backed for the counter wall or the table."""
import common as c
from common import kit

W, H, D = 0.15, 0.13, 0.12
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def napkin_dispenser():
    p = c.Prop("napkin_dispenser", "napkin_dispenser")
    # no two pieces share a plane: the base takes the floor, the back plate the wall, the sides stand on the base
    p.add("body", c.box(-HW, HW, 0.0, 0.006, BACK, FRONT, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-HW, HW, 0.006, H, BACK, BACK + 0.004, slot="metal", bev=0.001, seg=1))
    for s in (-1, 1):                                   # the side plates, a sloped front edge
        x0, x1 = sorted((s * HW, s * (HW - 0.004)))
        prof = [(BACK + 0.004, 0.006), (FRONT, 0.006), (FRONT, 0.040), (0.030, H - 0.006), (BACK + 0.004, H - 0.006)]
        p.add("body", kit.prism(prof, x0, x1, slot="metal", bev=0.0008, seg=1))
    p.add("body", c.box(-HW, HW, H - 0.006, H, BACK + 0.004, 0.032, slot="metal", bev=0.001, seg=1))   # the top plate
    p.add("body", c.box(-HW + 0.004, HW - 0.004, 0.006, 0.040, FRONT - 0.004, FRONT, slot="metal", bev=0.001, seg=1))
    # the napkins: a stack of folded sheets, a spring plate behind and its two rods
    p.add("body", c.box(-0.066, 0.066, 0.008, H - 0.012, -0.048, 0.056, slot="paper", bev=0.0015, seg=1))
    for i in range(14):
        z = -0.040 + i * 0.0068
        p.add("body", c.box(-0.0675, 0.0675, 0.0095, H - 0.0135, z, z + 0.0012, slot="enamel", bev=0, seg=1))
    p.add("body", c.box(-0.066, 0.066, 0.008, H - 0.012, BACK + 0.008, -0.050, slot="metal", bev=0.001, seg=1))
    for x in (-0.040, 0.040):
        p.add("body", kit.cyl(0.003, BACK + 0.004, BACK + 0.008, (x, 0.064), "z", 8, slot="metal", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.4)
    p.anchors["interact"] = (0.0, 0.07, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"napkin_dispenser": napkin_dispenser}
