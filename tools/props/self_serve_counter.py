"""The self-serve coffee counter (S107 batch 60), not lootable: `self_serve_counter`. 1.80 x 1.28 x 0.62 m.

Against a shop wall: a plinthed base cabinet in three door bays (frame, panel and bar pull each), a steel worktop with
a raised back upstand and rolled front edge; on it three pump airpots on a drip tray, a hot-water boiler, a napkin
holder, a sugar jar, a rack of lids and a tray of stirrers, with a steel shelf above the upstand on two brackets."""
import math

import common as c
from common import kit

W, H, D = 1.80, 1.28, 0.62
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.90


def airpot(p, x, z, slot_body):
    p.add("body", kit.lathe([(TOP + 0.052, 0.0), (TOP + 0.052, 0.070), (TOP + 0.062, 0.075), (TOP + 0.300, 0.075),
                             (TOP + 0.335, 0.060), (TOP + 0.350, 0.034), (TOP + 0.360, 0.034), (TOP + 0.360, 0.0)],
                            (x, 0.0, z), "y", 18, slot=slot_body, bev=0))
    p.add("body", kit.lathe([(TOP + 0.360, 0.040), (TOP + 0.375, 0.040), (TOP + 0.385, 0.030), (TOP + 0.390, 0.0)], (x, 0.0, z),
                            "y", 14, slot="plastic", bev=0))
    p.add("body", kit.sweep([(z + 0.034, TOP + 0.380), (z + 0.070, TOP + 0.395), (z + 0.085, TOP + 0.380), (z + 0.085, TOP + 0.360)],
                            0.016, 0.014, x=x, round_=True, n=8, slot="plastic", bev=0))
    p.add("body", c.box(x - 0.022, x + 0.022, TOP + 0.375, TOP + 0.388, z - 0.080, z + 0.0, slot="plastic", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.0125, TOP + 0.022, TOP + 0.052, (x, z + 0.045), "y", 10, slot="metal", bev=0.001))


def self_serve_counter():
    p = c.Prop("self_serve_counter", "self_serve_counter")
    p.add("body", c.box(-HW + 0.02, HW - 0.02, 0.0, 0.090, BACK + 0.02, FRONT - 0.04, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-HW, HW, 0.090, TOP - 0.035, BACK, FRONT - 0.06, slot="wood", bev=0.004, seg=1))
    # the doors: three bays, panels proud of the carcass
    for i in range(3):
        x0 = -HW + 0.030 + i * 0.5800
        x1 = x0 + 0.5800 - 0.004
        p.add("body", c.frame_loft(x0, x1, 0.110, TOP - 0.060, [(0.0, FRONT - 0.060), (0.0, FRONT - 0.030), (0.004, FRONT - 0.026),
                                                                  (0.058, FRONT - 0.026), (0.062, FRONT - 0.030),
                                                                  (0.062, FRONT - 0.060)], slot="wood", bev=0.001))
        p.add("body", c.box(x0 + 0.062, x1 - 0.062, 0.172, TOP - 0.122, FRONT - 0.060, FRONT - 0.034, slot="wood", bev=0.002, seg=1))
        p.add("body", c.box(x1 - 0.100, x1 - 0.092, 0.620, 0.800, FRONT - 0.030, FRONT - 0.014, slot="metal", bev=0.001, seg=1))
    # worktop and upstand
    p.add("body", c.box(-HW, HW, TOP - 0.035, TOP, BACK, FRONT, slot="metal", bev=0.006, seg=2))
    p.add("body", c.box(-HW, HW, TOP, TOP + 0.090, BACK, BACK + 0.018, slot="metal", bev=0.003, seg=1))
    # drip tray with a slatted grille
    p.add("body", c.box(-0.74, 0.14, TOP, TOP + 0.018, 0.10, 0.28, slot="plastic", bev=0.003, seg=1))
    for i in range(14):
        x = -0.72 + 0.062 * i
        p.add("body", c.box(x, x + 0.044, TOP + 0.018, TOP + 0.022, 0.115, 0.265, slot="metal", bev=0.0008, seg=1))
    for k, x in enumerate((-0.58, -0.30, -0.02)):
        airpot(p, x, -0.02, "metal" if k != 1 else "enamel")
    # boiler to the right, napkin holder, sugar, lids rack, stirrers
    p.add("body", kit.lathe([(TOP, 0.0), (TOP, 0.090), (TOP + 0.020, 0.095), (TOP + 0.380, 0.095), (TOP + 0.395, 0.080),
                             (TOP + 0.400, 0.0)], (0.50, 0.0, -0.10), "y", 20, slot="metal", bev=0))
    p.add("body", c.box(0.46, 0.54, TOP + 0.130, TOP + 0.155, 0.0, 0.034, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(0.485, 0.515, TOP + 0.100, TOP + 0.110, 0.012, 0.050, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(0.22, 0.40, TOP, TOP + 0.130, 0.16, 0.26, slot="metal", bev=0.004, seg=2))
    for i in range(6):
        p.add("body", c.box(0.24, 0.38, TOP + 0.130 + 0.0, TOP + 0.134, 0.17 + 0.014 * i, 0.178 + 0.014 * i, slot="paper", bev=0, seg=1))
    p.add("body", kit.lathe([(TOP, 0.0), (TOP, 0.048), (TOP + 0.004, 0.052), (TOP + 0.090, 0.052), (TOP + 0.100, 0.044),
                             (TOP + 0.102, 0.0)], (0.72, 0.0, 0.18), "y", 16, slot="enamel", bev=0))
    p.add("body", kit.lathe([(TOP + 0.102, 0.040), (TOP + 0.112, 0.040), (TOP + 0.122, 0.016), (TOP + 0.126, 0.0)], (0.72, 0.0, 0.18),
                            "y", 12, slot="plastic", bev=0))
    p.add("body", c.box(0.80, 0.92, TOP, TOP + 0.100, 0.12, 0.30, slot="plastic", bev=0.004, seg=1))
    for i in range(6):
        p.add("body", kit.cyl(0.0035, TOP + 0.015, TOP + 0.100, (0.82 + 0.018 * i, 0.20), "y", 6, slot="wood", bev=0))
    # steel shelf over the upstand on two brackets, with a stack of cups
    p.add("body", c.box(-0.70, 0.70, 1.160, 1.172, BACK, BACK + 0.200, slot="metal", bev=0.002, seg=1))
    for x in (-0.60, 0.60):
        p.add("body", kit.prism([(BACK, 1.040), (BACK + 0.018, 1.040), (BACK + 0.190, 1.160), (BACK, 1.160)], x - 0.008, x + 0.008,
                                slot="metal", bev=0.001, seg=1))
    for k in range(5):
        x = -0.30 + 0.140 * k
        p.add("body", kit.lathe([(1.172, 0.034), (1.172 + 0.110, 0.044), (1.172 + 0.112, 0.040), (1.172 + 0.004, 0.030),
                                 (1.172, 0.0)], (x, 0.0, BACK + 0.100), "y", 14, slot="enamel" if k % 2 else "paper", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 1.0, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"self_serve_counter": self_serve_counter}
