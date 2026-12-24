"""Rectangular hay bales stacked indoors (P373, batch 71), not lootable: `hay_bale_indoors`. 1.20 x 0.85 x 0.66 m.

Two bales below and one across on top, each squared but ragged, scored in flakes, bound with two twines, stalks
sticking out all over and loose hay round the foot."""
import math
import random

import common as c
from common import kit

W, H, D = 1.28, 0.85, 0.74
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def straw(rnd, at, length, direction, slot="paper"):
    q = c.box(0.0, length, -0.002, 0.002, -0.003, 0.003, slot=slot, bev=0)
    d = c.Vector(direction).normalized()
    m = d.to_track_quat("X", "Z").to_matrix().to_4x4()
    return q.transform(kit.Matrix.Translation(at) @ m)


def bale(p, cx, y0, cz, w, h, d, turn, seed):
    rnd = random.Random(seed)
    half = c.Vector((w / 2, h / 2, d / 2))

    def rough(q):
        flake = -0.009 if abs((q.x / 0.11) % 1.0 - 0.5) > 0.40 and abs(q.x) < half.x - 0.05 else 0.0
        out = c.Vector((0.0, q.y / half.y, q.z / half.z))
        n = c.Vector((rnd.uniform(-0.006, 0.006), rnd.uniform(-0.006, 0.006), rnd.uniform(-0.006, 0.006)))
        return q + out * flake + n

    got = [c.soft_box((w - 0.02, h - 0.012, d - 0.02), 0.035, rough, flat=(18, 4, 6), round_=2, slot="fabric")]
    # stalks lying on the faces and poking out
    for _ in range(280):
        face = rnd.choice((0, 1, 2, 2, 1, 3, 4))
        x = rnd.uniform(-half.x + 0.05, half.x - 0.09)
        y, z = rnd.uniform(-half.y + 0.03, half.y - 0.03), rnd.uniform(-half.z + 0.03, half.z - 0.03)
        lift = rnd.uniform(-0.05, 0.25)
        if face == 1:
            at, to = (x, half.y - 0.008, z), (1.0, lift * 0.4, rnd.uniform(-0.6, 0.6))
        elif face in (2, 3):
            s = 1 if face == 2 else -1
            at, to = (x, y, s * (half.z - 0.012)), (1.0, rnd.uniform(-0.8, 0.8), s * lift * 0.5)
        else:
            s = 1 if face == 0 else -1
            at, to = (s * (half.x - 0.025), y, z), (s * 1.0, rnd.uniform(-0.8, 0.8), rnd.uniform(-0.8, 0.8))
        got.append(straw(rnd, at, rnd.uniform(0.04, 0.085), to, "paper" if rnd.random() < 0.6 else "enamel"))
    for x in (-w * 0.24, w * 0.24):
        hy, hz = h / 2 - 0.006, d / 2 - 0.006
        ring = [(x, -hy, -hz + 0.02), (x, -hy + 0.02, -hz), (x, hy - 0.025, -hz), (x, hy, -hz + 0.025),
                (x, hy, hz - 0.025), (x, hy - 0.025, hz), (x, -hy + 0.02, hz), (x, -hy, hz - 0.02)]
        got.append(c.tube(ring, 0.0055, 6, slot="wood"))
    for q in got:
        q.rot("Y", turn).move(cx, y0 + h / 2, cz)
    p.add("body", *got)


def hay_bale_indoors():
    p = c.Prop("hay_bale_indoors", "hay_bale_indoors")
    bale(p, -0.295, 0.0, 0.0, 0.56, 0.42, 0.62, 0.0, 1)
    bale(p, 0.295, 0.0, -0.01, 0.56, 0.40, 0.60, 0.02, 2)
    bale(p, -0.04, 0.415, -0.02, 0.98, 0.40, 0.48, -0.06, 3)
    rnd = random.Random(12)
    for _ in range(90):
        x, z = rnd.uniform(-0.52, 0.52), rnd.uniform(0.25, 0.30)
        q = straw(rnd, (x, rnd.uniform(0.003, 0.012), z), rnd.uniform(0.04, 0.07),
                  (rnd.uniform(-1, 1), 0.02, rnd.uniform(-0.3, 0.3)))
        p.add("body", q)
    pts = [v.co for q in p.parts["body"] for v in q.bm.verts]
    low = min(v.y for v in pts)
    for q in p.parts["body"]:
        q.move(0.0, -low, 0.0)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.55, FRONT)
    p.col = [(-HW, HW, 0.0, 0.43, BACK, FRONT), (-0.54, 0.46, 0.43, H, -0.30, 0.26)]
    return p


BUILDERS = {"hay_bale_indoors": hay_bale_indoors}
