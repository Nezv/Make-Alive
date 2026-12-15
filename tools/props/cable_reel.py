"""The cable reel on its stand (S107 batch 41), not lootable: `cable_reel`. 0.92 x 0.82 x 0.72 m.

A field cable drum for the radio room: two wooden flanges bolted to a wound drum of dark cable, carried on an
A-frame stand with bearing caps on the axle, cross stretchers between the legs and a crank handle on the right
flange. Free standing."""
import math

import common as c
from common import kit

W, H, D = 0.92, 0.82, 0.72
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CY = 0.440          # the axle's height
FR = 0.340          # the flanges' radius


def flange(p, x0, x1):
    prof = [(x0, 0.0), (x0, FR - 0.040), (x0 + (x1 - x0) * 0.3, FR), (x1 - (x1 - x0) * 0.3, FR), (x1, FR - 0.040),
            (x1, 0.0)]
    p.add("body", kit.lathe(prof, (0.0, CY, 0.0), "x", 28, slot="wood", bev=0))
    face = x1 if x1 > 0 else x0
    out = 1 if x1 > 0 else -1
    for k in range(6):
        a = math.radians(60 * k + 30)
        y, z = CY + 0.260 * math.cos(a), 0.260 * math.sin(a)
        p.add("body", kit.cyl(0.012, face, face + out * 0.014, (y, z), "x", 10, slot="metal", bev=0))


def drum(p):
    p.add("body", kit.cyl(0.170, -0.200, 0.200, (CY, 0.0), "x", 24, slot="wood", bev=0.001))
    prof = [(-0.190, 0.170), (-0.190, 0.285)]
    t = -0.190
    while t < 0.165:
        t += 0.025
        prof.append((round(t, 4), 0.293))
        t += 0.012
        prof.append((round(min(t, 0.190), 4), 0.278))
    prof.append((0.190, 0.285))
    prof.append((0.190, 0.170))
    p.add("body", kit.lathe(prof, (0.0, CY, 0.0), "x", 28, slot="plastic", bev=0))


def stand(p):
    for sx in (-1, 1):
        x = sx * 0.290
        for z in (0.300, -0.300):
            p.add("body", c.tube([(x, CY, 0.0), (x, 0.035, z)], 0.022, 10, closed=False, slot="metal"))
            p.add("body", c.box(x - 0.035, x + 0.035, 0.0, 0.014, z - 0.045, z + 0.045, slot="plastic",
                                bev=0.003, seg=1))
        p.add("body", c.tube([(x, 0.028, -0.330), (x, 0.028, 0.330)], 0.018, 10, closed=False, slot="metal"))
        xa, xb = sorted((sx * 0.270, sx * 0.318))
        p.add("body", kit.cyl(0.045, xa, xb, (CY, 0.0), "x", 16, slot="plastic", bev=0.002))
    for z in (0.205, -0.205):           # the cross stretchers between the front and back legs
        p.add("body", kit.cyl(0.009, -0.290, 0.290, (0.160, z), "x", 8, slot="metal", bev=0))
    # the crank on the right-hand flange face: an arm out from the axle and a grip parallel to it
    p.add("body", c.tube([(0.320, CY, 0.0), (0.365, CY + 0.140, -0.100)], 0.016, 10, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.019, 0.360, 0.445, (CY + 0.140, -0.100), "x", 12, slot="plastic", bev=0.002))


def cable_reel():
    p = c.Prop("cable_reel", "cable_reel")
    flange(p, -0.245, -0.205)
    flange(p, 0.205, 0.245)
    drum(p)
    p.add("body", kit.cyl(0.032, -0.315, 0.315, (CY, 0.0), "x", 14, slot="metal", bev=0.001))
    stand(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (HW, CY, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cable_reel": cable_reel}
