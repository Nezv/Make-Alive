"""The wall cup dispenser (S107 batch 60), not lootable: `cup_dispenser`. 0.30 x 0.54 x 0.14 m.

At a self-serve coffee point: the origin is at its own bottom, flat backed, the room lifts it. A steel back plate and
two clear tubes side by side, one with a nested stack of paper cups lowering from the open top, one with a stack of lids,
each tube held by a top and a bottom collar; the lowest cup and lid hang out of the bottom ring ready to grab."""
import math

import common as c
from common import kit

W, H, D = 0.30, 0.54, 0.14
HW, BACK, FRONT = W / 2, -D / 2, D / 2
ZC = BACK + 0.012 + 0.052      # tube axis


def tube_set(p, x, cup):
    r = 0.046 if cup else 0.048
    p.add("body", kit.cyl(r, 0.080, 0.500, (x, ZC), "y", 20, slot="fabric", bev=0.0006))
    p.add("body", kit.lathe([(0.052, 0.050), (0.062, 0.052), (0.080, 0.052), (0.080, 0.043), (0.062, 0.043), (0.052, 0.040)],
                            (x, 0.0, ZC), "y", 20, closed=True, slot="metal", bev=0.0008))
    p.add("body", kit.lathe([(0.480, 0.054), (0.500, 0.054), (0.500, 0.0455), (0.480, 0.0455)], (x, 0.0, ZC), "y", 20,
                            closed=True, slot="metal", bev=0.0008))
    if cup:
        # a stack of nested cups: tall cones, each ring showing at the rim
        for i in range(12):
            y = 0.075 + 0.0335 * i
            p.add("body", kit.lathe([(y, 0.034), (y + 0.0035, 0.041), (y + 0.030, 0.043), (y + 0.0335, 0.044),
                                     (y + 0.0305, 0.040), (y + 0.0035, 0.037)], (x, 0.0, ZC), "y", 16, closed=True,
                                    slot="enamel" if i % 2 else "paper", bev=0))
        p.add("body", kit.lathe([(0.040, 0.026), (0.065, 0.036), (0.082, 0.040)], (x, 0.0, ZC), "y", 14, slot="paper", bev=0))
    else:
        for i in range(28):
            y = 0.095 + 0.0145 * i
            p.add("body", kit.lathe([(y, 0.0455), (y + 0.0055, 0.0455), (y + 0.0055, 0.0405), (y, 0.0405)], (x, 0.0, ZC), "y",
                                    16, closed=True, slot="plastic" if i % 2 else "fabric", bev=0))
        p.add("body", kit.lathe([(0.044, 0.044), (0.062, 0.044), (0.062, 0.050), (0.080, 0.050)], (x, 0.0, ZC), "y", 16,
                                slot="plastic", bev=0))


def cup_dispenser():
    p = c.Prop("cup_dispenser", "cup_dispenser")
    p.add("body", c.box(-HW, HW, 0.0, H, BACK, BACK + 0.012, slot="metal", bev=0.003, seg=1))
    for x in (-0.072, 0.072):
        tube_set(p, x, cup=(x < 0))
        p.add("body", c.box(x - 0.020, x + 0.020, 0.075, 0.500, BACK + 0.012, ZC - 0.040, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW + 0.010, HW - 0.010, 0.500, 0.532, BACK + 0.012, FRONT - 0.020, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-HW + 0.010, HW - 0.010, 0.030, 0.050, BACK + 0.012, FRONT - 0.020, slot="metal", bev=0.003, seg=1))
    p.anchors["front"] = (0.0, 0.3, FRONT + 0.4)
    p.anchors["interact"] = (0.0, 0.18, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cup_dispenser": cup_dispenser}
