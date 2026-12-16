"""The freestanding hand-sanitizer station (S107 batch 35), not lootable: `hand_sanitizer_station`. 0.46 x 1.28 x 0.36 m.

Free standing at a corridor or shop entrance: a weighted base, a slim post braced to it, a header panel at the
top carrying a droplet pictogram (no text), the dispenser body below it with its sensor eye, nozzle and a drop
about to fall, a drip tray under the nozzle, and a foot pedal bar at the bottom."""
import math

import common as c
from common import kit

W, H, D = 0.46, 1.28, 0.36
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def base_and_post(p):
    # the weighted base in two steps, and the post rising from its back half
    p.add("body", kit.plan(kit.rrect(0.44, 0.34, 0.050), 0.0, 0.035, slot="plastic", bev=0.004, seg=2))
    p.add("body", kit.plan(kit.rrect(0.34, 0.26, 0.040, 0.0, 0.010), 0.035, 0.060, slot="plastic", bev=0.003, seg=2))
    p.add("body", c.box(-0.055, 0.055, 0.060, 1.230, -0.135, -0.035, slot="enamel", bev=0.006))
    # diagonal braces from the post down to the base, front and back
    for z in (0.050, -0.140):
        brace = c.tube([(0.0, 0.480, -0.085), (0.0, 0.210, z)], 0.011, 8, closed=False, slot="metal")
        p.add("body", brace)
    # the foot pedal: a bar across the front of the base on two arms off the post
    for s in (-1, 1):
        p.add("body", kit.cyl(0.010, -0.100, 0.145, (s * 0.160, 0.085), "z", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.014, -0.175, 0.175, (0.085, 0.145), "x", 12, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.016, -0.060, 0.060, (0.085, 0.145), "x", 12, slot="fabric", bev=0.001))


def dispenser(p):
    # the dispenser body carried on the post, proud of it towards the front
    p.add("body", c.box(-0.160, 0.160, 0.680, 1.000, -0.020, 0.150, slot="enamel", bev=0.010, seg=2))
    p.add("body", c.box(-0.160, 0.160, 0.960, 1.000, -0.020, 0.155, slot="metal", bev=0.003, seg=1))
    # the sensor eye in a dark window high on the front, and the fill cap on top
    p.add("body", c.box(-0.045, 0.045, 0.905, 0.940, 0.150, 0.156, slot="plastic", bev=0.001, seg=1))
    p.add("body", kit.cyl(0.011, 0.155, 0.158, (0.0, 0.922), "z", 12, slot="metal", bev=0))
    p.add("body", kit.cyl(0.028, 1.000, 1.018, (0.090, 0.060), "y", 14, slot="plastic", bev=0.002))
    # the nozzle under the front, its outlet looking down, and one drop hanging from it
    p.add("body", c.box(-0.045, 0.045, 0.640, 0.715, 0.085, 0.140, slot="plastic", bev=0.004))
    p.add("body", kit.cyl(0.013, 0.628, 0.648, (0.0, 0.112), "y", 12, slot="plastic", bev=0.001))
    p.add("body", kit.lathe([(0.600, 0.0), (0.606, 0.006), (0.616, 0.004), (0.620, 0.002)], (0.0, 0, 0.112), "y",
                            10, slot="paper", bev=0))
    # the drip tray under the nozzle, on two arms off the post
    for s in (-1, 1):
        p.add("body", c.box(s * 0.120 - 0.012, s * 0.120 + 0.012, 0.575, 0.600, -0.030, 0.100, slot="metal",
                            bev=0.001, seg=1))
    p.add("body", c.box(-0.170, 0.170, 0.600, 0.632, 0.005, FRONT, slot="metal", bev=0.005))
    p.add("body", c.box(-0.140, 0.140, 0.630, 0.635, 0.035, 0.155, slot="plastic", bev=0.001, seg=1))


def header(p):
    # the sign panel at the top of the post, its droplet pictogram and two plain bars (no text, no logo)
    p.add("body", c.box(-0.210, 0.210, 1.020, H, -0.055, 0.025, slot="enamel", bev=0.008))
    p.add("body", c.box(-0.210, 0.210, 1.020, 1.045, -0.020, 0.040, slot="metal", bev=0.002, seg=1))
    drop = [(-0.030, 1.155), (0.030, 1.155), (0.026, 1.190), (0.0, 1.245), (-0.026, 1.190)]
    p.add("body", kit.section(drop, 0.025, 0.031, slot="fabric", bev=0.001, seg=1))
    for i, (ya, yb) in enumerate(((1.095, 1.115), (1.060, 1.075))):
        half = 0.110 if i == 0 else 0.075
        p.add("body", c.box(-half, half, ya, yb, 0.025, 0.030, slot="plastic", bev=0.001, seg=1))


def hand_sanitizer_station():
    p = c.Prop("hand_sanitizer_station", "hand_sanitizer_station")
    base_and_post(p)
    dispenser(p)
    header(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.82, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"hand_sanitizer_station": hand_sanitizer_station}
