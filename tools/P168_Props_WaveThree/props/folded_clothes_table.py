"""The clothes shop's display table (S107 batch 68): `folded_clothes_table`. 1.50 x 1.06 x 0.85 m, stands free.

A wooden table with tapered legs and a low shelf, on it neat stacks of folded shirts with collars and buttons, piles of
folded jeans with back pockets, rolled belts, and a price card in a stand; more folded knitwear below."""
import math

import common as c
from common import kit

W, H, D = 1.50, 1.06, 0.85
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.76


def folded(p, cx, y, cz, w, h, d, slot, turn):
    q = c.soft_box((w, h, d), min(h * 0.45, 0.014), lambda v: v + c.Vector((cx, y + h / 2, cz)), flat=(3, 1, 3),
                   round_=1, slot=slot)
    q.rot("Y", turn, (cx, 0, cz))
    p.add("body", q)


def shirts(p, cx, y, cz, n, slot, collar=True):
    for k in range(n):
        folded(p, cx + 0.006 * math.sin(k * 2.2 + cz * 9), y + k * 0.032, cz, 0.24, 0.033, 0.30, slot,
               0.05 * math.sin(k * 1.7 + cx * 7))
    top = y + n * 0.032
    if collar:
        for s in (-1, 1):
            flap = c.kit.plan([(cx + s * 0.004, cz - 0.150), (cx + s * 0.070, cz - 0.140), (cx + s * 0.055, cz - 0.092),
                               (cx + s * 0.012, cz - 0.105)], top - 0.001, top + 0.008, slot=slot, bev=0.002, seg=1)
            p.add("body", flap)
        p.add("body", c.box(cx - 0.006, cx + 0.006, top - 0.001, top + 0.003, cz - 0.100, cz + 0.145, slot, 0.001, 1))
        for i in range(4):
            p.add("body", kit.cyl(0.006, top + 0.003, top + 0.0055, (cx, cz - 0.07 + 0.06 * i), "y", 8,
                                  slot="plastic", bev=0))
    else:
        p.add("body", c.tube([(cx + 0.055 * math.cos(a), top + 0.002, cz - 0.150 + 0.050 * math.sin(a))
                              for a in [math.pi * i / 10 for i in range(11)]], 0.007, 6, closed=False, slot=slot))


def jeans(p, cx, y, cz, n, slot):
    for k in range(n):
        folded(p, cx + 0.005 * math.sin(k * 3), y + k * 0.042, cz, 0.28, 0.043, 0.33, slot, 0.04 * math.sin(k * 2.9 + 1))
    top = y + n * 0.042
    for s in (-1, 1):
        a = cx + s * 0.065
        p.add("body", c.kit.plan([(a - 0.048, cz - 0.075), (a + 0.048, cz - 0.075), (a + 0.046, cz + 0.030),
                                  (a, cz + 0.058), (a - 0.046, cz + 0.030)], top - 0.001, top + 0.004, slot=slot,
                                 bev=0.0015, seg=1))
    p.add("body", c.box(cx - 0.135, cx + 0.135, top - 0.001, top + 0.006, cz - 0.150, cz - 0.118, slot, 0.002, 1))
    p.add("body", c.box(cx + 0.045, cx + 0.095, top + 0.006, top + 0.008, cz - 0.146, cz - 0.122, "wood", 0))


def folded_clothes_table():
    p = c.Prop("folded_clothes_table", "folded_clothes_table")
    add = lambda *q: p.add("body", *q)
    add(c.box(-HW, HW, TOP - 0.045, TOP, BACK, FRONT, "wood", 0.008))
    for sx in (-1, 1):
        for sz in (-1, 1):
            rings = []
            for y, h, x, z in ((0.0, 0.022, HW - 0.05, FRONT - 0.05), (TOP - 0.045, 0.034, HW - 0.06, FRONT - 0.06)):
                rings.append([(sx * x - h, y, sz * z - h), (sx * x + h, y, sz * z - h),
                              (sx * x + h, y, sz * z + h), (sx * x - h, y, sz * z + h)])
            add(c.loft(rings, "metal", 0.003, 1))
    for s in (-1, 1):
        add(c.box(-HW + 0.085, HW - 0.085, TOP - 0.11, TOP - 0.045, s * (FRONT - 0.06) - 0.012,
                  s * (FRONT - 0.06) + 0.012, "metal", 0.003))
        add(c.box(s * (HW - 0.06) - 0.012, s * (HW - 0.06) + 0.012, TOP - 0.11, TOP - 0.045, -FRONT + 0.085,
                  FRONT - 0.085, "metal", 0.003))
    add(c.box(-HW + 0.05, HW - 0.05, 0.22, 0.25, BACK + 0.05, FRONT - 0.05, "wood", 0.005))
    for cx, slot, n, col in ((-0.55, "enamel", 6, True), (-0.27, "fabric", 4, True), (0.01, "paper", 5, False)):
        shirts(p, cx, TOP, -0.19, n, slot, col)
    for cx, slot, n, col in ((-0.54, "plastic", 3, False), (-0.25, "enamel", 5, False), (0.03, "fabric", 3, True)):
        shirts(p, cx, TOP, 0.19, n, slot, col)
    jeans(p, 0.34, TOP, -0.19, 5, "fabric")
    jeans(p, 0.54, TOP, 0.18, 4, "plastic")
    # rolled belts and the price card
    for i, (x, z) in enumerate(((0.28, 0.14), (0.31, 0.29))):
        for r in (0.052, 0.040, 0.028):
            add(kit.lathe([(0.0, r - 0.006), (0.0, r), (0.036, r), (0.036, r - 0.006)], (x, TOP, z), "y", 20,
                          closed=True, slot="wood" if i else "plastic", bev=0))
        add(c.box(x - 0.016, x + 0.016, TOP + 0.006, TOP + 0.030, z + 0.050, z + 0.058, "metal", 0.002, 1))
    add(kit.cyl(0.045, TOP, TOP + 0.008, (0.62, -0.20), "y", 16, slot="metal", bev=0.001))
    add(kit.cyl(0.005, TOP + 0.008, TOP + 0.20, (0.62, -0.20), "y", 8, slot="metal", bev=0))
    add(c.box(0.555, 0.685, TOP + 0.19, H, -0.206, -0.194, "enamel", 0.003))
    add(c.box(0.575, 0.665, TOP + 0.245, TOP + 0.272, -0.194, -0.193, "plastic", 0))
    add(c.box(0.595, 0.645, TOP + 0.212, TOP + 0.228, -0.194, -0.193, "plastic", 0))
    for x, slot, n in ((-0.45, "fabric", 3), (-0.08, "paper", 2), (0.32, "enamel", 4)):
        for k in range(n):
            folded(p, x, 0.25 + k * 0.055, 0.02 * math.sin(k + x * 5), 0.30, 0.056, 0.34, slot,
                   0.06 * math.sin(k * 2 + x * 11))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"folded_clothes_table": folded_clothes_table}
