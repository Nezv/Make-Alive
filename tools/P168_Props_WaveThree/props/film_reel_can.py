"""Film cans and a reel (P373 batch 63), not lootable: `film_reel_can`. 0.46 x 0.18 x 0.46 m.

A booth stack that stands on a shelf, a table or the floor: two ribbed round cans with their lids and paper labels,
and on top a spoked steel reel wound with film, its loose end curling down over the edge. Origin at its bottom."""
import math

import common as c
from common import kit

W, H, D = 0.46, 0.175, 0.46
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def can(p, x, z, y, r=0.205, turn=0.0):
    p.add("body", kit.lathe([(y, r - 0.012), (y + 0.004, r - 0.004), (y + 0.042, r - 0.004), (y + 0.042, r),
                             (y + 0.058, r), (y + 0.062, r - 0.008), (y + 0.062, r - 0.040), (y + 0.059, r - 0.045),
                             (y + 0.059, 0.070), (y + 0.063, 0.062), (y + 0.063, 0.0)], (x, 0, z), "y", 40,
                            slot="metal", bev=0))
    # a label on the lid and one round the side
    lab = c.box(x - 0.075, x + 0.075, y + 0.063, y + 0.064, z + 0.075, z + 0.130, slot="paper", bev=0)
    p.add("body", lab.rot("Y", turn, (x, y, z)))
    side = [(x + (r - 0.003) * math.sin(a), z + (r - 0.003) * math.cos(a))
            for a in [turn - 0.32 + 0.08 * i for i in range(9)]]
    outer = [(x + (r - 0.001) * math.sin(a), z + (r - 0.001) * math.cos(a))
             for a in [turn + 0.32 - 0.08 * i for i in range(9)]]
    p.add("body", kit.plan(side + outer, y + 0.010, y + 0.038, slot="paper", bev=0))


def reel(p, y):
    R = 0.190
    for y0 in (y, y + 0.040):
        p.add("body", kit.lathe([(y0, R - 0.022), (y0, R), (y0 + 0.005, R), (y0 + 0.005, R - 0.022)], (0, 0, 0), "y",
                                32, closed=True, slot="metal", bev=0))
        for k in range(5):
            spoke = c.box(0.030, R - 0.016, y0 + 0.0005, y0 + 0.0045, -0.015, 0.015, slot="metal", bev=0)
            p.add("body", spoke.rot("Y", 2 * math.pi * k / 5 + 0.2))
        p.add("body", kit.lathe([(y0, 0.014), (y0, 0.048), (y0 + 0.005, 0.048), (y0 + 0.005, 0.014)], (0, 0, 0), "y",
                                20, closed=True, slot="metal", bev=0))
    p.add("body", kit.lathe([(y + 0.007, 0.040), (y + 0.007, 0.148), (y + 0.038, 0.148), (y + 0.038, 0.040)],
                            (0, 0, 0), "y", 32, closed=True, slot="plastic", bev=0))
    # the loose end: off the wound film, over the flange, down to the can and along the table's can lid
    path = [(0.148, y + 0.022, 0.0), (0.165, y + 0.036, 0.060), (0.190, y + 0.020, 0.095),
            (0.180, y + 0.001, 0.110), (0.110, y + 0.001, 0.180)]
    rings = [[(x, yy - 0.0008, z), (x, yy + 0.0008, z), (x * 0.90, yy + 0.0008, z * 0.90),
              (x * 0.90, yy - 0.0008, z * 0.90)] for x, yy, z in path]
    p.add("body", c.loft(rings, "plastic"))


def film_reel_can():
    p = c.Prop("film_reel_can", "film_reel_can")
    can(p, -0.012, 0.010, 0.0, 0.212, 0.35)
    can(p, 0.010, -0.008, 0.064, 0.212, -0.25)
    reel(p, 0.128)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.4)
    p.anchors["interact"] = (0.0, 0.17, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"film_reel_can": film_reel_can}
