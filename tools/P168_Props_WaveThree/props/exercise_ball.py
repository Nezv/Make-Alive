"""The exercise ball (S107 batch 21), not lootable: `exercise_ball`. 0.65 x 0.65 x 0.65 m.

A fitness ball: a squashed contact patch on the floor, a full sphere, a raised seam ring round the middle and a
second one over the pole, the inflation plug with its collar near the top, and a heavy-duty moulded base ring."""
import math

import common as c
from common import kit

W = H = D = 0.65
R = 0.325
RB = 0.3215                     # the skin; the seam cords stand a little proud of it, out to R
HW = W / 2


def sphere_profile(rings=18):
    """(height, radius) from the flat contact patch over the equator to the top."""
    out = [(0.0, 0.085)]
    for i in range(1, rings):
        a = -math.pi / 2 + math.pi * i / rings          # latitude
        # a sphere of R sat on the floor: the bottom 8 mm is flattened by weight
        y = R + RB * math.sin(a)
        r = RB * math.cos(a)
        if y < 0.010:
            continue
        out.append((y, r))
    out.append((R + RB, 0.0))
    return out


def ring_at(y, r, r_cord=0.003, n=40):
    return c.tube([(r * math.cos(2 * math.pi * i / n), y, r * math.sin(2 * math.pi * i / n)) for i in range(n)],
                  r_cord, 5, slot="plastic")


def exercise_ball():
    p = c.Prop("exercise_ball", "exercise_ball")
    p.add("body", kit.lathe(sphere_profile(), (0, 0, 0), "y", 36, slot="plastic", bev=0))
    # seam ring round the middle, a second one over the top
    p.add("body", ring_at(R, RB + 0.0005))
    a = math.radians(54)
    p.add("body", ring_at(R + RB * math.sin(a), RB * math.cos(a) + 0.0005, n=32))
    # the inflation plug, in a collar a little off the pole
    ang = math.radians(15)
    cy = R + RB * math.cos(ang)
    cx = RB * math.sin(ang)
    p.add("body", kit.lathe([(0.0, 0.020), (0.004, 0.0215), (0.009, 0.0165), (0.010, 0.010), (0.012, 0.0)],
                            (cx, cy - 0.002, 0), "y", 16, slot="enamel", bev=0))
    # the base ring: where the ball rests, a darker moulded step
    p.add("body", kit.lathe([(0.0, 0.088), (0.003, 0.100), (0.006, 0.0885)], (0, 0, 0), "y", 24, slot="plastic", bev=0))
    p.anchors["front"] = (0.0, 0.0, HW + 0.45)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, -HW, HW)]
    return p


BUILDERS = {"exercise_ball": exercise_ball}
