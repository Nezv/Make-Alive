"""The old tube television (S107), not lootable: `tv`. 0.70 x 0.55 x 0.50 m, its origin at its own bottom.

A wooden case on four stub feet, a metal bezel round a bulging rounded tube, a control column with two channel dials,
two small knobs, a push button and a slatted speaker, louvres in the sides, and the dark hump of the tube's neck
behind, ending flat at the back."""
import math

import common as c
from common import kit

W, H, D = 0.70, 0.55, 0.50
HW, BACK, FRONT = W / 2, -D / 2, D / 2

CASE_X, Y0 = 0.348, 0.030
Z0, Z1 = -0.090, 0.224              # the wooden case


def case(p):
    for sx in (-1, 1):
        for z in (-0.060, 0.185):
            p.add("body", kit.lathe([(0.0, 0.016), (0.006, 0.019), (Y0 + 0.004, 0.026)], (sx * 0.285, 0, z), "y", 14,
                                    slot="plastic", bev=0.001))
    p.add("body", kit.section(kit.rrect(2 * CASE_X, H - Y0, 0.034, 0.0, (H + Y0) / 2), Z0, Z1, slot="wood",
                              bev=0.007, seg=2))
    # louvres in both sides
    for s in (-1, 1):
        x0, x1 = sorted((s * (CASE_X - 0.002), s * HW))
        for i in range(7):
            y = 0.300 + 0.024 * i
            p.add("body", c.box(x0, x1, y, y + 0.010, -0.055, 0.100, slot="plastic", bev=0.001, seg=1))


def hump(p):
    def ring(hx, y0, y1, z, r):
        return [(q.x, q.y, z) for q in kit.fillet(kit.rrect(2 * hx, y1 - y0, r, 0.0, (y0 + y1) / 2))]

    rings = [ring(0.300, 0.065, 0.515, Z0 + 0.004, 0.05), ring(0.292, 0.072, 0.508, -0.112, 0.05),
             ring(0.215, 0.105, 0.455, -0.180, 0.05), ring(0.135, 0.150, 0.385, -0.228, 0.05)]
    p.add("body", c.loft(rings, "plastic"))
    p.add("body", kit.section(kit.rrect(0.200, 0.160, 0.02, 0.0, 0.265), BACK, -0.224, slot="plastic", bev=0.004,
                              seg=1))
    for i in range(5):
        y = 0.215 + 0.025 * i
        p.add("body", c.box(-0.070, 0.070, y, y + 0.010, BACK, BACK + 0.003, slot="metal", bev=0.001, seg=1))


def screen(p):
    x0, x1, y0, y1 = -0.318, 0.150, 0.095, 0.497
    p.add("body", c.frame_loft(x0, x1, y0, y1, [(0.0, Z1 - 0.002), (0.0, 0.238), (0.007, 0.247), (0.018, 0.247),
                                                (0.027, 0.232), (0.027, Z1 - 0.002)], slot="metal"))
    p.add("body", c.box(x0 + 0.020, x1 - 0.020, y0 + 0.020, y1 - 0.020, Z1 - 0.002, 0.2265, slot="wood", bev=0))
    cx, cy, w, h = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0 - 0.056, y1 - y0 - 0.056
    face = kit.fillet(kit.rrect(w, h, 0.070, 0.0, 0.0), quarter=8)
    rings = [[(cx + q.x * k, cy + q.y * k, z) for q in face]
             for k, z in ((1.0, 0.226), (0.975, 0.232), (0.90, 0.2365), (0.72, 0.2405), (0.48, 0.2432), (0.22, 0.2445))]
    p.add("screen", c.loft(rings, "plastic"))


def knob(p, x, y, r, turn, ribs=True):
    p.add("body", kit.lathe([(0.230, r * 1.22), (0.233, r * 1.22), (0.234, r)], (x, y, 0), "z", 24, slot="metal",
                            bev=0.0006))
    p.add("body", kit.lathe([(0.232, r * 0.92), (0.244, r * 0.82), (0.247, r * 0.55)], (x, y, 0), "z",
                            18 if ribs else 12, slot="plastic", bev=0.001))
    bar = c.box(x - 0.005, x + 0.005, y - r * 0.72, y + r * 0.72, 0.244, FRONT, slot="plastic", bev=0.0015, seg=1)
    p.add("body", bar.rot("Z", turn, (x, y, 0)))


def controls(p):
    cx = 0.245
    p.add("body", kit.section(kit.rrect(0.160, 0.440, 0.012, cx, 0.296), Z1 - 0.002, 0.231, slot="metal", bev=0.002,
                              seg=1))
    knob(p, cx, 0.452, 0.040, 0.5)
    knob(p, cx, 0.352, 0.040, -1.1)
    knob(p, cx - 0.034, 0.275, 0.018, 0.2, ribs=False)
    knob(p, cx + 0.034, 0.275, 0.018, -0.7, ribs=False)
    p.add("body", c.box(cx - 0.060, cx + 0.060, 0.095, 0.240, 0.230, 0.2325, slot="plastic", bev=0.001, seg=1))
    for i in range(7):
        y = 0.103 + 0.020 * i
        p.add("body", c.box(cx - 0.056, cx + 0.056, y, y + 0.009, 0.231, 0.239, slot="wood", bev=0.002, seg=1))
    # the power button and the maker's plate (blank) under the tube
    p.add("body", kit.cyl(0.011, 0.222, 0.240, (cx, 0.063), "z", 14, slot="enamel", bev=0.002))
    p.add("body", c.box(-0.135, -0.035, 0.058, 0.078, Z1 - 0.002, 0.227, slot="metal", bev=0.001, seg=1))


def tv():
    p = c.Prop("tv", "tv")
    case(p)
    hump(p)
    screen(p)
    controls(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.245, 0.40, FRONT)
    p.col = [(-HW, HW, 0.0, H, Z0, FRONT), (-0.22, 0.22, 0.10, 0.46, BACK, Z0)]
    return p


BUILDERS = {"tv": tv}
