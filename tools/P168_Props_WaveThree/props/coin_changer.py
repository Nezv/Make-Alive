"""The laundromat's coin changer (P373), not lootable: `coin_changer`. 0.50 x 1.60 x 0.40 m.

A steel safe cabinet on a pedestal: the face with an illuminated CHANGE header (blank), a bill acceptor with its slot
and arrows, an instruction card, a status window, two tubular locks, the hinge strip, and the coin cup with its hood
and a few coins left in it."""
import math

import common as c
from common import kit

W, H, D = 0.50, 1.60, 0.40
BACK, FRONT = -D / 2, D / 2
FZ = 0.130


def coin_changer():
    p = c.Prop("coin_changer", "coin_changer")
    p.add("body", c.box(-0.230, 0.230, 0.0, 0.025, BACK, 0.150, slot="metal", bev=0.006))
    for x in (-0.19, 0.19):
        for z in (-0.16, 0.11):
            p.add("body", kit.cyl(0.011, 0.024, 0.036, (x, z), "y", 8, slot="metal", bev=0.002))
    p.add("body", c.box(-0.130, 0.130, 0.020, 0.760, BACK + 0.02, 0.060, slot="metal", bev=0.010))
    p.add("body", c.box(-0.250, 0.250, 0.750, H, BACK, FZ, slot="enamel", bev=0.014))
    # the door with its frame and hinge
    p.add("body", c.frame_loft(-0.232, 0.232, 0.768, 1.445, [(0.0, FZ - 0.004), (0.0, FZ + 0.012), (0.014, FZ + 0.012), (0.014, FZ - 0.004)], slot="metal"))
    p.add("body", c.box(-0.218, 0.218, 0.782, 1.431, FZ - 0.004, FZ + 0.006, slot="metal", bev=0.001, seg=1))
    for y in (0.820, 1.060, 1.300):
        p.add("body", kit.cyl(0.010, y, y + 0.100, (-0.235, FZ + 0.012), "y", 8, slot="metal", bev=0.002))
    # header
    p.add("body", c.box(-0.225, 0.225, 1.465, 1.580, FZ - 0.004, FZ + 0.014, slot="plastic", bev=0.006))
    p.add("body", c.box(-0.205, 0.205, 1.480, 1.565, FZ + 0.012, FZ + 0.018, slot="paper", bev=0.002, seg=1))
    for x in (-0.135, -0.045, 0.045, 0.135):     # round coins printed on it
        p.add("body", kit.cyl(0.030, FZ + 0.016, FZ + 0.021, (x, 1.5225), "z", 20, slot="metal", bev=0.001))
        p.add("body", kit.lathe([(FZ + 0.019, 0.018), (FZ + 0.019, 0.022), (FZ + 0.023, 0.022), (FZ + 0.023, 0.018)], (x, 1.5225, 0), "z", 20, closed=True, slot="plastic", bev=0))
    # bill acceptor
    p.add("body", c.box(-0.185, 0.005, 1.130, 1.370, FZ + 0.004, FZ + 0.040, slot="plastic", bev=0.012))
    p.add("body", c.box(-0.165, -0.015, 1.215, 1.245, FZ + 0.038, FZ + 0.050, slot="metal", bev=0.004))
    p.add("body", c.box(-0.150, -0.030, 1.227, 1.233, FZ + 0.049, FZ + 0.0515, slot="plastic", bev=0))
    p.add("body", c.box(-0.150, -0.030, 1.285, 1.350, FZ + 0.038, FZ + 0.043, slot="paper", bev=0.002, seg=1))
    for x in (-0.120, -0.060):
        p.add("body", kit.section([(x - 0.018, 1.322), (x, 1.298), (x + 0.018, 1.322), (x + 0.007, 1.322), (x + 0.007, 1.340), (x - 0.007, 1.340), (x - 0.007, 1.322)],
                                  FZ + 0.042, FZ + 0.045, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.010, FZ + 0.038, FZ + 0.046, (-0.090, 1.170), "z", 10, slot="fabric", bev=0.002))
    # card, window, locks
    p.add("body", c.box(0.035, 0.185, 1.150, 1.370, FZ + 0.004, FZ + 0.010, slot="paper", bev=0.001, seg=1))
    for i, w in enumerate((0.11, 0.09, 0.12, 0.08, 0.10, 0.11, 0.07)):
        y = 1.340 - 0.027 * i
        p.add("body", c.box(0.050, 0.050 + w, y, y + (0.014 if i == 0 else 0.007), FZ + 0.009, FZ + 0.012, slot="plastic", bev=0))
    for x, y in ((0.175, 1.060), (0.175, 0.850)):
        p.add("body", kit.cyl(0.022, FZ + 0.004, FZ + 0.026, (x, y), "z", 16, slot="metal", bev=0.004))
        p.add("body", kit.cyl(0.009, FZ + 0.025, FZ + 0.029, (x, y), "z", 10, slot="plastic", bev=0))
    p.add("body", c.box(-0.170, -0.030, 1.050, 1.090, FZ + 0.004, FZ + 0.012, slot="plastic", bev=0.003))
    # the coin cup: an open tray with a hood
    p.add("body", c.box(-0.140, 0.100, 0.845, 1.000, FZ + 0.004, FZ + 0.008, slot="plastic", bev=0))
    p.add("body", c.box(-0.140, 0.100, 0.830, 0.846, FZ + 0.004, FZ + 0.068, slot="metal", bev=0.003))
    p.add("body", c.box(-0.140, 0.100, 0.846, 0.875, FZ + 0.056, FZ + 0.068, slot="metal", bev=0.004))
    for x in (-0.140, 0.088):
        p.add("body", kit.prism([(FZ, 0.846), (FZ + 0.066, 0.846), (FZ + 0.060, 0.900), (FZ, 0.990)], x, x + 0.012, slot="metal", bev=0.003))
    p.add("body", c.box(-0.140, 0.100, 0.985, 1.005, FZ + 0.004, FZ + 0.045, slot="metal", bev=0.006))
    for i, (x, z) in enumerate(((-0.075, 0.030), (-0.052, 0.040), (-0.063, 0.022), (0.020, 0.035), (0.045, 0.028))):
        p.add("body", kit.cyl(0.013, 0.846 + 0.003 * (i % 3), 0.849 + 0.003 * (i % 3), (x, FZ + z), "y", 12, slot="metal", bev=0.0005))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.10, FRONT)
    p.col = [(-W / 2, W / 2, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"coin_changer": coin_changer}
