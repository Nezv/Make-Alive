"""The climbing frame (S107 batch 46), not lootable: `climbing_frame`. 1.60 x 1.49 x 0.70 m.

Free standing in the school gym: a monkey-bar climbing frame on four splayed legs with foot pads, two top
rails running its length with rungs across between them at the top, horizontal bars across both ends at two
heights, and diagonal braces on the end faces. Round steel tube throughout, in grey slots. The overhead rung
ladder on splayed legs is the read; not wall bars (no wall), not a stepladder (no steps)."""
import math

import common as c
from common import kit

W, H, D = 1.60, 1.49, 0.70
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP_Y = 1.460
LEG_X, LEG_Z = 0.760, 0.300          # leg centres at floor level


def tube(p, a, b, r, slot="metal"):
    """A straight round bar from 3D point a to 3D point b."""
    p.add("body", c.tube([a, b], r, 12, closed=False, slot=slot))


def legs(p):
    # four legs splaying out from the top rails to foot pads on the floor
    for sx in (-1, 1):
        for sz in (-1, 1):
            top = (sx * 0.680, TOP_Y, sz * 0.260)
            foot = (sx * LEG_X, 0.035, sz * LEG_Z)
            tube(p, foot, top, 0.026)
            p.add("body", kit.cyl(0.030, 0.0, 0.022, (foot[0], foot[2]), "y", 14, slot="plastic", bev=0.002))
            p.add("body", kit.cyl(0.034, 0.022, 0.040, (foot[0], foot[2]), "y", 14, slot="metal", bev=0.002))
    # low side stretchers front and back, and end stretchers, tying the legs together
    for sz in (-1, 1):
        tube(p, (-LEG_X + 0.025, 0.210, sz * (LEG_Z - 0.012)), (LEG_X - 0.025, 0.210, sz * (LEG_Z - 0.012)), 0.018)
    for sx in (-1, 1):
        tube(p, (sx * (LEG_X - 0.030), 0.210, -LEG_Z + 0.012), (sx * (LEG_X - 0.030), 0.210, LEG_Z - 0.012), 0.018)


def top_ladder(p):
    # the two top rails along the length, and the overhead rungs across between them
    for sz in (-1, 1):
        p.add("body", kit.cyl(0.024, -0.720, 0.720, (TOP_Y, sz * 0.260), "x", 14, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.019, -0.680, 0.680, (TOP_Y - 0.170, sz * 0.275), "x", 12, slot="metal", bev=0.001))
    for i in range(7):
        x = -0.660 + i * 0.220
        p.add("body", kit.cyl(0.016, -0.260, 0.260, (x, TOP_Y), "z", 12, slot="metal", bev=0.001))


def ends(p):
    # horizontal climbing bars across each end face, between the splayed legs, at two heights
    for sx in (-1, 1):
        for y, r in ((0.620, 0.018), (1.020, 0.018)):
            # leg x at this height, interpolated between foot (0.760) and top (0.680)
            t = (y - 0.035) / (TOP_Y - 0.035)
            xl = LEG_X + (0.680 - LEG_X) * t
            z_at = LEG_Z + (0.260 - LEG_Z) * t
            tube(p, (sx * xl, y, -z_at), (sx * xl, y, z_at), r)
        # diagonal braces on the end face, corner to corner of the lower bay
        tube(p, (sx * 0.719, 0.230, -0.284), (sx * 0.693, 0.600, 0.272), 0.013)
        tube(p, (sx * 0.719, 0.230, 0.284), (sx * 0.693, 0.600, -0.272), 0.013)


def climbing_frame():
    p = c.Prop("climbing_frame", "climbing_frame")
    legs(p)
    top_ladder(p)
    ends(p)
    # end caps: spheres of tube are square in grey slots, so use short fat cylinders over the rail ends
    for sx in (-1, 1):
        for sz in (-1, 1):
            x0, x1 = sorted((sx * 0.712, sx * 0.742))
            p.add("body", kit.cyl(0.027, x0, x1, (TOP_Y, sz * 0.260), "x", 12, slot="plastic", bev=0.002))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"climbing_frame": climbing_frame}
