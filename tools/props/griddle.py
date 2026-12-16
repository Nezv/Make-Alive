"""The flat-top griddle (S107 batch 58), not lootable: `griddle`. 0.92 x 1.08 x 0.78 m.

The burger line's cooking surface, against the wall: a stainless stand with an undershelf and four feet, a control
face with four dials and a pilot, a thick steel plate with a back and side splash, a grease trough along the front
with its drawer, and on the plate a scraper, a spatula and a row of patties (`clutter`)."""
import math

import common as c
from common import kit

W, H, D = 0.92, 1.08, 0.78
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOPY = 0.86


def stand(p):
    for x in (-0.42, 0.42):
        for z in (-0.33, 0.33):
            p.add("body", c.box(x - 0.025, x + 0.025, 0.10, TOPY, z - 0.025, z + 0.025, slot="metal", bev=0.003))
            p.add("body", kit.cyl(0.028, 0.0, 0.10, (x, z), "y", 10, slot="plastic", bev=0))
    # the undershelf and its front lip
    p.add("body", c.box(-0.42, 0.42, 0.20, 0.215, BACK + 0.04, FRONT - 0.04, slot="metal", bev=0.002))
    p.add("body", c.box(-0.42, 0.42, 0.215, 0.250, FRONT - 0.050, FRONT - 0.040, slot="metal", bev=0.001, seg=1))
    # the side and back panels of the cabinet above
    for s in (-1, 1):
        xa, xb = sorted((s * (HW - 0.012), s * HW))
        p.add("body", c.box(xa, xb, 0.50, TOPY, BACK, FRONT - 0.07, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-HW, HW, 0.50, TOPY, BACK, BACK + 0.012, slot="metal", bev=0.003, seg=1))
    # the control face
    p.add("body", c.box(-HW, HW, 0.58, TOPY, FRONT - 0.070, FRONT - 0.020, slot="metal", bev=0.004))
    for i in range(4):
        x = -0.30 + i * 0.20
        p.add("body", kit.lathe([(FRONT - 0.020, 0.0), (FRONT - 0.020, 0.030), (FRONT - 0.008, 0.024),
                                 (FRONT - 0.004, 0.020), (FRONT - 0.004, 0.0)], (x, 0.73, 0.0), "z", 14, slot="plastic",
                                bev=0))
        p.add("body", c.box(x - 0.0025, x + 0.0025, 0.73, 0.752, FRONT - 0.004, FRONT - 0.001, slot="paper", bev=0, seg=1))
    p.add("body", kit.cyl(0.007, FRONT - 0.020, FRONT - 0.014, (0.40, 0.66), "z", 8, slot="enamel", bev=0))


def plate(p):
    # the thick plate, its rim, the splashes and the trough
    p.add("body", c.box(-HW, HW, TOPY, TOPY + 0.040, BACK, FRONT - 0.070, slot="metal", bev=0.003))
    p.add("body", c.box(-HW + 0.012, HW - 0.012, TOPY + 0.040, TOPY + 0.046, BACK + 0.040, FRONT - 0.140, slot="plastic",
                        bev=0.001, seg=1))
    p.add("body", c.box(-HW, HW, TOPY + 0.040, 1.08, BACK, BACK + 0.020, slot="metal", bev=0.003))
    for s in (-1, 1):
        xa, xb = sorted((s * (HW - 0.020), s * HW))
        p.add("body", c.box(xa, xb, TOPY + 0.040, TOPY + 0.130, BACK + 0.020, FRONT - 0.070, slot="metal", bev=0.003))
    # the grease trough along the front, lower, with a drawer face under the control panel
    p.add("body", c.box(-HW + 0.02, HW - 0.02, TOPY + 0.040, TOPY + 0.052, FRONT - 0.130, FRONT - 0.070, slot="metal",
                        bev=0.002, seg=1))
    p.add("body", c.box(-0.20, 0.20, 0.50, 0.58, FRONT - 0.065, FRONT - 0.024, slot="plastic", bev=0.004))
    p.add("body", c.box(-0.12, 0.12, 0.535, 0.545, FRONT - 0.024, FRONT - 0.010, slot="metal", bev=0.003, seg=1))


def tools(p):
    y = TOPY + 0.046
    for i in range(5):                                         # patties, darker where they are done
        x = -0.34 + i * 0.16
        p.add("clutter", kit.lathe([(y, 0.0), (y, 0.05), (y + 0.012, 0.052), (y + 0.018, 0.04), (y + 0.018, 0.0)],
                                   (x, 0.0, -0.10), "y", 12, slot="fabric" if i % 2 else "plastic", bev=0))
    # the scraper laid on the right, the spatula on the left
    p.add("clutter", c.box(0.16, 0.34, y, y + 0.004, 0.06, 0.16, slot="metal", bev=0.001, seg=1))
    p.add("clutter", c.box(0.22, 0.28, y, y + 0.020, 0.16, 0.30, slot="plastic", bev=0.004, seg=1))
    p.add("clutter", c.box(-0.30, -0.14, y, y + 0.004, 0.08, 0.20, slot="metal", bev=0.001, seg=1))
    p.add("clutter", c.box(-0.235, -0.205, y, y + 0.014, 0.20, 0.32, slot="plastic", bev=0.004, seg=1))


def griddle():
    p = c.Prop("griddle", "griddle")
    stand(p)
    plate(p)
    tools(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.7)
    p.anchors["interact"] = (0.0, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"griddle": griddle}
