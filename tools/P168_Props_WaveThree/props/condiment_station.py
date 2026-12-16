"""The condiment station (S107 batch 58), not lootable: `condiment_station`. 1.20 x 1.24 x 0.56 m.

Against the wall of the burger bar's dining room: a stainless counter cabinet on a plinth with two doors, a top with a
shallow spill trough, a tall back panel with a rail, and on it three pump bottles (sauces), two napkin holders, a straw
tube, a lid stack and a cutlery caddy with forks and knives standing in its compartments."""
import math

import common as c
from common import kit

W, H, D = 1.20, 1.24, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.92


def cabinet(p):
    p.add("body", c.box(-HW + 0.03, HW - 0.03, 0.0, 0.10, BACK + 0.02, FRONT - 0.05, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, 0.10, TOP, BACK, FRONT - 0.034, slot="metal", bev=0.004))
    for x0, x1 in ((-HW + 0.03, -0.008), (0.008, HW - 0.03)):
        p.add("body", c.box(x0, x1, 0.14, TOP - 0.04, FRONT - 0.034, FRONT - 0.012, slot="metal", bev=0.004))
        hx = x1 - 0.06 if x0 < 0 else x0 + 0.06
        p.add("body", kit.cyl(0.008, 0.52, 0.78, (hx, FRONT - 0.010), "y", 8, slot="metal", bev=0))
        for y in (0.54, 0.76):
            p.add("body", c.box(hx - 0.005, hx + 0.005, y - 0.004, y + 0.004, FRONT - 0.012, FRONT - 0.010, slot="metal",
                                bev=0, seg=1))
    # the top, a spill trough along the front and the tall back panel
    p.add("body", c.box(-HW, HW, TOP, TOP + 0.030, BACK, FRONT, slot="metal", bev=0.004))
    p.add("body", c.box(-HW + 0.10, HW - 0.10, TOP + 0.030, TOP + 0.036, FRONT - 0.13, FRONT - 0.04, slot="plastic",
                        bev=0.001, seg=1))
    p.add("body", c.box(-HW, HW, TOP + 0.030, H, BACK, BACK + 0.020, slot="metal", bev=0.003))
    p.add("body", c.box(-HW, HW, 1.04, 1.075, BACK + 0.020, BACK + 0.080, slot="metal", bev=0.003, seg=1))   # a ledge
    p.add("body", c.box(-HW + 0.01, HW - 0.01, TOP + 0.030, TOP + 0.075, BACK + 0.020, BACK + 0.034, slot="plastic",
                        bev=0, seg=1))


def bottle(p, x, z, slot):
    y = TOP + 0.030
    p.add("body", kit.lathe([(y, 0.040), (y + 0.16, 0.042), (y + 0.19, 0.030), (y + 0.20, 0.016)], (x, 0.0, z), "y", 12,
                            slot=slot, bev=0))
    p.add("body", kit.cyl(0.011, y + 0.20, y + 0.235, (x, z), "y", 8, slot="metal", bev=0))
    p.add("body", c.box(x - 0.010, x + 0.010, y + 0.225, y + 0.240, z, z + 0.075, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(x - 0.012, x + 0.012, y + 0.200, y + 0.250, z + 0.065, z + 0.080, slot="metal", bev=0.001, seg=1))


def top(p):
    for x, slot in ((-0.44, "enamel"), (-0.34, "plastic"), (-0.24, "paper")):
        bottle(p, x, -0.12, slot)
    y = TOP + 0.030
    # two napkin holders: a stainless box with the napkins coming out of the slot
    for x in (0.0, 0.17):
        p.add("body", c.box(x - 0.065, x + 0.065, y, y + 0.17, -0.20, -0.06, slot="metal", bev=0.004))
        p.add("body", c.box(x - 0.055, x + 0.055, y + 0.15, y + 0.195, -0.17, -0.09, slot="paper", bev=0.003, seg=1))
        p.add("body", c.box(x - 0.058, x + 0.058, y + 0.03, y + 0.050, -0.06, -0.055, slot="paper", bev=0, seg=1))
    # a straw tube with its cap and a stack of lids
    p.add("body", kit.lathe([(y, 0.045), (y + 0.20, 0.045), (y + 0.22, 0.036), (y + 0.24, 0.0)], (0.38, 0.0, -0.12), "y",
                            14, slot="plastic", bev=0))
    for k in range(6):
        p.add("body", kit.cyl(0.048, y + k * 0.012, y + k * 0.012 + 0.010, (0.26, 0.04), "y", 14, slot="plastic", bev=0))
    # the cutlery caddy: a tray of three compartments with forks, knives and spoons standing in them
    p.add("body", c.box(-0.45, -0.07, y, y + 0.10, 0.02, 0.17, slot="metal", bev=0.003))
    for k in range(2):
        x = -0.32 + k * 0.125
        p.add("body", c.box(x - 0.003, x + 0.003, y + 0.10, y + 0.115, 0.02, 0.17, slot="metal", bev=0, seg=1))
    for k in range(9):
        x = -0.43 + 0.04 * k
        z = 0.095 + 0.02 * math.sin(k * 1.9)
        p.add("body", c.box(x - 0.005, x + 0.005, y + 0.10, y + 0.185, z - 0.003, z + 0.003, slot="metal", bev=0, seg=1))
    # a tray stop and a small sign holder on the right, flat
    p.add("body", c.box(0.35, 0.55, y, y + 0.012, 0.0, 0.20, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(0.38, 0.52, y + 0.012, y + 0.12, 0.10, 0.108, slot="paper", bev=0.002, seg=1))


def condiment_station():
    p = c.Prop("condiment_station", "condiment_station")
    cabinet(p)
    top(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.7)
    p.anchors["interact"] = (0.0, 1.0, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"condiment_station": condiment_station}
