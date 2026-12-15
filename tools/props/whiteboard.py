"""The wall whiteboard (S107 batch 32), not lootable: `whiteboard`. 1.20 x 0.90 x 0.09 m.

It hangs on a wall, flat backed, so the origin is at its own bottom: the depth is the marker tray's. An aluminium
frame round a plain enamel face with a few erased marker strokes, corner caps, and a tray underneath holding two
markers and an eraser."""
import math

import common as c
from common import kit

W, H, D = 1.20, 0.90, 0.09
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def board(p):
    # the face and the board behind it in matching tiles (one tile of the back under each enamel tile,
    # same footprint): single panels there are one pair of big triangles each, and the back panel's
    # triangle paints halfway across the face
    xs = (-0.558, -0.279, 0.0, 0.279, 0.558)
    ys = (0.048, 0.322, 0.596, 0.862)
    for i in range(4):
        for j in range(3):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], BACK, 0.004, slot="metal", bev=0, seg=1))
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], 0.004, 0.013, slot="enamel", bev=0, seg=1))
    # the frame bars standing proud of the face, running back to the board's back face
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.558, s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, 0.021, slot="metal", bev=0.003))
    for ya, yb in ((0.0, 0.048), (0.862, H)):
        p.add("body", c.box(-0.558, 0.558, ya, yb, BACK, 0.021, slot="metal", bev=0.003))
    for sx in (-1, 1):                      # plastic corner caps
        for ya in (0.0, H):
            cx, cy = sx * (HW - 0.021), ya + (0.021 if ya == 0 else -0.021)
            p.add("body", c.box(cx - 0.021, cx + 0.021, cy - 0.021, cy + 0.021, 0.018, 0.024, slot="plastic",
                                bev=0.002, seg=1))
    # erased marker strokes: a blanked diagram, no writing (a ring and ruled lines, all under a millimetre proud)
    pts = [(0.28 + 0.085 * math.cos(2 * math.pi * i / 20), 0.62 + 0.13 * math.sin(2 * math.pi * i / 20), 0.014)
           for i in range(20)]
    p.add("body", c.tube(pts, 0.0035, 5, slot="fabric"))
    for i, (y, x0, x1) in enumerate(((0.40, -0.42, -0.05), (0.33, -0.42, 0.12), (0.26, -0.42, -0.18),
                                     (0.66, -0.06, 0.42), (0.58, -0.02, 0.34))):
        line = c.box(x0, x1, y - 0.004, y + 0.004, 0.013, 0.0155, slot="fabric", bev=0, seg=1)
        p.add("body", line.rot("Z", math.radians(1.5 if i % 2 else -1), ((x0 + x1) / 2, y, 0.0)))


def tray(p):
    # a shelf at the foot of the face, its lip up at the front, on two brackets
    p.add("body", c.box(-0.460, 0.460, 0.048, 0.058, 0.006, FRONT, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.460, 0.460, 0.058, 0.078, FRONT - 0.006, FRONT, slot="metal", bev=0.002, seg=1))
    for xb in (-0.360, 0.360):
        # a triangular bracket (z, y) under the tray, back against the bottom rail
        prof = [(0.012, 0.002), (0.042, 0.048), (0.012, 0.048)]
        p.add("body", kit.prism(prof, xb - 0.006, xb + 0.006, slot="metal", bev=0.001, seg=1))
    # two markers lying on the tray, and the eraser beside them
    for x, z, slot in ((-0.280, 0.020, "plastic"), (-0.120, 0.033, "fabric")):
        p.add("body", kit.cyl(0.0085, x, x + 0.125, (0.0665, z), "x", 12, slot=slot, bev=0.0008))
        p.add("body", kit.cyl(0.0095, x, x + 0.030, (0.0665, z), "x", 12, slot="enamel", bev=0.0008))
    p.add("body", c.box(0.180, 0.300, 0.058, 0.086, 0.008, 0.036, slot="fabric", bev=0.004))
    p.add("body", c.box(0.180, 0.300, 0.058, 0.068, 0.008, 0.036, slot="plastic", bev=0.001, seg=1))


def whiteboard():
    p = c.Prop("whiteboard", "whiteboard")
    board(p)
    tray(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.45, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"whiteboard": whiteboard}
