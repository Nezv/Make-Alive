"""A crate of bottles (P373), not lootable: `bottle_crate`. 0.46 x 0.32 x 0.34 m.

On the floor: an open plastic crate with slotted walls, hand holes in the ends, a thick top rim and dividers, filled
with twelve capped bottles."""
import common as c
from common import kit

W, H, D = 0.46, 0.320, 0.34
HW, HD = W / 2, D / 2


def bottle_crate():
    p = c.Prop("bottle_crate", "bottle_crate")
    p.add("body", c.box(-HW + 0.008, HW - 0.008, 0.0, 0.018, -HD + 0.008, HD - 0.008, slot="plastic", bev=0.004))
    for s in (-1, 1):
        a, b = sorted((s * (HD - 0.016), s * HD))
        wall = c.box(-HW + 0.012, HW - 0.012, 0.012, 0.185, a, b, slot="plastic", bev=0.003, seg=1)
        for i in range(5):
            x = -0.160 + i * 0.080
            wall.cut(c.box(x - 0.028, x + 0.028, 0.070, 0.155, a - 0.01, b + 0.01, slot="plastic", bev=0))
        p.add("body", wall)
        a, b = sorted((s * (HW - 0.016), s * HW))
        end = c.box(a, b, 0.012, 0.215, -HD + 0.012, HD - 0.012, slot="plastic", bev=0.003, seg=1)
        end.cut(c.box(a - 0.01, b + 0.01, 0.145, 0.185, -0.065, 0.065, slot="plastic", bev=0.012, seg=2))
        end.cut(c.box(a - 0.01, b + 0.01, 0.040, 0.110, -0.110, -0.020, slot="plastic", bev=0))
        end.cut(c.box(a - 0.01, b + 0.01, 0.040, 0.110, 0.020, 0.110, slot="plastic", bev=0))
        p.add("body", end)
    for x in (-HW + 0.012, HW - 0.012):
        for z in (-HD + 0.012, HD - 0.012):
            p.add("body", c.box(x - 0.012, x + 0.012, 0.0, 0.215, z - 0.012, z + 0.012, slot="plastic", bev=0.005))
    for s in (-1, 1):
        p.add("body", c.box(-HW, HW, 0.183, 0.200, s * HD - 0.009 - 0.009 * s, s * HD + 0.009 - 0.009 * s, slot="plastic", bev=0.004))
    for x in (-0.108, 0.0, 0.108):
        p.add("body", c.box(x - 0.003, x + 0.003, 0.018, 0.120, -HD + 0.012, HD - 0.012, slot="plastic", bev=0))
    for z in (-0.052, 0.052):
        p.add("body", c.box(-HW + 0.012, HW - 0.012, 0.018, 0.120, z - 0.003, z + 0.003, slot="plastic", bev=0))
    for i, x in enumerate((-0.162, -0.054, 0.054, 0.162)):
        for j, z in enumerate((-0.104, 0.0, 0.104)):
            slot = "wood" if (i + j) % 5 else "fabric"
            p.add("body", kit.lathe([(0.018, 0.040), (0.026, 0.045), (0.170, 0.045), (0.215, 0.022), (0.300, 0.015),
                                     (0.303, 0.018), (0.308, 0.016)], (x, 0, z), "y", 12, slot=slot, bev=0))
            p.add("body", kit.lathe([(0.070, 0.0462), (0.135, 0.0462)], (x, 0, z), "y", 12, slot="paper", bev=0))
            p.add("body", kit.cyl(0.0175, 0.306, H, (x, z), "y", 10, slot="metal", bev=0))
    p.anchors["front"] = (0.0, 0.0, HD + 0.4)
    p.anchors["interact"] = (0.0, 0.25, HD)
    p.col = [(-HW, HW, 0.0, H, -HD, HD)]
    return p


BUILDERS = {"bottle_crate": bottle_crate}
