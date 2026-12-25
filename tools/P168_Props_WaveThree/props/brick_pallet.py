"""A pallet of bricks (P373, batch 71), not lootable: `brick_pallet`. 1.20 x 0.92 x 0.80 m.

Pierced bricks stacked crosswise in courses on a wooden pallet, two steel straps over the stack, the top course partly
taken and a few bricks lying on it. Only the bricks that can be seen are modelled."""
import random

import bmesh

import common as c
import pallet as pal
from common import kit

HW, BACK, FRONT = pal.HW, pal.BACK, pal.FRONT
H = 0.92
BL, BH, BW = 0.215, 0.066, 0.102
COURSE = BH + 0.004


def brick(p, x, y, z, turn=0.0, holes=False):
    q = c.box(-BL / 2, BL / 2, 0.0, BH, -BW / 2, BW / 2, slot="terracotta", bev=0.004, seg=1)
    got = [q]
    if holes:
        for i in range(3):
            got.append(c.disc((-0.058 + 0.058 * i, BH + 0.0006, 0.0), "+y", 0.019, n=8, slot="plastic"))
    for g in got:
        g.rot("Y", turn).move(x, y, z)
    p.add("body", *got)


def brick_pallet():
    p = c.Prop("brick_pallet", "brick_pallet")
    pal.deck(p)
    rnd = random.Random(11)
    levels = 10
    for k in range(levels):
        y = pal.H + k * COURSE
        along = k % 2 == 0
        nx, nz = (5, 7) if along else (11, 3)
        dx, dz = (BL + 0.004, BW + 0.004) if along else (BW + 0.004, BL + 0.004)
        for i in range(nx):
            for j in range(nz):
                edge = i in (0, nx - 1) or j in (0, nz - 1)
                top = k == levels - 1
                if not edge and k < levels - 2:
                    continue
                if top and ((i >= nx - 4 and j >= 1) or (i >= nx - 2)):
                    continue
                x = (i - (nx - 1) / 2) * dx + rnd.uniform(-0.003, 0.003)
                z = (j - (nz - 1) / 2) * dz + rnd.uniform(-0.003, 0.003)
                brick(p, x, y, z, 0.0 if along else 1.5708, holes=top or (k == levels - 2 and i >= nx - 5))
    ytop = pal.H + levels * COURSE - 0.004
    brick(p, 0.28, ytop - COURSE, 0.10, 0.4, True)
    brick(p, 0.45, ytop - COURSE, -0.12, 1.2, True)
    brick(p, -0.25, ytop, 0.05, -0.2, True)
    # straps over the left of the stack
    for x in (-0.42, -0.05):
        p.add("body", c.box(x - 0.012, x + 0.012, ytop, ytop + 0.004, -0.37, 0.37, slot="metal", bev=0.001, seg=1))
        for s in (-1, 1):
            z0, z1 = sorted((s * 0.372, s * 0.378))
            p.add("body", c.box(x - 0.012, x + 0.012, pal.H - 0.02, ytop + 0.004, z0, z1, slot="metal", bev=0.001, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.70, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"brick_pallet": brick_pallet}
