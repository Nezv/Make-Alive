"""The imaging control console (S107 batch 34), not lootable: `control_console`. 1.80 x 1.45 x 0.80 m.

Free standing in the imaging control room: two pedestals with a knee recess between them, a sloped control surface
carrying a keyboard, a trackball and rows of push-buttons with the big mushroom stop at its right end, a rear
housing with a speaker grille, and two monitors on the housing facing the operator (the front, +z)."""
import math

import common as c
from common import kit

W, H, D = 1.80, 1.45, 0.80
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SLOPE = 0.37                        # the control surface's tilt (rotation about x)
# points on the sloped surface: from its front edge (z 0.34, y 0.78) to its back edge (z -0.20, y 0.99)
SZ0, SY0, SZ1, SY1 = 0.34, 0.78, -0.20, 0.99


def on_slope(t, lift=0.0):
    return SZ0 + (SZ1 - SZ0) * t, SY0 + (SY1 - SY0) * t + lift


def carcass(p):
    # plinths, then the two pedestals and the back panel across the knee recess
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.520, s * 0.850))
        p.add("body", c.box(x0, x1, 0.0, 0.085, -0.360, 0.360, slot="plastic", bev=0.005))
        p.add("body", c.box(x0, x1, 0.085, 0.760, -0.340, 0.300, slot="metal", bev=0.006))
        # pedestal door seams and a handle on the operator's side
        p.add("body", c.frame_loft(x0 + 0.045, x1 - 0.045, 0.160, 0.690,
                                   [(0.0, 0.298), (0.004, 0.302), (0.010, 0.302), (0.012, 0.298)], slot="plastic"))
        hx = s * 0.580
        p.add("body", c.box(hx - 0.055, hx + 0.055, 0.640, 0.658, 0.300, 0.322, slot="plastic", bev=0.004))
    p.add("body", c.box(-0.520, 0.520, 0.085, 0.760, -0.340, -0.230, slot="metal", bev=0.004))
    p.add("body", c.box(-0.520, 0.520, 0.085, 0.135, -0.230, 0.300, slot="plastic", bev=0.003, seg=1))
    # the rear housing that carries the monitors, and its top cap
    p.add("body", c.box(-0.850, 0.850, 0.760, 1.020, -0.400, -0.200, slot="metal", bev=0.006))
    p.add("body", c.box(-HW, HW, 1.020, 1.045, BACK, -0.180, slot="plastic", bev=0.005))
    # the speaker grille: drilled holes in two patches of the housing's front face
    for cx in (-0.620, 0.620):
        for i in range(4):
            for j in range(3):
                p.add("body", c.disc((cx - 0.045 + 0.030 * i, 0.830 + 0.055 * j, -0.199), "+z", 0.008, 10,
                                     slot="plastic"))


def surface(p):
    # the sloped control slab between the pedestals, with a front rail under its front edge
    prof = [(SZ0 + 0.030, SY0 - 0.045), (SZ0, SY0), (SZ1, SY1), (SZ1 - 0.035, SY1 - 0.045)]
    p.add("body", kit.prism(prof, -0.520, 0.520, slot="enamel", bev=0.004, seg=2))
    p.add("body", c.box(-0.520, 0.520, 0.700, 0.780, 0.310, 0.355, slot="plastic", bev=0.005))
    # cheek plates closing the gap between slope and pedestals
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.520, s * 0.545))
        p.add("body", kit.prism(prof, x0, x1, slot="metal", bev=0.002, seg=1))


def controls(p):
    # the keyboard on the lower left of the slope: a slab with three rows of pale keys
    z, y = on_slope(0.18, 0.012)
    kb = c.box(-0.430, -0.090, y - 0.004, y + 0.010, z - 0.075, z + 0.075, slot="plastic", bev=0.004)
    p.add("body", kb.rot("X", SLOPE, (-0.260, y, z)))
    for r in range(3):
        zz, yy = on_slope(0.12 + 0.07 * r, 0.026)
        for i in range(9):
            x = -0.402 + 0.037 * i
            key = c.box(x - 0.014, x + 0.014, yy - 0.003, yy + 0.004, zz - 0.021, zz + 0.021,
                        slot="paper" if (i + r) % 5 else "plastic", bev=0.0015, seg=1)
            p.add("body", key.rot("X", SLOPE, (x, yy, zz)))
    # the trackball in its ring, centre of the slope
    z, y = on_slope(0.30, 0.014)
    ring = kit.lathe([(0.0, 0.052), (0.006, 0.050), (0.010, 0.040)], (0.020, y, z), "y", 20, slot="plastic", bev=0)
    p.add("body", ring.rot("X", SLOPE, (0.020, y, z)))
    ball = kit.lathe([(0.0, 0.0), (0.004, 0.030), (0.014, 0.040), (0.020, 0.030)], (0.020, y + 0.004, z), "y", 20,
                     slot="fabric", bev=0)
    p.add("body", ball.rot("X", SLOPE, (0.020, y + 0.004, z)))
    # two rows of push-buttons across the upper slope, with the mushroom stop at the right end
    for t in (0.62, 0.80):
        z, y = on_slope(t, 0.010)
        for i in range(7):
            x = -0.420 + 0.145 * i
            if t == 0.62 and i == 6:
                continue
            btn = kit.cyl(0.017, -0.012, 0.014, (x, 0.0), "z", 12, slot="plastic" if i % 3 else "enamel", bev=0.001)
            btn.move(0.0, y, z)
            p.add("body", btn.rot("X", SLOPE, (x, y, z)))
    z, y = on_slope(0.62, 0.012)
    x = -0.420 + 0.145 * 6
    base = kit.cyl(0.030, z - 0.006, z + 0.012, (x, y), "z", 16, slot="enamel", bev=0.002)
    p.add("body", base.rot("X", SLOPE, (x, y, z)))
    cap = kit.lathe([(-0.006, 0.044), (0.012, 0.046), (0.020, 0.034)], (x, y, z), "z", 18, slot="fabric", bev=0)
    p.add("body", cap.rot("X", SLOPE, (x, y, z)))
    # a small data screen sunk in the slope's upper left, its picture pale
    z, y = on_slope(0.78, 0.006)
    scr = c.box(-0.460, -0.280, y - 0.020, y - 0.012, z - 0.050, z + 0.050, slot="plastic", bev=0.002, seg=1)
    p.add("body", scr.rot("X", SLOPE, (-0.370, y, z)))
    pic = c.box(-0.440, -0.300, y - 0.013, y - 0.010, z - 0.038, z + 0.038, slot="enamel", bev=0)
    p.add("body", pic.rot("X", SLOPE, (-0.370, y, z)))


def monitors(p):
    for cx, slot in ((-0.430, "fabric"), (0.430, "plastic")):
        p.add("body", kit.cyl(0.032, 1.040, 1.120, (cx, -0.240), "y", 14, slot="plastic", bev=0.002))
        p.add("body", c.box(cx - 0.075, cx + 0.075, 1.100, 1.180, -0.265, -0.215, slot="plastic", bev=0.004))
        panel = c.box(cx - 0.410, cx + 0.410, 1.155, H, -0.275, -0.235, slot="plastic", bev=0.007, seg=2)
        p.add("body", panel)
        p.add("body", c.box(cx - 0.375, cx + 0.375, 1.190, 1.415, -0.236, -0.233, slot=slot, bev=0.001, seg=1))
        p.add("body", c.box(cx - 0.300, cx + 0.060, 1.300, 1.360, -0.2335, -0.232, slot="enamel", bev=0))
        p.add("body", kit.cyl(0.006, -0.235, -0.231, (cx + 0.360, 1.172), "z", 10, slot="enamel", bev=0))


def control_console():
    p = c.Prop("control_console", "control_console")
    carcass(p)
    surface(p)
    controls(p)
    monitors(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.85, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"control_console": control_console}
