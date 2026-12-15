"""The school phone (S107 batch 48), not lootable: `school_phone`. 0.26 x 0.34 x 0.10 m.

A wall telephone in the school corridor / classroom, flat backed on its mounting plate, so the origin is at its
own bottom and the room lifts it: a shallow enamel body with a tiled front, a display and keypad on the right,
a speaker grille, and the handset hanging vertically in its cradle on the left side with its coiled cord looping
down to the body. The wall body and side handset set it apart from the desk `telephone` and `office_phone`."""
import math

import common as c
from common import kit

W, H, D = 0.26, 0.34, 0.10
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.028                     # front face of the body tiles, inside the footprint
HX = -0.085                      # handset centre x


def body(p):
    # mounting plate flat at the back, wider than the body
    p.add("body", c.box(-HW, HW, 0.0, H, BACK, BACK + 0.014, slot="metal", bev=0.002, seg=1))
    for sx in (-1, 1):
        for y in (0.030, H - 0.030):
            p.add("body", kit.cyl(0.008, BACK + 0.012, BACK + 0.018, (sx * (HW - 0.022), y), "z", 10,
                                  slot="plastic", bev=0))
    # shallow body in front tiles: two columns, three rows, seams between them
    xs = (-0.108, 0.005, 0.108)
    ys = (0.025, 0.130, 0.235, 0.320)
    for i in range(2):
        for j in range(3):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1] - 0.002, BACK + 0.014, FACE, slot="enamel",
                                bev=0.002, seg=1))
    # a blank label plate across the top of the right column, and a small indicator lamp
    p.add("body", c.box(0.010, 0.098, 0.282, 0.308, FACE, FACE + 0.003, slot="paper", bev=0.001, seg=1))
    p.add("body", kit.cyl(0.007, FACE, FACE + 0.005, (0.085, 0.262), "z", 12, slot="plastic", bev=0.001))


def face_details(p):
    # display on the upper right, speaker grille slots below it, keypad grid on the lower right
    p.add("body", c.box(0.018, 0.098, 0.212, 0.252, FACE, FACE + 0.004, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(0.024, 0.092, 0.218, 0.246, FACE + 0.004, FACE + 0.006, slot="plastic", bev=0.001,
                        seg=1))
    for k in range(3):
        y = 0.160 + k * 0.018
        p.add("body", c.box(0.022, 0.094, y, y + 0.008, FACE, FACE + 0.003, slot="plastic", bev=0.001, seg=1))
    for r in range(3):
        for cc in range(3):
            x = 0.028 + cc * 0.026
            y = 0.045 + r * 0.040
            p.add("body", c.box(x - 0.009, x + 0.009, y - 0.013, y + 0.013, FACE, FACE + 0.004, slot="enamel",
                                bev=0.002, seg=1))
    # (the left column is covered by the handset, so no slider there)


def handset(p):
    # the handset hangs on the body's front face: its grip and ends stand proud of the face (FACE 0.028) to
    # the footprint's front plane (0.050), held by cradle cheeks at its sides and ledges under/over its ends
    gz = 0.038
    for y0, y1 in ((0.150, 0.172), (0.218, 0.240)):
        for s in (-1, 1):
            x0, x1 = sorted((HX + s * 0.012, HX + s * 0.032))
            p.add("body", c.box(x0, x1, y0, y1, FACE, FRONT, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(HX - 0.030, HX + 0.030, 0.036, 0.048, FACE, FRONT - 0.002, slot="plastic", bev=0.002,
                        seg=1))
    p.add("body", c.box(HX - 0.030, HX + 0.030, 0.312, 0.320, FACE, FRONT - 0.002, slot="plastic", bev=0.002,
                        seg=1))
    # grip and its two heavier ends, vertical, in front of the left column
    p.add("body", kit.cyl(0.011, 0.095, 0.255, (HX, gz), "y", 12, slot="plastic", bev=0.001))
    for y in (0.075, 0.275):
        p.add("body", c.soft_box((0.054, 0.068, 0.040), 0.013, slot="plastic").move(HX, y, 0.027))
    for y in (0.075, 0.275):
        p.add("body", kit.cyl(0.019, 0.047, FRONT, (HX, y), "z", 16, slot="fabric", bev=0))
    # coiled cord: a helix from the handset's bottom end down and into the body's lower face
    pts = []
    turns = 7
    for i in range(turns * 6 + 1):
        t = i / (turns * 6)
        a = 2 * math.pi * turns * t
        cx = HX + 0.028 * math.sin(t * math.pi * 0.7)
        pts.append((cx + 0.014 * math.cos(a), 0.062 - 0.055 * t, 0.030 + 0.014 * math.sin(a)))
    pts.append((HX + 0.030, 0.035, 0.012))
    pts.append((HX + 0.030, 0.035, BACK + 0.035))
    p.add("body", c.tube(pts, 0.0032, 6, closed=False, slot="plastic"))


def school_phone():
    p = c.Prop("school_phone", "school_phone")
    body(p)
    face_details(p)
    handset(p)
    p.anchors["front"] = (0.0, 0.17, FRONT + 0.35)
    p.anchors["interact"] = (HX, 0.17, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"school_phone": school_phone}
