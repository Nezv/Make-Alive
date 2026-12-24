"""The range target poster (batch 66), not lootable: `target_poster`. 0.60 x 0.80 x 0.012 m.

A paper target pinned flat on the wall: origin at its own bottom, hung at about 1.1 m. A sheet with a curled corner,
scoring rings round a dark bull, centre lines, corner marks, blank header bars, a grouping of bullet holes and tape
at the top corners."""
import math

import common as c
from common import kit
import gym66kit as g

W, H, D = 0.60, 0.80, 0.012
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CY = 0.385
FACE = BACK + 0.0030


def ring(p, r0, r1, z, slot, n=40):
    bm = c.bmesh.new()
    a = [bm.verts.new((r0 * math.cos(2 * math.pi * i / n), CY + r0 * math.sin(2 * math.pi * i / n), z)) for i in range(n)]
    b = [bm.verts.new((r1 * math.cos(2 * math.pi * i / n), CY + r1 * math.sin(2 * math.pi * i / n), z)) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], b[i], b[j], a[j]))
    p.add("body", c.piece(bm, slot))


def target_poster():
    p = c.Prop("target_poster", "target_poster")
    g.box(p, -HW, HW, 0.0, H, BACK, FACE, "paper", 0.0006)
    ring(p, 0.0, 0.080, FACE + 0.0006, "plastic")
    for i, r in enumerate((0.040, 0.080, 0.120, 0.165, 0.210, 0.255)):
        ring(p, r - 0.0025, r + 0.0025, FACE + 0.0012, "enamel" if r <= 0.080 else "plastic")
    ring(p, 0.0, 0.016, FACE + 0.0016, "enamel")
    for r in (0.100, 0.143, 0.188, 0.232):     # the score figures' marks
        for dx, dy in ((r, 0), (-r, 0), (0, r), (0, -r)):
            g.box(p, dx - 0.006, dx + 0.006, CY + dy - 0.010, CY + dy + 0.010, FACE, FACE + 0.0018, "fabric", 0)
    for s in (-1, 1):
        for t in (0.040, 0.735):
            g.box(p, s * 0.255 - 0.022, s * 0.255 + 0.022, t, t + 0.006, FACE, FACE + 0.001, "plastic", 0)
            g.box(p, s * 0.274 - 0.003, s * 0.274 + 0.003, t - 0.016, t + 0.022, FACE, FACE + 0.001, "plastic", 0)
    g.box(p, -0.160, 0.160, 0.718, 0.752, FACE, FACE + 0.001, "plastic", 0)
    g.box(p, -0.100, 0.100, 0.690, 0.702, FACE, FACE + 0.001, "fabric", 0)
    g.box(p, -0.210, 0.210, 0.052, 0.062, FACE, FACE + 0.001, "fabric", 0)
    holes = [(0.012, 0.022), (-0.031, 0.004), (0.046, -0.028), (-0.008, -0.052), (0.070, 0.055), (-0.095, 0.090),
             (0.028, 0.068), (0.135, -0.070), (-0.060, -0.118), (0.005, -0.008)]
    for x, y in holes:
        p.add("body", c.disc((x, CY + y, FACE + 0.0022), "+z", 0.0075, 7, slot="paper"))
        p.add("body", c.disc((x + 0.0006, CY + y, FACE + 0.0028), "+z", 0.0045, 7, slot="plastic"))
    for s in (-1, 1):
        tape = c.box(s * 0.252 - 0.040, s * 0.252 + 0.040, H - 0.057, H - 0.033, FACE + 0.001, FACE + 0.003, slot="wood",
                     bev=0.0004, seg=1)
        p.add("body", tape.rot("Z", -s * 0.75, (s * 0.252, H - 0.045, 0)))
    # the lower right corner curls off the wall
    curl = [(HW - 0.080, 0.0), (HW, 0.080), (HW - 0.012, 0.012)]
    bm = c.bmesh.new()
    vs = [bm.verts.new((curl[0][0], 0.0005, FACE + 0.0004)), bm.verts.new((curl[1][0], curl[1][1], FACE + 0.0004)),
          bm.verts.new((HW - 0.055, 0.052, FRONT))]
    bm.faces.new(vs)
    p.add("body", c.piece(bm, "enamel"))
    return g.finish(p, W, H, D, 0.40)


BUILDERS = {"target_poster": target_poster}
