"""A pallet of cement sacks (P373, batch 71), not lootable: `cement_bags`. 1.20 x 0.72 x 0.80 m.

Paper sacks laid crosswise in layers on a wooden pallet, each sagging with pinched stitched ends and a printed band
(shapes only, nothing to read); the top layer is half used and one sack has burst, spilling powder."""
import math
import random

import bmesh

import common as c
import pallet as pal
from common import kit

HW, BACK, FRONT = pal.HW, pal.BACK, pal.FRONT
H = 0.72


def sack(p, x, y, z, turn, seed):
    """One 0.56 x 0.11 x 0.37 sack, its long side along x before the turn."""
    rnd = random.Random(seed)
    w, h, d = 0.56, 0.118, 0.37

    def shape(q):
        u = q.x / (w / 2)
        v = q.z / (d / 2)
        pinch = 1.0 - 0.80 * max(0.0, abs(u) - 0.72) / 0.28
        bulge = 1.0 - 0.18 * v * v
        yy = q.y * pinch * bulge
        return c.Vector((q.x, yy, q.z * (1.0 - 0.03 * (1 - u * u))))

    got = [c.soft_box((w, h, d), 0.045, shape, flat=(6, 1, 3), round_=2, slot="paper")]
    band = rnd.choice(("fabric", "wood"))
    # the printed band, laid on the sack's top in a grid as fine as the sack's own
    bm = bmesh.new()
    grid = [[bm.verts.new(shape(c.Vector((-0.09 + 0.03 * i, h / 2, -0.13 + 0.026 * j))) + c.Vector((0, 0.0045, 0)))
             for j in range(11)] for i in range(7)]
    for i in range(6):
        for j in range(10):
            bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
    top = [c.piece(bm, band)]
    got += top
    for s in (-1, 1):
        got.append(c.box(s * 0.268 - 0.004, s * 0.268 + 0.004, -0.008, 0.008, -d / 2 + 0.035, d / 2 - 0.035,
                         slot="wood", bev=0))
    for g in got:
        g.rot("Y", turn + rnd.uniform(-0.05, 0.05)).move(x + rnd.uniform(-0.008, 0.008), y + h / 2, z)
    p.add("body", *got)


def cement_bags():
    p = c.Prop("cement_bags", "cement_bags")
    pal.deck(p)
    y = pal.H
    k = 0
    for layer in range(5):
        dy = y + layer * 0.108
        if layer % 2 == 0:
            spots = [(sx, sz, 0.0) for sz in (-0.195, 0.195) for sx in (-0.295, 0.295)]
        else:
            spots = [(x, 0.0, math.pi / 2) for x in (-0.39, 0.0, 0.39)]
        if layer == 4:
            spots = spots[:2]
        for x, z, t in spots:
            k += 1
            sack(p, x, dy, z, t, k)
    # the spill
    rnd = random.Random(4)
    p.add("body", kit.lathe([(0.0, 0.11), (0.012, 0.085), (0.030, 0.03), (0.034, 0.0)], (0.45, pal.H - 0.004, 0.26),
                            "y", 14, slot="enamel", bev=0))
    for _ in range(24):
        x, z, r = 0.45 + rnd.uniform(-0.12, 0.12), 0.27 + rnd.uniform(-0.1, 0.11), rnd.uniform(0.006, 0.016)
        p.add("body", kit.lathe([(0.0, r), (r * 0.8, 0.0)], (x, pal.H - 0.001, z), "y", 6, slot="enamel", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.55, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cement_bags": cement_bags}
