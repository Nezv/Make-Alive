"""The curtain screen (S107 batch 46), not lootable: `curtain_screen`. 1.84 x 1.82 x 0.56 m.

Free standing in the school nurse's room: a straight medical curtain screen on a wheeled frame. Round metal
uprights at both ends with flat foot bars and small castors, a top rail across, and between them one wide
pleated fabric curtain (the pleats modelled as a wave down its depth) hanging from runner rings under the
rail to a weighted hem, with a heading band at the top. One hanging cloth panel in a frame, unlike the
three solid leaves of `privacy_screen`, the louvres of `partition_screen` and the ceiling track of
`privacy_curtain`."""
import math

import common as c
from common import kit

W, H, D = 1.84, 1.82, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CURT_W, CURT_BOT, CURT_TOP = 1.640, 0.300, 1.680
RAIL_Y = 1.740


def pleat(p):
    """A point of the curtain pulled into its pleats: depth waved along x, hem wavy near the foot."""
    x, y, z = p.x, p.y, p.z
    z += 0.040 * math.sin(x * 30.0)
    low = max(0.0, min(1.0, (0.55 - y) / 0.25))
    y += 0.016 * math.sin(x * 30.0 + 1.0) * low
    return (x, y, z)


def curtain(p):
    panel = c.soft_box((CURT_W, CURT_TOP - CURT_BOT, 0.085), 0.032, deform=pleat, flat=(28, 8, 3), round_=2,
                       slot="fabric")
    p.add("body", panel.move(0.0, (CURT_TOP + CURT_BOT) / 2, 0.0))
    hem = c.soft_box((CURT_W, 0.110, 0.090), 0.020, deform=pleat, flat=(28, 2, 3), round_=2, slot="plastic")
    p.add("body", hem.move(0.0, CURT_BOT + 0.055, 0.0))
    head = c.soft_box((CURT_W, 0.140, 0.090), 0.020, deform=pleat, flat=(28, 2, 3), round_=2, slot="plastic")
    p.add("body", head.move(0.0, CURT_TOP - 0.070, 0.0))
    # runner rings from the heading band up over the rail
    for i in range(11):
        x = -0.720 + i * 0.144
        pts = [(x, CURT_TOP + 0.030 + 0.026 * math.cos(2 * math.pi * k / 10),
                0.026 * math.sin(2 * math.pi * k / 10)) for k in range(10)]
        p.add("body", c.tube(pts, 0.004, 6, closed=True, slot="metal"))


def frame(p):
    for s in (-1, 1):
        x = s * 0.860
        p.add("body", kit.cyl(0.021, 0.075, 1.760, (x, 0.0), "y", 14, slot="metal", bev=0.001))
        p.add("body", kit.lathe([(1.760, 0.024), (1.800, 0.020), (1.820, 0.0)], (x, 0, 0.0), "y", 14,
                                slot="plastic", bev=0))
        p.add("body", kit.cyl(0.027, 0.070, 0.100, (x, 0.0), "y", 12, slot="plastic", bev=0.001))
        # the foot bar across the upright's base with glide caps, and a castor at each end of it
        p.add("body", c.box(x - 0.022, x + 0.022, 0.045, 0.080, -0.230, 0.230, slot="metal", bev=0.003, seg=1))
        for sz in (-1, 1):
            z = sz * 0.205
            p.add("body", c.box(x - 0.026, x + 0.026, 0.0, 0.022, z - 0.042, z + 0.042, slot="plastic",
                                bev=0.002, seg=1))
            p.add("body", kit.cyl(0.032, x - 0.014, x + 0.014, (0.032, z), "x", 14, slot="plastic", bev=0.002))
            p.add("body", kit.cyl(0.009, x - 0.020, x + 0.020, (0.032, z), "x", 8, slot="metal", bev=0))
            p.add("body", c.box(x - 0.020, x + 0.020, 0.030, 0.055, z - 0.020, z + 0.020, slot="metal",
                                bev=0.001, seg=1))
        # the upright's diagonal brace down to the foot bar
        p.add("body", c.tube([(x, 0.420, 0.0), (x, 0.120, 0.150)], 0.012, 10, closed=False, slot="metal"))
        p.add("body", c.tube([(x, 0.420, 0.0), (x, 0.120, -0.150)], 0.012, 10, closed=False, slot="metal"))
    # the top rail between the uprights, and end caps over its joins
    p.add("body", kit.cyl(0.017, -0.860, 0.860, (RAIL_Y, 0.0), "x", 14, slot="metal", bev=0.001))
    for s in (-1, 1):
        p.add("body", kit.cyl(0.022, s * 0.838 if s > 0 else s * 0.882, s * 0.882 if s > 0 else s * 0.838,
                              (RAIL_Y, 0.0), "x", 12, slot="plastic", bev=0.001))
    # a low stretcher rail tying the uprights, behind the curtain's hem
    p.add("body", kit.cyl(0.013, -0.860, 0.860, (0.180, -0.030), "x", 12, slot="metal", bev=0.001))


def curtain_screen():
    p = c.Prop("curtain_screen", "curtain_screen")
    frame(p)
    curtain(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"curtain_screen": curtain_screen}
