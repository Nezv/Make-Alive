"""The wooden high chair (S107 batch 56), not lootable: `high_chair`. 0.56 x 0.96 x 0.60 m.

A restaurant baby's chair: tall rear legs carrying a three-slat back, a padded seat at 0.50 m, a footboard, arm bars
holding a lift-off tray with a rim, and the crotch post that stops a child slipping under it."""
import common as c
from common import kit

W, H, D = 0.56, 0.96, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RZ, FZ = -0.265, 0.265          # rear and front legs
LX = 0.235


def legs(p):
    for s in (-1, 1):
        x = s * LX
        p.add("body", c.box(x - 0.016, x + 0.016, 0.0, H, RZ - 0.016, RZ + 0.016, slot="wood", bev=0.003))
        p.add("body", c.box(x - 0.016, x + 0.016, 0.0, 0.66, FZ - 0.016, FZ + 0.016, slot="wood", bev=0.003))
        # side stretcher low down, and the arm bar holding the tray
        p.add("body", c.box(x - 0.012, x + 0.012, 0.20, 0.236, RZ, FZ, slot="wood", bev=0.002, seg=1))
        p.add("body", c.box(x - 0.020, x + 0.020, 0.640, 0.668, RZ, FZ + 0.03, slot="wood", bev=0.004))
        p.add("body", c.box(x - 0.012, x + 0.012, 0.47, 0.50, RZ, FZ, slot="wood", bev=0.002, seg=1))
    # front and rear stretchers
    p.add("body", c.box(-LX, LX, 0.20, 0.236, FZ - 0.012, FZ + 0.012, slot="wood", bev=0.002, seg=1))
    p.add("body", c.box(-LX, LX, 0.20, 0.236, RZ - 0.012, RZ + 0.012, slot="wood", bev=0.002, seg=1))


def seat(p):
    p.add("body", c.box(-0.22, 0.22, 0.495, 0.520, RZ + 0.010, FZ + 0.012, slot="wood", bev=0.004))
    p.add("body", c.box(-0.205, 0.205, 0.520, 0.552, RZ + 0.04, FZ - 0.01, slot="fabric", bev=0.012))
    # footboard
    p.add("body", c.box(-0.22, 0.22, 0.250, 0.272, FZ - 0.05, FZ + 0.03, slot="wood", bev=0.004))
    # crotch post, a rounded knob on it
    p.add("body", kit.cyl(0.012, 0.552, 0.615, (0.0, 0.205), "y", 12, slot="plastic", bev=0))
    p.add("body", kit.lathe([(0.615, 0.0), (0.617, 0.016), (0.640, 0.020), (0.660, 0.012), (0.668, 0.0)],
                             (0.0, 0.0, 0.205), "y", 12, slot="plastic", bev=0))
    # the back: slats between the rear legs and a top rail
    for y0, y1 in ((0.58, 0.64), (0.69, 0.75), (0.80, 0.86)):
        p.add("body", c.box(-LX + 0.016, LX - 0.016, y0, y1, RZ - 0.008, RZ + 0.008, slot="wood", bev=0.002, seg=1))
    p.add("body", c.box(-LX, LX, 0.90, 0.96, RZ - 0.020, RZ + 0.020, slot="wood", bev=0.006))


def tray(p):
    y0, y1 = 0.672, 0.690
    p.add("tray", c.box(-0.255, 0.255, y0, y1, 0.04, 0.300, slot="plastic", bev=0.004))
    for x0, x1, z0, z1 in ((-0.255, -0.240, 0.04, 0.30), (0.240, 0.255, 0.04, 0.30), (-0.255, 0.255, 0.285, 0.300)):
        p.add("tray", c.box(x0, x1, y1, y1 + 0.022, z0, z1, slot="plastic", bev=0.003, seg=1))
    # a dished centre and a cup ring
    p.add("tray", c.box(-0.19, 0.19, y1, y1 + 0.003, 0.08, 0.26, slot="enamel", bev=0.001, seg=1))
    p.add("tray", kit.lathe([(y1, 0.038), (y1 + 0.004, 0.038), (y1 + 0.004, 0.030)], (0.17, 0.0, 0.16), "y", 14,
                            slot="plastic", bev=0))
    p.add("tray", c.box(-0.215, 0.215, 0.652, y0, 0.07, 0.27, slot="plastic", bev=0.003, seg=1))


def high_chair():
    p = c.Prop("high_chair", "high_chair")
    legs(p)
    seat(p)
    tray(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.55, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"high_chair": high_chair}
