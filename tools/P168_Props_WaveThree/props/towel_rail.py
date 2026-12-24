"""The bathroom towel rail with its shelf (P373), not lootable: `towel_rail`. 0.66 x 0.62 x 0.24 m.

Wall hung, origin at its own bottom (the hanging towel's hem): two chrome brackets on round roses, a shelf of three
tubes with a rolled and a folded towel, and under it the bar with a bath towel draped over it."""
import math

import common as c
from common import kit

W, H, D = 0.69, 0.62, 0.25
BACK, FRONT = -D / 2, D / 2
BAR_Y, BAR_Z = 0.420, 0.055
SHELF_Y = 0.500


def towel_rail():
    p = c.Prop("towel_rail", "towel_rail")
    for x in (-0.315, 0.315):
        for y in (BAR_Y, SHELF_Y):
            p.add("body", kit.cyl(0.026, BACK, BACK + 0.012, (x, y), "z", 16, slot="metal", bev=0.003))
            p.add("body", kit.cyl(0.010, BACK + 0.012, BACK + 0.030, (x, y), "z", 10, slot="metal", bev=0.001))
        p.add("body", c.tube([(x, SHELF_Y, BACK + 0.02), (x, SHELF_Y, 0.105)], 0.009, 8, closed=False, slot="metal"))
        p.add("body", c.tube([(x, BAR_Y, BACK + 0.02), (x, BAR_Y, BAR_Z)], 0.009, 8, closed=False, slot="metal"))
        for y, z in ((SHELF_Y, 0.108), (BAR_Y, BAR_Z)):
            p.add("body", kit.lathe([(-0.015, 0.0), (-0.012, 0.015), (0.012, 0.015), (0.015, 0.0)], (x, y, z), "x", 12,
                                    slot="metal", bev=0))
    for z in (-0.075, -0.005, 0.105):
        p.add("body", c.tube([(-0.315, SHELF_Y, z), (0.315, SHELF_Y, z)], 0.008, 8, closed=False, slot="metal"))
    p.add("body", c.tube([(-0.315, BAR_Y, BAR_Z), (0.315, BAR_Y, BAR_Z)], 0.010, 10, closed=False, slot="metal"))
    # the draped towel: one strip over the bar, longer in front, with a woven band near each hem
    r, t = 0.0135, 0.010
    spine = [(BAR_Z - r - 0.008, 0.130), (BAR_Z - r - 0.003, 0.280), (BAR_Z - r, BAR_Y)]
    spine += [(BAR_Z + u, BAR_Y + v) for u, v in ((-0.010, 0.010), (0.0, 0.015), (0.010, 0.010))]
    spine += [(BAR_Z + r, BAR_Y), (BAR_Z + r + 0.006, 0.280), (BAR_Z + r + 0.002, 0.140), (BAR_Z + r + 0.010, 0.0)]
    p.add("body", kit.prism(kit.band(spine, t / 2), -0.230, 0.230, slot="fabric", bev=0.003, seg=1))
    for y, z in ((0.050, BAR_Z + r + 0.008), (0.180, BAR_Z - r - 0.007)):
        side = 1 if z > BAR_Z else -1
        p.add("body", c.box(-0.232, 0.232, y, y + 0.028, z + side * 0.002 - 0.004, z + side * 0.002 + 0.004, slot="paper", bev=0.001, seg=1))
    for x in (-0.077, 0.077):   # the creases of its folding
        p.add("body", c.tube([(x, 0.010, BAR_Z + r + 0.015), (x, 0.140, BAR_Z + r + 0.008), (x, 0.280, BAR_Z + r + 0.012),
                              (x, BAR_Y - 0.01, BAR_Z + r + 0.006)], 0.0025, 4, closed=False, slot="fabric"))
    # on the shelf: a folded pair and a rolled hand towel
    y = SHELF_Y + 0.008
    for i, slot in enumerate(("paper", "fabric")):
        p.add("body", kit.prism([(-0.095, y, 0.008), (0.095, y, 0.020), (0.095, y + 0.042, 0.020), (-0.095, y + 0.042, 0.008)],
                                -0.265 + 0.004 * i, 0.055 - 0.006 * i, slot=slot, bev=0.004, seg=1))
        p.add("body", c.box(-0.260, 0.048, y + 0.020, y + 0.023, 0.090, 0.0965, slot="fabric" if i == 0 else "paper", bev=0))
        y += 0.043
    cy, cz = SHELF_Y + 0.008 + 0.055, 0.0
    p.add("body", kit.lathe([(-0.100, 0.040), (-0.090, 0.055), (0.090, 0.055), (0.100, 0.040)], (0.180, cy, cz), "z", 18, slot="paper", bev=0))
    spiral = []
    for i in range(30):
        a = i * 0.55
        rr = 0.004 + 0.0015 * i
        spiral.append((0.180 + rr * math.cos(a), cy + rr * math.sin(a), 0.102))
    p.add("body", c.tube(spiral, 0.0028, 4, closed=False, slot="fabric"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, BAR_Y, FRONT)
    p.col = [(-W / 2, W / 2, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"towel_rail": towel_rail}
