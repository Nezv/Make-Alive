"""The classroom chalkboard (S107 batch 46), not lootable: `chalkboard`. 2.40 x 1.20 x 0.09 m.

Wall-hung in the school classroom, flat backed, so the origin is at its own bottom (the depth is the chalk
tray's), like the whiteboard it replaces on the wall. A wide dark writing face in matching tiles over a
backing board (single big panels paint diagonal triangles across each other), a timber frame standing proud
of the face, a chalk tray underneath on brackets holding chalk sticks and a felt eraser, and a few erased
chalk smudges and ruled lines under a millimetre proud. Darker and wider than `whiteboard`, with a wooden
frame, not aluminium."""
import math

import common as c
from common import kit

W, H, D = 2.40, 1.20, 0.09
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE_X, FACE_Y0, FACE_Y1 = 1.140, 0.060, 1.140


def board(p):
    # face tiles and matching backing tiles, same footprints, so no face spans a whole panel triangle
    xs = (-1.140, -0.760, -0.380, 0.0, 0.380, 0.760, 1.140)
    ys = (0.060, 0.360, 0.660, 0.960, 1.140)
    for i in range(6):
        for j in range(4):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], BACK, 0.002, slot="wood", bev=0, seg=1))
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], 0.002, 0.012, slot="plastic", bev=0, seg=1))
    # timber frame bars standing proud of the face, running back to the board's back face
    for s in (-1, 1):
        x0, x1 = sorted((s * FACE_X, s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, 0.024, slot="wood", bev=0.004))
    for ya, yb in ((0.0, FACE_Y0), (FACE_Y1, H)):
        p.add("body", c.box(-FACE_X, FACE_X, ya, yb, BACK, 0.024, slot="wood", bev=0.004))
    # mitred corner blocks where the frame bars meet
    for sx in (-1, 1):
        for ya in (0.0, H):
            cx, cy = sx * (HW - 0.030), ya + (0.030 if ya == 0 else -0.030)
            p.add("body", c.box(cx - 0.030, cx + 0.030, cy - 0.030, cy + 0.030, 0.022, 0.028, slot="wood",
                                bev=0.003, seg=1))
    # erased chalk: soft smudge patches and faint ruled lines, no writing
    for cx, cy, w, h in ((-0.620, 0.880, 0.520, 0.180), (0.420, 0.520, 0.660, 0.220), (-0.180, 0.280, 0.440, 0.140)):
        sm = c.soft_box((w, h, 0.004), 0.002, flat=(8, 3, 1), round_=1, slot="fabric")
        p.add("body", sm.move(cx, cy, 0.013))
    for i, (y, x0, x1) in enumerate(((0.960, -0.980, -0.420), (0.860, -0.980, -0.150), (0.760, -0.980, -0.560),
                                     (0.420, 0.180, 0.820), (0.350, 0.180, 0.640))):
        line = c.box(x0, x1, y - 0.005, y + 0.005, 0.012, 0.0145, slot="enamel", bev=0, seg=1)
        p.add("body", line.rot("Z", math.radians(1.2 if i % 2 else -0.8), ((x0 + x1) / 2, y, 0.0)))


def tray(p):
    # the chalk tray along the foot of the face, its lip up at the front, on two brackets
    p.add("body", c.box(-0.950, 0.950, 0.052, 0.064, 0.004, FRONT, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.950, 0.950, 0.064, 0.088, FRONT - 0.008, FRONT, slot="metal", bev=0.002, seg=1))
    for xb in (-0.720, 0.720):
        prof = [(0.010, 0.004), (0.040, 0.052), (0.010, 0.052)]
        p.add("body", kit.prism(prof, xb - 0.007, xb + 0.007, slot="metal", bev=0.001, seg=1))
    # chalk sticks lying on the tray, and the felt eraser beside them
    for x, z, slot in ((-0.620, 0.022, "enamel"), (-0.420, 0.030, "enamel"), (-0.240, 0.018, "paper")):
        p.add("body", kit.cyl(0.006, x, x + 0.085, (0.0705, z), "x", 10, slot=slot, bev=0.0005))
    p.add("body", c.box(0.430, 0.580, 0.064, 0.096, 0.006, 0.038, slot="fabric", bev=0.004))
    p.add("body", c.box(0.430, 0.580, 0.088, 0.096, 0.006, 0.038, slot="wood", bev=0.002, seg=1))


def chalkboard():
    p = c.Prop("chalkboard", "chalkboard")
    board(p)
    tray(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.60, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"chalkboard": chalkboard}
