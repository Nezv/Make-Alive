"""The supermarket overhead light (S107 batch 53), not lootable: `overhead_light`. 1.64 x 0.50 x 0.20 m.

Hung from the sales-floor ceiling on two rods, so the origin is the underside of the housing and the room hangs
it: a long metal housing with dark end caps and a vent row along its front, a pale diffuser underneath tiled in
four along its length, a cable tray on top, and two suspension rods up to ceiling plates with fixing screws.
A linear shop fitting, not the round `surgical_light` or a table lamp."""
import common as c
from common import kit

W, H, D = 1.64, 0.50, 0.20
HW, BACK, FRONT = W / 2, -D / 2, D / 2
HOUSING_TOP = 0.135


def overhead_light():
    p = c.Prop("overhead_light", "overhead_light")
    # the housing, in three lengths so its long faces are tiled, with dark end caps
    for i in range(3):
        x0 = -HW + 0.035 + i * (W - 0.070) / 3
        p.add("body", c.box(x0, x0 + (W - 0.070) / 3 - 0.004, 0.028, HOUSING_TOP, BACK + 0.020, FRONT - 0.020,
                            slot="metal", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.035), s * HW))
        p.add("body", c.box(x0, x1, 0.0, HOUSING_TOP, BACK + 0.012, FRONT - 0.012, slot="plastic",
                            bev=0.003, seg=1))
    # the pale diffuser under the housing, four tiles along the length at the prop's own bottom
    for i in range(4):
        x0 = -HW + 0.040 + i * (W - 0.080) / 4
        p.add("body", c.box(x0, x0 + (W - 0.080) / 4 - 0.005, 0.0, 0.028, BACK + 0.030, FRONT - 0.030,
                            slot="enamel", bev=0.001, seg=1))
    # a vent row along the housing's front face, proud slots in a tiled strip
    for i in range(12):
        x = -0.660 + i * 0.120
        p.add("body", c.box(x - 0.038, x + 0.038, 0.082, 0.100, FRONT - 0.020, FRONT - 0.016, slot="plastic",
                            bev=0.0008, seg=1))
    # the cable tray on top of the housing and the drop cable sagging to a rod
    p.add("body", c.box(-0.300, 0.300, HOUSING_TOP, HOUSING_TOP + 0.030, -0.045, 0.045, slot="plastic",
                        bev=0.002, seg=1))
    p.add("body", c.tube([(-0.700, HOUSING_TOP + 0.010, 0.0), (-0.620, HOUSING_TOP - 0.035, 0.0),
                          (-0.555, 0.300, 0.0)], 0.007, 8, closed=False, slot="plastic"))
    # the two suspension rods with collars at the housing and ceiling plates at the top
    for sx in (-0.550, 0.550):
        p.add("body", kit.cyl(0.008, HOUSING_TOP - 0.005, H - 0.040, (sx, 0.0), "y", 10, slot="metal", bev=0))
        p.add("body", kit.cyl(0.018, HOUSING_TOP - 0.004, HOUSING_TOP + 0.028, (sx, 0.0), "y", 12,
                              slot="metal", bev=0.001))
        p.add("body", c.box(sx - 0.085, sx + 0.085, H - 0.040, H, -0.070, 0.070, slot="metal", bev=0.002,
                            seg=1))
        for dx in (-0.058, 0.058):
            p.add("body", kit.cyl(0.007, H - 0.046, H - 0.038, (sx + dx, 0.0), "y", 8, slot="plastic", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.06, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"overhead_light": overhead_light}
