"""The deli meat slicer (S107 batch 53), not lootable: `meat_slicer`. 0.50 x 0.54 x 0.68 m.

The gravity-feed slicer that stands on the deli counter, origin at its own bottom so the room stands it on
`deli_counter`: a low enamel base on feet with its control strip on the front face, a motor housing at the
back, and against it the great round blade (dark back plate, bright disc, hub and a guard rim over the top)
facing the operator. In front of the blade the carriage runs on two rails: tray, a slab of meat against the
blade, the meat-holder plate with its grip handle behind it and two cut slices leaning on the tray. The
thickness dial on the right cheek and the switch on the front finish it."""
import math

import common as c
from common import kit

W, H, D = 0.50, 0.54, 0.68
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BLADE = (-0.020, 0.320, -0.055)      # centre (x, y, z) of the blade disc


def meat_slicer():
    p = c.Prop("meat_slicer", "meat_slicer")
    # feet and the base body, its control strip on the front face
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.018, 0.0, 0.022, (sx * 0.170, sz * 0.250), "y", 12, slot="plastic",
                                  bev=0.001))
    p.add("body", c.box(-0.210, 0.210, 0.020, 0.130, BACK + 0.040, FRONT - 0.040, slot="enamel", bev=0.006))
    p.add("body", c.box(-0.190, 0.190, 0.045, 0.115, FRONT - 0.042, FRONT - 0.030, slot="plastic", bev=0.002,
                        seg=1))
    p.add("body", kit.cyl(0.030, FRONT - 0.050, FRONT - 0.015, (0.120, 0.080), "z", 16, slot="metal",
                          bev=0.001))
    p.add("body", c.box(-0.045, 0.005, 0.060, 0.100, FRONT - 0.038, FRONT - 0.018, slot="enamel", bev=0.002,
                        seg=1))
    p.add("body", kit.cyl(0.009, FRONT - 0.038, FRONT - 0.024, (-0.130, 0.080), "z", 10, slot="paper",
                          bev=0.001))
    # the motor housing at the back, vented on its front face round the blade
    p.add("body", c.box(-0.190, 0.190, 0.130, 0.360, BACK + 0.040, -0.085, slot="enamel", bev=0.006, seg=1))
    for i in range(4):
        y = 0.160 + i * 0.028
        p.add("body", c.box(-0.150, -0.060, y, y + 0.012, -0.087, -0.083, slot="plastic", bev=0.0008, seg=1))
    # the blade: dark back plate, bright disc in front of it, hub, and the guard rim over the top half
    bx, by, bz = BLADE
    p.add("body", kit.cyl(0.185, bz - 0.022, bz - 0.012, (bx, by), "z", 36, slot="enamel", bev=0.001))
    p.add("body", kit.cyl(0.170, bz - 0.006, bz + 0.002, (bx, by), "z", 36, slot="metal", bev=0))
    p.add("body", kit.cyl(0.034, bz - 0.014, bz + 0.022, (bx, by), "z", 18, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.013, bz + 0.020, bz + 0.028, (bx, by), "z", 12, slot="plastic", bev=0.001))
    guard = [(bx + 0.192 * math.cos(math.pi * k / 12), by + 0.192 * math.sin(math.pi * k / 12), bz - 0.010)
             for k in range(13)]
    p.add("body", c.tube(guard, 0.012, 10, closed=False, slot="metal"))
    # the thickness dial on the right cheek of the housing
    p.add("body", kit.cyl(0.042, 0.188, 0.228, (0.240, -0.160), "x", 20, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.014, 0.226, 0.236, (0.240, -0.160), "x", 10, slot="metal", bev=0.001))
    # carriage rails on two end blocks, and the tray that runs on them
    for sx in (-1, 1):
        for sz in (-0.060, 0.260):
            p.add("body", c.box(sx * 0.140 - 0.022, sx * 0.140 + 0.022, 0.130, 0.195, sz - 0.025, sz + 0.025,
                                slot="metal", bev=0.002, seg=1))
        p.add("body", kit.cyl(0.011, -0.085, 0.285, (sx * 0.140, 0.200), "z", 12, slot="metal", bev=0.001))
    p.add("body", c.box(-0.195, 0.195, 0.235, 0.258, 0.030, 0.285, slot="enamel", bev=0.003, seg=1))
    p.add("body", c.box(-0.195, 0.195, 0.258, 0.278, 0.265, 0.285, slot="metal", bev=0.002, seg=1))
    # the meat slab against the blade and the holder plate pushing it, with its grip handle
    meat = c.soft_box((0.260, 0.190, 0.080), 0.028, flat=(5, 3, 2), round_=2, slot="fabric")
    p.add("body", meat.move(-0.020, 0.355, -0.010))
    p.add("body", c.box(-0.155, 0.115, 0.260, 0.405, 0.038, 0.061, slot="enamel", bev=0.003, seg=1))
    for sx in (-0.110, 0.070):
        p.add("body", c.box(sx - 0.011, sx + 0.011, 0.405, 0.435, 0.043, 0.058, slot="metal", bev=0.001,
                            seg=1))
    p.add("body", kit.cyl(0.013, -0.125, 0.085, (0.420, 0.051), "x", 12, slot="plastic", bev=0.001))
    # two cut slices leaning on the tray in front of the blade's lower edge
    for i, x in enumerate((-0.120, -0.070)):
        sl = c.box(x - 0.030, x + 0.030, 0.258, 0.360, -0.020, -0.010, slot="paper", bev=0.002, seg=1)
        p.add("body", sl.rot("X", -0.35, (x, 0.258, -0.015)))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 0.35, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"meat_slicer": meat_slicer}
