"""The X-ray table (S107 batch 40), not lootable: `xray_table`. 0.77 x 0.82 x 2.00 m (with the side grab rails).

Free standing in the hospital imaging room, its length along z: a long flat radiolucent top (dark, thin, square
ended) on a central pedestal column rising from a weighted floor base, with the film bucky tray slung under the top
towards the head end, side grab rails and a height crank at the side. Flat where an exam bed is padded and bent up,
so the two never read as one another."""
import math

import common as c
from common import kit

W, H, D = 0.75, 0.824, 2.00
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.820                       # the top face
BAL = -0.550                      # the bucky tray's centre, towards the head end (-z)


def xray_table():
    p = c.Prop("xray_table", "xray_table")
    # the weighted floor base, chamfered, on four levelling feet
    p.add("body", c.box(-0.300, 0.300, 0.030, 0.110, -0.720, 0.720, slot="metal", bev=0.006, seg=2))
    p.add("body", c.box(-0.260, 0.260, 0.110, 0.140, -0.660, 0.660, slot="plastic", bev=0.004, seg=1))
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.032, 0.0, 0.032, (sx * 0.240, sz * 0.640), "y", 12, slot="plastic", bev=0.001))
    # the pedestal: a tapered shroud over the lifting column, bellows rings at its top
    shroud = kit.prism([(-0.260, 0.140), (0.260, 0.140), (0.190, 0.560), (-0.190, 0.560)], -0.230, 0.230,
                       slot="enamel", bev=0.004, seg=1)
    p.add("body", shroud)
    p.add("body", c.box(-0.185, 0.185, 0.555, 0.615, -0.185, 0.185, slot="plastic", bev=0.003, seg=1))
    for y in (0.575, 0.595):
        p.add("body", c.box(-0.200, 0.200, y, y + 0.007, -0.200, 0.200, slot="fabric", bev=0.001, seg=1))
    # the underframe the top sits on, and the bucky tray hanging under the head end
    p.add("body", c.box(-0.300, 0.300, 0.640, 0.720, -0.780, 0.780, slot="metal", bev=0.004))
    p.add("body", c.box(-0.330, 0.330, 0.700, 0.760, BAL - 0.300, BAL + 0.300, slot="enamel", bev=0.003, seg=1))
    p.add("body", c.box(-0.300, 0.300, 0.712, 0.724, BAL - 0.270, BAL + 0.270, slot="paper", bev=0.001, seg=1))
    # the flat top: a dark slab with a lighter centre strip, square at both ends
    p.add("body", c.box(-HW, HW, TOP - 0.035, TOP, BACK, FRONT, slot="plastic", bev=0.004, seg=2))
    p.add("body", c.box(-0.300, 0.300, TOP - 0.037, TOP - 0.035, BACK + 0.120, FRONT - 0.120, slot="metal",
                        bev=0.001, seg=1))
    for i in range(5):            # grip strips across the top ends
        for zc in (BACK + 0.170, FRONT - 0.170):
            p.add("body", c.box(-0.300, 0.300, TOP, TOP + 0.004, zc - 0.060 + i * 0.030, zc - 0.048 + i * 0.030,
                                slot="fabric", bev=0.001, seg=1))
    # grab rails down both sides, on short posts
    for s in (-1, 1):
        x = s * (HW - 0.010)
        p.add("body", kit.cyl(0.013, -0.580, 0.580, (x, TOP - 0.055), "z", 10, slot="metal", bev=0.001))
        for z in (-0.500, 0.0, 0.500):
            p.add("body", kit.cyl(0.010, TOP - 0.055, TOP - 0.035, (x, z), "y", 8, slot="metal", bev=0.001))
            p.add("body", c.box(x - 0.020, x + 0.020, TOP - 0.038, TOP - 0.028, z - 0.020, z + 0.020, slot="plastic",
                                bev=0.001, seg=1))
    # the height crank on the right of the shroud, wheel in the x-y plane
    p.add("body", kit.cyl(0.012, 0.230, 0.300, (0.360, 0.0), "x", 10, slot="metal", bev=0.001))
    rim = [(0.302, 0.360 + 0.055 * math.cos(2 * math.pi * i / 12),
            0.055 * math.sin(2 * math.pi * i / 12)) for i in range(12)]
    p.add("body", c.tube(rim, 0.0075, 8, closed=True, slot="plastic"))
    p.add("body", kit.cyl(0.010, 0.298, 0.318, (0.360, 0.0), "x", 8, slot="plastic", bev=0.001))
    # a control pendant hanging from the underframe at the foot end
    p.add("body", c.tube([(0.240, 0.700, 0.720), (0.300, 0.560, 0.780), (0.300, 0.470, 0.770)], 0.006, 6,
                         closed=False, slot="plastic"))
    p.add("body", c.box(0.265, 0.335, 0.400, 0.470, 0.740, 0.800, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(0.280, 0.320, 0.442, 0.458, 0.800, 0.803, slot="enamel", bev=0.001, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, TOP, 0.30)
    p.col = [(-0.386, 0.386, 0.0, TOP + 0.004, BACK, FRONT)]
    return p


BUILDERS = {"xray_table": xray_table}
