"""The roll-up promotion banner stand (S107 batch 60), not lootable: `promo_banner`. 0.86 x 2.10 x 0.34 m.

A retractable banner on the shop floor by the door: a steel cassette base on two feet, a tall printed fabric sheet held
by a slim top bar with end caps, a rear leg and pole; the print is blank: a dark header band, a big round badge, three
product panels in different greys and a footer rule."""
import common as c
from common import kit

W, H, D = 0.86, 2.10, 0.34
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def promo_banner():
    p = c.Prop("promo_banner", "promo_banner")
    p.add("body", c.box(-0.430, 0.430, 0.012, 0.100, -0.050, 0.050, slot="metal", bev=0.012, seg=3))
    for s in (-1, 1):
        x = s * 0.400
        p.add("body", c.box(x - 0.030, x + 0.030, 0.0, 0.012, BACK + 0.04, FRONT - 0.06, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-0.400, 0.400, 0.100, 0.108, -0.006, 0.006, slot="plastic", bev=0, seg=1))
    # the banner sheet and its print
    p.add("body", c.box(-0.400, 0.400, 0.108, 2.020, -0.004, 0.004, slot="fabric", bev=0.0008, seg=1))
    zf = 0.004
    p.add("body", c.box(-0.390, 0.390, 1.700, 1.990, zf, zf + 0.001, slot="plastic", bev=0, seg=1))
    p.add("body", kit.lathe([(zf, 0.215), (zf + 0.0012, 0.215)], (0.0, 1.250, 0.0), "z", 28, slot="enamel", bev=0))
    p.add("body", kit.lathe([(zf + 0.0012, 0.160), (zf + 0.0024, 0.160)], (0.0, 1.250, 0.0), "z", 24, slot="plastic", bev=0))
    for i, slot in enumerate(("paper", "enamel", "paper")):
        x = -0.260 + 0.260 * i
        p.add("body", c.box(x - 0.115, x + 0.115, 0.350, 0.900, zf, zf + 0.001, slot=slot, bev=0, seg=1))
        p.add("body", c.box(x - 0.090, x + 0.090, 0.700, 0.860, zf + 0.001, zf + 0.002, slot="plastic", bev=0, seg=1))
    p.add("body", c.box(-0.390, 0.390, 0.140, 0.260, zf, zf + 0.001, slot="plastic", bev=0, seg=1))
    # top bar with end caps
    p.add("body", c.box(-0.420, 0.420, 2.020, 2.062, -0.018, 0.018, slot="metal", bev=0.006, seg=2))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.420, s * 0.428))
        p.add("body", c.box(x0, x1, 2.016, 2.066, -0.022, 0.022, slot="plastic", bev=0.003, seg=1))
    # the rear pole and the leg
    p.add("body", kit.cyl(0.010, 0.100, 2.050, (0.0, -0.030), "y", 10, slot="metal", bev=0))
    p.add("body", kit.sweep([(-0.030, 1.30), (-0.150, 0.60), (-0.165, 0.025)], 0.020, 0.020, x=0.0, round_=True, path_r=0.05, n=8,
                            slot="metal", bev=0))
    p.add("body", c.box(-0.060, 0.060, 0.0, 0.015, -0.168, -0.130, slot="plastic", bev=0.003, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.8)
    p.anchors["interact"] = (0.0, 1.2, 0.05)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"promo_banner": promo_banner}
