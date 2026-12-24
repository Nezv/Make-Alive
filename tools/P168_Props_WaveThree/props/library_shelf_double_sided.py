"""The double-sided library stack (P373 batch 63), not lootable: `library_shelf_double_sided`. 1.20 x 2.10 x 0.62 m.

A free-standing steel-and-timber book stack read from both sides: end panels with a shelf-mark card, a middle back
board, a plinth, a capped top and five shelves a side filled with books of many sizes, some leaning, some gaps.
It stands in rows."""
import math
import random

import common as c
from common import kit

W, H, D = 1.20, 2.10, 0.62
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SX = 0.560                      # the end panels' inner faces
LEVELS = (0.150, 0.520, 0.890, 1.260, 1.630)    # the tops of the shelves
SLOT = ("wood", "fabric", "plastic", "paper", "enamel", "metal")


def carcass(p):
    for s in (-1, 1):
        xa, xb = sorted((s * SX, s * (HW - 0.008)))
        p.add("body", c.box(xa, xb, 0.0, 2.040, BACK + 0.010, FRONT - 0.010, slot="wood", bev=0.008))
        # the shelf-mark card holder on the end
        xa, xb = sorted((s * (HW - 0.008), s * (HW - 0.002)))
        p.add("body", c.box(xa, xb, 1.350, 1.560, -0.090, 0.090, slot="metal", bev=0.002, seg=1))
        xa, xb = sorted((s * (HW - 0.003), s * HW))
        p.add("body", c.box(xa, xb, 1.365, 1.545, -0.075, 0.075, slot="paper", bev=0))
    p.add("body", c.box(-SX, SX, 0.0, 2.010, -0.012, 0.012, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-SX, SX, 0.040, 0.120, BACK + 0.050, FRONT - 0.050, slot="plastic", bev=0.006, seg=1))
    p.add("body", c.box(-HW, HW, 2.040, H, BACK, FRONT, slot="wood", bev=0.012))
    p.add("body", c.box(-SX, SX, 1.990, 2.040, -0.280, 0.280, slot="wood", bev=0.006, seg=1))
    for y in LEVELS:
        p.add("body", c.box(-SX, SX, y - 0.030, y, -0.290, 0.290, slot="metal", bev=0.004, seg=1))
        for s in (-1, 1):
            for x in (-0.30, 0.30):     # label strips on the shelf lips
                za, zb = sorted((s * 0.290, s * 0.293))
                p.add("body", c.box(x - 0.060, x + 0.060, y - 0.025, y - 0.005, za, zb, slot="paper", bev=0))


def books(p, s, rnd):
    def put(x0, w, y, h, d, slot, lean=0.0):
        z1 = s * (0.270 - rnd.uniform(0.0, 0.020))
        za, zb = sorted((z1, z1 - s * d))
        got = [c.box(x0, x0 + w, y, y + h, za, zb, slot=slot, bev=0.0015 if w > 0.03 else 0, seg=1)]
        if rnd.random() < 0.6:          # a title band on the spine
            yy = y + h * rnd.uniform(0.55, 0.72)
            a, b = sorted((z1, z1 + s * 0.0012))
            got.append(c.box(x0 + 0.004, x0 + w - 0.004, yy, yy + h * 0.14, a, b,
                             slot="paper" if slot not in ("paper", "enamel") else "plastic", bev=0))
        if lean:
            for q in got:
                q.rot("Z", lean, (x0 + w, y, 0))
        p.add("body", *got)

    for y in LEVELS:
        x = -SX + 0.006
        run_slot = rnd.choice(SLOT)
        while x < SX - 0.050:
            if rnd.random() < 0.05:             # a gap with one book leaning on what follows
                x += rnd.uniform(0.050, 0.100)
                w, h = rnd.uniform(0.026, 0.040), rnd.uniform(0.220, 0.260)
                if x + h * 0.36 + w < SX:
                    a = 0.30
                    put(x + h * math.sin(a), w, y, h, 0.180, rnd.choice(SLOT), a)
                    x += h * math.sin(a) + w + 0.010
                continue
            if rnd.random() < 0.22:
                run_slot = rnd.choice(SLOT)
            w = rnd.uniform(0.022, 0.058)
            w = min(w, SX - 0.004 - x)
            h = rnd.uniform(0.200, 0.305)
            put(x, w, y, h, rnd.uniform(0.150, 0.215), run_slot if rnd.random() < 0.6 else rnd.choice(SLOT))
            x += w + 0.002


def library_shelf_double_sided():
    p = c.Prop("library_shelf_double_sided", "library_shelf_double_sided")
    carcass(p)
    rnd = random.Random(11)
    for s in (-1, 1):
        books(p, s, rnd)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"library_shelf_double_sided": library_shelf_double_sided}
