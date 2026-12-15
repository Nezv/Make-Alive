"""The teacher's desk (S107 batch 49), not lootable: `teacher_desk`. 1.30 x 0.84 x 0.65 m (0.76 to the top).

At the front of the classroom facing the class: a wide boarded top with a plastic front edge, a drawer
pedestal at the left with three drawer fronts, a shallow centre drawer, an open knee hole at the right
with its modesty panel set back, and a recessed plinth. Books, papers and a mug sit on top. Bigger and
panelled solid timber, not the tubular-frame `student_desk` or the twin-pedestal `desk`."""
import math

import common as c
from common import kit

W, H, D = 1.30, 0.84, 0.65
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP0, TOP = 0.728, 0.760          # underside and face of the top
FACE = 0.275                       # the carcass front face
DRAWERS = ((0.105, 0.315), (0.335, 0.545), (0.565, 0.715))   # front faces, low to high


def carcass(p):
    # the plinth in tiles, set back from the face all round
    for i in range(3):
        x = -0.600 + i * 1.200 / 3
        p.add("body", c.box(x, x + 1.200 / 3 - 0.003, 0.0, 0.080, -0.270, 0.245, slot="plastic", bev=0.003,
                            seg=1))
    # left pedestal: sides, a boarded back and a top board between the drawers
    p.add("body", c.box(-0.620, -0.600, 0.080, 0.728, BACK + 0.020, FACE, slot="wood", bev=0.003, seg=1))
    p.add("body", c.box(-0.200, -0.180, 0.080, 0.728, BACK + 0.020, FACE, slot="wood", bev=0.003, seg=1))
    for i in range(3):
        x = -0.600 + i * 0.400 / 3
        p.add("body", c.box(x, x + 0.400 / 3 - 0.003, 0.080, 0.728, BACK + 0.020, BACK + 0.032, slot="wood",
                            bev=0.002, seg=1))
    for y in (0.085, 0.325, 0.555, 0.715):
        p.add("body", c.box(-0.600, -0.180, y, y + 0.020, -0.240, FACE, slot="wood", bev=0.0015, seg=1))
    # the pedestal's face frame around the drawer fronts
    for x0, x1 in ((-0.620, -0.600), (-0.200, -0.180)):
        p.add("body", c.box(x0, x1, 0.080, 0.728, FACE, FACE + 0.012, slot="wood", bev=0.002, seg=1))
    for y0, y1 in ((0.080, 0.105), (0.315, 0.335), (0.545, 0.565), (0.715, 0.728)):
        p.add("body", c.box(-0.600, -0.180, y0, y1, FACE, FACE + 0.012, slot="wood", bev=0.002, seg=1))
    # right side panel, the knee hole behind it and its modesty panel at the back
    p.add("body", c.box(0.580, 0.620, 0.080, 0.728, BACK + 0.020, FACE, slot="wood", bev=0.003, seg=1))
    p.add("body", c.box(0.580, 0.620, 0.080, 0.728, BACK + 0.020, FACE + 0.012, slot="wood", bev=0.002,
                        seg=1))
    for i in range(3):
        x = -0.140 + i * 0.700 / 3
        p.add("body", c.box(x, x + 0.700 / 3 - 0.003, 0.160, 0.700, BACK + 0.035, BACK + 0.055, slot="wood",
                            bev=0.002, seg=1))
    # the rail over the knee hole and the centre drawer's frame
    p.add("body", c.box(-0.180, 0.580, 0.565, 0.728, BACK + 0.020, FACE, slot="wood", bev=0.003, seg=1))
    p.add("body", c.box(-0.140, 0.540, 0.580, 0.712, FACE, FACE + 0.012, slot="wood", bev=0.002, seg=1))
    # stiles at the knee hole's edges
    for x0, x1 in ((-0.200, -0.180), (0.560, 0.580)):
        p.add("body", c.box(x0, x1, 0.080, 0.565, FACE, FACE + 0.012, slot="wood", bev=0.002, seg=1))


def drawer_fronts(p):
    fz = FACE + 0.012
    for y0, y1 in DRAWERS:
        for i in range(2):
            x = -0.595 + i * 0.405 / 2
            p.add("body", c.box(x, x + 0.405 / 2 - 0.003, y0 + 0.003, y1 - 0.003, fz, fz + 0.018,
                                slot="wood", bev=0.003, seg=1))
        hy = (y0 + y1) / 2
        for x in (-0.510, -0.290):
            p.add("body", kit.cyl(0.008, fz + 0.016, fz + 0.030, (x, hy), "z", 10, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.009, -0.535, -0.265, (hy, fz + 0.030), "x", 10, slot="metal", bev=0.001))
    # the shallow centre drawer front with its two pulls
    for i in range(3):
        x = -0.135 + i * 0.670 / 3
        p.add("body", c.box(x, x + 0.670 / 3 - 0.003, 0.585, 0.707, fz, fz + 0.016, slot="wood", bev=0.003,
                            seg=1))
    for x in (-0.120, 0.120):
        p.add("body", kit.cyl(0.008, fz + 0.014, fz + 0.028, (x, 0.646), "z", 10, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.009, x - 0.070, x + 0.070, (0.646, fz + 0.028), "x", 10, slot="metal",
                              bev=0.001))


def top_and_clutter(p):
    for i in range(3):
        x = -HW + i * W / 3
        for z0, z1 in ((BACK, 0.0), (0.003, FRONT)):
            p.add("body", c.box(x, x + W / 3 - 0.003, TOP0, TOP, z0, z1, slot="wood", bev=0.003, seg=1))
    for i in range(4):             # the plastic front edge in tiles
        x = -HW + i * W / 4
        p.add("body", c.box(x, x + W / 4 - 0.003, TOP0 + 0.003, TOP, FRONT - 0.012, FRONT, slot="plastic",
                            bev=0.002, seg=1))
    # a stack of books and an open register at the left, a mug and papers at the right
    y = TOP
    for w, d, t, turn, slot in ((0.240, 0.320, 0.028, 0.10, "fabric"), (0.210, 0.290, 0.022, -0.06,
                                                                      "plastic")):
        cx, cz = -0.380, -0.050
        bits = [c.box(cx - w / 2, cx + w / 2, y, y + t - 0.004, cz - d / 2, cz + d / 2, slot=slot,
                      bev=0.0008, seg=1),
                c.box(cx - w / 2, cx + w / 2, y + t - 0.004, y + t, cz - d / 2, cz + d / 2, slot=slot,
                      bev=0.0008, seg=1),
                c.box(cx - w / 2 + 0.006, cx + w / 2 - 0.006, y + 0.004, y + t - 0.004, cz - d / 2 + 0.006,
                      cz + d / 2 - 0.006, slot="paper", bev=0.0008, seg=1)]
        for q in bits:
            p.add("body", q.rot("Y", turn, (cx, TOP, cz)))
        y += t
    for i in range(3):
        sheet = c.box(0.150, 0.430, TOP + 0.001 + i * 0.002, TOP + 0.0028 + i * 0.002, -0.170, 0.130,
                      slot="paper", bev=0.0006, seg=1)
        p.add("body", sheet.rot("Y", 0.06 * (i - 1), (0.290, TOP, -0.020)))
    p.add("body", kit.lathe([(TOP, 0.0), (TOP, 0.036), (TOP + 0.005, 0.040), (TOP + 0.068, 0.041),
                             (TOP + 0.070, 0.037), (TOP + 0.014, 0.034), (TOP + 0.012, 0.0)],
                            (0.500, 0, 0.140), "y", 18, slot="enamel", bev=0))


def teacher_desk():
    p = c.Prop("teacher_desk", "teacher_desk")
    carcass(p)
    drawer_fronts(p)
    top_and_clutter(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.60, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"teacher_desk": teacher_desk}
