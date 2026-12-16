"""The toilet stall compartment (S107 batch 33), not lootable: `toilet_stall`. 0.95 x 1.86 x 1.15 m.

Against the wall it stands in: a full-height cubicle of enamel partitions raised clear of the floor on
metal pilasters at the front and short legs at the back, a headrail across the front top between the
pilasters, filler panels either side of a narrower louvred door hung on barrel hinges at the right with
a latch and a pull handle at the opening edge, and a clear gap under the door and under the partitions.
The pan itself is the `toilet` prop. The back and side partitions are panelled in tiles, and the door
is a grid of tiles on its louvre slots' edges, so no flat face is one pair of big triangles."""
import math

import common as c
from common import kit

W, H, D = 0.95, 1.86, 1.15
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PANEL0, PANEL1 = 0.200, 1.840        # the partitions' underside and top
DOOR_X = (-0.360, -0.180, 0.180, 0.360)
LOUVRES = (0.360, 0.390, 0.420, 0.450, 1.500, 1.530, 1.560, 1.590)


def partitions(p):
    # the back panel in four tiles, flat on the wall
    for x0, x1 in ((-0.455, 0.0), (0.0, 0.455)):
        for y0, y1 in ((PANEL0, 1.020), (1.020, PANEL1)):
            p.add("body", c.box(x0, x1, y0, y1, BACK, BACK + 0.020, slot="enamel", bev=0.002, seg=1))
    for s in (-1, 1):
        # each side partition in front and back panels, with its stiffening rail inside the top edge
        xi0, xi1 = sorted((s * 0.445, s * 0.465))
        for z0, z1 in ((BACK + 0.020, 0.140), (0.140, 0.480)):
            p.add("body", c.box(xi0, xi1, PANEL0, PANEL1, z0, z1, slot="enamel", bev=0.002, seg=1))
            ra, rb = sorted((s * 0.465, s * 0.437))
            p.add("body", c.box(ra, rb, 1.680, 1.735, z0, z1, slot="metal", bev=0.002, seg=1))
        # front pilaster, full height, with its shoe and foot, and a short leg at the back
        xa, xb = sorted((s * 0.415, s * HW))
        p.add("body", c.box(xa, xb, 0.0, H, 0.480, 0.555, slot="metal", bev=0.004))
        p.add("body", c.box(min(xa, xb - 0.004), max(xb, xa + 0.004), 0.0, 0.035, 0.465, 0.568,
                            slot="plastic", bev=0.003, seg=1))
        p.add("body", kit.cyl(0.028, 0.0, 0.016, (s * 0.445, 0.520), "y", 12, slot="plastic", bev=0.001))
        p.add("body", c.box(s * 0.440 - 0.015, s * 0.440 + 0.015, 0.0, PANEL0, BACK + 0.005, BACK + 0.060,
                            slot="metal", bev=0.003, seg=1))
    # the headrail across the front top, and the filler panels between the pilasters and the door
    p.add("body", c.box(-0.415, 0.415, 1.740, 1.800, 0.500, 0.545, slot="metal", bev=0.003, seg=1))
    for x0, x1 in ((-0.415, -0.360), (0.360, 0.415)):
        p.add("body", c.box(x0, x1, PANEL0, PANEL1, 0.505, 0.530, slot="enamel", bev=0.002, seg=1))


def door(p):
    ys = [0.260]
    for ly in LOUVRES:
        ys += [ly, ly + 0.018]
    ys.append(1.700)
    for i in range(3):
        for j in range(len(ys) - 1):
            if ys[j + 1] - ys[j] < 0.004:
                continue
            p.add("body", c.box(DOOR_X[i], DOOR_X[i + 1], ys[j], ys[j + 1], 0.505, 0.530, slot="enamel", bev=0,
                                seg=1))
    # louvre slots near the top and the bottom of the door, on their own tiles
    for ly in LOUVRES:
        p.add("body", c.box(-0.180, 0.180, ly, ly + 0.018, 0.530, 0.534, slot="plastic", bev=0.001, seg=1))
    # barrel hinges at the right edge
    for y in (0.500, 0.980, 1.460):
        p.add("body", kit.lathe([(-0.050, 0.013), (0.050, 0.013)], (0.367, y, 0.518), "y", 12, slot="metal",
                                bev=0))
        p.add("body", c.box(0.330, 0.368, y - 0.035, y + 0.035, 0.530, 0.534, slot="metal", bev=0.001, seg=1))
    # the pull handle at the opening edge, on two standoffs
    for y in (1.005, 1.135):
        p.add("body", kit.cyl(0.008, 0.528, 0.552, (-0.300, y), "z", 10, slot="metal", bev=0.0005))
    p.add("body", kit.cyl(0.011, 0.995, 1.145, (-0.300, 0.552), "y", 12, slot="metal", bev=0.001))
    # the latch case and its indicator above the handle
    p.add("body", c.box(-0.332, -0.268, 1.205, 1.265, 0.528, 0.538, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.011, 0.538, 0.543, (-0.300, 1.235), "z", 12, slot="plastic", bev=0.0005))


def toilet_stall():
    p = c.Prop("toilet_stall", "toilet_stall")
    partitions(p)
    door(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (-0.300, 1.070, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"toilet_stall": toilet_stall}
