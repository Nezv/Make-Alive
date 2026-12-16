"""The podium (S107 batch 43), not lootable: `podium`. 0.68 x 1.53 x 0.55 m (with the microphone).

Free standing in the military briefing room and on the school stage, speaker behind it facing +z: a wide
plinth, a tapered column narrower at the top with a recessed panel on its front, cheek brackets under a
sloped reading top with a lip along its lower edge and a sheet of paper on it, and a gooseneck microphone
curving up from the top's back edge. The sloped top and mic set it apart from desks and lectern-less stands."""
import math

import common as c
from common import kit

W, H, D = 0.68, 1.53, 0.55
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SLOPE = math.radians(24)
TOP_Y = 1.170                      # the reading top's centre height


def column(p):
    # the plinth: two stepped slabs, wider than the column
    p.add("body", c.box(-0.310, 0.310, 0.0, 0.045, -0.245, 0.245, slot="wood", bev=0.004, seg=1))
    p.add("body", c.box(-0.285, 0.285, 0.045, 0.085, -0.225, 0.225, slot="wood", bev=0.003, seg=1))
    # the tapered column: front vertical low, then sloping back to the narrower top
    prof = [(-0.220, 0.085), (0.205, 0.085), (0.205, 0.560), (0.125, 1.045), (-0.170, 1.045)]
    p.add("body", kit.prism(prof, -0.255, 0.255, slot="wood", bev=0.003, seg=1))
    # the recessed front panel: frame strips on the lower vertical face and a blank plate
    p.add("body", c.box(-0.165, 0.165, 0.170, 0.495, 0.203, 0.212, slot="wood", bev=0.001, seg=1))
    for a, b, ya, yb in ((-0.165, -0.145, 0.170, 0.495), (0.145, 0.165, 0.170, 0.495),
                         (-0.165, 0.165, 0.170, 0.190), (-0.165, 0.165, 0.475, 0.495)):
        p.add("body", c.box(a, b, ya, yb, 0.212, 0.219, slot="plastic", bev=0.0008, seg=1))
    p.add("body", c.box(-0.070, 0.070, 0.270, 0.340, 0.212, 0.217, slot="enamel", bev=0.001, seg=1))
    # vertical groove strips up the sloped upper front, following its lean
    lean = math.atan2(0.205 - 0.125, 1.045 - 0.560)
    for gx in (-0.180, -0.060, 0.060, 0.180):
        strip = c.box(gx - 0.012, gx + 0.012, 0.600, 0.980, 0.160, 0.168, slot="plastic", bev=0.0008, seg=1)
        p.add("body", strip.rot("X", lean, (gx, 0.600, 0.160)))


def reading_top(p):
    # cheek brackets either side under the top, their top edges following the slope's underside
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.235, sx * 0.260))
        prof = [(-0.170, 0.900), (0.160, 0.900), (0.195, 1.058), (-0.235, 1.248)]
        p.add("body", kit.prism(prof, x0, x1, slot="wood", bev=0.002, seg=1))
    # the sloped slab, in three boards across its width, turned about its centre
    cz, cy = -0.020, TOP_Y
    for i in range(3):
        x = -0.330 + i * (0.660 / 3)
        slab = c.box(x, x + 0.660 / 3, cy - 0.016, cy + 0.016, cz - 0.240, cz + 0.240, slot="wood", bev=0.002, seg=1)
        p.add("body", slab.rot("X", SLOPE, (0.0, cy, cz)))
    # a lighter writing field on the slope, and the lip along its lower (front) edge
    field = c.box(-0.290, 0.290, cy + 0.014, cy + 0.020, cz - 0.195, cz + 0.175, slot="enamel", bev=0.001, seg=1)
    p.add("body", field.rot("X", SLOPE, (0.0, cy, cz)))
    lip = c.box(-0.330, 0.330, cy + 0.010, cy + 0.048, cz + 0.228, cz + 0.246, slot="wood", bev=0.002, seg=1)
    p.add("body", lip.rot("X", SLOPE, (0.0, cy, cz)))
    # the sheet of paper left on the slope, a pencil across its foot
    sheet = c.box(-0.150, 0.150, cy + 0.020, cy + 0.023, cz - 0.120, cz + 0.150, slot="paper", bev=0.0005, seg=1)
    p.add("body", sheet.rot("X", SLOPE, (0.0, cy, cz)))
    for i in range(5):
        z = cz - 0.080 + i * 0.045
        line = c.box(-0.110, 0.080 - 0.012 * i, cy + 0.023, cy + 0.025, z, z + 0.008, slot="fabric", bev=0, seg=1)
        p.add("body", line.rot("X", SLOPE, (0.0, cy, cz)))
    pencil = kit.cyl(0.005, -0.070, 0.070, (cy + 0.028, cz + 0.185), "x", 6, slot="wood", bev=0)
    p.add("body", pencil.rot("X", SLOPE, (0.0, cy, cz)))


def microphone(p):
    # the gooseneck rising from the top's back edge, curving forward over the sheet
    pts = [(0.0, 1.205, -0.205), (0.0, 1.330, -0.200), (0.0, 1.430, -0.150), (0.0, 1.490, -0.060),
           (0.0, 1.510, 0.020)]
    p.add("body", c.tube(pts, 0.008, 8, closed=False, slot="plastic"))
    p.add("body", kit.cyl(0.030, 1.170, 1.215, (0.0, -0.205), "y", 14, slot="metal", bev=0.001))
    mic = kit.lathe([(1.470, 0.0), (1.480, 0.016), (1.505, 0.021), (1.520, 0.012), (1.520, 0.0)], (0.0, 0, 0.035),
                    "y", 14, slot="plastic", bev=0)
    p.add("body", mic.rot("X", -0.9, (0.0, 1.495, 0.030)))


def podium():
    p = c.Prop("podium", "podium")
    column(p)
    reading_top(p)
    microphone(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 1.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"podium": podium}
