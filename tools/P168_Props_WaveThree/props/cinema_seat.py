"""The cinema seat (P373 batch 63), not lootable: `cinema_seat`. 0.69 x 1.02 x 0.72 m.

A fixed theatre tip-up chair, seat down: two cast side standards bolted to the floor, padded armrests with a cup
holder at the front, a pivot bar, a thick upholstered seat on its shell and a tall upholstered back with a hard outer
shell, a rounded top and a number plate. It stands in rows, facing the screen."""
import common as c
from common import kit

W, H, D = 0.69, 1.02, 0.72
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SX = 0.290                      # the standards' centres


def standard(p, x, s):
    # the floor plate with its two bolts
    p.add("body", c.box(x - 0.028, x + 0.028, 0.0, 0.012, -0.200, 0.170, slot="metal", bev=0.003, seg=1))
    for z in (-0.170, 0.140):
        p.add("body", kit.cyl(0.011, 0.012, 0.022, (x, z), "y", 8, slot="metal", bev=0.001))
    # the cast upright: a waisted side profile (z, y)
    prof = [(-0.170, 0.012), (0.130, 0.012), (0.080, 0.160, 0.05), (0.085, 0.430), (0.200, 0.575, 0.04),
            (0.200, 0.615), (-0.215, 0.615), (-0.215, 0.560), (-0.120, 0.420, 0.06), (-0.115, 0.150, 0.05)]
    p.add("body", kit.prism(prof, x - 0.020, x + 0.020, slot="metal", bev=0.005, seg=1))
    # a raised panel on its outer face
    inner = [(-0.085, 0.070), (0.050, 0.070), (0.040, 0.460), (0.120, 0.560), (-0.140, 0.560), (-0.075, 0.440)]
    a, b = sorted((x + s * 0.020, x + s * 0.027))
    p.add("body", kit.prism(inner, a, b, r=0.02, slot="plastic", bev=0.002, seg=1))
    # the armrest: a rounded pad with the cup holder ring at its front
    p.add("body", c.box(x - 0.030, x + 0.030, 0.615, 0.655, -0.225, 0.215, slot="wood", bev=0.014, seg=2))
    z = 0.268
    p.add("body", kit.lathe([(0.560, 0.036), (0.560, 0.052), (0.655, 0.052), (0.655, 0.040), (0.575, 0.036)],
                            (x, 0.0, z), "y", 16, closed=True, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.040, 0.560, 0.570, (x, z), "y", 16, slot="plastic", bev=0))


def seat(p):
    def bulge(q):
        u, w = q.x / 0.26, q.z / 0.23
        k = max(0.0, 1 - u * u) * max(0.0, 1 - w * w)
        y = q.y + (0.022 * k if q.y > 0 else 0.0)
        if q.z > 0.12:                  # the front rolls down
            y -= 0.028 * ((q.z - 0.12) / 0.11) ** 2
        return c.Vector((q.x, y + 0.440, q.z + 0.070))
    p.add("body", c.soft_box((0.515, 0.090, 0.450), 0.035, bulge, flat=(8, 1, 7), round_=3))
    # the hard shell under it and the pivot bar
    p.add("body", c.box(-0.240, 0.240, 0.362, 0.398, -0.130, 0.240, slot="plastic", bev=0.018, seg=2))
    p.add("body", kit.cyl(0.020, -0.272, 0.272, (0.385, -0.090), "x", 12, slot="metal", bev=0.002))
    for s in (-1, 1):
        xa, xb = sorted((s * 0.238, s * 0.258))
        p.add("body", c.box(xa, xb, 0.360, 0.420, -0.140, 0.010, slot="metal", bev=0.008, seg=1))


def back(p):
    lean = -0.16
    pivot = (0.0, 0.50, -0.205)
    # the shell, a tall panel with a rounded top (x, y)
    outline = [(-0.255, 0.440), (0.255, 0.440), (0.262, 0.920, 0.02), (0.200, 1.015, 0.08), (0.0, 1.030, 0.3),
               (-0.200, 1.015, 0.08), (-0.262, 0.920, 0.02)]
    p.add("body", kit.section(outline, -0.268, -0.222, r=0.015, slot="plastic", bev=0.012, seg=2).rot_x(lean, pivot))

    def pad(q):
        u, v = q.x / 0.24, q.y / 0.25
        k = max(0.0, 1 - u * u) * max(0.0, 1 - v * v)
        top = 0.022 * max(0.0, 1 - u * u) if q.y > 0.17 else 0.0
        return c.Vector((q.x, q.y + top + 0.735, q.z - 0.195 + (0.030 * k if q.z > 0 else 0.0)))
    soft = c.soft_box((0.475, 0.500, 0.070), 0.030, pad, flat=(8, 8, 1), round_=3)
    p.add("body", soft.rot_x(lean, pivot))
    # the stitched channel seams
    for x in (-0.085, 0.085):
        pts = [(x, 0.735 + v, -0.195 + 0.0352 + 0.030 * (1 - (x / 0.24) ** 2) * (1 - (v / 0.25) ** 2))
               for v in (-0.210, -0.150, -0.080, 0.0, 0.080, 0.150, 0.210)]
        p.add("body", c.tube(pts, 0.0035, 5, closed=False, slot="plastic").rot_x(lean, pivot))
    # the number plate on the top of the shell's front
    plate = c.box(-0.035, 0.035, 0.998, 1.020, -0.224, -0.214, slot="metal", bev=0.003, seg=1)
    p.add("body", plate.rot_x(lean, pivot))
    for s in (-1, 1):                       # the back's brackets to the standards
        xa, xb = sorted((s * 0.245, s * 0.285))
        p.add("body", c.box(xa, xb, 0.530, 0.595, -0.265, -0.180, slot="metal", bev=0.008, seg=1))


def cinema_seat():
    p = c.Prop("cinema_seat", "cinema_seat")
    for s in (-1, 1):
        standard(p, s * SX, s)
    seat(p)
    back(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.48, 0.10)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cinema_seat": cinema_seat}
