"""The countertop dish rack (S107 batch 32), not lootable: `dish_rack`. 0.44 x 0.26 x 0.32 m.

Its origin is at its own bottom: the room lifts it onto a draining board. A plastic tray with a raised lip, a wire
rack over it with loop dividers, dinner plates standing upright in the slots and a bowl upside down at the end."""
import math

import common as c
from common import kit

W, H, D = 0.44, 0.26, 0.32
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def tray(p):
    p.add("body", c.box(-0.215, 0.215, 0.004, 0.024, -0.155, 0.155, slot="plastic", bev=0.006))
    for s in (-1, 1):                       # the raised lip round the tray
        xa, xb = sorted((s * 0.205, s * 0.215))
        p.add("body", c.box(xa, xb, 0.024, 0.046, -0.155, 0.155, slot="plastic", bev=0.003, seg=1))
        za, zb = sorted((s * 0.145, s * 0.155))
        p.add("body", c.box(-0.215, 0.215, 0.024, 0.046, za, zb, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-0.060, -0.010, 0.0, 0.006, 0.120, 0.155, slot="plastic", bev=0.001, seg=1))  # drain spout pad
    # side rails of the wire rack, and the bars they stand on
    for s in (-1, 1):                       # rails along z at each side, at tray height
        p.add("body", kit.cyl(0.0045, -0.115, 0.115, (s * 0.125, 0.045), "z", 8, slot="metal", bev=0))
    for z in (-0.100, -0.050, 0.0, 0.050, 0.100):
        p.add("body", kit.cyl(0.004, -0.195, 0.135, (0.040, z), "x", 8, slot="metal", bev=0))


def wire(p):
    # inverted-U dividers across the rack, spaced along it; a plate stands between each pair
    for x in (-0.180, -0.115, -0.050, 0.015, 0.080):
        pts = [(x, 0.040, -0.115), (x, 0.155, -0.115), (x, 0.185, -0.060), (x, 0.185, 0.060), (x, 0.155, 0.115),
               (x, 0.040, 0.115)]
        p.add("body", c.tube(pts, 0.0035, 6, closed=False, slot="metal"))


def plates(p):
    def plate(x, r=0.105, slot="enamel"):
        # a disc seen edge-on along x, with its rim rolled out and the well dished on both faces
        prof = [(-0.007, 0.0), (-0.007, r * 0.62), (-0.004, r * 0.86), (0.0, r), (0.004, r * 0.86),
                (0.007, r * 0.62), (0.007, 0.0)]
        p.add("body", kit.lathe(prof, (x, 0.142, 0.0), "x", 24, slot=slot, bev=0))
        p.add("body", kit.cyl(r * 0.58, x - 0.0085, x + 0.0085, (0.142, 0.0), "x", 20, slot="enamel", bev=0.0006))

    plate(-0.148)
    plate(-0.082, 0.098, "fabric")
    plate(-0.018, 0.105)
    plate(0.048, 0.092, "enamel")
    # a bowl upside down at the open end, and a cup beside it
    p.add("body", kit.lathe([(0.030, 0.068), (0.055, 0.066), (0.095, 0.048), (0.118, 0.022), (0.122, 0.0)],
                            (0.145, 0.0, -0.050), "y", 20, slot="enamel", bev=0.001))
    p.add("body", kit.lathe([(0.030, 0.034), (0.105, 0.042), (0.108, 0.038)], (0.155, 0.0, 0.075), "y", 18,
                            slot="fabric", bev=0.001))
    handle = c.tube([(0.196, 0.085, 0.075), (0.211, 0.075, 0.075), (0.211, 0.052, 0.075), (0.194, 0.048, 0.075)],
                    0.0045, 6, closed=False, slot="fabric")
    p.add("body", handle)


def dish_rack():
    p = c.Prop("dish_rack", "dish_rack")
    tray(p)
    wire(p)
    plates(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.12, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"dish_rack": dish_rack}
