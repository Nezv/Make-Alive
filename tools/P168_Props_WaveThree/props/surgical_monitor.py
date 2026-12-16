"""The surgical monitor (S107 batch 39), not lootable: `surgical_monitor`. 0.92 x 1.78 x 0.64 m.

Free standing beside the operating table on a mobile weighted base: a column
carrying an articulated arm forward to a large flat panel tilted down at the
surgeons, its screen showing a round endoscopic image with a dark pupil and a
small inset picture (no text), grip handles down both sides of the panel."""
import math

import common as c
from common import kit

W, H, D = 0.92, 1.78, 0.64
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PANEL_Y, PANEL_Z = 1.420, 0.100
TILT = 0.16


def base_and_column(p):
    for sx in (-1, 1):
        for dz in (-0.170, 0.170):
            x, z = sx * 0.195, -0.050 + dz
            p.add("body", kit.cyl(0.050, x - 0.015, x + 0.015, (0.050, z), "x", 16, slot="plastic", bev=0.001))
            p.add("body", kit.cyl(0.013, 0.080, 0.125, (x, z), "y", 10, slot="metal", bev=0.0005))
            p.add("body", c.box(x - 0.026, x + 0.026, 0.075, 0.125, z - 0.036, z + 0.036, slot="metal",
                                bev=0.002, seg=1))
    p.add("body", kit.cyl(0.260, 0.110, 0.150, (0.0, -0.050), "y", 28, slot="plastic", bev=0.004, seg=2))
    p.add("body", kit.cyl(0.215, 0.150, 0.175, (0.0, -0.050), "y", 28, slot="enamel", bev=0.004, seg=2))
    # the column and its front shroud, with a height crank on the right
    p.add("body", c.box(-0.056, 0.056, 0.170, 1.280, -0.175, -0.095, slot="enamel", bev=0.006, seg=2))
    p.add("body", c.box(-0.040, 0.040, 0.300, 1.150, -0.095, -0.082, slot="plastic", bev=0.003, seg=1))
    for i in range(4):
        y = 0.420 + i * 0.180
        p.add("body", c.box(-0.028, 0.028, y, y + 0.020, -0.082, -0.078, slot="fabric", bev=0, seg=1))
    p.add("body", kit.cyl(0.010, 0.056, 0.085, (0.820, -0.135), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.012, 0.790, 0.925, (0.085, -0.135), "y", 10, slot="plastic", bev=0.001))
    # the articulated arm reaching forward from the column top, jointed at both ends
    p.add("body", kit.cyl(0.048, -0.052, 0.052, (1.285, -0.135), "x", 18, slot="metal", bev=0.002))
    p.add("body", c.box(-0.038, 0.038, 1.240, 1.325, -0.135, 0.070, slot="metal", bev=0.004, seg=1))
    p.add("body", kit.cyl(0.042, -0.046, 0.046, (1.285, 0.065), "x", 18, slot="metal", bev=0.002))
    # signal cable down the back of the column to the base
    p.add("body", c.tube([(0.085, 1.300, -0.060), (0.100, 1.000, -0.145), (0.070, 0.500, -0.165),
                          (0.045, 0.180, -0.110)], 0.008, 8, closed=False, slot="plastic"))


def panel(p):
    casing = c.box(-0.410, 0.410, PANEL_Y - 0.260, PANEL_Y + 0.260, PANEL_Z - 0.025, PANEL_Z + 0.025,
                   slot="plastic", bev=0.008, seg=2)
    p.add("body", casing.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    scr = c.box(-0.375, 0.375, PANEL_Y - 0.210, PANEL_Y + 0.210, PANEL_Z + 0.024, PANEL_Z + 0.029,
                slot="fabric", bev=0.001, seg=1)
    p.add("body", scr.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    z = PANEL_Z + 0.029
    # the round endoscopic image: bright field, dark pupil, a small highlight
    p.add("body", kit.cyl(0.132, z, z + 0.004, (-0.135, PANEL_Y + 0.010), "z", 28, slot="enamel", bev=0.001)
            .rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    p.add("body", kit.cyl(0.056, z + 0.003, z + 0.007, (-0.150, PANEL_Y - 0.015), "z", 20, slot="plastic", bev=0)
            .rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    p.add("body", kit.cyl(0.026, z + 0.004, z + 0.008, (-0.085, PANEL_Y + 0.065), "z", 14, slot="paper", bev=0)
            .rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    # a small inset picture top right and a bright trace under it
    inset = c.box(0.150, 0.345, PANEL_Y + 0.085, PANEL_Y + 0.185, z, z + 0.004, slot="enamel", bev=0.001, seg=1)
    p.add("body", inset.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    dark = c.box(0.185, 0.310, PANEL_Y + 0.105, PANEL_Y + 0.155, z + 0.004, z + 0.006, slot="plastic", bev=0, seg=1)
    p.add("body", dark.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    trace = c.box(0.150, 0.345, PANEL_Y - 0.045, PANEL_Y - 0.018, z, z + 0.004, slot="plastic", bev=0.001, seg=1)
    p.add("body", trace.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    # grip handles down both sides, and status lamps in the lower bezel
    for s in (-1, 1):
        grip = kit.cyl(0.013, PANEL_Y - 0.100, PANEL_Y + 0.100, (s * 0.438, PANEL_Z), "y", 12, slot="plastic",
                       bev=0.001)
        p.add("body", grip.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
        for y in (PANEL_Y - 0.085, PANEL_Y + 0.085):
            arm = kit.cyl(0.009, s * 0.405, s * 0.440, (y, PANEL_Z), "x", 10, slot="plastic", bev=0)
            p.add("body", arm.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    for i in range(4):
        led = kit.cyl(0.006, PANEL_Z + 0.022, PANEL_Z + 0.027, (0.240 + i * 0.032, PANEL_Y - 0.235), "z", 10,
                      slot="enamel" if i else "fabric", bev=0)
        p.add("body", led.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    # vents low on the back of the casing and the mount bracket to the arm
    for i in range(4):
        y = PANEL_Y - 0.205 + i * 0.020
        v = c.box(-0.260, 0.260, y, y + 0.009, PANEL_Z - 0.0265, PANEL_Z - 0.0245, slot="fabric", bev=0)
        p.add("body", v.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    bracket = c.box(-0.060, 0.060, PANEL_Y - 0.070, PANEL_Y + 0.070, PANEL_Z - 0.045, PANEL_Z - 0.024,
                    slot="metal", bev=0.003, seg=1)
    p.add("body", bracket.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))


def surgical_monitor():
    p = c.Prop("surgical_monitor", "surgical_monitor")
    base_and_column(p)
    panel(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, PANEL_Y, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"surgical_monitor": surgical_monitor}
