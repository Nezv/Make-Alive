"""The bean-to-cup coffee machine (S107 batch 60), not lootable: `espresso_machine`. 0.34 x 0.60 x 0.46 m.

A self-serve counter machine: a slab drip tray with a slotted grid and a paper cup under the spout, a steel back column,
a dark head with a pale front panel carrying a screen and six round buttons, twin brew spouts, a tapered bean hopper
with a lid on top and a steam wand with a plastic grip on the right flank."""
import common as c
from common import kit

W, H, D = 0.34, 0.60, 0.46
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def espresso_machine():
    p = c.Prop("espresso_machine", "espresso_machine")
    # tray and grid
    p.add("body", c.box(-HW + 0.01, HW - 0.01, 0.0, 0.040, BACK + 0.12, FRONT, slot="plastic", bev=0.004, seg=2))
    p.add("body", c.box(-HW + 0.025, HW - 0.025, 0.040, 0.046, BACK + 0.14, FRONT - 0.015, slot="metal", bev=0.0008, seg=1))
    for i in range(10):
        z = BACK + 0.16 + 0.027 * i
        p.add("body", c.box(-HW + 0.03, HW - 0.03, 0.046, 0.050, z, z + 0.014, slot="metal", bev=0.0008, seg=1))
    # body: back column and head
    p.add("body", c.box(-HW, HW, 0.0, 0.52, BACK, BACK + 0.14, slot="metal", bev=0.006, seg=2))
    p.add("body", c.box(-HW, HW, 0.250, 0.520, BACK, FRONT - 0.060, slot="plastic", bev=0.008, seg=2))
    p.add("body", c.box(-HW + 0.012, HW - 0.012, 0.300, 0.500, FRONT - 0.060, FRONT - 0.040, slot="enamel", bev=0.005, seg=2))
    # screen and buttons
    p.add("body", c.box(-0.080, 0.080, 0.410, 0.480, FRONT - 0.040, FRONT - 0.034, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.068, 0.068, 0.420, 0.470, FRONT - 0.034, FRONT - 0.0325, slot="fabric", bev=0, seg=1))
    for i in range(3):
        for j in range(2):
            p.add("body", kit.cyl(0.0125, FRONT - 0.040, FRONT - 0.030, (-0.080 + 0.080 * i, 0.375 - 0.045 * j), "z", 12,
                                  slot="metal" if (i + j) % 2 == 0 else "plastic", bev=0.001))
    # brew spouts and a cup standing on the grid
    p.add("body", c.box(-0.050, 0.050, 0.236, 0.250, 0.0 + 0.010, FRONT - 0.075, slot="plastic", bev=0.003, seg=1))
    for x in (-0.026, 0.026):
        p.add("body", kit.cyl(0.0075, 0.190, 0.240, (x, 0.0 + 0.0), "y", 10, slot="metal", bev=0.0006))
    p.add("body", kit.lathe([(0.050, 0.0), (0.050, 0.026), (0.056, 0.032), (0.140, 0.040), (0.144, 0.037), (0.056, 0.0295),
                             (0.054, 0.0)], (0.0, 0.0, 0.0), "y", 16, slot="paper", bev=0))
    # the bean hopper with its lid
    p.add("body", c.loft([[(-0.115, 0.520, -0.115), (0.115, 0.520, -0.115), (0.115, 0.520, 0.060), (-0.115, 0.520, 0.060)],
                          [(-0.130, 0.595, -0.130), (0.130, 0.595, -0.130), (0.130, 0.595, 0.075), (-0.130, 0.595, 0.075)]],
                         slot="fabric", bev=0.003))
    p.add("body", c.box(-0.136, 0.136, 0.592, 0.600, -0.136, 0.081, slot="plastic", bev=0.003, seg=1))
    # steam wand on the right flank, grip on its elbow
    p.add("body", c.tube([(HW - 0.004, 0.43, BACK + 0.10), (HW + 0.0, 0.43, 0.0), (HW + 0.0, 0.34, 0.11), (HW - 0.020, 0.20, 0.13)],
                         0.0045, 8, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.011, 0.395, 0.455, (HW - 0.003, BACK + 0.10), "y", 10, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.010, HW - 0.004, HW, (0.43, BACK + 0.10), "x", 10, slot="metal", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.40, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"espresso_machine": espresso_machine}
