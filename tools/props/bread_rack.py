"""The supermarket bread rack (S107 batch 52), not lootable: `bread_rack`. 1.20 x 1.55 x 0.62 m.

Against the wall in the bakery corner, flat backed: a steel frame with slatted back panels, four shelves sloping
down towards the shopper, each with a front lip and a price rail, and loaves resting at the slope's angle on every
tier under a blank header panel. The slope is what tells it from shelving."""
import math

import common as c
from common import kit

W, H, D = 1.20, 1.55, 0.62
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TIERS = (0.20, 0.58, 0.96, 1.30)       # the front (low) edge of each sloping shelf
SLOPE = math.atan2(0.13, 0.40)         # shelves fall 0.13 over their 0.40 depth


def loaf(p, x, y, z, turn=0.0, slot="wood"):
    b = c.soft_box((0.30, 0.11, 0.13), 0.045, flat=(4, 1, 2), round_=3, slot=slot)
    p.add("body", b.rot("X", SLOPE, (0.0, 0.0, 0.0)).rot("Y", turn, (0.0, 0.0, 0.0)).move(x, y, z))


def bread_rack():
    p = c.Prop("bread_rack", "bread_rack")
    # frame: side posts, back slats, feet and the header panel
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.035), s * HW))
        p.add("body", c.box(x0, x1, 0.0, H - 0.14, BACK, FRONT - 0.06, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(x0, x1, 0.0, 0.025, BACK, FRONT, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, H - 0.14, H, BACK, BACK + 0.030, slot="enamel", bev=0.004))
    p.add("body", c.box(-HW + 0.035, HW - 0.035, H - 0.115, H - 0.035, BACK + 0.028, BACK + 0.034, slot="paper",
                        bev=0.001, seg=1))
    for i in range(9):
        y = 0.10 + i * 0.155
        p.add("body", c.box(-HW + 0.035, HW - 0.035, y, y + 0.085, BACK, BACK + 0.022, slot="metal", bev=0.002, seg=1))
    # the sloping shelves with lips and price rails, and the loaves on them
    for ti, yf in enumerate(TIERS):
        shelf = c.box(-HW + 0.035, HW - 0.035, yf - 0.008, yf + 0.008, -0.20, 0.20, slot="wood", bev=0.002, seg=1)
        p.add("body", shelf.rot("X", SLOPE, (0.0, yf, 0.0)))
        lip = c.box(-HW + 0.035, HW - 0.035, yf, yf + 0.055, 0.195, 0.215, slot="metal", bev=0.002, seg=1)
        p.add("body", lip.rot("X", SLOPE, (0.0, yf, 0.0)))
        rail = c.box(-HW + 0.035, HW - 0.035, yf + 0.012, yf + 0.042, 0.215, 0.228, slot="plastic", bev=0.001, seg=1)
        p.add("body", rail.rot("X", SLOPE, (0.0, yf, 0.0)))
        for x in (-0.38, 0.0, 0.38):
            # loaf centre on the slope: the shelf line rises 0.13 from front (z 0.20) to back (z -0.20)
            z = 0.02
            y = yf + 0.13 * (0.20 - z) / 0.40 + 0.045
            loaf(p, x, y, z, turn=(0.06 if ti % 2 else -0.05), slot=("wood", "fabric", "paper")[(ti + int(x * 10)) % 3])
        if ti < 3:
            loaf(p, -0.19, yf + 0.13 * (0.20 - 0.10) / 0.40 + 0.045, 0.10, turn=0.12, slot="wood")
            loaf(p, 0.19, yf + 0.13 * (0.20 - 0.10) / 0.40 + 0.045, 0.10, turn=-0.08, slot="fabric")
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"bread_rack": bread_rack}
