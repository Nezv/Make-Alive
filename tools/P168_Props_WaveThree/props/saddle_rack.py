"""A wall saddle rack with a saddle on it (P373, batch 71), not lootable: `saddle_rack`. 0.60 x 0.90 x 0.62 m.

It hangs on the wall (origin at its own bottom, flat back): a wooden back board, a padded arm on an angle brace, an
English saddle over the arm with flaps, a raised pommel and cantle, stirrups on leathers, and a bridle on a peg."""
import math

import bmesh

import common as c
from common import kit

W, H, D = 0.60, 0.90, 0.62
HW, BACK, FRONT = W / 2, -D / 2, D / 2
ARM = 0.62                      # the top of the arm


def sheet(p, fn, nu, nv, slot, t=0.012):
    """A thick curved leather: fn(u, v) -> (point, normal-ish up vector), u v in 0..1."""
    bm = bmesh.new()
    a, b = [], []
    for j in range(nv + 1):
        ra, rb = [], []
        for i in range(nu + 1):
            q, n = fn(i / nu, j / nv)
            ra.append(bm.verts.new(q + n * (t / 2)))
            rb.append(bm.verts.new(q - n * (t / 2)))
        a.append(ra)
        b.append(rb)
    for j in range(nv):
        for i in range(nu):
            bm.faces.new((a[j][i], a[j][i + 1], a[j + 1][i + 1], a[j + 1][i]))
            bm.faces.new((b[j][i], b[j + 1][i], b[j + 1][i + 1], b[j][i + 1]))
    edge = [(0, i) for i in range(nu + 1)] + [(j, nu) for j in range(1, nv + 1)] + \
           [(nv, i) for i in range(nu - 1, -1, -1)] + [(j, 0) for j in range(nv - 1, 0, -1)]
    for (j, i), (k, m) in zip(edge, edge[1:] + edge[:1]):
        bm.faces.new((a[j][i], b[j][i], b[k][m], a[k][m]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    p.add("body", c.piece(bm, slot))


def drape(z0, z1, half, low, rise, cz=0.02):
    """A leather laid over the arm: u goes from one side's hem over the top to the other's, v from back to front."""
    def fn(u, v):
        s = 2 * u - 1
        z = z0 + (z1 - z0) * v
        a = abs(s)
        x = half * math.sin(min(a, 0.75) / 0.75 * math.pi / 2) * (1 if s > 0 else -1)
        top = ARM + 0.065 + rise * (2 * v - 1) ** 2
        y = top - low * max(0.0, a - 0.22) ** 1.5 / 0.78 ** 1.5
        belly = 1.0 - 0.30 * a ** 2 * (2 * v - 1) ** 2
        z = cz + (z - cz) * belly * (1.0 - 0.50 * a ** 4) + 0.055 * a ** 2
        n = c.Vector((s * a, 1.0 - a * 0.85, 0)).normalized()
        return c.Vector((x, y, z)), n
    return fn


def saddle(p):
    sheet(p, drape(-0.17, 0.27, 0.235, 0.34, 0.035), 20, 8, "wood", 0.016)          # the flaps
    sheet(p, drape(-0.21, 0.25, 0.155, 0.13, 0.055), 16, 10, "fabric", 0.030)         # the skirts
    # the seat: a soft dished pad, high at the cantle (back) and the pommel (front)
    def seat(q):
        t = q.z / 0.21
        y = q.y + 0.085 * max(0.0, -t) ** 2 + 0.070 * max(0.0, t) ** 2 - 0.9 * q.x * q.x
        x = q.x * (1.0 - 0.45 * max(0.0, t) ** 1.5)
        return c.Vector((x, y + ARM + 0.105, q.z + 0.02))
    p.add("body", c.soft_box((0.26, 0.055, 0.42), 0.024, seat, flat=(8, 1, 12), round_=2, slot="wood"))
    welt = [seat(c.Vector((0.125 * math.cos(2 * math.pi * i / 28), 0.026, 0.195 * math.sin(2 * math.pi * i / 28))))
            for i in range(28)]
    p.add("body", c.tube(welt, 0.006, 6, slot="plastic"))
    for s in (-1, 1):
        x = s * 0.245
        # the stirrup leather and iron
        p.add("body", c.box(x - 0.004, x + 0.004, 0.205, 0.55, 0.075, 0.105, slot="plastic", bev=0.001, seg=1))
        p.add("body", c.box(x - 0.006, x + 0.006, 0.40, 0.43, 0.067, 0.113, slot="metal", bev=0.001, seg=1))
        iron = [(x, 0.215, 0.09), (x, 0.19, 0.135), (x, 0.11, 0.155), (x, 0.09, 0.09), (x, 0.11, 0.025),
                (x, 0.19, 0.045)]
        p.add("body", c.tube(iron, 0.008, 8, slot="metal"))
        p.add("body", c.box(x - 0.022, x + 0.022, 0.086, 0.100, 0.040, 0.140, slot="metal", bev=0.003, seg=1))


def rack(p):
    p.add("body", c.box(-0.17, 0.17, 0.28, 0.86, BACK, BACK + 0.028, bev=0.006, seg=1))
    for x in (-0.13, 0.13):
        for y in (0.32, 0.82):
            p.add("body", kit.cyl(0.010, BACK + 0.028, BACK + 0.034, (x, y), "z", 8, slot="metal", bev=0.001))
    p.add("body", c.box(-0.045, 0.045, ARM - 0.07, ARM, BACK + 0.028, 0.24, bev=0.020, seg=2))
    p.add("body", c.box(-0.075, 0.075, ARM - 0.012, ARM + 0.035, BACK + 0.028, 0.175, slot="fabric", bev=0.022, seg=2))
    p.add("body", c.tube([(0.0, 0.32, BACK + 0.03), (0.0, ARM - 0.065, 0.10)], 0.018, 8, closed=False, slot="metal"))
    # a bridle hung from a peg above
    z = BACK + 0.075
    p.add("body", kit.cyl(0.018, BACK + 0.028, z + 0.02, (0.11, 0.80), "z", 10, slot="wood", bev=0.003))
    for dx, low in ((0.055, 0.34), (0.095, 0.44)):
        loop = [(0.11 - 0.012, 0.822, z), (0.11 + 0.012, 0.822, z), (0.11 + dx, 0.68, z), (0.11 + dx * 0.8, low, z),
                (0.11, low - 0.07, z), (0.11 - dx * 0.8, low, z), (0.11 - dx, 0.68, z)]
        p.add("body", c.tube(loop, 0.007, 6, slot="plastic"))
    for x in (0.11 - 0.078, 0.11 + 0.078):
        ring = [(x + 0.024 * math.cos(i * math.pi / 6), 0.36 + 0.024 * math.sin(i * math.pi / 6), z + 0.004)
                for i in range(12)]
        p.add("body", c.tube(ring, 0.004, 6, slot="metal"))


def saddle_rack():
    p = c.Prop("saddle_rack", "saddle_rack")
    rack(p)
    saddle(p)
    low = min(v.co.y for q in p.parts["body"] for v in q.bm.verts)
    for q in p.parts["body"]:
        q.move(0.0, -low, 0.0)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.62, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"saddle_rack": saddle_rack}
