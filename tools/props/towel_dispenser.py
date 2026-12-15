"""The paper towel dispenser (S107 batch 32), not lootable: `towel_dispenser`. 0.28 x 0.42 x 0.15 m.

It hangs on a wall, flat backed, so the origin is at its own bottom. A steel case with a sloped top, a door seam
and a level window on the front, a dark dispensing slot low down and a paper towel hanging out of it."""
import common as c
from common import kit

W, H, D = 0.28, 0.42, 0.15
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def case(p):
    p.add("body", c.box(-0.128, 0.128, 0.0, H, BACK, BACK + 0.010, slot="metal", bev=0.002, seg=1))
    prof = [(-0.055, 0.025), (0.062, 0.025), (0.062, 0.335), (0.038, 0.398), (-0.055, 0.398)]
    p.add("body", kit.prism(prof, -0.134, 0.134, slot="metal", bev=0.006, seg=2))
    # the door seam round the front, and the screws in its corners
    p.add("body", c.frame_loft(-0.118, 0.118, 0.055, 0.380,
                               [(0.0, 0.061), (0.001, 0.0645), (0.005, 0.0645), (0.006, 0.061)], slot="plastic"))
    for x in (-0.112, 0.112):
        for y in (0.068, 0.365):
            p.add("body", kit.lathe([(0.0, 0.006), (0.0025, 0.005), (0.004, 0.0)], (x, y, 0.0615), "z", 10,
                                    slot="metal", bev=0))
    # the level window: a dark strip with the paper showing low in it
    p.add("body", c.box(0.082, 0.104, 0.120, 0.290, 0.060, 0.0645, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(0.085, 0.101, 0.120, 0.180, 0.0645, 0.0655, slot="paper", bev=0, seg=1))
    # the dispensing slot and the towel hanging from it
    p.add("body", c.box(-0.088, 0.088, 0.072, 0.102, 0.056, 0.066, slot="plastic", bev=0.003))
    p.add("body", c.box(-0.072, 0.072, 0.012, 0.090, 0.058, 0.066, slot="paper", bev=0.0006, seg=1))
    p.add("body", c.box(-0.072, 0.072, 0.034, 0.037, 0.066, 0.067, slot="fabric", bev=0, seg=1))


def towel_dispenser():
    p = c.Prop("towel_dispenser", "towel_dispenser")
    case(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.21, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"towel_dispenser": towel_dispenser}
