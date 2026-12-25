"""The theatre drape (P373 batch 63), not lootable: `wall_curtain`. 1.40 x 3.00 x 0.24 m.

One heavy velvet curtain against a wall, floor to rail: deep folds, gathered by a tasselled tie-back to one side at
waist height, a pleated pelmet with a fringe over a steel rail. Origin on the floor, back flat at the wall."""
import math

import bmesh

import common as c
from common import kit

W, H, D = 1.40, 3.00, 0.24
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TIE = 1.00                      # the tie-back's height


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def span(y):
    """The cloth's left and right edge at a height: full above, drawn to the left at the tie."""
    if y >= TIE:
        k = smooth((y - TIE) / 1.45)
    else:
        k = 0.55 * smooth((TIE - y) / 0.95)
    return -0.660, -0.150 + (0.810) * k, k


def cloth(p):
    n, folds = 96, 9
    rings = []
    ys = [0.0, 0.10, 0.30, 0.55, 0.78, 0.92, TIE, 1.09, 1.25, 1.50, 1.80, 2.15, 2.50, 2.75, 2.85]
    for y in ys:
        x0, x1, k = span(y)
        front, rear = [], []
        for i in range(n + 1):
            t = i / n
            x = x0 + (x1 - x0) * t
            phase = 2 * math.pi * folds * t
            amp = 0.032 + 0.012 * math.sin(3.7 * t * math.pi + 1.0)
            z = -0.015 + amp * math.sin(phase + 0.35 * math.sin(2.3 * y + 5 * t))
            if abs(y - TIE) < 0.01:
                z = -0.015 + 0.6 * amp * math.sin(phase)
            front.append((x, y, z + 0.012))
            rear.append((x, y, z - 0.004))
        rings.append(front + rear[::-1])
    p.add("body", c.loft(rings, "fabric"))


def pelmet(p):
    p.add("body", c.box(-HW, HW, 2.90, 3.00, BACK, 0.085, slot="wood", bev=0.012, seg=2))
    n, folds = 72, 12
    rings = []
    for y, lift in ((2.66, 1.0), (2.72, 0.5), (2.82, 0.0), (2.90, 0.0)):
        front = []
        for i in range(n + 1):
            t = i / n
            x = -HW + 0.01 + (W - 0.02) * t
            yy = y + lift * 0.045 * (1 - abs(math.sin(math.pi * 4 * t)))
            front.append((x, yy, 0.070 + 0.022 * abs(math.sin(math.pi * folds * t))))
        rings.append(front + [(x, yy, 0.060) for x, yy, _ in front[::-1]])
    p.add("body", c.loft(rings, "fabric"))
    hem = [(q[0], q[1] - 0.004, q[2] - 0.004) for q in rings[0][:n + 1]]
    p.add("body", c.tube(hem, 0.010, 6, closed=False, slot="paper"))
    for q in hem[1::3]:
        p.add("body", kit.lathe([(q[1] - 0.060, 0.006), (q[1] - 0.006, 0.004)], (q[0], 0, q[2]), "y", 6,
                                slot="paper", bev=0))


def tie(p):
    x0, x1, _ = span(TIE)
    mid, half = (x0 + x1) / 2, (x1 - x0) / 2
    loop = [(mid + (half + 0.012) * math.cos(a), TIE + 0.030 * math.cos(a), -0.011 + 0.055 * math.sin(a))
            for a in (2 * math.pi * i / 28 for i in range(28))]
    p.add("body", c.tube(loop, 0.014, 6, slot="paper"))
    # the tassel at the free end and the hook in the wall
    x, y = x1 + 0.010, TIE + 0.020
    p.add("body", kit.lathe([(y - 0.070, 0.016), (y - 0.040, 0.028), (y - 0.015, 0.012), (y, 0.016)],
                            (x, 0, 0.040), "y", 10, slot="paper", bev=0))
    p.add("body", kit.lathe([(y - 0.210, 0.038), (y - 0.070, 0.016)], (x, 0, 0.040), "y", 12, slot="paper", bev=0))
    p.add("body", kit.cyl(0.015, BACK, -0.040, (x0 - 0.010, TIE - 0.020), "z", 10, slot="metal", bev=0.002))


def wall_curtain():
    p = c.Prop("wall_curtain", "wall_curtain")
    cloth(p)
    pelmet(p)
    tie(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 1.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


def wall_curtain_right():
    """The same curtain drawn the other way, for the screen's other side: every piece mirrored across x."""
    p = wall_curtain()
    p.id = "wall_curtain_right"
    for pieces in p.parts.values():
        for q in pieces:
            for part in (q, *q.cutters):
                bmesh.ops.scale(part.bm, vec=(-1.0, 1.0, 1.0), verts=part.bm.verts)
                bmesh.ops.reverse_faces(part.bm, faces=part.bm.faces)
    return p


BUILDERS = {"wall_curtain": wall_curtain, "wall_curtain_right": wall_curtain_right}
