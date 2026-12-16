"""The oxygen tank (S107 batch 43), not lootable: `oxygen_tank`. 0.32 x 1.42 x 0.32 m.

Against the wall in the military medical bay: a tall medical gas cylinder (size G, about 1.4 m) on a foot
ring, shoulder curving in to the neck, a paper label band round the middle, a valve block with a handwheel,
and a regulator facing the front carrying two round gauges and the outlet. A retaining band straps it to a
bracket at the back. Far taller than a fire extinguisher, with gauges instead of a hose."""
import math

import common as c
from common import kit

W, H, D = 0.32, 1.42, 0.32
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def tank(p):
    # the foot ring and the cylinder body, shouldered in to the neck
    prof = [(0.0, 0.0), (0.0, 0.132), (0.018, 0.138), (0.055, 0.132), (0.070, 0.118), (0.090, 0.116),
            (1.030, 0.116), (1.080, 0.112), (1.150, 0.098), (1.215, 0.072), (1.265, 0.045), (1.295, 0.034),
            (1.320, 0.034)]
    p.add("body", kit.lathe(prof, (0.0, 0, 0.0), "y", 28, slot="enamel", bev=0))
    # the dark label band round the middle
    p.add("body", kit.lathe([(0.520, 0.1175), (0.860, 0.1175)], (0.0, 0, 0.0), "y", 28, slot="fabric", bev=0))
    # the retaining band and the bracket reaching back to the wall plane
    p.add("body", kit.lathe([(0.985, 0.121), (1.025, 0.121)], (0.0, 0, 0.0), "y", 28, slot="metal", bev=0))
    p.add("body", c.box(-0.045, 0.045, 0.985, 1.025, -0.160, -0.110, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.070, 0.070, 0.940, 1.060, BACK, BACK + 0.018, slot="metal", bev=0.002, seg=1))


def valve(p):
    # the valve block on the neck, its handwheel lying flat on top of the stem
    p.add("body", kit.cyl(0.034, 1.300, 1.360, (0.0, 0.0), "y", 16, slot="metal", bev=0.001))
    p.add("body", c.box(-0.045, 0.045, 1.330, 1.380, -0.030, 0.055, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.014, 1.355, 1.400, (0.0, 0.0), "y", 12, slot="metal", bev=0.001))
    pts = [(0.048 * math.cos(2 * math.pi * i / 12), 1.410,
            0.010 + 0.048 * math.sin(2 * math.pi * i / 12)) for i in range(12)]
    p.add("body", c.tube(pts, 0.007, 8, closed=True, slot="plastic"))
    for a in (0.0, 1.047, 2.094):
        spoke = c.box(-0.046, 0.046, 1.407, 1.413, 0.006, 0.014, slot="plastic", bev=0)
        p.add("body", spoke.rot("Y", a, (0.0, 1.410, 0.010)))
    p.add("body", kit.cyl(0.018, 1.398, 1.414, (0.0, 0.010), "y", 12, slot="plastic", bev=0.001))
    # the safety pin and cap on the side of the valve block
    p.add("body", kit.cyl(0.014, 0.035, 0.065, (1.360, 0.010), "x", 12, slot="plastic", bev=0.001))


def regulator(p):
    # the regulator body reaching forward from the valve, two gauges on its front face
    p.add("body", c.box(-0.075, 0.075, 1.295, 1.378, -0.025, 0.105, slot="metal", bev=0.005))
    p.add("body", kit.cyl(0.020, 0.100, 0.140, (0.0, 1.338), "z", 12, slot="metal", bev=0.001))
    for gx, gr in ((-0.043, 0.038), (0.043, 0.030)):
        p.add("body", kit.cyl(gr + 0.006, 0.098, 0.122, (gx, 1.338 + (0.020 if gr < 0.030 else 0.0)), "z", 20,
                              slot="plastic", bev=0.001))
        p.add("body", kit.cyl(gr, 0.120, 0.126, (gx, 1.338 + (0.020 if gr < 0.030 else 0.0)), "z", 20, slot="enamel",
                              bev=0))
        p.add("body", c.disc((gx, 1.338 + (0.020 if gr < 0.030 else 0.0), 0.127), "+z", 0.004, 8, slot="plastic"))
    # the outlet nozzle pointing down at the front, with a blank tag tied to it
    p.add("body", kit.cyl(0.012, 0.095, 0.145, (0.055, 1.315), "z", 12, slot="metal", bev=0.001))
    p.add("body", c.box(0.058, 0.095, 1.240, 1.290, 0.130, 0.136, slot="paper", bev=0.001, seg=1))
    p.add("body", c.tube([(0.055, 1.315, 0.140), (0.072, 1.292, 0.134)], 0.004, 6, closed=False, slot="plastic"))


def oxygen_tank():
    p = c.Prop("oxygen_tank", "oxygen_tank")
    tank(p)
    valve(p)
    regulator(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 1.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"oxygen_tank": oxygen_tank}
