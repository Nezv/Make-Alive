"""The shoe bench (S107 batch 61), not lootable: `shoe_bench`. 0.90 x 0.46 x 0.34 m.

An entryway bench with shoe storage, against the wall: a padded fabric seat on a wooden frame, two end panels with
a back rail, and two open shelves under it, a slatted lower one and a closed upper one, with three pairs of plain
shoes standing on them (they are part of the model, not loot)."""
import common as c
from common import kit

W, H, D = 0.90, 0.46, 0.34
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def shoe(x, y, z, flip=1.0):
    """One plain low shoe (sole, upper, tongue), heel at the back, 0.27 long, 0.09 wide."""
    prof = [(-0.135, 0.015), (0.130, 0.015), (0.136, 0.040), (0.105, 0.058), (0.050, 0.070), (0.030, 0.100), (-0.020, 0.108),
            (-0.100, 0.092), (-0.134, 0.070)]
    return [
        kit.prism([(-0.138, 0.0), (0.138, 0.0), (0.138, 0.015), (-0.138, 0.015)], x - 0.047, x + 0.047, 0.004,
                  slot="plastic", bev=0.001, seg=1).move(0, y, z),
        kit.prism(prof, x - 0.043, x + 0.043, 0.012, slot="fabric", bev=0.003, seg=1).move(0, y, z),
        kit.prism([(0.028, 0.102), (0.080, 0.066), (0.086, 0.070), (0.032, 0.108)], x - 0.020, x + 0.020, slot="paper",
                  bev=0.001, seg=1).move(0, y, z),
    ]


def bench(p):
    t = 0.020
    # end panels, back rail and the two shelves
    for s in (-1, 1):
        x0, x1 = sorted((s * HW, s * (HW - t)))
        p.add("body", c.box(x0, x1, 0.0, 0.400, BACK, FRONT, slot="wood", bev=0.003, seg=1))
    p.add("body", c.box(-HW + t, HW - t, 0.060, 0.400, BACK, BACK + t, slot="wood", bev=0.002, seg=1))
    p.add("body", c.box(-HW + t, HW - t, 0.385, 0.400, BACK + t, FRONT, slot="wood", bev=0.002, seg=1))   # seat board
    p.add("body", c.box(-HW + t, HW - t, 0.220, 0.236, BACK + t, FRONT - 0.010, slot="wood", bev=0.002, seg=1))
    # the lower shelf is slatted
    for i in range(6):
        z0 = BACK + t + 0.004 + i * 0.047
        p.add("body", c.box(-HW + t, HW - t, 0.080, 0.094, z0, z0 + 0.040, slot="wood", bev=0.002, seg=1))
    p.add("body", c.box(-HW + t, HW - t, 0.080, 0.094, BACK + t, BACK + t + 0.003, slot="wood", bev=0.001, seg=1))
    # the seat pad, with a front lip
    p.add("body", c.box(-HW - 0.000, HW, 0.400, 0.460, BACK + 0.0, FRONT, slot="fabric", bev=0.012, seg=3))
    # the shoes: two pairs below, one pair on the shelf above
    for x, y in ((-0.30, 0.094), (-0.17, 0.094), (0.15, 0.094), (0.28, 0.094), (-0.10, 0.236), (0.03, 0.236)):
        for pc in shoe(x, y, 0.0 - 0.005):
            p.add("body", pc)


def shoe_bench():
    p = c.Prop("shoe_bench", "shoe_bench")
    bench(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.40, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"shoe_bench": shoe_bench}
