"""The mobile radiation shield (S107 batch 38), not lootable: `radiation_shield`. 0.92 x 1.78 x 0.56 m.

Free standing in the imaging room: a lead-glass window in a metal frame over a
solid lead lower panel, on two sled feet with castors and a push handle at the
back. The trefoil on the lower panel is three plain blades round a centre disc
(no lettering)."""
import math

import common as c
from common import kit

W, H, D = 0.92, 1.78, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def feet(p):
    for s in (-1, 1):
        x = s * 0.405
        # sled foot running front to back, a castor wheel under each end
        p.add("body", c.box(x - 0.035, x + 0.035, 0.095, 0.160, -0.265, 0.265, slot="metal", bev=0.005, seg=2))
        p.add("body", c.box(x - 0.040, x + 0.040, 0.150, 0.185, -0.240, 0.240, slot="plastic", bev=0.003, seg=1))
        for z, swing in ((-0.190, 0.3), (0.190, -0.25)):
            r = 0.072
            wz = z - 0.018
            parts = [kit.cyl(r, x - 0.020, x + 0.020, (r, wz), "x", 18, slot="plastic", bev=0.002),
                     kit.cyl(0.010, x - 0.030, x + 0.030, (r, wz), "x", 10, slot="metal", bev=0),
                     c.box(x - 0.014, x + 0.014, 0.095, 0.150, wz - 0.030, wz - 0.024, slot="metal", bev=0.001, seg=1),
                     c.box(x - 0.014, x + 0.014, 0.095, 0.150, wz + 0.024, wz + 0.030, slot="metal", bev=0.001, seg=1)]
            for q in parts:
                q.rot("Y", swing * s, (x, 0.0, z))
                p.add("body", q)
            p.add("body", kit.cyl(0.016, 0.145, 0.175, (x, z), "y", 12, slot="metal", bev=0.001))
        # uprights rising from the feet to the top rail
        p.add("body", c.box(x - 0.026, x + 0.026, 0.185, H - 0.045, -0.026, 0.026, slot="metal", bev=0.004, seg=2))


def panels(p):
    # the solid lower panel, in three tiles, with its mid rail
    xs = (-0.405, -0.140, 0.140, 0.405)
    for i in range(3):
        p.add("body", c.box(xs[i], xs[i + 1], 0.280, 0.800, -0.022, 0.022, slot="enamel", bev=0.001, seg=1))
    p.add("body", c.box(-0.405, 0.405, 0.800, 0.865, -0.030, 0.030, slot="metal", bev=0.004, seg=2))
    p.add("body", c.box(-0.405, 0.405, 0.235, 0.280, -0.028, 0.028, slot="metal", bev=0.003, seg=1))
    # the lead-glass window: a dark sheet in four tiles inside a frame
    zs = (-0.016, 0.016)
    for i in range(3):
        for yy0, yy1 in ((0.865, 1.205), (1.205, 1.545)):
            p.add("body", c.box(xs[i], xs[i + 1], yy0, yy1, zs[0], zs[1], slot="plastic", bev=0.0008, seg=1))
    # window frame bars standing proud of the glass on both faces
    for s in (-1, 1):
        z0, z1 = sorted((s * 0.016, s * 0.026))
        for yy0, yy1 in ((0.865, 0.905), (1.505, 1.545)):
            p.add("body", c.box(-0.405, 0.405, yy0, yy1, z0, z1, slot="metal", bev=0.002, seg=1))
        for xx0, xx1 in ((-0.405, -0.365), (0.365, 0.405)):
            p.add("body", c.box(xx0, xx1, 0.865, 1.545, z0, z1, slot="metal", bev=0.002, seg=1))
    # the top rail with end caps, and the push handle across the back
    p.add("body", c.box(-HW, HW, H - 0.075, H - 0.010, -0.034, 0.034, slot="metal", bev=0.006, seg=2))
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.013, BACK + 0.025, -0.034, (sx * 0.360, 1.620), "z", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.015, -0.360, 0.360, (1.620, BACK + 0.025), "x", 12, slot="plastic", bev=0.001))


def trefoil(p):
    # three blades round a centre disc on the lower panel's front face
    cy, cz = 0.540, 0.022
    p.add("body", kit.cyl(0.020, cz, cz + 0.006, (0.0, cy), "z", 16, slot="plastic", bev=0.0005))
    for a_deg in (90, 210, 330):
        a = math.radians(a_deg)
        cx, cyy = 0.058 * math.cos(a), cy + 0.058 * math.sin(a)
        blade = c.box(cx - 0.017, cx + 0.017, cyy - 0.038, cyy + 0.038, cz, cz + 0.006, slot="plastic",
                      bev=0.001, seg=1)
        p.add("body", blade.rot("Z", a - math.pi / 2, (cx, cyy, cz)))
    # a plain warning plate above the trefoil and one below, no lettering
    p.add("body", c.box(-0.120, 0.120, 0.700, 0.765, 0.022, 0.028, slot="metal", bev=0.001, seg=1))
    for x in (-0.100, 0.100):
        p.add("body", c.box(x - 0.004, x + 0.004, 0.722, 0.743, 0.028, 0.031, slot="plastic", bev=0, seg=1))


def radiation_shield():
    p = c.Prop("radiation_shield", "radiation_shield")
    feet(p)
    panels(p)
    trefoil(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"radiation_shield": radiation_shield}
