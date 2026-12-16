"""The tobacco gantry (S107 batch 60), not lootable: `cigarette_rack`. 0.90 x 1.50 x 0.26 m.

Behind a shop counter, against the wall: a steel base cabinet with two door panels, above it a gantry of five shelves
whose fronts carry a pack-width rail, each shelf a row of upright cigarette packs (alternating plain greys, blank), a
dark crown board on top and a sliding lockable shutter frame at the fronts."""
import common as c
from common import kit

W, H, D = 0.90, 1.50, 0.26
HW, BACK, FRONT = W / 2, -D / 2, D / 2
T = 0.016


def cigarette_rack():
    p = c.Prop("cigarette_rack", "cigarette_rack")
    # base cabinet
    p.add("body", c.box(-HW + 0.02, HW - 0.02, 0.0, 0.07, BACK + 0.02, FRONT - 0.03, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-HW, HW, 0.07, 0.40, BACK, FRONT - 0.04, slot="metal", bev=0.003, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.012, s * 0.430))
        p.add("body", c.box(x0, x1, 0.095, 0.375, FRONT - 0.040, FRONT - 0.030, slot="metal", bev=0.003, seg=1))
        hx = s * 0.040
        p.add("body", c.box(hx - 0.008, hx + 0.008, 0.200, 0.300, FRONT - 0.030, FRONT - 0.014, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, 0.40, 0.425, BACK, FRONT, slot="wood", bev=0.003, seg=1))
    # the gantry's carcass
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - T), s * HW))
        p.add("body", c.box(x0, x1, 0.425, 1.42, BACK, FRONT - 0.04, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW + T, HW - T, 0.425, 1.42, BACK, BACK + 0.012, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, 1.42, 1.50, BACK, FRONT - 0.02, slot="plastic", bev=0.004, seg=1))
    # five shelves, each with a front rail and a row of packs
    colours = ("paper", "plastic", "enamel", "fabric")
    for r in range(5):
        y = 0.440 + 0.196 * r
        p.add("body", c.box(-HW + T, HW - T, y, y + 0.012, BACK + 0.012, FRONT - 0.04, slot="metal", bev=0.001, seg=1))
        p.add("body", c.box(-HW + T, HW - T, y + 0.012, y + 0.030, FRONT - 0.052, FRONT - 0.044, slot="enamel", bev=0.001, seg=1))
        for i in range(11):
            x = -0.396 + 0.0792 * i
            slot = colours[(i + 2 * r) % 4]
            p.add("body", c.box(x, x + 0.070, y + 0.012, y + 0.100, FRONT - 0.100, FRONT - 0.062, slot=slot, bev=0.0012, seg=1))
            p.add("body", c.box(x + 0.006, x + 0.064, y + 0.062, y + 0.084, FRONT - 0.0615, FRONT - 0.0605, slot="paper" if slot != "paper" else "plastic",
                                bev=0, seg=1))
    # the shutter frame across the front: two rails and uprights at the ends, a lock
    p.add("body", c.box(-HW + T, HW - T, 1.385, 1.420, FRONT - 0.04, FRONT - 0.016, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW + T, HW - T, 0.425, 0.440, FRONT - 0.040, FRONT - 0.016, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.012, FRONT - 0.016, FRONT - 0.004, (0.38, 1.402), "z", 12, slot="plastic", bev=0.0008))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.9, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cigarette_rack": cigarette_rack}
