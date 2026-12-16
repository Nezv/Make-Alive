"""The toilet brush in its holder (S107 batch 33), not lootable: `toilet_brush`. 0.15 x 0.44 x 0.15 m.

Free standing beside the pan: a tapered enamel holder open at the top, its foot ring in dark plastic, and the
brush itself standing in it, the rounded end of its handle above the rim with two grip rings, the bristle head
down in the dark of the holder."""

import common as c
from common import kit

W, H, D = 0.15, 0.44, 0.15
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def holder(p):
    # the holder turned outside up, over the rim and down inside to its own floor
    prof = [(0.0, 0.0), (0.0, 0.055), (0.010, 0.060), (0.300, 0.054), (0.340, 0.056), (0.360, 0.058),
            (0.360, 0.049), (0.330, 0.045), (0.045, 0.045), (0.038, 0.0)]
    p.add("body", kit.lathe(prof, (0.0, 0.0, 0.0), "y", 20, slot="enamel", bev=0))
    # the foot ring
    p.add("body", kit.lathe([(0.0, 0.062), (0.012, 0.064), (0.022, 0.058)], (0.0, 0.0, 0.0), "y", 20,
                            slot="plastic", bev=0))
    # darkness just inside the rim, round the handle
    p.add("body", kit.cyl(0.048, 0.338, 0.348, (0.0, 0.0), "y", 20, slot="plastic", bev=0))


def brush(p):
    # the bristle head down in the holder, and the neck rising to the handle
    p.add("body", kit.lathe([(0.050, 0.020), (0.070, 0.042), (0.160, 0.040), (0.200, 0.022), (0.280, 0.012)],
                            (0.0, 0.0, 0.0), "y", 16, slot="fabric", bev=0))
    p.add("body", kit.cyl(0.011, 0.260, 0.405, (0.0, 0.0), "y", 12, slot="enamel", bev=0.001))
    for y in (0.345, 0.362):
        p.add("body", kit.cyl(0.0135, y, y + 0.007, (0.0, 0.0), "y", 12, slot="plastic", bev=0.0005))
    # the rounded knob at the top of the handle
    p.add("body", kit.lathe([(0.400, 0.0135), (0.418, 0.0155), (0.432, 0.011), (0.440, 0.0)], (0.0, 0.0, 0.0), "y",
                            16, slot="enamel", bev=0))


def toilet_brush():
    p = c.Prop("toilet_brush", "toilet_brush")
    holder(p)
    brush(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.35)
    p.anchors["interact"] = (0.0, 0.25, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"toilet_brush": toilet_brush}
