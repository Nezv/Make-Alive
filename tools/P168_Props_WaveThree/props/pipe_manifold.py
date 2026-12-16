"""The pipe manifold (S107 batch 37), not lootable: `pipe_manifold`. 1.70 x 1.40 x 0.36 m.

Free standing in the plant room against the wall: a steel frame with feet
carrying two long horizontal mains joined by end risers, a shorter middle run,
flanged joints and elbow balls, branch valves along the pipes with spoked hand
wheels facing out, two pressure gauges with needles on the upper main, and a
drain dropping from the lower main's right end."""
import math

import common as c
from common import kit

W, H, D = 1.70, 1.40, 0.36
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PZ = -0.020                          # the pipes' axis line, in z
UP_Y, MID_Y, LO_Y = 1.180, 0.780, 0.380


def frame(p):
    for x in (-0.720, 0.720):
        p.add("body", c.box(x - 0.035, x + 0.035, 0.045, 1.380, -0.105, -0.015, slot="metal", bev=0.004))
        p.add("body", c.box(x - 0.045, x + 0.045, 0.0, 0.045, -0.160, 0.160, slot="plastic", bev=0.005))
        for z in (-0.120, 0.120):
            p.add("body", kit.cyl(0.020, 0.045, 0.070, (x, z), "y", 12, slot="metal", bev=0.001))
    for y in (0.200, 1.300):
        p.add("body", c.box(-0.720, 0.720, y - 0.025, y + 0.025, -0.100, -0.045, slot="metal", bev=0.003, seg=1))
    # pipe clamps from the frame posts out to the mains
    for x in (-0.720, 0.720):
        for y, r in ((UP_Y, 0.032), (LO_Y, 0.026)):
            p.add("body", c.box(x - 0.018, x + 0.018, y - r - 0.012, y + r + 0.012, -0.100, PZ, slot="plastic",
                                bev=0.002, seg=1))


def ball(p, x, y, r):
    prof = [(-r * 1.25, 0.0), (-r * 0.7, r * 0.92), (0.0, r), (r * 0.7, r * 0.92), (r * 1.25, 0.0)]
    p.add("body", kit.lathe(prof, (x, y, PZ), "y", 14, slot="metal", bev=0))


def pipes(p):
    p.add("body", kit.cyl(0.032, -0.780, 0.780, (UP_Y, PZ), "x", 18, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.026, -0.780, 0.780, (LO_Y, PZ), "x", 18, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.022, -0.780, 0.400, (MID_Y, PZ), "x", 16, slot="metal", bev=0.001))
    for x in (-0.780, 0.780):
        p.add("body", kit.cyl(0.030, LO_Y, UP_Y, (x, PZ), "y", 16, slot="metal", bev=0.001))
        ball(p, x, UP_Y, 0.040)
        ball(p, x, LO_Y, 0.034)
    # the middle run's capped end, with its elbow ball at the left riser
    ball(p, -0.780, MID_Y, 0.030)
    p.add("body", kit.cyl(0.028, 0.400, 0.430, (MID_Y, PZ), "x", 14, slot="plastic", bev=0.001))
    # flanges along the mains, fat rings proud of the pipe
    for x in (-0.480, -0.050, 0.380, 0.660):
        p.add("body", kit.cyl(0.043, x - 0.013, x + 0.013, (UP_Y, PZ), "x", 16, slot="enamel", bev=0.001))
    for x in (-0.360, 0.120, 0.560):
        p.add("body", kit.cyl(0.036, x - 0.012, x + 0.012, (LO_Y, PZ), "x", 16, slot="enamel", bev=0.001))
    # the drain dropping from the lower main near its right end
    p.add("body", kit.cyl(0.019, 0.120, LO_Y, (0.620, PZ), "y", 14, slot="metal", bev=0.001))
    ball(p, 0.620, LO_Y, 0.027)
    p.add("body", kit.cyl(0.025, 0.100, 0.125, (0.620, PZ), "y", 12, slot="plastic", bev=0.001))


def wheel(p, x, y, r):
    z = 0.105
    p.add("body", kit.cyl(0.014, -0.010, z, (x, y), "z", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.023, 0.055, 0.082, (x, y), "z", 12, slot="enamel", bev=0.001))
    pts = [(x + r * math.cos(2 * math.pi * i / 16), y + r * math.sin(2 * math.pi * i / 16), z)
           for i in range(16)]
    p.add("body", c.tube(pts, 0.009, 8, closed=True, slot="plastic"))
    for a in (0.0, math.pi / 3, 2 * math.pi / 3):
        spoke = c.box(x - r + 0.004, x + r - 0.004, y - 0.006, y + 0.006, z - 0.005, z + 0.005, slot="plastic",
                      bev=0.001, seg=1)
        p.add("body", spoke.rot("Z", a, (x, y, z)))
    p.add("body", kit.cyl(0.016, z - 0.010, z + 0.012, (x, y), "z", 12, slot="metal", bev=0.001))


def valves(p):
    for x in (-0.550, -0.200, 0.150, 0.500):
        wheel(p, x, UP_Y, 0.075)
    for x in (-0.350, 0.250):
        wheel(p, x, LO_Y, 0.060)
    wheel(p, -0.450, MID_Y, 0.058)
    # a small gate valve on the drain, wheel up
    p.add("body", c.box(0.605, 0.635, 0.200, 0.265, PZ - 0.022, PZ + 0.022, slot="enamel", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.009, 0.265, 0.300, (0.620, PZ), "y", 10, slot="metal", bev=0.001))
    pts = [(0.620 + 0.045 * math.cos(2 * math.pi * i / 12), 0.308, PZ + 0.045 * math.sin(2 * math.pi * i / 12))
           for i in range(12)]
    p.add("body", c.tube(pts, 0.007, 8, closed=True, slot="plastic"))


def gauge(p, x, ang):
    y, z = UP_Y, 0.062
    p.add("body", kit.cyl(0.008, 0.005, z, (x, UP_Y), "z", 10, slot="metal", bev=0.0005))
    p.add("body", kit.cyl(0.055, z, z + 0.026, (x, y), "z", 22, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.047, z + 0.024, z + 0.029, (x, y), "z", 22, slot="enamel", bev=0))
    needle = c.box(x - 0.003, x + 0.003, y, y + 0.038, z + 0.029, z + 0.032, slot="plastic", bev=0, seg=1)
    p.add("body", needle.rot("Z", ang, (x, y, z + 0.030)))
    p.add("body", kit.cyl(0.007, z + 0.029, z + 0.034, (x, y), "z", 10, slot="plastic", bev=0))


def pipe_manifold():
    p = c.Prop("pipe_manifold", "pipe_manifold")
    frame(p)
    pipes(p)
    valves(p)
    gauge(p, -0.375, 0.7)
    gauge(p, 0.325, -0.9)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, UP_Y, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pipe_manifold": pipe_manifold}
