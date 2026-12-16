"""The counter pizza warmer (S107 batch 56), not lootable: `pizza_warmer_case`. 0.64 x 0.66 x 0.58 m.

A heated display case for the counter: a stainless plinth with a control strip (a dial and a lit switch), a glass
cabinet drawn as its slim steel frame (posts, rails, a sliding front door's frame) with two shelves, a whole pizza on
the lower one and slices in a pan on the upper, and a warm-light bar under the roof."""
import math

import common as c
from common import kit

W, H, D = 0.64, 0.66, 0.58
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BASE = 0.115


def plinth(p):
    pf = FRONT - 0.026                                  # the plinth's front face, the controls stand out of it
    p.add("body", c.box(-HW, HW, 0.012, BASE, BACK, pf, slot="metal", bev=0.006))
    for x in (-0.27, 0.27):
        for z in (-0.20, 0.20):
            p.add("body", kit.cyl(0.020, 0.0, 0.014, (x, z), "y", 10, slot="plastic", bev=0.001))
    # the control strip: a dial with its mark, a lit switch and a pilot
    p.add("body", c.box(-0.28, 0.28, 0.030, 0.095, pf, pf + 0.004, slot="plastic", bev=0.001, seg=1))
    p.add("body", kit.lathe([(0.0, 0.0), (0.0, 0.020), (0.006, 0.022), (0.016, 0.018), (0.020, 0.0)],
                            (-0.16, 0.0625, pf + 0.004), "z", 14, slot="metal", bev=0))
    p.add("body", c.box(-0.163, -0.157, 0.0625 + 0.008, 0.0625 + 0.020, pf + 0.0205, pf + 0.0225, slot="enamel",
                        bev=0, seg=1))
    p.add("body", c.box(0.12, 0.17, 0.052, 0.074, pf + 0.004, pf + 0.014, slot="enamel", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.006, pf + 0.004, pf + 0.008, (0.22, 0.063), "z", 10, slot="paper", bev=0))


def cabinet(p):
    y0, y1 = BASE, H
    for x in (-0.295, 0.295):
        for z in (-0.235, 0.235):
            p.add("body", c.box(x - 0.012, x + 0.012, y0, y1, z - 0.012, z + 0.012, slot="metal", bev=0.002))
    # the deck, a drip rim and the roof
    p.add("body", c.box(-HW, HW, y0, y0 + 0.012, BACK, FRONT, slot="metal", bev=0.003))
    p.add("body", c.box(-HW, HW, y1 - 0.040, y1, BACK, FRONT, slot="metal", bev=0.005))
    for z in (-0.235, 0.235):                          # rails round the cabinet, top and bottom, front and back
        p.add("body", c.box(-0.295, 0.295, y0 + 0.012, y0 + 0.030, z - 0.008, z + 0.008, slot="metal", bev=0.001,
                            seg=1))
        p.add("body", c.box(-0.295, 0.295, y1 - 0.060, y1 - 0.040, z - 0.008, z + 0.008, slot="metal", bev=0.001,
                            seg=1))
    for x in (-0.295, 0.295):
        p.add("body", c.box(x - 0.008, x + 0.008, y0 + 0.012, y0 + 0.030, -0.235, 0.235, slot="metal", bev=0.001,
                            seg=1))
        p.add("body", c.box(x - 0.008, x + 0.008, y1 - 0.060, y1 - 0.040, -0.235, 0.235, slot="metal", bev=0.001,
                            seg=1))
    # the sliding door's frame, mid-height rail across the front glass
    p.add("body", c.frame_loft(-0.285, 0.285, y0 + 0.032, y1 - 0.062, [(0.0, FRONT - 0.034), (0.0, FRONT - 0.026),
                                                                       (0.010, FRONT - 0.026), (0.010, FRONT - 0.034)],
                               slot="metal"))
    p.add("body", c.box(-0.285, 0.285, 0.34, 0.352, FRONT - 0.034, FRONT - 0.026, slot="metal", bev=0.001, seg=1))
    # the lamp bar under the roof
    p.add("body", c.box(-0.26, 0.26, y1 - 0.082, y1 - 0.060, -0.05, 0.05, slot="metal", bev=0.003))
    p.add("body", c.box(-0.24, 0.24, y1 - 0.086, y1 - 0.082, -0.04, 0.04, slot="enamel", bev=0.001, seg=1))
    # shelves
    for y in (0.222, 0.450):
        p.add("body", c.box(-0.283, 0.283, y, y + 0.008, -0.223, 0.223, slot="metal", bev=0.002))
        for i in range(6):                            # a wire pattern in the shelf
            z = -0.18 + i * 0.072
            p.add("body", c.box(-0.283, 0.283, y + 0.008, y + 0.011, z - 0.003, z + 0.003, slot="metal", bev=0, seg=1))


def food(p):
    y, r = 0.234, 0.145
    p.add("clutter", kit.lathe([(y, 0.0), (y, r), (y + 0.010, r + 0.010), (y + 0.020, r + 0.006), (y + 0.016, r - 0.010),
                                (y + 0.007, r - 0.012), (y + 0.007, 0.0)], (-0.05, 0.0, 0.0), "y", 26, slot="paper",
                               bev=0))
    for k in range(7):
        a = k * 2.399
        rr = 0.03 + 0.09 * ((k * 0.37) % 1.0)
        p.add("clutter", kit.cyl(0.013, y + 0.007, y + 0.013, (-0.05 + rr * math.cos(a), rr * math.sin(a)), "y", 8,
                                 slot="enamel" if k % 2 else "plastic", bev=0))
    # a pan of slices on the top shelf
    y = 0.462
    p.add("clutter", c.box(-0.21, 0.21, y, y + 0.020, -0.15, 0.15, slot="metal", bev=0.003))
    for i in range(4):
        x = -0.15 + i * 0.100
        p.add("clutter", c.box(x - 0.040, x + 0.040, y + 0.020, y + 0.036, -0.11, 0.11, slot="paper", bev=0.004, seg=1))


def pizza_warmer_case():
    p = c.Prop("pizza_warmer_case", "pizza_warmer_case")
    plinth(p)
    cabinet(p)
    food(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.4, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pizza_warmer_case": pizza_warmer_case}
