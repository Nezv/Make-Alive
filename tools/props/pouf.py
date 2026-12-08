"""The round pouf (S107), not lootable: `pouf`. 0.60 x 0.40 x 0.60 m.

As the reference: a drum on four short wooden feet, a lower band, a deeply drawn-in seam, a domed top cushion with
piping, stitched panel seams and a button in the middle."""
import math

import common as c
from common import kit

W, H, D = 0.60, 0.40, 0.60
HW = W / 2
SIDES = 40


def ring(r, y, r_cord, part_slot="fabric"):
    return c.tube([(r * math.cos(2 * math.pi * i / SIDES), y, r * math.sin(2 * math.pi * i / SIDES))
                   for i in range(SIDES)], r_cord, 5, slot=part_slot)


def pouf():
    p = c.Prop("pouf", "pouf")
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        x, z = 0.215 * math.cos(a), 0.215 * math.sin(a)
        p.add("legs", kit.lathe([(0.0, 0.0200), (0.012, 0.0215), (0.014, 0.0200)], (x, 0, z), "y", 12,
                                slot="metal", bev=0.0008))
        p.add("legs", kit.lathe([(0.014, 0.0210), (0.062, 0.0310), (0.075, 0.0320)], (x, 0, z), "y", 12,
                                slot="wood", bev=0.001))
    # the lower band
    p.add("body", kit.lathe([(0.070, 0.255), (0.073, 0.280), (0.085, 0.293), (0.110, 0.296), (0.150, 0.294),
                             (0.166, 0.284), (0.176, 0.270)], (0, 0, 0), "y", SIDES, slot="fabric", bev=0))
    p.add("body", ring(0.290, 0.088, 0.0065))
    p.add("body", ring(0.289, 0.160, 0.0065))
    # the top cushion: full at the sides, domed, dimpled in the middle
    dome = [(0.176, 0.270), (0.188, 0.286), (0.210, 0.2945), (0.250, 0.2940), (0.300, 0.289), (0.335, 0.276),
            (0.360, 0.250), (0.378, 0.205), (0.389, 0.140), (0.392, 0.080), (0.386, 0.030), (0.378, 0.0)]
    p.add("pad", kit.lathe(dome, (0, 0, 0), "y", SIDES, slot="fabric", bev=0))
    p.add("pad", ring(0.2885, 0.3005, 0.0065))

    def surface(r):
        for (y0, r0), (y1, r1) in zip(dome[4:], dome[5:]):
            if r1 <= r <= r0:
                return y0 + (y1 - y0) * (r0 - r) / (r0 - r1)
        return dome[-1][0]

    for i in range(6):
        a = math.pi / 6 + i * math.pi / 3
        pts = [(r * math.cos(a), surface(r) + 0.001, r * math.sin(a))
               for r in (0.026, 0.080, 0.140, 0.205, 0.250, 0.276, 0.289)]
        p.add("pad", c.tube(pts, 0.0048, 5, closed=False))
    p.add("pad", kit.lathe([(0.374, 0.034), (0.388, 0.032), (0.397, 0.020), (H, 0.0)], (0, 0, 0), "y", 16,
                           slot="fabric", bev=0))
    p.anchors["front"] = (0.0, 0.0, HW + 0.45)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, -HW, HW)]
    return p


BUILDERS = {"pouf": pouf}
