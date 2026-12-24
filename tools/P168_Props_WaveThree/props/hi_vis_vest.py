"""A high visibility vest on a hanger (P373, batch 71), not lootable: `hi_vis_vest`. 0.56 x 0.86 x 0.11 m, on a wall.

A wall peg plate, a wire hanger, and the vest: front open down a zip, V neck, arm holes, two reflective bands round the
body and over the shoulders, a chest pocket with a pen, a clear badge pocket. Flat back, origin at its own bottom."""
import math

import bmesh

import common as c
from common import kit

W, H, D = 0.56, 0.86, 0.11
HW, BACK, FRONT = W / 2, -D / 2, D / 2
ZB = BACK + 0.022


def fold(x, y):
    """How far the cloth of the front stands out from its back."""
    drape = max(0.0, 1.0 - y / 0.68)
    return 0.040 + 0.010 * math.sin(x * 34 + y * 3) * drape + 0.006 * math.sin(x * 11 - y * 17)


def cloth(p, pts, z0, slot):
    p.add("body", kit.section(pts, z0, z0 + 0.010, slot=slot, bev=0.003, seg=1))


def panel(p, s, y0, y1, x0, x1, off, slot, n=10, thick=0.004, x_of=None):
    """A strip lying on the vest's front face on side s: x0..x1 from the middle, y0..y1."""
    bm = bmesh.new()
    rows = 2 if y1 - y0 < 0.1 else 10
    front, back = [], []
    for j in range(rows + 1):
        y = y0 + (y1 - y0) * j / rows
        a, b = x_of(y) if x_of else (x0, x1)
        for store, dz in ((front, off), (back, off - thick)):
            store.append([bm.verts.new((s * (a + (b - a) * i / n), y, ZB + fold(s * (a + (b - a) * i / n), y) + dz))
                          for i in range(n + 1)])
    for j in range(rows):
        for i in range(n):
            bm.faces.new((front[j][i], front[j][i + 1], front[j + 1][i + 1], front[j + 1][i]))
            bm.faces.new((back[j][i], back[j + 1][i], back[j + 1][i + 1], back[j][i + 1]))
    edge = [(j, 0) for j in range(rows + 1)] + [(rows, i) for i in range(1, n + 1)] + \
           [(j, n) for j in range(rows - 1, -1, -1)] + [(0, i) for i in range(n - 1, 0, -1)]
    for (j, i), (k, m) in zip(edge, edge[1:] + edge[:1]):
        bm.faces.new((front[j][i], front[k][m], back[k][m], back[j][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    p.add("body", c.piece(bm, slot))


def outline(y):
    """Inner and outer edge of a front half at height y: the zip, the V neck, the arm hole."""
    inner = 0.006 if y < 0.46 else 0.006 + 0.10 * (y - 0.46) / 0.22
    if y < 0.40:
        outer = 0.265 - 0.012 * y
    elif y < 0.47:
        t = (y - 0.40) / 0.07
        outer = 0.260 - 0.075 * math.sin(t * math.pi / 2)
    else:
        outer = 0.185 - 0.010 * (y - 0.47) / 0.21
    return inner, outer


def hi_vis_vest():
    p = c.Prop("hi_vis_vest", "hi_vis_vest")
    # the back of the vest
    back = [(-0.265, 0.0), (0.265, 0.0), (0.260, 0.40), (0.185, 0.47), (0.175, 0.685, 0.02), (0.065, 0.70),
            (0.0, 0.665), (-0.065, 0.70), (-0.175, 0.685, 0.02), (-0.185, 0.47), (-0.260, 0.40)]
    cloth(p, back, ZB, "paper")
    for s in (-1, 1):
        panel(p, s, 0.0, 0.675, 0, 0, 0.0, "paper", n=10, thick=0.008, x_of=outline)
        panel(p, s, 0.11, 0.165, 0, 0, 0.004, "metal", x_of=outline)
        panel(p, s, 0.215, 0.270, 0, 0, 0.004, "metal", x_of=outline)
        panel(p, s, 0.270, 0.672, 0.085, 0.130, 0.004, "metal", n=2,
              x_of=lambda y: (max(0.078, outline(y)[0] + 0.012), max(0.128, outline(y)[0] + 0.062)))
        panel(p, s, 0.0, 0.466, 0.006, 0.017, 0.006, "plastic", n=1)      # the zip tape
        # binding round the arm hole
        pts = [(s * outline(y)[1], y, ZB + fold(s * outline(y)[1], y)) for y in [0.39 + 0.0285 * i for i in range(11)]]
        p.add("body", c.tube(pts, 0.0065, 6, closed=False, slot="fabric"))
    panel(p, 1, 0.040, 0.100, 0.055, 0.185, 0.009, "fabric", n=6, thick=0.012)
    panel(p, -1, 0.310, 0.400, 0.145, 0.230, 0.008, "enamel", n=5, thick=0.010)
    pen = ZB + fold(0.19, 0.11) + 0.014
    p.add("body", kit.cyl(0.006, 0.075, 0.160, (0.17, pen), "y", 8, slot="plastic", bev=0.001))
    # zip pull
    p.add("body", c.box(-0.006, 0.006, 0.425, 0.465, ZB + 0.046, ZB + 0.054, slot="metal", bev=0.002, seg=1))
    # the hanger, its hook and the peg
    p.add("body", c.tube([(-0.18, 0.680, ZB + 0.014), (0.0, 0.755, ZB + 0.014), (0.18, 0.680, ZB + 0.014)], 0.008, 8,
                         closed=False, slot="wood"))
    p.add("body", c.tube([(0.0, 0.755, ZB + 0.014), (0.0, 0.795, ZB + 0.014), (0.022, 0.820, ZB + 0.012),
                          (0.012, 0.842, ZB + 0.008), (-0.010, 0.838, ZB + 0.006), (-0.016, 0.818, ZB + 0.004)],
                         0.0032, 6, closed=False, slot="metal"))
    p.add("body", c.box(-0.035, 0.035, 0.785, H, BACK, BACK + 0.012, slot="wood", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.006, BACK + 0.010, BACK + 0.038, (0.0, 0.828), "z", 8, slot="metal", bev=0.001))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.40, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"hi_vis_vest": hi_vis_vest}
