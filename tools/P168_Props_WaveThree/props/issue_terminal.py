"""The issue terminal (S107 batch 42), not lootable: `issue_terminal`. 0.72 x 1.42 x 0.55 m.

Free standing by the military issue counter: a heavy pedestal kiosk on a wide plinth, an access door low on
its front with vents below, a sloped console head carrying a keyboard with keys, a badge and signature pad
with its stylus and a receipt slot, and a raised screen housing at the back whose dark screen shows pale
bars (no words) and a status light. A card reader slot is on the head's right cheek. One freestanding
terminal, not a desk console: a single narrow pedestal and one screen."""
import math

import common as c
from common import kit

W, H, D = 0.72, 1.42, 0.55
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SLOPE = 0.32                       # the console surface's tilt (rotation about x)
SZ0, SY0, SZ1, SY1 = 0.230, 0.940, -0.090, 1.045   # the slope: front edge to back edge


def on_slope(t, lift=0.0):
    return SZ0 + (SZ1 - SZ0) * t, SY0 + (SY1 - SY0) * t + lift


def pedestal(p):
    # plinth and tapered pedestal, its front face in bands aligned on the access door
    p.add("body", c.box(-0.330, 0.330, 0.0, 0.070, -0.235, 0.235, slot="plastic", bev=0.005, seg=1))
    p.add("body", c.box(-0.285, 0.285, 0.070, 0.130, -0.200, 0.200, slot="metal", bev=0.004, seg=1))
    for ya, yb in ((0.130, 0.320), (0.320, 0.480), (0.480, 0.660), (0.660, 0.920)):
        p.add("body", c.box(-0.240, 0.240, ya, yb, -0.165, 0.165, slot="metal", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.200, s * 0.240))
        for ya, yb in ((0.130, 0.480), (0.480, 0.920)):
            p.add("body", c.box(x0, x1, ya, yb, -0.165, 0.165, slot="metal", bev=0.002, seg=1))
    # the access door on the front: a panel seam, its handle and the vent slots low down
    for a, b, ya, yb in ((-0.165, -0.150, 0.200, 0.620), (0.150, 0.165, 0.200, 0.620),
                         (-0.165, 0.165, 0.200, 0.215), (-0.165, 0.165, 0.605, 0.620)):
        p.add("body", c.box(a, b, ya, yb, 0.165, 0.172, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(0.105, 0.145, 0.395, 0.435, 0.172, 0.190, slot="plastic", bev=0.002, seg=1))
    for i in range(4):
        y = 0.235 + i * 0.038
        p.add("body", c.box(-0.110, 0.110, y, y + 0.016, 0.165, 0.173, slot="fabric", bev=0.0005, seg=1))
    # the label plate above the door and vents on the back face for the rear view
    p.add("body", c.box(-0.090, 0.090, 0.800, 0.850, 0.165, 0.172, slot="enamel", bev=0.001, seg=1))
    for i in range(5):
        y = 0.300 + i * 0.090
        p.add("body", c.box(-0.150, 0.150, y, y + 0.020, -0.172, -0.165, slot="plastic", bev=0.0005, seg=1))
    p.add("body", c.box(-0.170, 0.170, 0.760, 0.820, -0.172, -0.165, slot="plastic", bev=0.001, seg=1))


def head(p):
    # the console wedge between pedestal and screen housing, cheeks closing its sides
    prof = [(SZ0 + 0.020, SY0 - 0.075), (SZ0, SY0), (SZ1, SY1), (SZ1 - 0.025, SY1 - 0.080)]
    p.add("body", kit.prism(prof, -0.300, 0.300, slot="enamel", bev=0.004, seg=2))
    p.add("body", c.box(-0.300, 0.300, 0.880, SY0 - 0.010, 0.130, 0.250, slot="plastic", bev=0.003, seg=1))
    # the screen housing at the back, standing proud of the pedestal, with its top cap
    p.add("body", c.box(-0.310, 0.310, 1.020, 1.390, -0.240, -0.100, slot="plastic", bev=0.006, seg=2))
    p.add("body", c.box(-0.330, 0.330, 1.390, H, -0.250, -0.090, slot="metal", bev=0.004, seg=1))
    # the card reader plate on the right cheek of the head's front rail, slot and light on its outer face
    p.add("body", c.box(0.298, 0.336, 0.890, 0.928, 0.150, 0.225, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(0.336, 0.341, 0.902, 0.916, 0.168, 0.208, slot="fabric", bev=0.0005, seg=1))
    p.add("body", kit.cyl(0.008, 0.336, 0.343, (0.909, 0.150), "x", 10, slot="enamel", bev=0.001))


def screen(p):
    # the screen in tiles matching the housing face, its picture made of pale bars
    xs = (-0.275, -0.200, -0.075, 0.075, 0.200, 0.275)
    ys = (1.130, 1.170, 1.230, 1.290, 1.350)
    for i in range(5):
        for j in range(4):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], -0.105, -0.092, slot="plastic", bev=0.001,
                                seg=1))
    pic_xs = ((-0.215, 0.150), (-0.215, 0.215), (-0.215, 0.020), (-0.215, 0.180))
    for j in range(3):
        ya, yb = ys[1 + j], ys[2 + j] - 0.018
        xa, xb = pic_xs[j]
        p.add("body", c.box(xa, xb, ya + 0.010, yb, -0.092, -0.088, slot="fabric", bev=0, seg=1))
        p.add("body", c.box(xa, xa + 0.045, ya + 0.010, yb, -0.088, -0.086, slot="enamel", bev=0, seg=1))
    for x in (-0.150, -0.050, 0.050):
        p.add("body", c.box(x, x + 0.060, 1.145, 1.158, -0.092, -0.088, slot="enamel", bev=0.0005, seg=1))
    p.add("body", kit.cyl(0.006, -0.092, -0.086, (0.240, 1.150), "z", 10, slot="enamel", bev=0))


def console(p):
    # the keyboard on the left of the slope: a slab with four rows of keys
    z, y = on_slope(0.30, 0.010)
    kb = c.box(-0.260, 0.020, y - 0.006, y + 0.008, z - 0.070, z + 0.070, slot="plastic", bev=0.003, seg=1)
    p.add("body", kb.rot("X", SLOPE, (-0.120, y, z)))
    for r in range(4):
        zz, yy = on_slope(0.16 + 0.09 * r, 0.024)
        for i in range(8):
            x = -0.238 + i * 0.034
            key = c.box(x - 0.013, x + 0.013, yy - 0.004, yy + 0.003, zz - 0.020, zz + 0.020,
                        slot="paper" if (i + r) % 5 else "plastic", bev=0.0015, seg=1)
            p.add("body", key.rot("X", SLOPE, (x, yy, zz)))
    # the badge and signature pad on the right of the slope, stylus lying across it
    z, y = on_slope(0.32, 0.008)
    pad = c.box(0.080, 0.270, y - 0.004, y + 0.006, z - 0.075, z + 0.075, slot="plastic", bev=0.003, seg=1)
    p.add("body", pad.rot("X", SLOPE, (0.175, y, z)))
    face = c.box(0.100, 0.250, y + 0.006, y + 0.009, z - 0.055, z + 0.055, slot="fabric", bev=0.001, seg=1)
    p.add("body", face.rot("X", SLOPE, (0.175, y, z)))
    stylus = kit.cyl(0.005, -0.060, 0.060, (0.0, 0.0), "x", 8, slot="metal", bev=0.001)
    p.add("body", stylus.move(0.175, y + 0.016, z).rot("Y", 0.5, (0.175, y + 0.016, z)))
    p.add("body", c.box(0.255, 0.275, y - 0.002, y + 0.014, z - 0.060, z - 0.040, slot="plastic", bev=0.001, seg=1))
    # the receipt slot at the slope's front right, with a strip of paper standing out of it
    z, y = on_slope(0.06, 0.010)
    slot = c.box(0.150, 0.270, y - 0.004, y + 0.008, z - 0.022, z + 0.022, slot="fabric", bev=0.001, seg=1)
    p.add("body", slot.rot("X", SLOPE, (0.210, y, z)))
    strip = c.box(0.180, 0.240, y + 0.006, y + 0.105, z - 0.006, z + 0.020, slot="paper", bev=0.0005, seg=1)
    p.add("body", strip.rot("X", 0.30, (0.210, y + 0.008, z + 0.005)))
    # two buttons above the keyboard, by the screen base
    for x in (-0.240, -0.190):
        zz, yy = on_slope(0.82, 0.012)
        btn = kit.cyl(0.014, -0.010, 0.012, (x, 0.0), "z", 12, slot="enamel" if x < -0.20 else "plastic", bev=0.001)
        p.add("body", btn.move(0.0, yy, zz).rot("X", SLOPE, (x, yy, zz)))


def issue_terminal():
    p = c.Prop("issue_terminal", "issue_terminal")
    pedestal(p)
    head(p)
    screen(p)
    console(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"issue_terminal": issue_terminal}
