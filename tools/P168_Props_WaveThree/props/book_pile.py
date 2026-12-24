"""A pile of books on the floor (P373 batch 63), not lootable: `book_pile`. 0.69 x 0.40 x 0.50 m.

Two leaning stacks of hardbacks and paperbacks of different sizes, a few fallen ones leaning against them and one
lying open face up: covers over recessed page blocks, spine bands. Clutter for the stacks and reading rooms."""
import math
import random

import common as c
from common import kit

W, H, D = 0.69, 0.40, 0.50
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SLOT = ("wood", "fabric", "plastic", "enamel", "metal")


def book(w, t, d, slot):
    """A book lying flat, centred on x and z, its bottom at 0, spine at -x."""
    k = min(0.004, t * 0.18)
    got = [c.box(-w / 2, w / 2, 0.0, k, -d / 2, d / 2, slot=slot, bev=0.0012, seg=1),
           c.box(-w / 2, w / 2, t - k, t, -d / 2, d / 2, slot=slot, bev=0.0012, seg=1),
           c.box(-w / 2, -w / 2 + 0.008, k, t - k, -d / 2, d / 2, slot=slot, bev=0.0012, seg=1),
           c.box(-w / 2 + 0.008, w / 2 - 0.006, k, t - k, -d / 2 + 0.006, d / 2 - 0.006, slot="paper", bev=0)]
    for z in (-d * 0.22, d * 0.24):
        got.append(c.box(-w / 2 - 0.001, -w / 2, k, t - k, z - 0.008, z + 0.008, slot="paper", bev=0))
    got.append(c.box(-w * 0.20, w * 0.25, t, t + 0.0006, -d * 0.12, d * 0.02, slot="paper", bev=0))
    return got


def stack(p, rnd, x, z, n, base):
    y = 0.0
    for i in range(n):
        t = rnd.uniform(0.022, 0.052)
        s = 1.0 - 0.3 * i / n
        got = book(rnd.uniform(0.15, 0.22) * s + 0.02, t, rnd.uniform(0.21, 0.27) * s + 0.01, rnd.choice(SLOT))
        a = base + rnd.uniform(-0.45, 0.45) + (math.pi if rnd.random() < 0.3 else 0.0)
        dx, dz = x + rnd.uniform(-0.018, 0.018), z + rnd.uniform(-0.018, 0.018)
        for q in got:
            p.add("body", q.rot("Y", a).move(dx, y, dz))
        y += t + 0.0008
        if y > H - 0.07:
            break


def leaning(p, x, z, w, t, d, ang, yaw, slot):
    """A book stood on its fore edge and tipped by ang from upright (towards -x when positive)."""
    got = book(w, t, d, slot)
    for q in got:
        q.rot("Z", math.pi / 2 - ang)
    pts = [v.co for q in got for v in q.bm.verts]
    low = min(v.y for v in pts)
    mid = (min(v.x for v in pts) + max(v.x for v in pts)) / 2
    for q in got:
        q.move(-mid, -low, 0)
        p.add("body", q.rot("Y", yaw).move(x, 0, z))


def opened(p, x, z, yaw):
    got = []
    for s in (-1, 1):
        xa, xb = sorted((0.0, s * 0.130))
        got.append(c.box(xa, xb, 0.0, 0.004, -0.095, 0.095, slot="fabric", bev=0.0012, seg=1))
        pts = [(0.0, 0.004), (s * 0.122, 0.004), (s * 0.122, 0.012), (s * 0.060, 0.022), (s * 0.018, 0.020),
               (0.0, 0.008)]
        got.append(kit.section(pts, -0.089, 0.089, slot="paper", bev=0))
        for k in range(8):              # lines of text
            zz = -0.070 + 0.019 * k
            xa, xb = sorted((s * 0.066, s * 0.112))
            y = 0.022 - 0.010 * (0.089 - 0.060) / 0.062
            line = c.box(xa, xb, y - 0.001, y + 0.0006, zz, zz + 0.004, slot="plastic", bev=0)
            line.rot("Z", -s * math.atan2(0.010, 0.062), (s * 0.089, y, 0))
            got.append(line)
    for q in got:
        p.add("body", q.rot("Y", yaw).move(x, 0, z))


def book_pile():
    p = c.Prop("book_pile", "book_pile")
    rnd = random.Random(21)
    stack(p, rnd, -0.150, -0.060, 11, 0.1)
    stack(p, rnd, 0.095, -0.065, 6, 1.4)
    leaning(p, 0.255, -0.020, 0.160, 0.035, 0.220, 0.50, 0.15, "plastic")
    leaning(p, -0.270, 0.060, 0.130, 0.028, 0.190, -0.45, 0.35, "enamel")
    opened(p, 0.040, 0.125, 0.25)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.4)
    p.anchors["interact"] = (0.0, 0.20, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"book_pile": book_pile}
