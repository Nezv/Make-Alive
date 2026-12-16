"""The gym mat (S107 batch 21), not lootable: `gym_mat`. 1.20 x 0.03 x 0.60 m.

A folding exercise mat lying open on the floor: a soft foam slab with rounded corners and edges, a slightly raised top
cover in two panels with a fold seam across the middle, stitched piping round each panel, a firm border, two metal
eyelets at one end and a hook-and-loop tab at the other."""
import math

import common as c
from common import kit

W, H, D = 1.20, 0.03, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SLAB = 0.026


def gym_mat():
    p = c.Prop("gym_mat", "gym_mat")
    pts = [(-HW, BACK, 0.030), (HW, BACK, 0.030), (HW, FRONT, 0.030), (-HW, FRONT, 0.030)]
    p.add("body", kit.plan(pts, 0.0, SLAB, slot="plastic", bev=0.005, seg=2))
    # two top panels, raised a little, with a gap at the fold
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.004, s * (HW - 0.030)))
        panel = [(x0, BACK + 0.030, 0.012), (x1, BACK + 0.030, 0.012), (x1, FRONT - 0.030, 0.012), (x0, FRONT - 0.030, 0.012)]
        p.add("body", kit.plan(panel, SLAB - 0.001, H, slot="fabric", bev=0.0025, seg=2))
        # piping round each panel: a thin cord on the panel's top edge
        r = 0.0016
        ring = [(x0 + 0.005, H - r + 0.0004, BACK + 0.035), (x1 - 0.005, H - r + 0.0004, BACK + 0.035),
                (x1 - 0.005, H - r + 0.0004, FRONT - 0.035), (x0 + 0.005, H - r + 0.0004, FRONT - 0.035)]
        p.add("body", c.tube(ring, r, 5, slot="plastic"))
    # the fold seam: a strip of hinge in the gap
    p.add("body", c.box(-0.0045, 0.0045, SLAB - 0.004, SLAB + 0.002, BACK + 0.030, FRONT - 0.030, slot="plastic", bev=0))
    # eyelets at the left end, a hook-and-loop tab at the right
    for z in (-0.18, 0.18):
        p.add("body", kit.lathe([(SLAB - 0.001, 0.0150), (SLAB + 0.0015, 0.0150), (SLAB + 0.0015, 0.0105),
                                 (SLAB - 0.001, 0.0105)], (-HW + 0.020, 0, z), "y", 16, closed=True, slot="metal", bev=0))
    p.add("body", c.box(HW - 0.027, HW - 0.004, SLAB - 0.001, SLAB + 0.002, -0.090, 0.090, slot="paper", bev=0.0008, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"gym_mat": gym_mat}
