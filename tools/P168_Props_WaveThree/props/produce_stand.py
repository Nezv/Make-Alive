"""The greengrocer's stand (S107), lootable: `produce_stand_closed` (eight crates heaped with produce) and
`produce_stand_open` (the same stand, picked bare). 1.40 x 1.00 x 0.90 m.

A boarded wooden case on a dark plinth, its sides cut on a slant, and on it a tray of 4 x 2 compartments that falls
towards the front. Nothing opens: all the produce is `clutter`."""
import math
import random

from mathutils import Matrix

import common as c
from common import kit

W, H, D = 1.40, 1.00, 0.90
HW, BACK, FRONT = W / 2, -D / 2, D / 2
K = 0.32 / D                      # how fast the tray falls towards the front
FLOOR = 0.725                     # the crates' floor at z = 0
RIM = 0.840                       # their rim at z = 0
T, DIV = 0.024, 0.018
XS = [-HW + T, -0.338, 0.0, 0.338, HW - T]


def floor_y(z):
    return FLOOR - K * z


def sheared(piece, base):
    """A piece drawn level (y above the slant) laid on the slant whose height at z = 0 is `base`."""
    return piece.transform(Matrix(((1, 0, 0, 0), (0, 1, -K, base), (0, 0, 1, 0), (0, 0, 0, 1))))


def clipped(y0, y1, z0, z1):
    """The side profile (z, y) of a board y0..y1, z0..z1, cut off by the rim's slant."""
    pts = [(z0, y0), (z1, y0), (z1, y1), (z0, y1)]
    out = []
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        da, db = a[1] - (RIM - K * a[0]), b[1] - (RIM - K * b[0])
        if da <= 0:
            out.append(a)
        if da * db < 0:
            t = da / (da - db)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def case(p):
    p.add("body", c.box(-HW + 0.04, HW - 0.04, 0.0, 0.07, BACK + 0.03, FRONT - 0.04, slot="plastic", bev=0.004))
    p.add("body", c.box(-HW + 0.01, HW - 0.01, 0.065, 0.085, BACK, FRONT - 0.008, bev=0.003))
    # horizontal boards: front and back
    step = 0.098
    for i in range(5):
        y0 = 0.085 + step * i
        y1 = min(y0 + step - 0.004, floor_y(FRONT) + 0.002)
        p.add("body", c.box(-HW + 0.012, HW - 0.012, y0, y1, FRONT - 0.026, FRONT - 0.008, bev=0.004, seg=1))
    for i in range(9):
        y0 = 0.085 + step * i
        y1 = min(y0 + step - 0.004, floor_y(BACK))
        if y1 - y0 > 0.02:
            p.add("body", c.box(-HW + 0.012, HW - 0.012, y0, y1, BACK, BACK + 0.018, bev=0.004, seg=1))
    # the slanted sides, board on board up to the rim
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - T), s * (HW - 0.004)))
        for i in range(10):
            y0 = 0.085 + step * i
            prof = clipped(y0, y0 + step - 0.004, BACK, FRONT - 0.006)
            if len(prof) > 2:
                p.add("body", kit.prism(prof, x0, x1, slot="wood", bev=0.004, seg=1))
        # corner posts
        a0, a1 = sorted((s * (HW - 0.036), s * HW))
        for z0, z1 in ((BACK, BACK + 0.036), (FRONT - 0.036, FRONT)):
            p.add("body", kit.prism(clipped(0.06, 1.2, z0, z1), a0, a1, slot="wood", bev=0.004, seg=1))


def tray(p):
    z0, z1 = BACK + 0.012, FRONT - 0.012
    p.add("body", sheared(c.box(-HW + T, HW - T, -0.018, 0.0, z0, z1, bev=0.001, seg=1), FLOOR))
    top = RIM - FLOOR
    # the front and back rims, the middle wall, the three cross walls
    for a, b, h in ((FRONT - 0.034, FRONT - 0.008, top - 0.012), (BACK, BACK + 0.026, top), (-DIV / 2, DIV / 2, top - 0.012)):
        p.add("body", sheared(c.box(-HW + T, HW - T, -0.02, h, a, b, bev=0.003, seg=1), FLOOR))
    for x in XS[1:-1]:
        p.add("body", sheared(c.box(x - DIV / 2, x + DIV / 2, -0.005, top - 0.012, z0, z1, bev=0.003, seg=1), FLOOR))
    # a metal ticket strip along the front rim
    p.add("body", c.box(-HW + 0.05, HW - 0.05, floor_y(FRONT) + 0.025, floor_y(FRONT) + 0.062, FRONT - 0.009, FRONT - 0.001,
                        slot="metal", bev=0.002, seg=1))
    for i in range(4):
        x = (XS[i] + XS[i + 1]) / 2
        p.add("body", c.box(x - 0.055, x + 0.055, floor_y(FRONT) + 0.012, floor_y(FRONT) + 0.074, FRONT - 0.002, FRONT,
                            slot="paper", bev=0.001, seg=1))


def ball(at, r, ry, slot, n=8):
    return kit.lathe([(-ry, 0.0), (-ry * 0.68, r * 0.74), (0.0, r), (ry * 0.68, r * 0.74), (ry, 0.0)], at, "y", n,
                     slot=slot, bev=0)


# kind, slot, columns, rows
CRATES = (
    ("round", "enamel", 4, 5), ("carrot", "fabric", 5, 3), ("round", "paper", 4, 5), ("banana", "paper", 3, 3),
    ("round", "plastic", 4, 5), ("long", "wood", 3, 4), ("round", "enamel", 3, 4), ("round", "fabric", 4, 5),
)


def produce(p):
    rnd = random.Random(15)
    for n, (kind, slot, cols, rows) in enumerate(CRATES):
        col, row = n % 4, n // 4          # row 0 at the back
        x0, x1 = XS[col] + DIV / 2, XS[col + 1] - DIV / 2
        z0, z1 = (BACK + 0.028, -DIV / 2) if row == 0 else (DIV / 2, FRONT - 0.036)
        # the heap under the top layer
        p.add("clutter", sheared(c.box(x0 + 0.004, x1 - 0.004, 0.0, 0.052, z0 + 0.004, z1 - 0.004, slot=slot, bev=0.012,
                                       seg=1), FLOOR))
        dx, dz = (x1 - x0) / cols, (z1 - z0) / rows
        for i in range(cols):
            for j in range(rows):
                x = x0 + dx * (i + 0.5) + rnd.uniform(-0.006, 0.006)
                z = z0 + dz * (j + 0.5) + rnd.uniform(-0.006, 0.006)
                lump = 0.022 * math.sin(math.pi * (i + 0.5) / cols) * math.sin(math.pi * (j + 0.5) / rows)
                y = floor_y(z) + 0.066 + lump + rnd.uniform(-0.006, 0.008)
                r = min(dx, dz) * 0.53
                if kind == "round":
                    p.add("clutter", ball((x, y, z), r, r * 0.92, slot))
                elif kind == "long":
                    m = ball((x, y, z), r * 0.72, r * 1.12, slot)
                    m.rot("X", math.pi / 2, (x, y, z)).rot("Y", rnd.uniform(-0.6, 0.6), (x, y, z))
                    p.add("clutter", m)
                elif kind == "carrot":
                    m = kit.lathe([(-0.085, 0.0), (-0.07, 0.006), (0.045, 0.022), (0.075, 0.018), (0.082, 0.0)], (x, y, z),
                                  "z", 7, slot=slot, bev=0)
                    m.rot("Y", rnd.uniform(-0.18, 0.18), (x, y, z)).rot("X", math.atan(K), (x, y, z))
                    p.add("clutter", m)
                else:                        # a hand of bananas: three bent fingers
                    for k in (-1, 0, 1):
                        pts = [(x - 0.048, y + 0.016, z + k * 0.032), (x - 0.025, y - 0.002, z + k * 0.033),
                               (x + 0.005, y - 0.006, z + k * 0.034), (x + 0.032, y + 0.002, z + k * 0.030),
                               (x + 0.048, y + 0.020, z + k * 0.012)]
                        p.add("clutter", c.tube(pts, 0.016, 6, closed=False, slot=slot))


def produce_stand(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"produce_stand_{state}", "produce_stand", state, f"produce_stand_{other}", lootable=True)
    case(p)
    tray(p)
    if state == "closed":
        produce(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.70, FRONT)
    p.col = [(-HW, HW, 0.0, floor_y(FRONT) + 0.11, 0.0, FRONT), (-HW, HW, 0.0, H, BACK, 0.0)]
    return p


BUILDERS = {"produce_stand_closed": lambda: produce_stand("closed"), "produce_stand_open": lambda: produce_stand("open")}
