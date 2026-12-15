"""The standby diesel generator (S107 batch 35), not lootable: `generator`. 2.20 x 1.45 x 0.95 m.

Free standing in the plant room on its skid: a long enamel enclosure on two skid rails with forklift pockets, a
louvred service door along the front, a radiator grille in the right end, a control panel with screen, lamps and
emergency stop on the front's right bay, a fuel cap and lifting eyes on top, and the exhaust stack rising at the
front-left corner under a rain cap."""
import math

import common as c
from common import kit

W, H, D = 2.20, 1.45, 0.95
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def skid(p):
    # two skid rails running the length, joined by cross members, dark pockets showing at the front
    for z in (-0.36, 0.36):
        p.add("body", c.box(-HW, HW, 0.0, 0.12, z - 0.055, z + 0.055, slot="plastic", bev=0.006))
    for x in (-0.80, 0.0, 0.80):
        p.add("body", c.box(x - 0.055, x + 0.055, 0.0, 0.12, -0.36, 0.36, slot="plastic", bev=0.004))
    for x in (-0.55, 0.55):
        p.add("body", c.box(x - 0.16, x + 0.16, 0.03, 0.09, FRONT - 0.012, FRONT, slot="fabric", bev=0.001, seg=1))


def enclosure(p):
    p.add("body", c.box(-1.02, 1.02, 0.12, 1.28, -0.42, 0.42, slot="enamel", bev=0.012, seg=2))
    p.add("body", c.box(-1.05, 1.05, 1.28, 1.33, BACK + 0.04, FRONT - 0.04, slot="enamel", bev=0.008))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.10), s * HW))
        # corner posts standing a touch proud of the enclosure's ends
        p.add("body", c.box(x0, x1, 0.12, 1.28, -0.42, 0.42, slot="metal", bev=0.004, seg=1))


def front_bays(p):
    # the louvred service door filling the left two thirds of the long front
    p.add("body", c.box(-0.98, 0.18, 0.22, 1.20, 0.415, 0.445, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-0.94, 0.14, 0.26, 1.16, 0.445, 0.458, slot="plastic", bev=0.002, seg=1))
    for i in range(7):
        y = 0.34 + i * 0.105
        slat = c.box(-0.88, 0.08, y, y + 0.055, 0.452, 0.466, slot="fabric", bev=0.003, seg=1)
        p.add("body", slat.rot("X", 0.35, (-0.40, y + 0.027, 0.458)))
    # door hinges on its left edge and a latch handle at its right
    for y in (0.40, 0.95):
        p.add("body", kit.cyl(0.014, y - 0.045, y + 0.045, (-0.99, 0.435), "y", 10, slot="metal", bev=0))
    p.add("body", c.box(0.02, 0.05, 0.66, 0.78, 0.458, 0.475, slot="metal", bev=0.004))
    # the seams between the front bays
    for x in (0.18, 0.62):
        p.add("body", c.box(x - 0.004, x + 0.004, 0.22, 1.20, 0.420, 0.428, slot="plastic", bev=0, seg=1))


def control_panel(p):
    # the control bay at the right of the front: dark plate, screen, lamps, knob and emergency stop
    p.add("body", c.box(0.24, 0.58, 0.72, 1.18, 0.415, 0.445, slot="plastic", bev=0.005))
    p.add("body", c.box(0.28, 0.44, 0.98, 1.12, 0.445, 0.452, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(0.30, 0.42, 1.00, 1.08, 0.450, 0.454, slot="metal", bev=0, seg=1))
    for i, x in enumerate((0.30, 0.38, 0.46)):
        p.add("body", kit.cyl(0.016, 0.445, 0.458, (x, 0.90), "z", 12,
                              slot="fabric" if i == 1 else "enamel", bev=0.001))
    p.add("body", kit.lathe([(0.442, 0.030), (0.452, 0.028), (0.462, 0.020)], (0.34, 0.82, 0), "z", 14,
                            slot="fabric", bev=0))
    # the emergency stop: a mushroom head on a yellow-grey collar (no colour slot for red, so dark on light)
    p.add("body", kit.cyl(0.032, 0.445, 0.452, (0.50, 0.82), "z", 14, slot="enamel", bev=0.001))
    p.add("body", kit.lathe([(0.452, 0.012), (0.460, 0.028), (0.466, 0.030), (0.470, 0.0)], (0.50, 0.82, 0), "z",
                            14, slot="plastic", bev=0))
    # the radiator grille in the right end face, with vertical bars over its dark well
    p.add("body", c.box(HW - 0.012, HW, 0.30, 1.15, -0.30, 0.30, slot="plastic", bev=0.002, seg=1))
    for i in range(6):
        z = -0.24 + i * 0.096
        p.add("body", c.box(HW - 0.006, HW, 0.34, 1.11, z, z + 0.030, slot="metal", bev=0.001, seg=1))
    # a vent panel low on the left end, and service-door seams on the flat back
    for i in range(4):
        y = 0.45 + i * 0.16
        p.add("body", c.box(-HW, -HW + 0.008, y, y + 0.070, -0.22, 0.22, slot="plastic", bev=0.001, seg=1))
    for x in (-0.35, 0.35):
        p.add("body", c.box(x - 0.004, x + 0.004, 0.20, 1.22, BACK + 0.002, BACK + 0.010, slot="plastic", bev=0, seg=1))


def top_fittings(p):
    # exhaust stack at the front-left of the roof, collared at its foot, under a rain cap on a stem
    x, z = -0.78, 0.20
    p.add("body", kit.cyl(0.075, 1.30, 1.345, (x, z), "y", 16, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.048, 1.32, H - 0.035, (x, z), "y", 16, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.010, H - 0.045, H - 0.015, (x, z), "y", 8, slot="metal", bev=0))
    p.add("body", kit.lathe([(H - 0.020, 0.085), (H - 0.008, 0.045), (H, 0.0)], (x, 0, z), "y", 16,
                            slot="metal", bev=0))
    # the fuel filler cap, and two lifting eyes standing on the roof
    p.add("body", kit.cyl(0.055, 1.325, 1.355, (0.72, 0.18), "y", 16, slot="plastic", bev=0.003))
    p.add("body", kit.cyl(0.020, 1.355, 1.365, (0.72, 0.18), "y", 12, slot="metal", bev=0.001))
    for x in (-0.45, 0.45):
        eye = c.tube([(x - 0.045, 1.33, -0.30), (x - 0.045, 1.362, -0.30), (x + 0.045, 1.362, -0.30),
                      (x + 0.045, 1.33, -0.30)], 0.009, 8, closed=False, slot="metal")
        p.add("body", eye)


def generator():
    p = c.Prop("generator", "generator")
    skid(p)
    enclosure(p)
    front_bays(p)
    control_panel(p)
    top_fittings(p)
    p.anchors["front"] = (0.40, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.41, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"generator": generator}
