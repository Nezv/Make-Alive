"""The produce misting bar (S107 batch 53), not lootable: `mist_nozzle`. 1.30 x 0.54 x 0.14 m.

Hung over the produce stand on two rods, so the origin is the nozzle tips and the room hangs it: a stainless
feed pipe with dark end caps and clamp rings, five nozzle heads dropping from it on short stems (cone bodies
with dark tips), a small valve wheel on the front of the pipe, a feed hose leaving the right end and rising, and
ceiling plates on the rod tops. One fitting as it would be fitted, a row of nozzles over one bay of produce."""
import math

import common as c
from common import kit

W, H, D = 1.30, 0.54, 0.14
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PIPE_Y = 0.165
NOZZLES = (-0.480, -0.240, 0.0, 0.240, 0.480)


def mist_nozzle():
    p = c.Prop("mist_nozzle", "mist_nozzle")
    # the feed pipe and its end caps
    p.add("body", kit.cyl(0.021, -0.585, 0.585, (PIPE_Y, 0.0), "x", 16, slot="metal", bev=0.001))
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.027, sx * 0.585, sx * 0.615, (PIPE_Y, 0.0), "x", 16, slot="plastic",
                              bev=0.001))
    # five nozzle heads: clamp band and stem on the pipe, a cone body below, a dark tip at the prop's bottom
    for x in NOZZLES:
        ring = [(x + 0.025 * math.cos(2 * math.pi * k / 12), PIPE_Y + 0.025 * math.sin(2 * math.pi * k / 12), 0.0)
                for k in range(12)]
        p.add("body", c.tube(ring, 0.005, 6, closed=True, slot="metal"))
        p.add("body", kit.cyl(0.008, 0.075, PIPE_Y, (x, 0.0), "y", 10, slot="metal", bev=0))
        p.add("body", kit.lathe([(0.018, 0.006), (0.026, 0.017), (0.048, 0.021), (0.068, 0.013)],
                                (x, 0.0, 0.0), "y", 16, slot="metal", bev=0))
        p.add("body", kit.cyl(0.006, 0.0, 0.020, (x, 0.0), "y", 10, slot="plastic", bev=0))
    # the valve wheel on the front of the pipe: stem forward, a rim and three spokes
    p.add("body", kit.cyl(0.009, 0.018, 0.052, (0.300, PIPE_Y), "z", 10, slot="metal", bev=0))
    wheel = [(0.300 + 0.034 * math.cos(2 * math.pi * k / 16), PIPE_Y + 0.034 * math.sin(2 * math.pi * k / 16), 0.056)
             for k in range(16)]
    p.add("body", c.tube(wheel, 0.006, 8, closed=True, slot="plastic"))
    for a in (0.0, math.radians(60), math.radians(120)):
        spoke = c.box(0.300 - 0.004, 0.300 + 0.004, PIPE_Y - 0.032, PIPE_Y + 0.032, 0.052, 0.060,
                      slot="plastic", bev=0, seg=1)
        p.add("body", spoke.rot("Z", a, (0.300, PIPE_Y, 0.056)))
    p.add("body", kit.cyl(0.011, 0.048, 0.064, (0.300, PIPE_Y), "z", 10, slot="plastic", bev=0.001))
    # the feed hose leaving the right cap, curving up and back between the rods
    p.add("body", c.tube([(0.615, PIPE_Y, 0.0), (0.640, PIPE_Y + 0.060, -0.015), (0.600, PIPE_Y + 0.170, -0.035),
                          (0.470, H - 0.060, -0.038), (0.440, H - 0.025, -0.030)], 0.011, 10, closed=False,
                         slot="plastic"))
    # the two suspension rods with collars and ceiling plates
    for sx in (-0.380, 0.380):
        p.add("body", kit.cyl(0.023, PIPE_Y - 0.014, PIPE_Y + 0.014, (PIPE_Y, 0.0), "x", 14, slot="metal",
                              bev=0.001))
        p.add("body", kit.cyl(0.007, PIPE_Y, H - 0.045, (sx, 0.0), "y", 10, slot="metal", bev=0))
        p.add("body", c.box(sx - 0.060, sx + 0.060, H - 0.045, H, -0.050, 0.050, slot="metal", bev=0.002,
                            seg=1))
        for dx in (-0.040, 0.040):
            p.add("body", kit.cyl(0.006, H - 0.053, H - 0.043, (sx + dx, 0.0), "y", 8, slot="plastic", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.35)
    p.anchors["interact"] = (0.0, PIPE_Y, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"mist_nozzle": mist_nozzle}
