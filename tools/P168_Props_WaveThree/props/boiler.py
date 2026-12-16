"""The plant-room boiler (S107 batch 34), not lootable: `boiler`. 0.90 x 1.85 x 0.93 m.

A floor-standing cylindrical boiler against the wall: an enamelled jacket with seam bands over a dark plinth ring on
feet, a domed top with the flue rising out of it, a control panel on the front carrying two round gauges and a row of
lamps, flow and return pipes low on the jacket with a gate valve, and a drain tap at the bottom."""
import math

import common as c
from common import kit

W, H, D = 0.90, 1.85, 0.93
HW, BACK, FRONT = W / 2, -D / 2, D / 2
R = 0.41                        # the jacket's radius
PANEL_Z = 0.425                 # the front of the control panel


def jacket(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.30, sz * 0.30
            p.add("body", c.box(x - 0.045, x + 0.045, 0.0, 0.090, z - 0.045, z + 0.045, slot="plastic", bev=0.006))
    p.add("body", kit.cyl(0.430, 0.085, 0.210, (0.0, 0.0), "y", 28, slot="plastic", bev=0.004))
    p.add("body", kit.cyl(R, 0.200, 1.620, (0.0, 0.0), "y", 28, slot="enamel", bev=0.002))
    # the domed top
    p.add("body", kit.lathe([(1.600, R), (1.680, 0.375), (1.745, 0.270), (1.795, 0.140), (1.815, 0.0)],
                            (0.0, 0.0, 0.0), "y", 28, slot="enamel", bev=0))
    # seam bands round the jacket, and the lifting eyes on the dome's shoulders
    for y in (0.620, 1.060, 1.480):
        p.add("body", kit.cyl(R + 0.006, y, y + 0.028, (0.0, 0.0), "y", 28, slot="metal", bev=0.002))
    for sx in (-1, 1):
        eye = c.tube([(sx * 0.300, 1.700, -0.150), (sx * 0.300, 1.790, -0.150), (sx * 0.300, 1.795, -0.115),
                      (sx * 0.300, 1.720, -0.115)], 0.011, 8, closed=False, slot="metal")
        p.add("body", eye)


def flue(p):
    # the flue rising out of the dome towards the back, capped, with a collar at its foot
    fx, fz = 0.160, -0.140
    p.add("body", kit.cyl(0.125, 1.660, 1.710, (fx, fz), "y", 20, slot="metal", bev=0.003))
    p.add("body", kit.cyl(0.088, 1.680, 1.830, (fx, fz), "y", 20, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.132, 1.830, H, (fx, fz), "y", 20, slot="plastic", bev=0.003))
    for a in (0.0, math.radians(120), math.radians(240)):
        bolt = kit.cyl(0.011, 1.705, 1.725, (fx + 0.108 * math.cos(a), fz + 0.108 * math.sin(a)), "y", 8,
                       slot="plastic", bev=0)
        p.add("body", bolt)


def gauge(p, x, y):
    p.add("body", kit.cyl(0.058, PANEL_Z - 0.020, PANEL_Z + 0.012, (x, y), "z", 20, slot="plastic", bev=0.003))
    p.add("body", kit.cyl(0.048, PANEL_Z + 0.010, PANEL_Z + 0.014, (x, y), "z", 20, slot="enamel", bev=0.001, seg=1))
    needle = c.box(x - 0.003, x + 0.040, y - 0.003, y + 0.003, PANEL_Z + 0.013, PANEL_Z + 0.016, slot="plastic", bev=0)
    p.add("body", needle.rot("Z", 0.7 if x < 0 else -0.4, (x, y, PANEL_Z + 0.014)))
    p.add("body", kit.cyl(0.007, PANEL_Z + 0.013, PANEL_Z + 0.018, (x, y), "z", 10, slot="metal", bev=0))


def panel(p):
    p.add("body", c.box(-0.290, 0.290, 0.920, 1.360, 0.300, PANEL_Z, slot="metal", bev=0.008, seg=2))
    p.add("body", c.frame_loft(-0.255, 0.255, 0.955, 1.325,
                               [(0.0, PANEL_Z - 0.001), (0.005, PANEL_Z + 0.002), (0.012, PANEL_Z + 0.002),
                                (0.014, PANEL_Z - 0.001)], slot="plastic"))
    gauge(p, -0.145, 1.190)
    gauge(p, 0.145, 1.190)
    # the row of indicator lamps and the main knob under the gauges
    for i, x in enumerate((-0.200, -0.120, -0.040, 0.040, 0.120, 0.200)):
        slot = "fabric" if i == 2 else "enamel"
        p.add("body", kit.cyl(0.016, PANEL_Z, PANEL_Z + 0.010, (x, 1.010), "z", 12, slot="plastic", bev=0.001))
        p.add("body", kit.cyl(0.011, PANEL_Z + 0.008, PANEL_Z + 0.014, (x, 1.010), "z", 12, slot=slot, bev=0.001))
    p.add("body", kit.lathe([(PANEL_Z - 0.004, 0.042), (PANEL_Z + 0.018, 0.040), (PANEL_Z + 0.028, 0.028)],
                            (0.0, 1.300, 0.0), "z", 18, slot="plastic", bev=0))
    p.add("body", c.box(-0.005, 0.005, 1.300, 1.336, PANEL_Z + 0.022, PANEL_Z + 0.028, slot="enamel", bev=0))


def pipes(p):
    # flow and return stubs low on the front of the jacket, the left carrying a gate valve
    for x, wheel in ((-0.210, True), (0.210, False)):
        p.add("body", kit.cyl(0.042, 0.300, 0.420, (x, 0.360), "z", 16, slot="metal", bev=0.002))
        p.add("body", kit.cyl(0.058, 0.385, 0.420, (x, 0.360), "z", 16, slot="plastic", bev=0.002))
    wx = -0.210
    p.add("body", kit.cyl(0.016, 0.380, 0.460, (wx, 0.370), "y", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.022, 0.442, 0.465, (wx, 0.370), "y", 10, slot="plastic", bev=0.001))
    rim = [(wx + 0.045 * math.cos(2 * math.pi * i / 12), 0.465, 0.370 + 0.045 * math.sin(2 * math.pi * i / 12))
           for i in range(12)]
    p.add("body", c.tube(rim, 0.009, 8, closed=True, slot="fabric"))
    for a in (0.0, math.radians(120), math.radians(240)):
        spoke = kit.cyl(0.008, 0.370, 0.410, (wx, 0.465), "z", 8, slot="fabric", bev=0)
        p.add("body", spoke.rot("Y", a, (wx, 0.465, 0.370)))
    # the drain tap low at the front centre
    p.add("body", kit.cyl(0.018, 0.360, 0.415, (0.0, 0.240), "z", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.012, 0.185, 0.240, (0.0, 0.405), "y", 10, slot="metal", bev=0.001))
    p.add("body", c.box(-0.045, 0.045, 0.245, 0.258, 0.398, 0.418, slot="plastic", bev=0.003))


def boiler():
    p = c.Prop("boiler", "boiler")
    jacket(p)
    flue(p)
    panel(p)
    pipes(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 1.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"boiler": boiler}
