"""The shoe shop wall rack (S107 batch 68): `shoe_rack`. 1.20 x 1.60 x 0.38 m.

Two slotted steel uprights with side frames, four tilted wooden shelves with a heel stop, on each a row of shoes
(trainers, dress shoes and ankle boots: soles, shaped uppers, openings, laces), price strips and a header board."""
import math

import common as c
from common import kit

W, H, D = 1.20, 1.60, 0.38
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LEVELS = (0.14, 0.48, 0.82, 1.16)
TILT = 0.24                               # the shelf drops towards the front


def outline(cx, hw, length, z0):
    """A shoe's plan, heel at z0, toe towards +z."""
    pts = [(-0.70, 0.00), (0.70, 0.00), (0.86, 0.14), (0.78, 0.40), (1.00, 0.68), (0.88, 0.89), (0.45, 1.00),
           (-0.30, 1.00), (-0.82, 0.88), (-1.00, 0.66), (-0.80, 0.38), (-0.86, 0.14)]
    return [(cx + u * hw, z0 + v * length) for u, v in pts]


def shoe(cx, z0, kind, upper, mirror):
    """A shoe standing on y 0: list of pieces."""
    L = 0.27
    sole_h = 0.028 if kind == "trainer" else 0.018
    got = [kit.plan(outline(cx, 0.050, L, z0), 0.0, sole_h, slot="enamel" if kind == "trainer" else "plastic",
                    bev=0.004, seg=1)]
    high = 0.150 if kind == "boot" else 0.100
    # the upper as rings from heel to toe: (z along, half width, height)
    prof = [(0.02, 0.030, high * 0.80), (0.08, 0.042, high), (0.30, 0.043, high * 0.92), (0.46, 0.040, 0.075),
            (0.66, 0.047, 0.052), (0.86, 0.043, 0.038), (0.97, 0.022, 0.022)]
    rings = []
    for v, w, h in prof:
        z = z0 + v * L
        rings.append([(cx - w, sole_h, z), (cx + w, sole_h, z), (cx + w * 0.95, sole_h + h * 0.45, z),
                      (cx + w * 0.55, sole_h + h * 0.92, z), (cx, sole_h + h, z), (cx - w * 0.55, sole_h + h * 0.92, z),
                      (cx - w * 0.95, sole_h + h * 0.45, z)])
    got.append(c.loft(rings, upper, 0.0015, 1))
    y = sole_h + high
    got.append(c.tube([(cx + 0.027 * math.cos(a), y - 0.004, z0 + 0.19 * L + 0.040 * math.sin(a))
                       for a in [2 * math.pi * i / 16 for i in range(16)]], 0.0045, 5,
                      slot="paper" if upper != "paper" else "plastic"))
    got.append(kit.plan([(cx + 0.022 * math.cos(a), z0 + 0.19 * L + 0.034 * math.sin(a))
                         for a in [2 * math.pi * i / 12 for i in range(12)]], y - 0.006, y - 0.001,
                        slot="plastic" if upper != "plastic" else "fabric", bev=0, seg=1))
    if kind != "boot" or True:
        for i in range(3):
            v = 0.37 + 0.075 * i
            yy = sole_h + (high * 0.88 - (high * 0.88 - 0.072) * (i / 2.0)) + 0.002
            got.append(c.tube([(cx - 0.017, yy - 0.004, z0 + v * L), (cx, yy + 0.003, z0 + (v + 0.02) * L),
                               (cx + 0.017, yy - 0.004, z0 + v * L)], 0.0028, 5, closed=False,
                              slot="enamel" if upper != "enamel" else "plastic"))
    if kind == "trainer":
        for s in (-1, 1):
            got.append(c.box(cx + s * 0.043 - 0.002, cx + s * 0.043 + 0.002, sole_h + 0.018, sole_h + 0.030,
                             z0 + 0.25 * L, z0 + 0.70 * L, "plastic" if upper != "plastic" else "enamel", 0))
    return got


def shoe_rack():
    p = c.Prop("shoe_rack", "shoe_rack")
    add = lambda *q: p.add("body", *q)
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.035), s * HW))
        add(c.box(x0, x1, 0.0, 1.57, BACK, BACK + 0.035, "metal", 0.004))
        add(c.box(x0, x1, 0.0, 0.030, BACK + 0.035, FRONT, "metal", 0.004))
        add(c.box(x0, x1, 0.030, 1.30, FRONT - 0.040, FRONT - 0.020, "metal", 0.004))
        for i in range(28):
            add(c.disc((s * (HW - 0.0175), 0.08 + 0.052 * i, BACK + 0.0352), "+z", 0.005, 6, "plastic"))
    add(c.box(-HW + 0.035, HW - 0.035, 0.08, 1.45, BACK, BACK + 0.012, "wood", 0.002))
    add(c.box(-HW, HW, 1.47, H, BACK, BACK + 0.050, "wood", 0.008))
    for i, w in enumerate((0.10, 0.06, 0.13, 0.05)):
        x = -0.24 + i * 0.13
        add(c.box(x, x + w * 0.9, 1.515, 1.555, BACK + 0.050, BACK + 0.053, "enamel", 0.001, 1))
    kinds = (("boot", ("wood", "plastic", "wood")), ("trainer", ("enamel", "fabric", "paper")),
             ("dress", ("plastic", "wood", "plastic")), ("trainer", ("paper", "plastic", "enamel")))
    for y, (kind, slots) in zip(LEVELS, kinds):
        zc, yc = 0.0, y + 0.035
        board = [c.box(-HW + 0.035, HW - 0.035, yc - 0.022, yc, -0.165, 0.165, "wood", 0.004),
                 c.box(-HW + 0.035, HW - 0.035, yc - 0.028, yc + 0.012, 0.165, 0.180, "metal", 0.003)]
        for i in range(6):
            x = -0.46 + 0.184 * i
            board.append(c.box(x - 0.028, x + 0.028, yc - 0.020, yc + 0.006, 0.180, 0.182, "enamel", 0))
        for i in range(6):
            x = -0.46 + 0.184 * i
            pair_x = x + (0.012 if i % 2 else -0.004)
            for q in shoe(pair_x, -0.135, kind, slots[(i // 2) % 3], i % 2):
                board.append(q.move(0.0, yc, 0.0))
        for q in board:
            q.rot_x(TILT, (0, yc, zc))
        add(*board)
        for s in (-1, 1):
            x0, x1 = sorted((s * (HW - 0.040), s * (HW - 0.030)))
            add(c.box(x0, x1, y - 0.04, y + 0.005, BACK + 0.012, 0.09, "metal", 0.002, 1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.90, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"shoe_rack": shoe_rack}
